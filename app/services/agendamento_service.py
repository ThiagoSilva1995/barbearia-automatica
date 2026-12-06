# app/services/agendamento_service.py
import asyncio
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, insert, delete, update, func
from sqlalchemy.orm import selectinload
from datetime import date, time, datetime, timedelta
from typing import List, Optional, Dict
from decimal import Decimal

from app.models.agendamento import Agendamento
from app.models.barbeiro import Barbeiro
from app.models.cliente import Cliente
from app.models.servico import Servico, agendamento_servico
from app.models.produto import Produto, agendamento_produto
from app.schemas.agendamento import AgendamentoCreate
from app.services.coordenacao_agenda import proteger_gravacao_agenda
from app.utils.intervalos_agenda import buscar_ocupacoes_intervalo

# =============================================================================
# FUNÇÕES AUXILIARES INTERNAS (LÓGICA LEVE)
# =============================================================================


def reiniciar_lembretes_remarcacao(
    agendamento: Agendamento, nova_data: date, nova_hora: time
) -> None:
    """Libera lembretes somente para uma remarcação efetiva de reserva não paga."""
    if agendamento.pago or (agendamento.data == nova_data and agendamento.hora == nova_hora):
        return
    agendamento.lembrete_24h_enviado = False
    agendamento.lembrete_1h_enviado = False
    agendamento.lembrete_30min_enviado = False


async def _get_duracao_total(db: AsyncSession, servico_ids: List[int]) -> int:
    """Calcula a duração total em minutos baseada nos IDs dos serviços."""
    if not servico_ids:
        return 30  # Padrão seguro

    stmt = select(Servico.duracao_minutos).where(Servico.id.in_(servico_ids))
    result = await db.execute(stmt)
    duracoes = result.scalars().all()

    # Soma as durações, ignorando nulos, com fallback para 30 se a lista estiver vazia
    total = sum(d for d in duracoes if d)
    return total if total > 0 else 30


def _time_to_minutes(t: time) -> int:
    """Converte objeto time para minutos totais desde o início do dia."""
    return t.hour * 60 + t.minute


async def _checar_conflito(
    db: AsyncSession,
    barbeiro_id: int,
    data: date,
    inicio_min: int,
    fim_min: int,
    exclude_id: Optional[int] = None,
    buffer: int = 0,
) -> bool:
    """
    Verifica conflito usando matemática simples de minutos.
    Retorna True se houver conflito.
    
    Args:
        buffer: Minutos de buffer entre agendamentos (limpeza). 
                Se > 0, estende o fim do agendamento existente para validar sobreposição.
    """
    inicio_dia = datetime.combine(data, time.min)
    ocupados = await buscar_ocupacoes_intervalo(
        db, inicio_dia + timedelta(minutes=inicio_min),
        inicio_dia + timedelta(minutes=fim_min), barbeiro_id, exclude_id, buffer)

    for occ_data, occ_hora, occ_duracao in ocupados:
        # Mantém a precisão em minutos do contrato interno e inclui a data real.
        occ_inicio = (occ_data - data).days * 1440 + _time_to_minutes(occ_hora)
        occ_fim = occ_inicio + (occ_duracao or 30) + buffer  # ✅ Adiciona buffer no fim do existente

        # Lógica de sobreposição: (InicioA < FimB) e (FimA > InicioB)
        if inicio_min < occ_fim and fim_min > occ_inicio:
            return True

    return False


# =============================================================================
# FUNÇÕES PÚBLICAS DO SERVIÇO
# =============================================================================


async def verificar_disponibilidade(
    db: AsyncSession,
    barbeiro_id: int,
    data: date,
    hora_inicio: time,
    duracao_minutos: int = 30,
    exclude_id: Optional[int] = None,
    buffer: int = 0,
) -> bool:
    """Verifica se um horário está disponível (True = Ocupado/Conflito)."""
    inicio_min = _time_to_minutes(hora_inicio)
    fim_min = inicio_min + duracao_minutos
    return await _checar_conflito(db, barbeiro_id, data, inicio_min, fim_min, exclude_id, buffer=buffer)


