"""
API REST - Agendamentos
========================

Endpoints REST para gerenciamento de agendamentos da barbearia.
Documentação completa disponível em /docs (Swagger UI)
"""

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status, Query
from fastapi.exceptions import RequestValidationError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload
from typing import List, Optional
from datetime import date, datetime, time
import json
import pytz

tz_br = pytz.timezone("America/Sao_Paulo")

from app.database import get_db
from app.models import Agendamento, Cliente, Barbeiro, Servico
from app.schemas.agendamento import AgendamentoCreate, AgendamentoResponse, AgendamentoUpdate
from app.utils.horarios import gerar_slots_admin
from app.services.agendamento_service import (
    criar_agendamento,
    remover_agendamento,
    confirmar_pagamento_e_baixar_estoque,
    verificar_disponibilidade,
    reiniciar_lembretes_remarcacao,
    bloquear_remarcacao_agendamento,
)

from app.services.promocao_integracao import iniciar, preparar_destino, resposta_cotacao, caixa_do_request, erro_caixa

router = APIRouter(
    prefix="/api/agendamentos",
    tags=["📅 Agendamentos"],
    responses={
        404: {"description": "Agendamento não encontrado"},
        409: {"description": "Conflito de horário"},
        500: {"description": "Erro interno do servidor"}
    }
)



_RESPONSE_LOADS = (
    selectinload(Agendamento.cliente),
    selectinload(Agendamento.barbeiro),
    selectinload(Agendamento.servicos),
    selectinload(Agendamento.produtos),
)


def _serializar_agendamento(agendamento: Agendamento) -> dict:
    """Converte apenas os campos públicos, com relações já carregadas."""
    cliente = agendamento.cliente
    barbeiro = agendamento.barbeiro
    return {
        "id": agendamento.id,
        "cliente_id": agendamento.cliente_id,
        "barbeiro_id": agendamento.barbeiro_id,
        "data": agendamento.data,
        "hora": agendamento.hora,
        "pago": agendamento.pago,
        "is_confirmed": agendamento.is_confirmed,
        "duracao_minutos": agendamento.duracao_minutos,
        "servico_ids": [servico.id for servico in agendamento.servicos],
        "produto_ids": [produto.id for produto in agendamento.produtos],
        "cliente": {
            "id": cliente.id, "nome": cliente.nome, "telefone": cliente.telefone,
            "data_nascimento": cliente.data_nascimento,
            "parabens_enviado": cliente.parabens_enviado,
        } if cliente else None,
        "barbeiro": {
            "id": barbeiro.id, "nome": barbeiro.nome, "telefone": barbeiro.telefone,
        } if barbeiro else None,
        "servicos": [
            {
                "id": servico.id, "nome": servico.nome, "descricao": servico.descricao,
                "preco": servico.preco, "ativo": servico.ativo,
                "duracao_minutos": servico.duracao_minutos,
            }
            for servico in agendamento.servicos
        ],
    }


@router.get(
    "/",
    response_model=List[AgendamentoResponse],
    summary="Listar agendamentos",
    description="Retorna lista de agendamentos com filtros opcionais por data e barbeiro.",
    response_description="Lista de agendamentos encontrados"
)
async def listar_agendamentos(
    data: Optional[date] = Query(None, description="Filtrar por data específica (YYYY-MM-DD)"),
    barbeiro_id: Optional[int] = Query(None, description="Filtrar por ID do barbeiro"),
    pago: Optional[bool] = Query(None, description="Filtrar por status de pagamento"),
    skip: int = Query(0, ge=0, description="Número de registros para pular"),
    limit: int = Query(100, ge=1, le=1000, description="Número máximo de registros"),
    db: AsyncSession = Depends(get_db)
):
    """
    Lista agendamentos com filtros opcionais.
    
    - **data**: Filtrar por data específica (formato YYYY-MM-DD)
    - **barbeiro_id**: Filtrar por ID do barbeiro
    - **pago**: Filtrar por status de pagamento (True/False)
    - **skip**: Quantos registros pular (paginação)
    - **limit**: Máximo de registros a retornar (1-1000)
    
    Retorna lista de agendamentos ordenados por data e hora.
    """
    stmt = (
        select(Agendamento)
        .options(*_RESPONSE_LOADS)
        .offset(skip)
        .limit(limit)
    )
    
    # Aplicar filtros
    if data:
        stmt = stmt.where(Agendamento.data == data)
    
    if barbeiro_id:
        stmt = stmt.where(Agendamento.barbeiro_id == barbeiro_id)
    
    if pago is not None:
        stmt = stmt.where(Agendamento.pago == pago)
    
    stmt = stmt.order_by(Agendamento.data.desc(), Agendamento.hora.desc())
    
    result = await db.execute(stmt)
    agendamentos = result.scalars().all()
    
    return [_serializar_agendamento(agendamento) for agendamento in agendamentos]


