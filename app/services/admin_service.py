from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, case, or_, and_
from sqlalchemy.orm import selectinload
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import List, Optional, Dict
import pytz
from app.utils.phone_utils import format_phone_for_storage
import re
from app.utils.formatters import format_name

from app.models import Cliente, Barbeiro, Servico, Produto, Agendamento
from app.services.coordenacao_agenda import bloquear_exclusao_cliente

# ==========================================
# CLIENTES
# ==========================================


async def get_clientes(db: AsyncSession, search: str = None, limit: int = 100):
    query = select(Cliente).order_by(Cliente.nome)
    if search:
        query = query.where(Cliente.nome.ilike(f"%{search}%"))
    query = query.limit(limit)
    result = await db.execute(query)
    return result.scalars().all()


async def get_cliente_com_visitas(db: AsyncSession, cliente_id: int):
    """Retorna um cliente com a contagem de visitas na última semana"""
    stmt = select(Cliente).where(Cliente.id == cliente_id)
    result = await db.execute(stmt)
    cliente = result.scalars().first()
    return cliente


async def contar_visitas_ultima_semana(db: AsyncSession, cliente_id: int) -> int:
    """Conta quantas vezes o cliente teve agendamentos na última semana"""
    hoje = date.today()
    sete_dias_atras = hoje - timedelta(days=7)

    stmt = select(func.count(Agendamento.id)).where(
        Agendamento.cliente_id == cliente_id,
        Agendamento.data >= sete_dias_atras,
        Agendamento.data <= hoje,
    )
    result = await db.execute(stmt)
    return result.scalar() or 0


async def get_clientes_com_visitas(db: AsyncSession):
    """Retorna todos os clientes com a contagem de visitas na última semana"""
    stmt = select(Cliente).order_by(Cliente.nome)
    result = await db.execute(stmt)
    clientes = result.scalars().all()

    clientes_com_visitas = []
    for cliente in clientes:
        visitas = await contar_visitas_ultima_semana(db, cliente.id)
        clientes_com_visitas.append(
            {"cliente": cliente, "visitas_ultima_semana": visitas}
        )

    return clientes_com_visitas


TZ_SAO_PAULO = pytz.timezone("America/Sao_Paulo")


