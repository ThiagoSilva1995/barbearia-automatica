"""Persistência opcional. Sem commit próprio e sem ligação com o app normal."""
from datetime import datetime, timezone
import json
import pytz
from sqlalchemy import select, update, delete, insert, func, text, and_, or_
from app.models import Agendamento, Servico, Produto, Barbeiro
from app.models.servico import agendamento_servico
from app.models.produto import agendamento_produto
from app.models.promocao import (Promocao, promocao_servicos, promocao_produtos,
    promocao_barbeiros, promocao_dias_semana, SnapshotPromocoes, SnapshotPromocaoItem,
    SnapshotPromocaoAplicacao)
from app.services.promocao_service import RegraPromocao

class ConflitoPromocao(ValueError):
    pass


VINCULOS = ((promocao_servicos, 'servico_id', 'servico_ids', Servico),
            (promocao_produtos, 'produto_id', 'produto_ids', Produto),
            (promocao_barbeiros, 'barbeiro_id', 'barbeiro_ids', Barbeiro),
            (promocao_dias_semana, 'dia', 'dias_semana', None))
CAMPOS = ('titulo', 'ativa', 'tipo_alvo', 'tipo_desconto', 'valor_beneficio', 'escopo_produtos',
          'escopo_barbeiros', 'data_inicio', 'data_fim', 'hora_inicio', 'hora_fim')


async def _escrita(db, identifier=0):
    if db.get_bind().dialect.name == 'sqlite':
        if await db.scalar(text('PRAGMA foreign_keys')) != 1:
            raise RuntimeError('Promoções exigem FKs habilitadas.')
        await db.execute(update(Promocao).where(Promocao.id == identifier).values(id=Promocao.id)
                         .execution_options(synchronize_session=False))
    elif db.get_bind().dialect.name == 'postgresql':
        # Mutex do CRUD deste módulo, antes de promoções e catálogo. Não usa lock de agendamento.
        await db.execute(text('SELECT pg_advisory_xact_lock(184556, 7202)'))
    else:
        raise RuntimeError('Banco não suportado.')


async def obter_promocao(db, identifier, *, bloquear=False):
    stmt = select(Promocao).where(Promocao.id == identifier).execution_options(populate_existing=True)
    if bloquear and db.get_bind().dialect.name == 'postgresql':
        stmt = stmt.with_for_update()
    obj = await db.scalar(stmt)
    if obj is None:
        raise LookupError('Promoção não encontrada.')
    return obj


async def vinculos_promocoes(db, ids):
    result = {identifier: {} for identifier in ids}
    if not ids:
        return result
    for table, coluna, attr, _ in VINCULOS:
        for identifier, value in (await db.execute(select(table.c.promocao_id, table.c[coluna])
                .where(table.c.promocao_id.in_(ids)).order_by(table.c[coluna]))).all():
            result[identifier].setdefault(attr, []).append(value)
    return result


def regra_do_modelo(obj, vinculos):
    return RegraPromocao(id=obj.id, versao=obj.versao, chave=obj.chave,
                        **{c: getattr(obj, c) for c in CAMPOS}, **vinculos)