@router.get(
    "/hoje",
    response_model=List[AgendamentoResponse],
    summary="Listar agendamentos de hoje",
    description="Retorna todos os agendamentos do dia atual, ordenados por horário.",
    response_description="Lista de agendamentos de hoje"
)
async def listar_agendamentos_hoje(
    db: AsyncSession = Depends(get_db)
):
    """
    Lista todos os agendamentos do dia atual.

    Retorna lista de agendamentos de hoje ordenados por hora.
    """
    hoje = datetime.now(tz_br).date()

    stmt = (
        select(Agendamento)
        .options(*_RESPONSE_LOADS)
        .where(Agendamento.data == hoje)
        .order_by(Agendamento.hora)
    )

    result = await db.execute(stmt)
    agendamentos = result.scalars().all()

    return [_serializar_agendamento(agendamento) for agendamento in agendamentos]


@router.get(
    "/semana",
    response_model=List[AgendamentoResponse],
    summary="Listar agendamentos da semana",
    description="Retorna todos os agendamentos dos próximos 7 dias.",
    response_description="Lista de agendamentos da semana"
)
async def listar_agendamentos_semana(
    db: AsyncSession = Depends(get_db)
):
    """
    Lista todos os agendamentos dos próximos 7 dias.

    Retorna lista de agendamentos ordenados por data e hora.
    """
    hoje = datetime.now(tz_br).date()
    from datetime import timedelta
    semana_que_vem = hoje + timedelta(days=7)

    stmt = (
        select(Agendamento)
        .options(*_RESPONSE_LOADS)
        .where(
            Agendamento.data >= hoje,
            Agendamento.data <= semana_que_vem
        )
        .order_by(Agendamento.data, Agendamento.hora)
    )

    result = await db.execute(stmt)
    agendamentos = result.scalars().all()

    return [_serializar_agendamento(agendamento) for agendamento in agendamentos]