# app/services/agendamento_service.py


async def _bloquear_criacao_agendamento(db: AsyncSession, barbeiro_id: int) -> None:
    """Serializa criações até o commit/rollback, inclusive entre processos.

    PostgreSQL bloqueia a linha do profissional. SQLite não oferece FOR UPDATE:
    a atribuição do ID a ele mesmo adquire o bloqueio de escrita sem mudar valores.
    A consulta de conflitos deve acontecer depois deste bloqueio, na mesma sessão.
    O bloqueio é compartilhado com remarcações e confirmação de pagamentos.
    """
    await proteger_gravacao_agenda(db)
    dialect = db.get_bind().dialect.name
    if dialect == "sqlite":
        stmt = (update(Barbeiro).where(Barbeiro.id == barbeiro_id)
                .values(id=Barbeiro.id).execution_options(synchronize_session=False))
    elif dialect == "postgresql":
        stmt = select(Barbeiro.id).where(Barbeiro.id == barbeiro_id).with_for_update()
    else:
        raise RuntimeError("Banco sem suporte ao bloqueio de criação de agendamentos.")
    await db.execute(stmt)


async def bloquear_remarcacao_agendamento(
    db: AsyncSession, agendamento_id: int, novo_barbeiro_id: Optional[int | str] = None,
    cliente_id: Optional[int] = None,
) -> Optional[Agendamento]:
    """Bloqueia a reserva, relê seu estado e bloqueia o profissional de destino.

    A ordem reserva/profissional serializa alterações da mesma reserva. O destino
    usa o mesmo bloqueio da criação. Nenhum valor persistido é alterado aqui.
    """
    await proteger_gravacao_agenda(db)
    criterios = [Agendamento.id == agendamento_id]
    if cliente_id is not None:
        criterios.append(Agendamento.cliente_id == cliente_id)
    stmt = select(Agendamento).where(*criterios).execution_options(populate_existing=True)
    dialect = db.get_bind().dialect.name
    if dialect == "sqlite":
        await db.execute(update(Agendamento).where(*criterios).values(id=Agendamento.id)
                         .execution_options(synchronize_session=False))
    elif dialect == "postgresql":
        stmt = stmt.with_for_update()
    else:
        raise RuntimeError("Banco sem suporte ao bloqueio de remarcação de agendamentos.")
    agendamento = (await db.execute(stmt)).scalars().first()
    if agendamento is not None:
        destino = agendamento.barbeiro_id
        # Formulários devem manter a prioridade de não encontrado/pago antes de
        # validar o campo profissional, como nos fluxos anteriores ao bloqueio.
        if novo_barbeiro_id is not None and not agendamento.pago:
            destino = int(novo_barbeiro_id)
        await _bloquear_criacao_agendamento(db, destino)
    return agendamento