async def listar_promocoes(db, pagina=1):
    total = await db.scalar(select(func.count()).select_from(Promocao))
    paginas = max(1, (total + 24) // 25)
    pagina = min(pagina, paginas)
    rows = (await db.scalars(select(Promocao).order_by(Promocao.id.desc()).offset((pagina-1)*25).limit(25))).all()
    return rows, await vinculos_promocoes(db, [r.id for r in rows]), {
        'pagina': pagina, 'total': total, 'total_paginas': paginas,
        'tem_anterior': pagina > 1, 'tem_proxima': pagina < paginas}


def _conferir_identidade(obj, chave, versao):
    if (not isinstance(chave, str) or not chave or chave != obj.chave
            or type(versao) is not int or versao != obj.versao):
        raise ConflitoPromocao('Promoção alterada ou substituída. Atualize a página.')


async def salvar_promocao(db, regra, *, identifier=None, chave=None, versao=None, descricao=None):
    if not isinstance(regra, RegraPromocao):
        raise ValueError('Regra inválida.')
    if descricao is not None and len(descricao) > 2000:
        raise ValueError('Descrição deve ter até 2000 caracteres.')
    await _escrita(db, identifier or 0)
    obj = await obter_promocao(db, identifier, bloquear=True) if identifier else Promocao(versao=1)
    if identifier:
        _conferir_identidade(obj, chave, versao)
    for table, coluna, attr, model in VINCULOS:
        ids = getattr(regra, attr)
        if len(ids) > 128:
            raise ValueError('Seleção muito extensa.')
        if model and ids:
            stmt = select(model.id).where(model.id.in_(ids)).order_by(model.id)
            if db.get_bind().dialect.name == 'postgresql':
                stmt = stmt.with_for_update(read=True)
            if set((await db.scalars(stmt)).all()) != set(ids):
                raise ValueError('Há item ou profissional inexistente na seleção.')
    if not identifier:
        db.add(obj)
    else:
        obj.versao += 1
    for field in CAMPOS:
        setattr(obj, field, getattr(regra, field))
    obj.requer_revisao = False
    obj.titulo = obj.titulo.strip()
    obj.descricao = descricao.strip() if descricao else None
    obj.atualizada_em = datetime.now(timezone.utc)
    await db.flush()
    for table, coluna, attr, _ in VINCULOS:
        await db.execute(delete(table).where(table.c.promocao_id == obj.id))
        if getattr(regra, attr):
            await db.execute(insert(table), [{'promocao_id': obj.id, coluna: i} for i in getattr(regra, attr)])
    await db.flush()
    return obj


async def definir_estado(db, identifier, *, chave=None, versao, ativa):
    if type(ativa) is not bool:
        raise ValueError('Estado inválido.')
    await _escrita(db, identifier)
    obj = await obter_promocao(db, identifier, bloquear=True)
    _conferir_identidade(obj, chave, versao)
    if ativa and obj.requer_revisao:
        raise ValueError('Edite os vínculos antes de reativar esta promoção.')
    # Estado desejado explícito; duplicar requisição não inverte de volta.
    if obj.ativa != ativa:
        obj.ativa = ativa
        obj.versao += 1
        obj.atualizada_em = datetime.now(timezone.utc)
    await db.flush()
    return obj


async def remover_promocao(db, identifier, *, chave=None, versao):
    await _escrita(db, identifier)
    obj = await obter_promocao(db, identifier, bloquear=True)
    _conferir_identidade(obj, chave, versao)
    await db.execute(delete(Promocao).where(Promocao.id == identifier))
    await db.flush()


async def desvincular_catalogo_sem_futuro(db, tipo, identifier, *, agora):
    """Preparação para integração futura dos cadastros; não exclui o próprio catálogo."""
    if tipo not in ('SERVICO', 'PRODUTO', 'BARBEIRO') or type(identifier) is not int or identifier <= 0:
        raise ValueError('Referência inválida.')
    if not isinstance(agora, datetime) or agora.tzinfo is None or agora.utcoffset() is None:
        raise ValueError('Informe o instante com fuso.')
    await _escrita(db)
    agora = agora.astimezone(pytz.timezone('America/Sao_Paulo'))
    futuros = or_(Agendamento.data > agora.date(), and_(Agendamento.data == agora.date(), Agendamento.hora >= agora.time().replace(tzinfo=None)))
    if tipo == 'BARBEIRO':
        vinculado = Agendamento.barbeiro_id == identifier
        table, coluna = promocao_barbeiros, 'barbeiro_id'
    else:
        assoc, campo = (agendamento_servico, 'servico_id') if tipo == 'SERVICO' else (agendamento_produto, 'produto_id')
        direta = select(assoc.c.agendamento_id).where(assoc.c[campo] == identifier)
        snapshots = select(SnapshotPromocoes.agendamento_id).join(SnapshotPromocaoItem).where(
            SnapshotPromocoes.vigente == True, SnapshotPromocaoItem.tipo == tipo,
            SnapshotPromocaoItem.referencia_id == identifier)
        vinculado = or_(Agendamento.id.in_(direta), Agendamento.id.in_(snapshots))
        table, coluna = (promocao_servicos, 'servico_id') if tipo == 'SERVICO' else (promocao_produtos, 'produto_id')
    if await db.scalar(select(Agendamento.id).where(futuros, vinculado).limit(1)) is not None:
        raise ValueError('Há atendimento futuro vinculado; exclusão bloqueada.')
    ids = (await db.scalars(select(table.c.promocao_id).where(table.c[coluna] == identifier))).all()
    if ids:
        await db.execute(update(Promocao).where(Promocao.id.in_(ids)).values(
            ativa=False, requer_revisao=True, versao=Promocao.versao+1, atualizada_em=datetime.now(timezone.utc)))
        await db.execute(delete(table).where(table.c[coluna] == identifier))
    return len(ids)


def snapshot_do_resultado(resultado, *, agendamento_id, revisao, data, hora, barbeiro_id,
                          barbeiro_nome, garantida_em):
    """Somente constrói o objeto; não adiciona, grava ou confirma agendamentos."""
    return SnapshotPromocoes(agendamento_id=agendamento_id, revisao=revisao,
        motor_versao=resultado.motor_versao, data_atendimento=data, hora_atendimento=hora,
        barbeiro_id_snapshot=barbeiro_id, barbeiro_nome_snapshot=barbeiro_nome, garantida_em=garantida_em,
        valor_bruto=resultado.bruto, desconto_total=resultado.desconto, valor_liquido=resultado.liquido,
        itens=[SnapshotPromocaoItem(tipo=l.item.tipo, referencia_id=l.item.referencia_id,
            nome_snapshot=l.item.nome, quantidade=l.item.quantidade, preco_unitario_snapshot=l.item.preco_unitario,
            valor_bruto=l.bruto, desconto=l.desconto, valor_liquido=l.liquido) for l in resultado.itens],
        aplicacoes=[SnapshotPromocaoAplicacao(promocao_id=a.id if a.origem == 'VIGENTE' else None,
            promocao_id_snapshot=a.id, chave_snapshot=a.chave, versao_snapshot=a.versao,
            titulo_snapshot=a.titulo, origem=a.origem, tipo_alvo=a.tipo_alvo,
            itens_referencia=[list(i) for i in a.itens], regra_snapshot=json.loads(a.regra_json),
            valor_bruto=a.bruto, desconto=a.desconto, valor_liquido=a.liquido) for a in resultado.aplicacoes])