@router.get(
    "/horarios-disponiveis",
    summary="Consultar horários da marcação administrativa",
    description="Consulta sem reserva, usando duração dos serviços e conflitos do profissional, sem limites de expediente.",
)
async def consultar_horarios_administrativos(
    response: Response,
    data: date = Query(..., description="Dia escolhido (YYYY-MM-DD)"),
    barbeiro_id: int = Query(..., gt=0, description="Profissional escolhido"),
    servico_ids: Optional[List[int]] = Query(None, min_length=1, description="Repetir a chave para cada serviço; obrigatório na criação"),
    agendamento_id: Optional[int] = Query(None, gt=0, description="Agendamento não pago a excluir dos conflitos na edição"),
    db: AsyncSession = Depends(get_db),
):
    """Consulta criação/edição sem reservar, com o buffer zero da gravação."""
    if agendamento_id is None and servico_ids is None:
        # Conservar a resposta de validação da criação, apesar da condição nova.
        raise RequestValidationError([{
            "type": "missing", "loc": ("query", "servico_ids"),
            "msg": "Field required", "input": None,
        }])
    ids = list(dict.fromkeys(servico_ids or []))
    if any(item <= 0 for item in ids):
        raise HTTPException(status_code=422, detail="Informe IDs de serviços positivos.")
    agendamento = None
    if agendamento_id is not None:
        agendamento = (await db.execute(select(
            Agendamento.id, Agendamento.data, Agendamento.hora,
            Agendamento.barbeiro_id, Agendamento.pago,
        ).where(Agendamento.id == agendamento_id))).first()
        if agendamento is None:
            raise HTTPException(status_code=404, detail="Agendamento não encontrado.")
        if agendamento.pago:
            raise HTTPException(status_code=409, detail="Agendamento pago não pode ser alterado ou excluído.")
    if await db.scalar(select(Barbeiro.id).where(Barbeiro.id == barbeiro_id)) is None:
        raise HTTPException(status_code=404, detail="Barbeiro não encontrado.")
    servicos = (await db.execute(select(Servico.id, Servico.duracao_minutos).where(
        Servico.id.in_(ids)))).all()
    if {item.id for item in servicos} != set(ids):
        raise HTTPException(status_code=404, detail="Um ou mais serviços não foram encontrados.")

    # Mesma soma por serviço único e fallback de 30 minutos dos POSTs.
    total = sum(item.duracao_minutos for item in servicos if item.duracao_minutos)
    duracao = total if total > 0 else 30
    try:
        horarios = await gerar_slots_admin(
            db, data, passo_minutos=10, duracao_necessaria=duracao,
            buffer=0, barbeiro_id=barbeiro_id, exclude_id=agendamento_id,
            horario_limite=time(23, 50))
        if agendamento is not None and agendamento.data == data and agendamento.barbeiro_id == barbeiro_id:
            # O POST recebe HH:MM; conservar também o minuto salvo fora da grade.
            hora_atual = agendamento.hora.replace(second=0, microsecond=0)
            valor_atual = hora_atual.strftime("%H:%M")
            if valor_atual not in horarios and not await verificar_disponibilidade(
                db, barbeiro_id, data, hora_atual, duracao_minutos=duracao,
                exclude_id=agendamento_id,
            ):
                horarios.append(valor_atual)
                horarios.sort()
    except OverflowError:
        raise HTTPException(status_code=422, detail="Data ou duração fora do intervalo suportado.")
    response.headers["Cache-Control"] = "no-store"
    resultado = {
        "data": data.isoformat(), "barbeiro_id": barbeiro_id,
        "servico_ids": ids, "duracao_minutos": duracao,
        "passo_minutos": 10, "buffer_minutos": 0,
        "horarios_disponiveis": horarios,
    }
    if agendamento_id is not None:
        resultado["agendamento_id"] = agendamento_id
    return resultado