async def criar_agendamento(
    db: AsyncSession,
    dados: AgendamentoCreate,
    ignorar_regras_horario: bool = False,
    *, cotacao=None,
) -> Agendamento:
    """
    Cria um novo agendamento após verificar disponibilidade e regras de negócio.
    
    Args:
        ignorar_regras_horario: Se True, pula validações de horário de funcionamento
                                e domingo (usado pelo admin para agendar fora do expediente).
                                A validação de conflito de horário (mesmo barbeiro/mesma hora)
                                permanece SEMPRE ativa.
    """

    try:
        if cotacao is not None:
            await cotacao.bloquear(db)
        await _bloquear_criacao_agendamento(db, dados.barbeiro_id)
        # O cadastro pode ter sido excluído enquanto a criação aguardava.
        cliente_existe = (await db.execute(select(Cliente.id).where(
            Cliente.id == dados.cliente_id))).scalar_one_or_none()
        if cliente_existe is None:
            raise ValueError("Cliente não encontrado.")
        # 1. Calcular duração total
        duracao_total = await _get_duracao_total(db, dados.servico_ids)

        # A administração mantém sua exceção de expediente e o conflito sem buffer.
        if ignorar_regras_horario:
            if await verificar_disponibilidade(
                db, dados.barbeiro_id, dados.data, dados.hora, duracao_total
            ):
                raise ValueError("Horário indisponível para a duração selecionada.")
        else:
            from app.models.configuracao import Configuracao
            from app.utils.horarios import validar_horario_cliente

            config = (await db.execute(select(Configuracao).limit(1))).scalars().first()
            await validar_horario_cliente(
                db, config, dados.data, dados.hora, duracao_total, dados.barbeiro_id)

        if cotacao is not None:
            from app.services.promocao_integracao import preparar_destino
            await preparar_destino(cotacao,db,cliente_id=dados.cliente_id,barbeiro_id=dados.barbeiro_id,
                data=dados.data,hora=dados.hora,servico_ids=dados.servico_ids)

        # 4. Criar objeto base
        novo_agd = Agendamento(
            cliente_id=dados.cliente_id,
            barbeiro_id=dados.barbeiro_id,
            data=dados.data,
            hora=dados.hora,  # Objeto time válido
            pago=False,
            is_confirmed=False,
            duracao_minutos=duracao_total,
        )

        # 5. Associar serviços
        if dados.servico_ids:
            stmt = select(Servico).where(Servico.id.in_(dados.servico_ids))
            result = await db.execute(stmt)
            novo_agd.servicos = list(result.scalars().all())

        db.add(novo_agd)
        if cotacao is not None:
            await cotacao.gravar(db,novo_agd)
        await db.commit()
        await db.refresh(novo_agd)
        return novo_agd
    except Exception:
        # As rotas HTML capturam exceções: liberar a transação também aqui.
        await db.rollback()
        raise


async def remover_agendamento(db: AsyncSession, agendamento_id: int) -> bool:
    """Remove um agendamento pelo ID."""
    try:
        agendamento = await bloquear_remarcacao_agendamento(db, agendamento_id)
        if agendamento is None:
            await db.rollback()
            return False
        if agendamento.pago:
            raise ValueError("Agendamento pago não pode ser alterado ou excluído.")
        await db.delete(agendamento)
        await db.commit()
        return True
    except Exception:
        await db.rollback()
        raise


async def _buscar_produto_para_pagamento(db: AsyncSession, produto_id: int) -> Optional[Produto]:
    """Relê o saldo sob bloqueio, mantido até concluir ou desfazer o pagamento.

    Em SQLite, o bloqueio de escrita já foi obtido ao bloquear o agendamento.
    PostgreSQL precisa bloquear cada produto, compartilhado entre profissionais.
    """
    stmt = (select(Produto).where(Produto.id == produto_id)
            .execution_options(populate_existing=True))
    if db.get_bind().dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    return (await db.execute(stmt)).scalars().first()


async def _conflito_aumento_duracao_pagamento(
    db: AsyncSession, agendamento: Agendamento, duracao_minutos: int,
) -> bool:
    """Compara intervalos completos sob o bloqueio já obtido para o pagamento."""
    inicio = datetime.combine(agendamento.data, agendamento.hora)
    fim = inicio + timedelta(minutes=duracao_minutos)
    criterios = (
        Agendamento.barbeiro_id == agendamento.barbeiro_id,
        Agendamento.id != agendamento.id,
    )
    # Inclui reservas anteriores que atravessam a meia-noite, sem carregar o histórico.
    maior_duracao = await db.scalar(
        select(func.max(Agendamento.duracao_minutos)).where(*criterios)
    )
    primeira_data = (inicio - timedelta(minutes=max(30, maior_duracao or 30))).date()
    stmt = select(Agendamento.data, Agendamento.hora, Agendamento.duracao_minutos).where(
        *criterios, Agendamento.data >= primeira_data, Agendamento.data <= fim.date(),
    )
    for data_ocupada, hora_ocupada, duracao_ocupada in (await db.execute(stmt)).all():
        inicio_ocupado = datetime.combine(data_ocupada, hora_ocupada)
        fim_ocupado = inicio_ocupado + timedelta(minutes=duracao_ocupada or 30)
        if inicio < fim_ocupado and fim > inicio_ocupado:
            return True
    return False