async def get_pagina_clientes_com_visitas(
    db: AsyncSession,
    *,
    q: str = "",
    pagina: int = 1,
    agora: Optional[datetime] = None,
):
    """Filtra/pagina clientes e agrega visitas, última visita e próximo agendamento sem N+1."""
    if not isinstance(q, str) or len(q) > 200:
        raise ValueError("Busca deve ter até 200 caracteres.")
    if type(pagina) is not int or pagina < 1:
        raise ValueError("Página deve ser um inteiro positivo.")
    q = q.strip()
    criterios = []
    if q:
        busca = Cliente.nome.icontains(q, autoescape=True)
        # Formatos nacionais/com 55 e pontuação comum; não alterar dados salvos.
        if re.fullmatch(r"[0-9\s()+.\-]+", q) and re.search(r"[0-9]", q):
            digitos = re.sub(r"[^0-9]", "", q)
            telefone = Cliente.telefone
            for separador in (" ", "+", "(", ")", "-", ".", "\t", "\r", "\n"):
                telefone = func.replace(telefone, separador, "")
            busca = or_(busca, telefone.contains(digitos, autoescape=True))
        criterios.append(busca)
    total = await db.scalar(select(func.count(Cliente.id)).where(*criterios)) or 0
    por_pagina = 25
    total_paginas = max(1, (total + por_pagina - 1) // por_pagina)
    pagina = min(pagina, total_paginas)
    offset = (pagina - 1) * por_pagina
    clientes = (await db.execute(select(Cliente).where(*criterios)
        .order_by(Cliente.nome, Cliente.id).offset(offset).limit(por_pagina))).scalars().all()
    dados_agendamentos = {}
    if clientes:
        if agora is None:
            agora_local = datetime.now(TZ_SAO_PAULO)
            # Preserva o mesmo hoje/corte semanal do helper legado quando agora não é fornecido.
            hoje_visitas = date.today()
        else:
            agora_local = agora.astimezone(TZ_SAO_PAULO) if agora.tzinfo is not None else agora
            hoje_visitas = agora_local.date()
        hoje = agora_local.date()
        hora_atual = agora_local.time()

        cliente_ids = [c.id for c in clientes]
        ja_ocorreu_ou_concluido = or_(
            Agendamento.pago.is_(True),
            Agendamento.data < hoje,
            and_(Agendamento.data == hoje, Agendamento.hora <= hora_atual),
        )
        futuro_nao_pago = and_(
            or_(Agendamento.pago.is_(False), Agendamento.pago.is_(None)),
            or_(
                Agendamento.data > hoje,
                and_(Agendamento.data == hoje, Agendamento.hora > hora_atual),
            ),
        )

        resumo_subq = (
            select(
                Agendamento.cliente_id.label("cliente_id"),
                func.sum(
                    case((Agendamento.data <= hoje_visitas, 1), else_=0)
                ).label("total"),
                func.sum(
                    case(
                        (
                            and_(
                                Agendamento.data <= hoje_visitas,
                                Agendamento.data >= hoje_visitas - timedelta(days=7),
                            ),
                            1,
                        ),
                        else_=0,
                    )
                ).label("semana"),
                func.max(
                    case((ja_ocorreu_ou_concluido, Agendamento.data), else_=None),
                    type_=Agendamento.data.type,
                ).label("ultima_visita"),
            )
            .where(Agendamento.cliente_id.in_(cliente_ids))
            .group_by(Agendamento.cliente_id)
            .subquery("resumo_agendamentos")
        )

        proximos_subq = (
            select(
                Agendamento.cliente_id.label("cliente_id"),
                Agendamento.data.label("prox_data"),
                Agendamento.hora.label("prox_hora"),
                func.row_number()
                .over(
                    partition_by=Agendamento.cliente_id,
                    order_by=(
                        Agendamento.data.asc(),
                        Agendamento.hora.asc(),
                        Agendamento.id.asc(),
                    ),
                )
                .label("rn"),
            )
            .where(
                Agendamento.cliente_id.in_(cliente_ids),
                futuro_nao_pago,
            )
            .subquery("proximos_agendamentos")
        )

        stmt_agendamentos = (
            select(
                resumo_subq.c.cliente_id,
                resumo_subq.c.total,
                resumo_subq.c.semana,
                resumo_subq.c.ultima_visita,
                proximos_subq.c.prox_data,
                proximos_subq.c.prox_hora,
            )
            .select_from(
                resumo_subq.outerjoin(
                    proximos_subq,
                    and_(
                        proximos_subq.c.cliente_id == resumo_subq.c.cliente_id,
                        proximos_subq.c.rn == 1,
                    ),
                )
            )
        )

        rows = (await db.execute(stmt_agendamentos)).all()
        for row in rows:
            proximo = (
                {"data": row.prox_data, "hora": row.prox_hora}
                if row.prox_data is not None and row.prox_hora is not None
                else None
            )
            dados_agendamentos[row.cliente_id] = (
                int(row.total or 0),
                int(row.semana or 0),
                row.ultima_visita,
                proximo,
            )
    itens = []
    for cliente in clientes:
        historico, semana, ultima_visita, proximo_agendamento = dados_agendamentos.get(
            cliente.id, (0, 0, None, None)
        )
        itens.append(
            {
                "cliente": cliente,
                "visitas_ultima_semana": semana,
                "visitas_total": historico,
                "ultima_visita": ultima_visita,
                "proximo_agendamento": proximo_agendamento,
            }
        )
    return {
        "clientes": itens, "q": q, "pagina": pagina, "por_pagina": por_pagina,
        "total_clientes": total, "total_paginas": total_paginas,
        "inicio": offset + 1 if clientes else 0, "fim": offset + len(clientes) if clientes else 0,
        "tem_anterior": pagina > 1, "tem_proxima": pagina < total_paginas,
    }


async def criar_cliente(
    db: AsyncSession, nome: str, telefone: str, data_nascimento: date
):
    # ✅ Formatar nome com função utilitária (mais robusto que .title())
    nome_formatado = format_name(nome)

    telefone_padronizado = format_phone_for_storage(telefone)

    # Verifica duplicidade
    stmt_check = select(Cliente).where(
        Cliente.telefone.like(f"%{telefone_padronizado[-9:]}")
    )
    if (await db.execute(stmt_check)).scalars().first():
        raise ValueError("Telefone já cadastrado!")

    novo_cliente = Cliente(
        nome=nome_formatado,  # ← Usa nome formatado pela função utilitária
        telefone=telefone_padronizado,
        data_nascimento=data_nascimento,
        parabens_enviado=False,
    )
    db.add(novo_cliente)
    await db.commit()
    await db.refresh(novo_cliente)
    return novo_cliente


async def atualizar_cliente(
    db: AsyncSession,
    cliente_id: int,
    nome: str,
    telefone: str,
    data_nascimento: date,
):
    # ✅ Formatar nome com função utilitária
    nome_formatado = format_name(nome)

    telefone_padronizado = format_phone_for_storage(telefone)

    stmt = select(Cliente).where(Cliente.id == cliente_id)
    res = await db.execute(stmt)
    cliente = res.scalars().first()

    if not cliente:
        raise ValueError("Cliente não encontrado")

    # Atualizar com valores formatados
    cliente.nome = nome_formatado  # ← Usa nome formatado
    cliente.telefone = telefone_padronizado
    cliente.data_nascimento = data_nascimento

    await db.commit()
    await db.refresh(cliente)

    return cliente


async def excluir_cliente(db: AsyncSession, cliente_id: int):
    try:
        cliente = await bloquear_exclusao_cliente(db, cliente_id)
        if cliente is None:
            await db.rollback()
            return False
        pago_id = (await db.execute(select(Agendamento.id).where(
            Agendamento.cliente_id == cliente_id, Agendamento.pago.is_(True)
        ).limit(1))).scalar_one_or_none()
        if pago_id is not None:
            raise ValueError("Cliente possui agendamento pago e não pode ser excluído.")
        await db.delete(cliente)
        await db.commit()
        return True
    except Exception:
        await db.rollback()
        raise


# ==========================================
# BARBEIROS
# ==========================================


async def get_barbeiros(db: AsyncSession):
    result = await db.execute(select(Barbeiro).order_by(Barbeiro.nome))
    return result.scalars().all()


async def criar_barbeiro(
    db: AsyncSession,
    nome: str,
    telefone: str,
) -> Barbeiro:
    nome_formatado = format_name(nome)
    from app.utils.phone_utils import format_phone_for_storage

    telefone_formatado = format_phone_for_storage(telefone)

    stmt_check = select(Barbeiro).where(Barbeiro.nome.ilike(nome_formatado))
    if (await db.execute(stmt_check)).scalars().first():
        raise ValueError("Barbeiro já cadastrado!")

    novo_barbeiro = Barbeiro(
        nome=nome_formatado,
        telefone=telefone_formatado,
    )

    db.add(novo_barbeiro)
    await db.commit()
    await db.refresh(novo_barbeiro)

    return novo_barbeiro


async def atualizar_barbeiro(
    db: AsyncSession,
    barbeiro_id: int,
    nome: str,
    telefone: str,
) -> Barbeiro:

    nome_formatado = format_name(nome)
    telefone_formatado = format_phone_for_storage(telefone)

    stmt = select(Barbeiro).where(Barbeiro.id == barbeiro_id)
    res = await db.execute(stmt)
    barbeiro = res.scalars().first()

    if not barbeiro:
        raise ValueError("Barbeiro não encontrado")

    barbeiro.nome = nome_formatado
    barbeiro.telefone = telefone_formatado

    await db.commit()
    await db.refresh(barbeiro)

    return barbeiro


async def excluir_barbeiro(db: AsyncSession, barbeiro_id: int):
    stmt = select(Barbeiro).where(Barbeiro.id == barbeiro_id)
    result = await db.execute(stmt)
    barbeiro = result.scalars().first()
    if barbeiro:
        await db.delete(barbeiro)
        await db.commit()
        return True
    return False


# ==========================================
# SERVIÇOS (CORTES)
# ==========================================


async def get_servicos(db: AsyncSession):
    result = await db.execute(select(Servico).order_by(Servico.nome))
    return result.scalars().all()


async def criar_servico(
    db: AsyncSession,
    nome: str,
    preco: float,
    duracao_minutos: int = None,
) -> Servico:
    """Cria um novo serviço com nome padronizado"""

    nome_formatado = format_name(nome)

    stmt_check = select(Servico).where(Servico.nome.ilike(nome_formatado))
    if (await db.execute(stmt_check)).scalars().first():
        raise ValueError("Serviço já cadastrado!")

    novo_servico = Servico(
        nome=nome_formatado,  # ← ✅ Nome formatado
        preco=preco,
        duracao_minutos=duracao_minutos,
    )

    db.add(novo_servico)
    await db.commit()
    await db.refresh(novo_servico)

    return novo_servico


async def atualizar_servico(
    db: AsyncSession,
    servico_id: int,
    nome: str,
    preco: float,
    duracao_minutos: int = None,
) -> Servico:
    """Atualiza serviço com nome padronizado"""

    nome_formatado = format_name(nome)

    stmt = select(Servico).where(Servico.id == servico_id)
    res = await db.execute(stmt)
    servico = res.scalars().first()

    if not servico:
        raise ValueError("Serviço não encontrado")

    servico.nome = nome_formatado
    servico.preco = preco
    if duracao_minutos is not None:
        servico.duracao_minutos = duracao_minutos

    await db.commit()
    await db.refresh(servico)

    return servico


async def excluir_servico(db: AsyncSession, servico_id: int):
    stmt = select(Servico).where(Servico.id == servico_id)
    result = await db.execute(stmt)
    servico = result.scalars().first()
    if servico:
        await db.delete(servico)
        await db.commit()
        return True
    return False


# ==========================================
# PRODUTOS
# ==========================================


async def get_produtos(db: AsyncSession):
    result = await db.execute(select(Produto).order_by(Produto.nome))
    return result.scalars().all()


async def criar_produto(
    db: AsyncSession,
    nome: str,
    preco: float,
    estoque: int = 0,
    descricao: str = None,
) -> Produto:

    nome_formatado = format_name(nome)

    # Verificar duplicidade
    stmt_check = select(Produto).where(Produto.nome.ilike(nome_formatado))
    if (await db.execute(stmt_check)).scalars().first():
        raise ValueError("Produto já cadastrado!")

    novo_produto = Produto(
        nome=nome_formatado,
        preco=preco,
        estoque=estoque,
        descricao=descricao,
    )

    db.add(novo_produto)
    await db.commit()
    await db.refresh(novo_produto)

    return novo_produto


async def atualizar_produto(
    db: AsyncSession,
    produto_id: int,
    nome: str,
    preco: float,
    estoque: int = None,
    descricao: str = None,
) -> Produto:
    """Atualiza produto com nome padronizado"""

    nome_formatado = format_name(nome)

    stmt = select(Produto).where(Produto.id == produto_id)
    res = await db.execute(stmt)
    produto = res.scalars().first()

    if not produto:
        raise ValueError("Produto não encontrado")

    produto.nome = nome_formatado
    produto.preco = preco
    if estoque is not None:
        produto.estoque = estoque
    if descricao is not None:
        produto.descricao = descricao

    await db.commit()
    await db.refresh(produto)

    return produto


async def excluir_produto(db: AsyncSession, produto_id: int):
    stmt = select(Produto).where(Produto.id == produto_id)
    result = await db.execute(stmt)
    produto = result.scalars().first()
    if produto:
        await db.delete(produto)
        await db.commit()
        return True
    return False


# ==========================================
# ESTATÍSTICAS GERAIS
# ==========================================


async def get_estatisticas_gerais(db: AsyncSession, data_inicio: date, data_fim: date):
    # Receita Total de Cortes no Período
    # Usamos func.sum() corretamente
    query_receita_cortes = (
        select(func.sum(Servico.preco))
        .select_from(Agendamento)
        .join(Agendamento.servicos)
        .where(
            Agendamento.pago == True,
            Agendamento.data >= data_inicio,
            Agendamento.data <= data_fim,
        )
    )
    res_rec = await db.execute(query_receita_cortes)
    receita_cortes = res_rec.scalar() or Decimal("0.00")

    # Receita de Produtos (Estimativa baseada no preço atual do produto vinculado)
    # Nota: Em um sistema real de histórico, deveríamos salvar o preço no momento da venda.
    # Aqui, somamos o preço atual dos produtos vinculados aos agendamentos pagos.
    query_receita_produtos = (
        select(func.sum(Produto.preco))
        .select_from(Agendamento)
        .join(Agendamento.produtos)
        .where(
            Agendamento.pago == True,
            Agendamento.data >= data_inicio,
            Agendamento.data <= data_fim,
        )
    )
    res_prod = await db.execute(query_receita_produtos)
    receita_produtos = res_prod.scalar() or Decimal("0.00")

    return {
        "receita_cortes": receita_cortes,
        "receita_produtos": receita_produtos,
        "receita_total": receita_cortes + receita_produtos,
    }