@router.get(
    "/{agendamento_id}",
    response_model=AgendamentoResponse,
    summary="Buscar agendamento por ID",
    description="Retorna os dados completos de um agendamento específico.",
    response_description="Dados completos do agendamento"
)
async def buscar_agendamento(
    agendamento_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    Busca um agendamento específico pelo ID.
    
    - **agendamento_id**: ID único do agendamento
    
    Retorna dados completos incluindo cliente, barbeiro e serviços.
    """
    stmt = (
        select(Agendamento)
        .options(*_RESPONSE_LOADS)
        .where(Agendamento.id == agendamento_id)
    )
    
    result = await db.execute(stmt)
    agendamento = result.scalars().first()
    
    if not agendamento:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Agendamento com ID {agendamento_id} não encontrado"
        )
    
    return _serializar_agendamento(agendamento)


@router.get(
    "/cliente/{cliente_id}",
    response_model=List[AgendamentoResponse],
    summary="Listar agendamentos de um cliente",
    description="Retorna todos os agendamentos de um cliente específico, ordenados por data.",
    response_description="Lista de agendamentos do cliente"
)
async def listar_agendamentos_cliente(
    cliente_id: int,
    futuros: bool = Query(False, description="Se True, retorna apenas agendamentos futuros"),
    db: AsyncSession = Depends(get_db)
):
    """
    Lista todos os agendamentos de um cliente.
    
    - **cliente_id**: ID do cliente
    - **futuros**: Se True, retorna apenas agendamentos futuros (data >= hoje)
    
    Retorna lista de agendamentos ordenados por data (mais recentes primeiro).
    """
    stmt = (
        select(Agendamento)
        .options(*_RESPONSE_LOADS)
        .where(Agendamento.cliente_id == cliente_id)
    )
    
    if futuros:
        hoje = datetime.now(tz_br).date()
        stmt = stmt.where(Agendamento.data >= hoje)
    
    stmt = stmt.order_by(Agendamento.data.desc(), Agendamento.hora.desc())
    
    result = await db.execute(stmt)
    agendamentos = result.scalars().all()
    
    return [_serializar_agendamento(agendamento) for agendamento in agendamentos]


@router.get(
    "/barbeiro/{barbeiro_id}",
    response_model=List[AgendamentoResponse],
    summary="Listar agendamentos de um barbeiro",
    description="Retorna todos os agendamentos de um barbeiro específico em uma data.",
    response_description="Lista de agendamentos do barbeiro"
)
async def listar_agendamentos_barbeiro(
    barbeiro_id: int,
    data: date = Query(..., description="Data para buscar agendamentos (YYYY-MM-DD)"),
    db: AsyncSession = Depends(get_db)
):
    """
    Lista agendamentos de um barbeiro em uma data específica.
    
    - **barbeiro_id**: ID do barbeiro
    - **data**: Data para buscar (formato YYYY-MM-DD)
    
    Retorna lista de agendamentos ordenados por hora.
    """
    stmt = (
        select(Agendamento)
        .options(*_RESPONSE_LOADS)
        .where(
            Agendamento.barbeiro_id == barbeiro_id,
            Agendamento.data == data
        )
        .order_by(Agendamento.hora)
    )
    
    result = await db.execute(stmt)
    agendamentos = result.scalars().all()
    
    return [_serializar_agendamento(agendamento) for agendamento in agendamentos]


@router.post(
    "/",
    response_model=AgendamentoResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Criar novo agendamento",
    description="Cria um novo agendamento com validação de disponibilidade e horário de funcionamento.",
    response_description="Agendamento criado com sucesso"
)
async def criar_novo_agendamento(
    agendamento: AgendamentoCreate,
    request: Request,
    db: AsyncSession = Depends(get_db)
):
    """
    Cria um novo agendamento.
    
    - **cliente_id**: ID do cliente
    - **barbeiro_id**: ID do barbeiro
    - **data**: Data do agendamento (YYYY-MM-DD)
    - **hora**: Horário de início (HH:MM)
    - **servico_ids**: Lista de IDs dos serviços
    - **produto_ids**: Lista de IDs dos produtos (opcional)
    
    O sistema valida:
    - Disponibilidade do horário (sem conflitos)
    - Horário de funcionamento da barbearia
    - Duração total dos serviços
    
    Retorna erro 409 se houver conflito de horário.
    """
    try:
        cotacao = await iniciar(request,db)
        novo_agendamento = await criar_agendamento(db, agendamento, **({"cotacao":cotacao} if cotacao is not None else {}))
        await db.refresh(novo_agendamento, attribute_names=["cliente", "barbeiro", "servicos", "produtos"])
        return _serializar_agendamento(novo_agendamento)
    except ValueError as e:
        await db.rollback()
        resposta = resposta_cotacao(e)
        if resposta is not None:
            return resposta
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao criar agendamento: {str(e)}"
        )


@router.put(
    "/{agendamento_id}",
    response_model=AgendamentoResponse,
    summary="Atualizar agendamento",
    description="Atualiza os dados de um agendamento existente com validação de disponibilidade.",
    response_description="Agendamento atualizado com sucesso"
)
async def atualizar_agendamento(
    agendamento_id: int,
    agendamento_update: AgendamentoUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db)
):
    """
    Atualiza um agendamento existente.
    
    - **agendamento_id**: ID do agendamento a ser atualizado
    - **cliente_id**: Novo ID do cliente (opcional)
    - **barbeiro_id**: Novo ID do barbeiro (opcional)
    - **data**: Nova data (opcional, YYYY-MM-DD)
    - **hora**: Novo horário (opcional, HH:MM)
    - **servico_ids**: Nova lista de serviços (opcional)
    
    Apenas os campos fornecidos serão atualizados.
    O sistema valida disponibilidade se data/hora/barbeiro forem alterados.
    """
    try:
        cotacao = await iniciar(request,db)
        await bloquear_remarcacao_agendamento(db, agendamento_id, agendamento_update.barbeiro_id)
        stmt = (
            select(Agendamento)
            .options(*_RESPONSE_LOADS)
            .where(Agendamento.id == agendamento_id)
        )
        agendamento = (await db.execute(stmt)).scalars().first()
        if not agendamento:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Agendamento com ID {agendamento_id} não encontrado",
            )


        if agendamento.pago:
            raise HTTPException(status_code=409, detail="Agendamento pago não pode ser alterado ou excluído.")

        # Status e itens financeiros não podem contornar a confirmação de pagamento.
        if agendamento_update.pago is not None and agendamento_update.pago != agendamento.pago:
            if agendamento_update.pago:
                detalhe = (
                    f"Use POST /api/agendamentos/{agendamento_id}/pagar "
                    "para confirmar o pagamento e processar o estoque."
                )
            else:
                detalhe = "O PUT não realiza estorno de pagamento ou devolução de estoque."
            raise HTTPException(status_code=409, detail=detalhe)

        if agendamento_update.produto_ids is not None:
            produtos_atuais = {produto.id for produto in agendamento.produtos}
            if set(agendamento_update.produto_ids) != produtos_atuais:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        f"Use POST /api/agendamentos/{agendamento_id}/pagar "
                        "para definir produtos e quantidades na confirmação de pagamento."
                    ),
                )

        if agendamento.pago and agendamento_update.servico_ids is not None:
            servicos_atuais = {servico.id for servico in agendamento.servicos}
            if set(agendamento_update.servico_ids) != servicos_atuais:
                raise HTTPException(
                    status_code=409,
                    detail="Agendamento já pago: alteração de serviços exige ajuste financeiro específico.",
                )

        cliente_id = agendamento_update.cliente_id
        if cliente_id is None:
            cliente_id = agendamento.cliente_id
        elif await db.get(Cliente, cliente_id) is None:
            raise HTTPException(status_code=404, detail="Cliente não encontrado")

        barbeiro_id = agendamento_update.barbeiro_id
        if barbeiro_id is None:
            barbeiro_id = agendamento.barbeiro_id
        elif await db.get(Barbeiro, barbeiro_id) is None:
            raise HTTPException(status_code=404, detail="Barbeiro não encontrado")

        nova_data = agendamento_update.data or agendamento.data
        nova_hora = agendamento_update.hora or agendamento.hora
        novos_servicos = list(agendamento.servicos)
        if agendamento_update.servico_ids is not None:
            ids = set(agendamento_update.servico_ids)
            novos_servicos = list((await db.execute(
                select(Servico).where(Servico.id.in_(ids)).order_by(Servico.id)
            )).scalars().all())
            if {servico.id for servico in novos_servicos} != ids:
                raise HTTPException(status_code=422, detail="Um ou mais serviços não existem")

        duracao_servicos = sum(s.duracao_minutos or 0 for s in novos_servicos)
        if duracao_servicos <= 0:
            duracao_servicos = 30
        nova_duracao = agendamento.duracao_minutos or 30
        if agendamento_update.servico_ids is not None:
            nova_duracao = duracao_servicos
        if agendamento_update.duracao_minutos is not None:
            nova_duracao = agendamento_update.duracao_minutos
            if nova_duracao <= 0 or nova_duracao < duracao_servicos:
                raise HTTPException(
                    status_code=422,
                    detail="A duração deve ser positiva e comportar os serviços selecionados",
                )

        altera_intervalo = any(value is not None for value in (
            agendamento_update.data, agendamento_update.hora,
            agendamento_update.barbeiro_id, agendamento_update.servico_ids,
            agendamento_update.duracao_minutos,
        ))
        if altera_intervalo and await verificar_disponibilidade(
            db, barbeiro_id, nova_data, nova_hora,
            duracao_minutos=nova_duracao, exclude_id=agendamento_id,
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Horário indisponível para a duração selecionada.",
            )

        await preparar_destino(cotacao,db,cliente_id=cliente_id,barbeiro_id=barbeiro_id,
            data=nova_data,hora=nova_hora,servico_ids=[s.id for s in novos_servicos],original=agendamento)

        # Altera o objeto somente após validar o estado final completo.
        agendamento.cliente_id = cliente_id
        agendamento.barbeiro_id = barbeiro_id
        reiniciar_lembretes_remarcacao(agendamento, nova_data, nova_hora)
        agendamento.data = nova_data
        agendamento.hora = nova_hora
        agendamento.duracao_minutos = nova_duracao
        if agendamento_update.servico_ids is not None:
            agendamento.servicos = novos_servicos

        if cotacao is not None:
            await cotacao.gravar(db,agendamento)
        await db.commit()
        await db.refresh(agendamento)
        await db.refresh(agendamento, attribute_names=["cliente", "barbeiro", "servicos", "produtos"])
        return _serializar_agendamento(agendamento)
    except HTTPException:
        await db.rollback()
        raise
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Não foi possível atualizar: conflito de integridade dos dados.",
        )
    except Exception as e:
        await db.rollback()
        resposta = resposta_cotacao(e)
        if resposta is not None:
            return resposta
        raise


@router.delete(
    "/{agendamento_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Cancelar agendamento",
    description="Remove permanentemente um agendamento do sistema.",
    response_description="Agendamento cancelado com sucesso"
)
async def cancelar_agendamento(
    agendamento_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    Cancela um agendamento permanentemente.
    
    - **agendamento_id**: ID do agendamento a ser cancelado
    
    ⚠️ **ATENÇÃO**: Esta ação não pode ser desfeita.
    """
    try:
        sucesso = await remover_agendamento(db, agendamento_id)
    except ValueError as error:
        await db.rollback()
        raise HTTPException(status_code=409, detail=str(error))
    
    if not sucesso:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Agendamento com ID {agendamento_id} não encontrado"
        )
    
    return None