async def confirmar_pagamento_e_baixar_estoque(
    db: AsyncSession,
    agendamento_id: int,
    servico_ids: List[int],
    produtos_qtd: Dict[int, int],
    *, registro_financeiro=None,
) -> Dict:
    """Confirma pagamento, atualiza serviços/produtos e baixa estoque."""

    try:
        if registro_financeiro is not None and hasattr(registro_financeiro,'bloquear'):
            await registro_financeiro.bloquear(db)
        # Compartilha o bloqueio da reserva e da agenda com as remarcações.
        await bloquear_remarcacao_agendamento(db, agendamento_id)
        # Buscar agendamento
        stmt = (
            select(Agendamento)
            .options(
                selectinload(Agendamento.cliente),
                selectinload(Agendamento.barbeiro),
                selectinload(Agendamento.servicos),
                selectinload(Agendamento.produtos),
            )
            .execution_options(populate_existing=True)
            .where(Agendamento.id == agendamento_id)
        )

        result = await db.execute(stmt)
        agd = result.scalars().first()

        if not agd:
            raise ValueError("Agendamento não encontrado.")
        if agd.pago:
            raise ValueError("Este agendamento já foi pago.")

        preparacao = None
        if registro_financeiro is not None:
            try:
                preparacao = await registro_financeiro.preparar(db, agd, servico_ids, produtos_qtd)
            except ValueError:
                raise
            except Exception:
                raise RuntimeError('Não foi possível preparar o registro financeiro. Pagamento não concluído.') from None

        servicos_cobrados = []
        if preparacao is None:
            stmt_serv = (select(Servico).where(Servico.id.in_(servico_ids)).order_by(Servico.id)
                         .execution_options(populate_existing=True))
            if db.get_bind().dialect.name == "postgresql":
                stmt_serv = stmt_serv.with_for_update(read=True)
            servicos_cobrados = list((await db.execute(stmt_serv)).scalars().all())
            if {servico.id for servico in servicos_cobrados} != set(servico_ids):
                raise ValueError("Um ou mais serviços não foram encontrados.")

        # Validar o aumento antes de alterar serviços, produtos ou estoque.
        duracao_total = (preparacao.duracao_minutos if preparacao is not None
                         else await _get_duracao_total(db, servico_ids))
        if duracao_total > (agd.duracao_minutos or 30):
            if await _conflito_aumento_duracao_pagamento(db, agd, duracao_total):
                raise ValueError(
                    "A duração selecionada conflita com outro agendamento. "
                    "Ajuste a agenda antes de confirmar o pagamento."
                )

        # --- Atualizar Serviços e Duração ---
        agd.servicos.clear()

        if preparacao is not None:
            agd.servicos = list(preparacao.servicos)
        else:
            agd.servicos = servicos_cobrados

        agd.duracao_minutos = duracao_total

        # --- Processar Produtos e Baixar Estoque ---
        total_produtos_val = Decimal("0.00")

        # Limpar associações antigas de produtos
        await db.execute(
            delete(agendamento_produto).where(agendamento_produto.c.agendamento_id == agd.id)
        )

        # Ordem fixa evita que pagamentos disputem os mesmos produtos em ordem inversa.
        for prod_id, qtd in sorted(produtos_qtd.items()):
            if qtd <= 0:
                continue

            produto = (preparacao.produtos.get(prod_id) if preparacao is not None
                       else await _buscar_produto_para_pagamento(db, prod_id))

            if not produto:
                raise ValueError(f"Produto ID {prod_id} não encontrado.")
            if produto.estoque < qtd:
                raise ValueError(
                    f"Estoque insuficiente para '{produto.nome}'. Disponível: {produto.estoque}."
                )

            produto.estoque -= qtd
            total_produtos_val += produto.preco * qtd

            # Insert explícito na tabela associativa com quantidade
            await db.execute(
                insert(agendamento_produto).values(
                    agendamento_id=agd.id, produto_id=prod_id, quantidade=qtd
                )
            )

        # --- Finalizar ---
        total_servicos_val = sum(s.preco for s in agd.servicos)
        total_geral = total_servicos_val + total_produtos_val

        if preparacao is not None and hasattr(registro_financeiro,'totais'):
            total_servicos_val,total_produtos_val,total_geral=registro_financeiro.totais(preparacao)

        agd.pago = True
        agd.is_confirmed = True

        if registro_financeiro is not None:
            try:
                await registro_financeiro.registrar(
                    db, agd, preparacao, total_servicos_val, total_produtos_val, total_geral)
            except Exception:
                raise RuntimeError('Não foi possível registrar o histórico financeiro. Pagamento não concluído.') from None

        await db.commit()
        await db.refresh(agd)

        return {
            "agendamento": agd,
            **({"caixa":preparacao.publico} if preparacao is not None and hasattr(preparacao,"publico") else {}),
            "total_geral": float(total_geral),
            "total_servicos": float(total_servicos_val),
            "total_produtos": float(total_produtos_val),
            "duracao_minutos": duracao_total,
        }
    except asyncio.CancelledError:
        await db.rollback()
        raise
    except Exception as error:
        # Também protege chamadas diretas e rotas que capturam a exceção.
        await db.rollback()
        if registro_financeiro is not None and not isinstance(error, ValueError):
            raise RuntimeError('Não foi possível confirmar o pagamento com registro financeiro.') from None
        raise