@router.post(
    "/{agendamento_id}/pagar",
    response_model=AgendamentoResponse,
    summary="Confirmar pagamento",
    description="Confirma o pagamento de um agendamento e baixa estoque de produtos vendidos.",
    response_description="Pagamento confirmado com sucesso"
)
async def confirmar_pagamento(
    agendamento_id: int,
    request: Request,
    servico_ids: List[int] = Query(..., description="Lista de IDs dos serviços cobrados"),
    produtos_qtd: Optional[str] = Query(None, description="JSON string: {\"produto_id\": quantidade}"),
    db: AsyncSession = Depends(get_db)
):
    """
    Confirma o pagamento de um agendamento.
    
    - **agendamento_id**: ID do agendamento
    - **servico_ids**: Lista de IDs dos serviços cobrados
    - **produtos_qtd**: String JSON com quantidade de produtos vendidos (opcional). Exemplo: `{"1": 2, "3": 1}`
    
    O sistema:
    - Marca o agendamento como pago
    - Baixa estoque dos produtos vendidos
    - Calcula valor total
    
    Retorna erro 404 se agendamento não encontrado ou já pago.
    """
    try:
        # Parse JSON string para dict
        produtos_dict = {}
        if getattr(request.app.state,'promocoes_caixa',None) is not None:
            from app.services.promocao_caixa_service import ler_produtos_json
            produtos_dict=ler_produtos_json(produtos_qtd)
        elif produtos_qtd:
            try:
                produtos_dict = json.loads(produtos_qtd)
                # Converter chaves para int
                produtos_dict = {int(k): int(v) for k, v in produtos_dict.items()}
            except (json.JSONDecodeError, ValueError) as e:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Formato inválido para produtos_qtd. Use JSON: {str(e)}"
                )
        
        opcoes_financeiras = {}
        registro = getattr(request.app.state, 'registro_financeiro', None)
        caixa=caixa_do_request(request)
        if caixa is not None:
            registro=caixa
        if registro is not None:
            opcoes_financeiras['registro_financeiro'] = registro
        resultado = await confirmar_pagamento_e_baixar_estoque(
            db, agendamento_id, servico_ids, produtos_dict, **opcoes_financeiras
        )
        
        # Buscar agendamento atualizado
        stmt = (
            select(Agendamento)
            .options(*_RESPONSE_LOADS)
            .execution_options(populate_existing=True)
            .where(Agendamento.id == agendamento_id)
        )
        result = await db.execute(stmt)
        agendamento = result.scalars().first()
        
        return _serializar_agendamento(agendamento)
        
    except ValueError as e:
        resposta=erro_caixa(e)
        if resposta is not None:
            await db.rollback()
            return resposta
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao confirmar pagamento: {str(e)}"
        )