async def atualizar_agendamento(
    db: AsyncSession,
    agendamento_id: int,
    nova_data: date,
    nova_hora: time,
    novo_barbeiro_id: int,
    novos_servico_ids: List[int],
    *, cotacao=None,
) -> Agendamento:
    """Atualiza um agendamento existente com nova data/hora/barbeiro/serviços."""

    try:
        if cotacao is not None:
            await cotacao.bloquear(db)
        agd = await bloquear_remarcacao_agendamento(db, agendamento_id, novo_barbeiro_id)

        if not agd:
            raise ValueError("Agendamento não encontrado.")
        if agd.pago:
            raise ValueError("Agendamento pago não pode ser alterado ou excluído.")

        # Calcular nova duração
        duracao_total = await _get_duracao_total(db, novos_servico_ids)

        # Verificar disponibilidade do NOVO horário
        inicio_min = _time_to_minutes(nova_hora)
        fim_min = inicio_min + duracao_total

        if await _checar_conflito(
            db, novo_barbeiro_id, nova_data, inicio_min, fim_min, exclude_id=agendamento_id
        ):
            raise ValueError("Novo horário indisponível para a duração selecionada.")

        if cotacao is not None:
            from app.services.promocao_integracao import preparar_destino
            await preparar_destino(cotacao,db,cliente_id=agd.cliente_id,barbeiro_id=novo_barbeiro_id,
                data=nova_data,hora=nova_hora,servico_ids=novos_servico_ids,original=agd)

        # Atualizar dados básicos
        reiniciar_lembretes_remarcacao(agd, nova_data, nova_hora)
        agd.data = nova_data
        agd.hora = nova_hora
        agd.barbeiro_id = novo_barbeiro_id
        agd.duracao_minutos = duracao_total

        # Atualizar serviços (via delete/insert manual para garantir consistência)
        await db.execute(
            delete(agendamento_servico).where(agendamento_servico.c.agendamento_id == agendamento_id)
        )

        if novos_servico_ids:
            for serv_id in novos_servico_ids:
                await db.execute(
                    insert(agendamento_servico).values(
                        agendamento_id=agendamento_id, servico_id=serv_id
                    )
                )

        if cotacao is not None:
            await cotacao.gravar(db,agd)
        await db.commit()
        await db.refresh(agd)
        return agd
    except Exception:
        await db.rollback()
        raise
