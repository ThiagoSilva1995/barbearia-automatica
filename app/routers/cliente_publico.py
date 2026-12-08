from app.core.csrf_exclusoes import confirmar_exclusao, validar_exclusao
from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, Response, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime, date, time, timedelta
import logging
import math
from urllib.parse import quote_plus
import pytz
from sqlalchemy import and_, exists, func, insert, or_, select, delete
from sqlalchemy.exc import OperationalError, ProgrammingError
from sqlalchemy.orm import selectinload
import asyncio

from app.database import get_db, AsyncSessionLocal
from app.models import Cliente, Barbeiro, Servico, Agendamento, Configuracao
from app.models.servico import agendamento_servico
from app.schemas.agendamento import AgendamentoCreate
from app.services.agendamento_service import (
    criar_agendamento,
    reiniciar_lembretes_remarcacao,
    bloquear_remarcacao_agendamento,
)
from app.services.auditoria_service import registrar_auditoria
from app.utils.horarios import gerar_horarios_livres_cliente, validar_horario_cliente
from app.core.cliente_auth import (
    autenticar_cliente, limpar_sessao_cliente, obter_cliente_autenticado, require_cliente_api,
)
from app.services import whatsapp_service
from app.services.notificacao_service import NotificacaoService

from app.services.promocao_integracao import iniciar, preparar_destino, resposta_cotacao, resposta_formulario

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")
tz_br = pytz.timezone("America/Sao_Paulo")
logger = logging.getLogger(__name__)


@router.get("/cliente", response_class=HTMLResponse)
async def area_cliente_home(request: Request):
    return templates.TemplateResponse("cliente/acesso.html", {"request": request})


@router.post("/cliente/acessar")
async def area_cliente_acessar(request: Request, db: AsyncSession = Depends(get_db)):
    form = await request.form()
    limpar_sessao_cliente(request)
    telefone = "".join(filter(str.isdigit, form.get("telefone", "")))
    telefone_nacional = (telefone[2:] if len(telefone) in (12, 13)
                         and telefone.startswith("55") else telefone)
    erro = "/cliente?erro=Telefone+ou+ano+de+nascimento+inválidos"
    if len(telefone_nacional) not in (10, 11):
        return RedirectResponse(url=erro, status_code=303)
    ano_texto = form.get("data_nascimento", "")
    if (not isinstance(ano_texto, str) or len(ano_texto) != 4
            or not ano_texto.isascii() or not ano_texto.isdigit()):
        return RedirectResponse(url=erro, status_code=303)
    ano = int(ano_texto)
    if not 1000 <= ano <= datetime.now(tz_br).year:
        return RedirectResponse(url=erro, status_code=303)

    # Aceita DDD com/sem 55, sem autenticar por fragmentos de outro telefone.
    telefones = (telefone_nacional, "55" + telefone_nacional)
    stmt = select(Cliente).where(
        Cliente.telefone.in_(telefones),
        Cliente.data_nascimento.between(date(ano, 1, 1), date(ano, 12, 31))).limit(2)
    clientes = (await db.execute(stmt)).scalars().all()
    if not clientes:
        telefone_existe = await db.scalar(select(Cliente.id).where(
            Cliente.telefone.in_(telefones)).limit(1))
        if telefone_existe is None:
            return templates.TemplateResponse(
                "cliente/cadastro.html", {"request": request, "telefone": telefone,
                                          "ano_nascimento": ano}
            )
        return RedirectResponse(url=erro, status_code=303)
    if len(clientes) != 1:
        return RedirectResponse(url=erro, status_code=303)

    autenticar_cliente(request, clientes[0])
    return RedirectResponse(url="/cliente/meus-agendamentos", status_code=303)


@router.post("/cliente/cadastrar")
async def area_cliente_cadastrar(request: Request, db: AsyncSession = Depends(get_db)):
    form = await request.form()
    nome = (form.get("nome") or "").strip()
    telefone_bruto = (form.get("telefone") or "").strip()
    data_nasc_str = (form.get("data_nascimento") or "").strip()

    if not nome or len(nome) > 100:
        return RedirectResponse(
            url=f"/cliente?erro={quote_plus('Informe seu nome completo.')}",
            status_code=303,
        )

    tel_digitos = "".join(filter(str.isdigit, telefone_bruto))
    if tel_digitos.startswith("0055") and len(tel_digitos[4:]) in (10, 11):
        telefone_nacional = tel_digitos[4:]
    elif len(tel_digitos) in (12, 13) and tel_digitos.startswith("55"):
        telefone_nacional = tel_digitos[2:]
    elif (
        tel_digitos.startswith("0")
        and not tel_digitos.startswith("00")
        and len(tel_digitos[1:]) in (10, 11)
    ):
        telefone_nacional = tel_digitos[1:]
    else:
        telefone_nacional = tel_digitos

    if len(telefone_nacional) not in (10, 11):
        return RedirectResponse(
            url=f"/cliente?erro={quote_plus('Informe um telefone válido com DDD.')}",
            status_code=303,
        )

    try:
        data_nasc = datetime.strptime(data_nasc_str, "%Y-%m-%d").date()
    except ValueError:
        return RedirectResponse(
            url=f"/cliente?erro={quote_plus('Informe uma data de nascimento válida.')}",
            status_code=303,
        )

    hoje = datetime.now(tz_br).date()
    if data_nasc.year < 1900 or data_nasc > hoje:
        return RedirectResponse(
            url=f"/cliente?erro={quote_plus('Informe uma data de nascimento válida.')}",
            status_code=303,
        )

    telefone_padronizado = "55" + telefone_nacional

    try:
        tel_col = Cliente.telefone
        for sep in (" ", "+", "(", ")", "-", "."):
            tel_col = func.replace(tel_col, sep, "")
        variantes_telefone = (
            telefone_nacional,
            telefone_padronizado,
            "0" + telefone_nacional,
            "0055" + telefone_nacional,
        )
        ja_cadastrado = await db.scalar(
            select(Cliente.id).where(tel_col.in_(variantes_telefone)).limit(1)
        )
        if ja_cadastrado is not None:
            return RedirectResponse(
                url=(
                    "/cliente?erro="
                    + quote_plus(
                        "Este WhatsApp já possui cadastro. Use a aba Já sou cliente para entrar."
                    )
                ),
                status_code=303,
            )

        novo_cliente = Cliente(
            nome=nome,
            telefone=telefone_padronizado,
            data_nascimento=data_nasc,
        )
        db.add(novo_cliente)
        await db.commit()
        await db.refresh(novo_cliente)

        autenticar_cliente(request, novo_cliente)
        return RedirectResponse(url="/cliente/agendar", status_code=303)
    except Exception:
        await db.rollback()
        logger.exception("Erro inesperado ao cadastrar cliente público")
        return RedirectResponse(
            url=f"/cliente?erro={quote_plus('Não foi possível concluir o cadastro. Tente novamente.')}",
            status_code=303,
        )


@router.get("/cliente/agendar", response_class=HTMLResponse)
async def area_cliente_agendar(request: Request, db: AsyncSession = Depends(get_db)):
    cliente_id = obter_cliente_autenticado(request)
    if not cliente_id:
        return RedirectResponse(url="/cliente", status_code=status.HTTP_303_SEE_OTHER)

    agora = datetime.now(tz_br)
    hoje = agora.date()
    hora_atual = agora.time()
    data_str = request.query_params.get("data", str(hoje))
    barbeiro_id = request.query_params.get("barbeiro")

    try:
        data_selecionada = datetime.strptime(data_str, "%Y-%m-%d").date()
    except ValueError:
        data_selecionada = hoje

    cliente_atual = (
        (await db.execute(select(Cliente).where(Cliente.id == cliente_id))).scalars().first()
    )

    # ✅ Ordem Alfabética Garantida
    barbeiros = (await db.execute(select(Barbeiro).order_by(Barbeiro.nome))).scalars().all()
    servicos = (await db.execute(select(Servico).order_by(Servico.nome))).scalars().all()

    stmt_config = select(Configuracao).limit(1)
    config = (await db.execute(stmt_config)).scalars().first()

    # ✅ Calcular duração total baseada nos serviços selecionados
    servico_ids_param = request.query_params.getlist("servico")
    duracao_total = 30
    servicos_selecionados_ids = []

    if servico_ids_param:
        try:
            ids = [int(s) for s in servico_ids_param]
            servicos_selecionados_ids = ids
            stmt_serv = select(Servico).where(Servico.id.in_(ids))
            res_serv = await db.execute(stmt_serv)
            servicos_sel = res_serv.scalars().all()
            if servicos_sel:
                duracao_total = sum(s.duracao_minutos for s in servicos_sel)
        except Exception:
            pass

    horarios_livres = await gerar_horarios_livres_cliente(
        db, config, data_selecionada, duracao_total,
        barbeiro_id=int(barbeiro_id) if barbeiro_id else None,
    )

    # ✅ Obter horário selecionado (para manter marcado)
    hora_selecionada = request.query_params.get("hora")

    exibir_familia = bool(getattr(request.app.state, "familia_agendamentos", False))
    dependentes_cliente = []
    if exibir_familia:
        from app.services.familia_agendamento_service import listar_dependentes

        dependentes_cliente = await listar_dependentes(db, cliente_id)

    ultimo_corte = None
    condicao_passado = or_(
        Agendamento.data < hoje,
        and_(Agendamento.data == hoje, Agendamento.hora <= hora_atual),
    )
    stmt_ultimo_base = (
        select(Agendamento)
        .options(selectinload(Agendamento.servicos))
        .where(
            Agendamento.cliente_id == cliente_id,
            Agendamento.pago.is_(True),
            condicao_passado,
        )
        .order_by(Agendamento.data.desc(), Agendamento.hora.desc(), Agendamento.id.desc())
        .limit(1)
    )
    try:
        from app.models.familia_agendamento import AgendamentoGrupoItem

        stmt_ultimo_sem_familia = (
            select(Agendamento)
            .options(selectinload(Agendamento.servicos))
            .where(
                Agendamento.cliente_id == cliente_id,
                Agendamento.pago.is_(True),
                condicao_passado,
                ~exists(
                    select(1).where(AgendamentoGrupoItem.agendamento_id == Agendamento.id)
                ),
            )
            .order_by(Agendamento.data.desc(), Agendamento.hora.desc(), Agendamento.id.desc())
            .limit(1)
        )
        async with db.begin_nested():
            ultimo_ag = (await db.execute(stmt_ultimo_sem_familia)).scalars().first()
    except (OperationalError, ProgrammingError):
        ultimo_ag = (await db.execute(stmt_ultimo_base)).scalars().first()
    if ultimo_ag:
        servicos_ativos_ids = {s.id for s in servicos}
        barbeiros_ativos_map = {b.id: b.nome for b in barbeiros}
        servicos_validos = [s for s in ultimo_ag.servicos if s.id in servicos_ativos_ids]
        if servicos_validos:
            barb_id_valido = ultimo_ag.barbeiro_id if ultimo_ag.barbeiro_id in barbeiros_ativos_map else None
            ultimo_corte = {
                "servico_ids": [s.id for s in servicos_validos],
                "servicos_nomes": [s.nome for s in servicos_validos],
                "barbeiro_id": barb_id_valido,
                "barbeiro_nome": barbeiros_ativos_map.get(barb_id_valido) if barb_id_valido else None,
            }

    return templates.TemplateResponse(
        "cliente/agendar.html",
        {
            "request": request,
            "exibir_promocoes_cliente": getattr(request.app.state,"promocoes",None) is not None,
            "exibir_familia": exibir_familia,
            "dependentes_cliente": dependentes_cliente,
            "ultimo_corte": ultimo_corte,
            "cliente": cliente_atual,
            "barbeiros": barbeiros,
            "servicos": servicos,
            "horarios_livres": horarios_livres,
            "data_selecionada": data_selecionada,
            "barbeiro_selecionado": int(barbeiro_id) if barbeiro_id else None,
            "hoje": hoje,
            "msg": request.query_params.get("msg"),
            "erro": request.query_params.get("erro"),
            "cliente_logado": True,
            "duracao_total": duracao_total,
            "servicos_selecionados_ids": servicos_selecionados_ids,
            "hora_selecionada": hora_selecionada,
        },
    )


@router.post("/cliente/agendar/confirmar")
async def area_cliente_confirmar(request: Request, db: AsyncSession = Depends(get_db)):
    form = await request.form()
    cliente_id = obter_cliente_autenticado(request)
    if not cliente_id:
        return resposta_formulario(request, url="/cliente", status_code=303)

    try:
        cotacao = await iniciar(request,db,form)
        servico_ids = [int(x) for x in form.getlist("servico")]

        # ✅ Calcular duração total dos serviços selecionados para salvar no agendamento
        stmt_serv = select(Servico).where(Servico.id.in_(servico_ids))
        res_serv = await db.execute(stmt_serv)
        servicos_sel = res_serv.scalars().all()
        duracao_total = sum(s.duracao_minutos for s in servicos_sel) if servicos_sel else 30

        dados = AgendamentoCreate(
            cliente_id=cliente_id,
            barbeiro_id=int(form["barbeiro"]),
            data=datetime.strptime(form["data"], "%Y-%m-%d").date(),
            hora=datetime.strptime(form["hora"], "%H:%M").time(),
            servico_ids=servico_ids,
            duracao_minutos=duracao_total,
        )

        # Chama o serviço que já contém a validação de horário de funcionamento
        novo_agd = await criar_agendamento(db, dados, **({"cotacao":cotacao} if cotacao is not None else {}))

        # Disparo do WhatsApp para novo agendamento (supervisionado em segundo plano)
        try:
            await enviar_notificacoes_agendamento(novo_agd.id)
        except Exception as e:
            print(f"⚠️ Erro ao enviar WhatsApp: {e}")

        # 🔔 Criar notificação in-app para o admin
        try:
            # Buscar dados completos do agendamento
            stmt_completo = (
                select(Agendamento)
                .options(
                    selectinload(Agendamento.cliente),
                    selectinload(Agendamento.barbeiro),
                    selectinload(Agendamento.servicos),
                )
                .where(Agendamento.id == novo_agd.id)
            )
            res_completo = await db.execute(stmt_completo)
            agd_completo = res_completo.scalars().first()
            
            if agd_completo:
                servicos_nomes = [s.nome for s in agd_completo.servicos]
                await NotificacaoService.criar_notificacao_agendamento(
                    db=db,
                    agendamento=agd_completo,
                    cliente_nome=agd_completo.cliente.nome,
                    barbeiro_nome=agd_completo.barbeiro.nome if agd_completo.barbeiro else "Equipe",
                    servicos_nomes=servicos_nomes,
                    acao="criado"
                )
        except Exception as e:
            print(f"⚠️ Erro ao criar notificação in-app: {e}")

        return resposta_formulario(request,
            url="/cliente/meus-agendamentos?msg=Agendamento+realizado!", status_code=303
        )

    except ValueError as e:
        await db.rollback()
        resposta = resposta_cotacao(e)
        if resposta is not None:
            return resposta
        # Captura erros específicos como "Horário ultrapassa funcionamento"
        print(f"⚠️ [BLOQUEIO DE AGENDAMENTO] Cliente ID: {cliente_id} | Erro: {str(e)}")
        return resposta_formulario(
            request, url=f"/cliente/agendar?erro={quote_plus(str(e))}", status_code=303
        )

    except Exception as e:
        await db.rollback()
        print(f"❌ [ERRO CRÍTICO] Falha ao agendar: {e}")
        return resposta_formulario(request,
            url="/cliente/agendar?erro=Erro+interno+do+sistema", status_code=303
        )


@router.get("/cliente/meus-agendamentos", response_class=HTMLResponse)
async def area_cliente_meus_agendamentos(
    request: Request,
    pagina: int = Query(1, ge=1),
    db: AsyncSession = Depends(get_db),
):
    cliente_id = obter_cliente_autenticado(request)
    if not cliente_id:
        return RedirectResponse(url="/cliente", status_code=303)

    por_pagina = 10
    total_agendamentos = (
        await db.scalar(
            select(func.count(Agendamento.id)).where(Agendamento.cliente_id == cliente_id)
        )
        or 0
    )
    total_paginas = max(1, math.ceil(total_agendamentos / por_pagina))
    pagina = min(pagina, total_paginas)

    stmt = (
        select(Agendamento)
        .options(selectinload(Agendamento.barbeiro), selectinload(Agendamento.servicos))
        .where(Agendamento.cliente_id == cliente_id)
        .order_by(Agendamento.data.desc(), Agendamento.hora.desc(), Agendamento.id.desc())
        .offset((pagina - 1) * por_pagina)
        .limit(por_pagina)
    )

    res = await db.execute(stmt)
    agendamentos = res.scalars().all()

    agora = datetime.now(tz_br)
    hoje = agora.date()
    hora_atual = agora.time()

    exibir_familia = bool(getattr(request.app.state, "familia_agendamentos", False))
    grupos_mapa = {}
    if exibir_familia and agendamentos:
        from app.services.familia_agendamento_service import obter_mapa_grupo_por_agendamentos

        grupos_mapa = await obter_mapa_grupo_por_agendamentos(
            db, [agd.id for agd in agendamentos]
        )

    return templates.TemplateResponse(
        "cliente/meus_agendamentos.html",
        {
            "request": request,
            "agendamentos": agendamentos,
            "exibir_familia": exibir_familia,
            "grupos_mapa": grupos_mapa,
            "msg": request.query_params.get("msg"),
            "erro": request.query_params.get("erro"),
            "hoje": hoje,
            "hora_atual": hora_atual,
            "pagina": pagina,
            "total_paginas": total_paginas,
            "total_agendamentos": total_agendamentos,
            "tem_anterior": pagina > 1,
            "tem_proxima": pagina < total_paginas,
        },
    )


# =============================================================================
# ROTAS DE EDIÇÃO/CANCELAMENTO
# =============================================================================


@router.get("/cliente/editar/{agendamento_id}/horarios-disponiveis",
            dependencies=[Depends(require_cliente_api)])
async def consultar_horarios_edicao_cliente(
    request: Request,
    response: Response,
    agendamento_id: int = Path(..., gt=0),
    data: date = Query(...),
    barbeiro: int = Query(..., gt=0),
    servico: list[int] | None = Query(None),
    cliente_id: int = Depends(require_cliente_api),
    db: AsyncSession = Depends(get_db),
):
    """Consulta somente a origem do cliente, sem reservar ou alterar a agenda."""
    headers = {"Cache-Control": "no-store"}
    response.headers.update(headers)
    ids = list(dict.fromkeys(servico or []))
    if any(identifier <= 0 for identifier in ids):
        raise HTTPException(status_code=422, detail="Informe IDs de serviços positivos.", headers=headers)
    try:
        agendamento = (await db.execute(select(
            Agendamento.id, Agendamento.data, Agendamento.hora,
            Agendamento.barbeiro_id, Agendamento.pago,
        ).where(Agendamento.id == agendamento_id,
                Agendamento.cliente_id == cliente_id))).first()
        if agendamento is None:
            raise HTTPException(status_code=404, detail="Agendamento não encontrado.", headers=headers)
        inicio_original = tz_br.localize(datetime.combine(agendamento.data, agendamento.hora))
        if agendamento.pago or inicio_original < datetime.now(tz_br):
            raise HTTPException(status_code=409, detail="Este agendamento não pode ser editado.", headers=headers)
        if await db.scalar(select(Barbeiro.id).where(Barbeiro.id == barbeiro)) is None:
            raise HTTPException(status_code=404, detail="Profissional não encontrado.", headers=headers)
        servicos = (await db.execute(select(Servico.id, Servico.duracao_minutos).where(
            Servico.id.in_(ids)))).all()
        if {item.id for item in servicos} != set(ids):
            raise HTTPException(status_code=404, detail="Um ou mais serviços não foram encontrados.", headers=headers)
        # Mesma soma por serviço único do POST público; seleção vazia usa 30min.
        duracao = sum(item.duracao_minutos for item in servicos) if servicos else 30
        config = (await db.execute(select(Configuracao).limit(1))).scalars().first()
        irmaos_grupo = set()
        if getattr(request.app.state, "familia_agendamentos", False):
            from app.services.familia_agendamento_service import obter_ids_irmaos_grupo
            irmaos_grupo = await obter_ids_irmaos_grupo(db, agendamento.id)
        horarios = await gerar_horarios_livres_cliente(
            db, config, data, duracao, barbeiro_id=barbeiro, exclude_id=agendamento.id,
            sem_buffer_ids=irmaos_grupo or None)
        if agendamento.data == data and agendamento.barbeiro_id == barbeiro:
            # Conservar o minuto salvo só se as regras atuais ainda o aceitarem.
            hora_atual = agendamento.hora.replace(second=0, microsecond=0)
            valor_atual = hora_atual.strftime("%H:%M")
            if valor_atual not in horarios and await gerar_horarios_livres_cliente(
                    db, config, data, duracao, barbeiro_id=barbeiro,
                    exclude_id=agendamento.id, hora_candidata=hora_atual,
                    sem_buffer_ids=irmaos_grupo or None):
                horarios = sorted(set(horarios) | {valor_atual})
        return {"agendamento_id": agendamento.id, "data": data.isoformat(),
                "barbeiro_id": barbeiro, "servico_ids": ids, "duracao_minutos": duracao,
                "passo_minutos": 10, "buffer_minutos": 10, "horarios_disponiveis": horarios}
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=500, detail="Não foi possível consultar os horários.", headers=headers) from None


@router.get("/cliente/editar/{agendamento_id}", response_class=HTMLResponse)
async def cliente_editar_agendamento(
    agendamento_id: int, request: Request, db: AsyncSession = Depends(get_db)
):
    cliente_id = obter_cliente_autenticado(request)
    if not cliente_id:
        return RedirectResponse(url="/cliente", status_code=303)

    stmt = (
        select(Agendamento)
        .options(selectinload(Agendamento.barbeiro), selectinload(Agendamento.servicos))
        .where(Agendamento.id == agendamento_id, Agendamento.cliente_id == cliente_id)
    )
    res = await db.execute(stmt)
    agendamento = res.scalars().first()

    if not agendamento:
        return RedirectResponse(
            url="/cliente/meus-agendamentos?erro=Agendamento+não+encontrado",
            status_code=303,
        )

    agora = datetime.now(tz_br)
    data_hora_agd = tz_br.localize(datetime.combine(agendamento.data, agendamento.hora))

    if agendamento.pago or data_hora_agd < agora:
        return RedirectResponse(
            url="/cliente/meus-agendamentos?erro=Este+agendamento+não+pode+ser+editado",
            status_code=303,
        )

    stmt_config = select(Configuracao).limit(1)
    config = (await db.execute(stmt_config)).scalars().first()

    barbeiros = (await db.execute(select(Barbeiro).order_by(Barbeiro.nome))).scalars().all()
    servicos = (await db.execute(select(Servico).order_by(Servico.nome))).scalars().all()

    duracao_atual = agendamento.duracao_minutos or 30
    irmaos_grupo = set()
    if getattr(request.app.state, "familia_agendamentos", False):
        from app.services.familia_agendamento_service import obter_ids_irmaos_grupo
        irmaos_grupo = await obter_ids_irmaos_grupo(db, agendamento_id)

    horarios_livres = await gerar_horarios_livres_cliente(
        db, config, agendamento.data, duracao_atual,
        barbeiro_id=agendamento.barbeiro_id, exclude_id=agendamento_id,
        sem_buffer_ids=irmaos_grupo or None,
    )

    agora_edit = datetime.now(tz_br)
    hoje_edit = agora_edit.date()
    hora_atual_edit = agora_edit.time()

    return templates.TemplateResponse(
        "cliente/editar_agendamento.html",
        {
            "request": request,
            "exibir_promocoes_cliente": getattr(request.app.state,"promocoes",None) is not None,
            "agendamento": agendamento,
            "barbeiros": barbeiros,
            "servicos": servicos,
            "horarios_sugeridos": horarios_livres,
            "servicos_atuais_ids": [s.id for s in agendamento.servicos],
            "msg": request.query_params.get("msg"),
            "erro": request.query_params.get("erro"),
            "hoje": hoje_edit,
            "hora_atual": hora_atual_edit,
        },
    )


# app/routers/cliente_publico.py


@router.post("/cliente/editar/{agendamento_id}")
async def cliente_editar_agendamento_action(
    agendamento_id: int, request: Request, db: AsyncSession = Depends(get_db)
):
    cliente_id = obter_cliente_autenticado(request)
    if not cliente_id:
        return resposta_formulario(request, url="/cliente", status_code=303)

    form = await request.form()

    try:
        cotacao = await iniciar(request,db,form)
        await bloquear_remarcacao_agendamento(
            db, agendamento_id,
            form.get("barbeiro") or None,
            cliente_id=cliente_id,
        )
        # Buscar agendamento original
        stmt = (
            select(Agendamento)
            .options(
                selectinload(Agendamento.cliente),
                selectinload(Agendamento.barbeiro),
                selectinload(Agendamento.servicos),
            )
            .where(Agendamento.id == agendamento_id, Agendamento.cliente_id == cliente_id)
        )
        res = await db.execute(stmt)
        agendamento = res.scalars().first()

        if not agendamento:
            return resposta_formulario(request,
                url="/cliente/meus-agendamentos?erro=Agendamento+não+encontrado",
                status_code=303,
            )

        if agendamento.pago:
            return resposta_formulario(request, url="/cliente/meus-agendamentos?erro=Agendamento+pago:+alteração+ou+exclusão+bloqueada", status_code=303)

        inicio_original = tz_br.localize(datetime.combine(agendamento.data, agendamento.hora))
        if inicio_original < datetime.now(tz_br):
            await db.rollback()
            return resposta_formulario(request,
                url="/cliente/meus-agendamentos?erro=Este+agendamento+não+pode+ser+editado",
                status_code=303,
            )

        # Salvar dados antigos para notificação
        data_antiga = agendamento.data.strftime("%d/%m/%Y")
        hora_antiga = agendamento.hora.strftime("%H:%M")
        barbeiro_nome = agendamento.barbeiro.nome
        cliente_nome = agendamento.cliente.nome
        servicos_nomes_antigos = [s.nome for s in agendamento.servicos]

        nova_data = datetime.strptime(form["data"], "%Y-%m-%d").date()
        nova_hora = datetime.strptime(form["hora"], "%H:%M").time()
        novo_barbeiro_id = int(form["barbeiro"])
        novos_servico_ids = list(
            dict.fromkeys(int(x) for x in form.getlist("servico") if str(x).strip())
        )
        if not novos_servico_ids or any(sid <= 0 for sid in novos_servico_ids):
            raise ValueError("Selecione pelo menos um serviço.")

        # ✅ 1. Calcular NOVA duração total
        stmt_serv = select(Servico).where(Servico.id.in_(novos_servico_ids))
        res_serv = await db.execute(stmt_serv)
        servicos_sel = res_serv.scalars().all()
        if len(servicos_sel) != len(novos_servico_ids):
            raise ValueError("Selecione pelo menos um serviço válido.")
        nova_duracao = sum(s.duracao_minutos for s in servicos_sel) or 30

        config = (await db.execute(select(Configuracao).limit(1))).scalars().first()
        irmaos_grupo = set()
        if getattr(request.app.state, "familia_agendamentos", False):
            from app.services.familia_agendamento_service import obter_ids_irmaos_grupo
            irmaos_grupo = await obter_ids_irmaos_grupo(db, agendamento_id)
        await validar_horario_cliente(
            db, config, nova_data, nova_hora, nova_duracao,
            novo_barbeiro_id, exclude_id=agendamento_id,
            sem_buffer_ids=irmaos_grupo or None,
        )

        await preparar_destino(cotacao,db,cliente_id=cliente_id,barbeiro_id=novo_barbeiro_id,
            data=nova_data,hora=nova_hora,servico_ids=novos_servico_ids,original=agendamento)

        # --- Se passou pelas validações, atualiza o banco ---

        # Atualizar dados básicos
        reiniciar_lembretes_remarcacao(agendamento, nova_data, nova_hora)
        agendamento.data = nova_data
        agendamento.hora = nova_hora
        agendamento.barbeiro_id = novo_barbeiro_id
        agendamento.duracao_minutos = nova_duracao

        # Atualizar serviços via SQL direto
        await db.execute(
            delete(agendamento_servico).where(
                agendamento_servico.c.agendamento_id == agendamento_id
            )
        )
        if novos_servico_ids:
            for serv_id in novos_servico_ids:
                await db.execute(
                    insert(agendamento_servico).values(
                        agendamento_id=agendamento_id, servico_id=serv_id
                    )
                )

        if cotacao is not None:
            await cotacao.gravar(db,agendamento)
        await db.commit()

        # 🔔 Criar notificação in-app de alteração
        try:
            # Recarregar agendamento com dados atualizados
            stmt_atualizado = (
                select(Agendamento)
                .options(
                    selectinload(Agendamento.cliente),
                    selectinload(Agendamento.barbeiro),
                    selectinload(Agendamento.servicos),
                )
                .where(Agendamento.id == agendamento_id)
            )
            res_atualizado = await db.execute(stmt_atualizado)
            agd_atualizado = res_atualizado.scalars().first()
            
            if agd_atualizado:
                novos_servicos_nomes = [s.nome for s in agd_atualizado.servicos]
                await NotificacaoService.criar_notificacao_agendamento(
                    db=db,
                    agendamento=agd_atualizado,
                    cliente_nome=agd_atualizado.cliente.nome,
                    barbeiro_nome=agd_atualizado.barbeiro.nome if agd_atualizado.barbeiro else "Equipe",
                    servicos_nomes=novos_servicos_nomes,
                    acao="alterado"
                )
        except Exception as e:
            print(f"⚠️ Erro ao criar notificação de alteração: {e}")

        # 📤 ENVIAR NOTIFICAÇÃO DE ALTERAÇÃO POR WHATSAPP
        # ✅ CORREÇÃO: Dispara para barbearia E cliente (como faz no novo agendamento)
        try:
            await enviar_notificacoes_alteracao(
                agendamento_id=agendamento_id,
                data_antiga=data_antiga,
                hora_antiga=hora_antiga,
            )
        except Exception as e:
            print(f"⚠️ Erro ao enviar WhatsApp de alteração: {e}")

        return resposta_formulario(request,
            url="/cliente/meus-agendamentos?msg=Agendamento+atualizado+com+sucesso!",
            status_code=303,
        )

    except ValueError as e:
        await db.rollback()
        resposta = resposta_cotacao(e)
        if resposta is not None:
            return resposta
        print(f"ERRO AO EDITAR: {e}")
        return resposta_formulario(
            request,
            url=f"/cliente/editar/{agendamento_id}?erro={quote_plus(str(e))}",
            status_code=303,
        )
    except (KeyError, TypeError):
        await db.rollback()
        return resposta_formulario(
            request,
            url=f"/cliente/editar/{agendamento_id}?erro={quote_plus('Dados inválidos para atualizar o agendamento.')}",
            status_code=303,
        )
    except Exception:
        await db.rollback()
        logger.exception("Erro inesperado ao editar agendamento %s (cliente)", agendamento_id)
        return resposta_formulario(
            request,
            url=f"/cliente/editar/{agendamento_id}?erro={quote_plus('Erro interno ao atualizar agendamento.')}",
            status_code=303,
        )


@router.get("/cliente/cancelar/{agendamento_id}")
async def confirmar_cancelamento_cliente(agendamento_id: int, request: Request, db: AsyncSession = Depends(get_db)):
    cliente_id = obter_cliente_autenticado(request)
    if not cliente_id:
        return RedirectResponse(url="/cliente", status_code=303)
    agendamento = await db.scalar(select(Agendamento).where(
        Agendamento.id == agendamento_id, Agendamento.cliente_id == cliente_id))
    if agendamento is None or agendamento.pago:
        return RedirectResponse(url="/cliente/meus-agendamentos?erro=Não+foi+possível+cancelar", status_code=303)
    return confirmar_exclusao(request, titulo="Cancelar agendamento", cliente=True,
        descricao=f"Cancelar o atendimento de {agendamento.data:%d/%m/%Y} às {agendamento.hora:%H:%M}?",
        cancelar_url="/cliente/meus-agendamentos")


@router.post("/cliente/cancelar/{agendamento_id}")
async def cliente_cancelar_agendamento(
    agendamento_id: int, request: Request, db: AsyncSession = Depends(get_db)
):
    cliente_id = obter_cliente_autenticado(request)
    if not cliente_id:
        return RedirectResponse(url="/cliente", status_code=303)

    await validar_exclusao(request)
    await bloquear_remarcacao_agendamento(db, agendamento_id, cliente_id=cliente_id)
    stmt = (
        select(Agendamento)
        .options(
            selectinload(Agendamento.cliente),
            selectinload(Agendamento.barbeiro),
            selectinload(Agendamento.servicos),
        )
        .where(Agendamento.id == agendamento_id, Agendamento.cliente_id == cliente_id)
    )
    res = await db.execute(stmt)
    agendamento = res.scalars().first()

    if agendamento and not agendamento.pago:
        cliente_nome = agendamento.cliente.nome
        data_str = agendamento.data.strftime("%d/%m/%Y")
        hora_str = agendamento.hora.strftime("%H:%M")
        barbeiro_nome = agendamento.barbeiro.nome if agendamento.barbeiro else "Equipe"
        servicos_nomes = [s.nome for s in agendamento.servicos]
        servicos_snapshot = [
            {"id": s.id, "nome": s.nome, "preco": float(s.preco) if s.preco else 0.0}
            for s in agendamento.servicos
        ]
        data_iso = agendamento.data.strftime("%Y-%m-%d")
        agendamento_id_para_notificacao = agendamento.id
        snapshot_auditoria = {
            "agendamento_id": agendamento.id,
            "cliente_nome": cliente_nome,
            "barbeiro_nome": barbeiro_nome,
            "data_agendamento": data_iso,
            "hora_agendamento": hora_str,
            "servicos": servicos_snapshot,
        }

        # Agora sim, deletar o agendamento
        await db.delete(agendamento)
        await db.commit()
        # 🔔 Criar notificação in-app de cancelamento APÓS excluir o agendamento
        try:
            await NotificacaoService.criar_notificacao(
                db=db,
                tipo="agendamento",
                titulo=f"❌ Agendamento Cancelado: {cliente_nome}",
                mensagem=f"""
❌ Agendamento cancelado pelo cliente
👤 Cliente: {cliente_nome}
💇 Barbeiro: {barbeiro_nome}
📅 Data: {data_str} às {hora_str}
✂️ Serviços: {', '.join(servicos_nomes)}
                """.strip(),
                icone="❌",
                cor="red",
                link=f"/agendamentos?data={data_iso}",
                agendamento_id=None,
                data_agendamento=data_iso,
                dados_extra={
                    "agendamento_id": agendamento_id_para_notificacao,
                    "cliente_nome": cliente_nome,
                    "barbeiro_nome": barbeiro_nome,
                    "servicos": servicos_nomes,
                    "data": data_str,
                    "hora": hora_str,
                    "acao": "cancelado"
                }
            )
        except Exception as e:
            print(f"⚠️ Erro ao criar notificação de cancelamento: {e}")

        
        # 🔍 Registrar auditoria de cancelamento pelo cliente (usa snapshot pré-extraído antes do delete)
        try:
            await registrar_auditoria(
                db=db,
                acao="cancelado_cliente",
                agendamento_id=agendamento_id_para_notificacao,
                usuario_tipo="cliente",
                usuario_id=cliente_id,
                usuario_nome=cliente_nome,
                ip_origem=request.client.host if request.client else None,
                snapshot=snapshot_auditoria,
            )
        except Exception as e:
            print(f"⚠️ Erro ao registrar auditoria de cancelamento: {e}")

        # 📤 ENVIAR NOTIFICAÇÕES DE CANCELAMENTO POR WHATSAPP
        # ✅ CORREÇÃO: Dispara para barbearia E cliente (como faz no novo agendamento e edição)
        try:
            await enviar_notificacoes_cancelamento(
                cliente_nome=cliente_nome,
                cliente_telefone=None,  # Busca da sessão temporária
                data_str=data_str,
                hora_str=hora_str,
                barbeiro_nome=barbeiro_nome,
                servicos_nomes=servicos_nomes,
                cliente_id=cliente_id,
            )
        except Exception as e:
            print(f"⚠️ Erro ao enviar WhatsApp de cancelamento: {e}")

        return RedirectResponse(
            url="/cliente/meus-agendamentos?msg=Agendamento+cancelado+com+sucesso!",
            status_code=303,
        )

    return RedirectResponse(
        url="/cliente/meus-agendamentos?erro=Não+foi+possível+cancelar",
        status_code=303,
    )


async def enviar_notificacoes_agendamento(agendamento_id: int):
    """Envia confirmações para barbearia e cliente sem segurar sessão ou travar a tela."""
    try:
        mensagens = []
        async with AsyncSessionLocal() as db_temp:
            stmt = (
                select(Agendamento)
                .options(
                    selectinload(Agendamento.cliente),
                    selectinload(Agendamento.barbeiro),
                    selectinload(Agendamento.servicos),
                )
                .where(Agendamento.id == agendamento_id)
            )
            res = await db_temp.execute(stmt)
            agd = res.scalars().first()
            if not agd or not agd.cliente:
                return

            stmt_cfg = select(Configuracao).limit(1)
            cfg = (await db_temp.execute(stmt_cfg)).scalars().first()
            tel_barbearia = cfg.telefone_barbearia if cfg else None

            servicos_nomes = [s.nome for s in agd.servicos]
            data_str = agd.data.strftime("%d/%m/%Y")
            hora_str = agd.hora.strftime("%H:%M")
            barbeiro_nome = agd.barbeiro.nome if agd.barbeiro else "Equipe"
            cliente_nome = agd.cliente.nome or "Cliente"
            cliente_telefone = agd.cliente.telefone
            partes_nome = cliente_nome.strip().split()
            primeiro_nome = partes_nome[0] if partes_nome else "Cliente"

            if tel_barbearia:
                msg_barb = whatsapp_service.gerar_mensagem_novo_agendamento(
                    cliente_nome,
                    servicos_nomes,
                    data_str,
                    hora_str,
                    barbeiro_nome,
                )
                mensagens.append((tel_barbearia, msg_barb))

            if cliente_telefone:
                msg_cliente = whatsapp_service.gerar_mensagem_confirmacao_cliente(
                    primeiro_nome,
                    data_str,
                    hora_str,
                    barbeiro_nome,
                    servicos_nomes,
                )
                mensagens.append((cliente_telefone, msg_cliente))

        if mensagens:
            await whatsapp_service.agendar_envios_em_lote(
                mensagens, nome=f"whatsapp-novo-{agendamento_id}"
            )

    except Exception as e:
        print(f"⚠️ Erro ao enviar notificação de agendamento: {e}")


async def enviar_notificacoes_alteracao(
    agendamento_id: int,
    data_antiga: str,
    hora_antiga: str,
):
    """Envia notificação de alteração para barbearia e cliente sem travar a requisição HTTP."""
    try:
        mensagens = []
        async with AsyncSessionLocal() as db_temp:
            stmt = (
                select(Agendamento)
                .options(
                    selectinload(Agendamento.cliente),
                    selectinload(Agendamento.barbeiro),
                    selectinload(Agendamento.servicos),
                )
                .where(Agendamento.id == agendamento_id)
            )
            res = await db_temp.execute(stmt)
            agd = res.scalars().first()
            if not agd or not agd.cliente:
                print("⚠️ Agendamento não encontrado para envio de notificação de alteração")
                return

            stmt_cfg = select(Configuracao).limit(1)
            cfg = (await db_temp.execute(stmt_cfg)).scalars().first()
            tel_barbearia = cfg.telefone_barbearia if cfg else None

            # Dados ATUALIZADOS do agendamento
            servicos_nomes_novos = [s.nome for s in agd.servicos]
            data_nova_str = agd.data.strftime("%d/%m/%Y")
            hora_nova_str = agd.hora.strftime("%H:%M")
            cliente_nome = agd.cliente.nome or "Cliente"
            barbeiro_nome = agd.barbeiro.nome if agd.barbeiro else "Equipe"
            cliente_telefone = agd.cliente.telefone

            # 1. Enviar para a BARBEARIA (avisando que o cliente alterou)
            if tel_barbearia:
                msg_barb = whatsapp_service.gerar_mensagem_alteracao_agendamento(
                    cliente_nome=cliente_nome,
                    data_antiga=data_antiga,
                    hora_antiga=hora_antiga,
                    data_nova=data_nova_str,
                    hora_nova=hora_nova_str,
                    servicos_nomes=servicos_nomes_novos,
                )
                mensagens.append((tel_barbearia, msg_barb))

            # 2. Enviar para o CLIENTE (confirmando a alteração dele)
            if cliente_telefone:
                partes_nome = cliente_nome.strip().split()
                primeiro_nome = partes_nome[0] if partes_nome else "Cliente"
                servicos_str = ", ".join(servicos_nomes_novos)
                msg_cliente = (
                    f"🔄 *SEU AGENDAMENTO FOI ALTERADO!* 🔄\n\n"
                    f"Olá, *{primeiro_nome}*! Seu horário foi atualizado com sucesso.\n\n"
                    f"✂️ *Serviços:* {servicos_str}\n"
                    f"📅 *Nova Data:* {data_nova_str}\n"
                    f"⏰ *Novo Horário:* {hora_nova_str}\n"
                    f"💇 *Barbeiro:* {barbeiro_nome}\n\n"
                    f"Chegue com 5 minutos de antecedência. Qualquer imprevisto, nos avise!\n"
                    f"Te esperamos! 💈✨"
                )
                mensagens.append((cliente_telefone, msg_cliente))

        if mensagens:
            await whatsapp_service.agendar_envios_em_lote(
                mensagens, nome=f"whatsapp-alteracao-{agendamento_id}"
            )

    except Exception as e:
        print(f"⚠️ Erro ao enviar notificação de alteração: {e}")


async def enviar_notificacoes_cancelamento(
    cliente_nome: str,
    cliente_telefone: str,
    data_str: str,
    hora_str: str,
    barbeiro_nome: str,
    servicos_nomes: list,
    cliente_id: int,
):
    """Envia notificação de cancelamento para barbearia e cliente sem travar a requisição HTTP."""
    try:
        mensagens = []
        async with AsyncSessionLocal() as db_temp:
            # Buscar telefone do cliente se não foi passado
            if not cliente_telefone:
                stmt_cliente = select(Cliente).where(Cliente.id == cliente_id)
                res_cliente = await db_temp.execute(stmt_cliente)
                cliente = res_cliente.scalars().first()
                cliente_telefone = cliente.telefone if cliente else None

            stmt_cfg = select(Configuracao).limit(1)
            cfg = (await db_temp.execute(stmt_cfg)).scalars().first()
            tel_barbearia = cfg.telefone_barbearia if cfg else None

            # 1. Enviar para a BARBEARIA (avisando que o cliente cancelou)
            if tel_barbearia:
                msg_barb = whatsapp_service.gerar_mensagem_cancelamento(
                    cliente_nome=cliente_nome,
                    data_str=data_str,
                    hora_str=hora_str,
                    barbeiro_nome=barbeiro_nome,
                    servicos_nomes=servicos_nomes,
                )
                mensagens.append((tel_barbearia, msg_barb))

            # 2. Enviar para o CLIENTE (confirmando que ele cancelou)
            if cliente_telefone:
                partes_nome = (cliente_nome or "").strip().split()
                primeiro_nome = partes_nome[0] if partes_nome else "Cliente"
                servicos_str = ", ".join(servicos_nomes)
                msg_cliente = (
                    f"❌ *AGENDAMENTO CANCELADO* ❌\n\n"
                    f"Olá, *{primeiro_nome}*! Seu agendamento foi cancelado com sucesso.\n\n"
                    f"✂️ *Serviços:* {servicos_str}\n"
                    f"📅 *Data:* {data_str}\n"
                    f"⏰ *Horário:* {hora_str}\n"
                    f"💇 *Barbeiro:* {barbeiro_nome}\n\n"
                    f"Esperamos te ver em breve! 💈✨\n"
                    f"Se precisar remarcar, é só acessar nosso sistema novamente."
                )
                mensagens.append((cliente_telefone, msg_cliente))

        if mensagens:
            await whatsapp_service.agendar_envios_em_lote(
                mensagens, nome=f"whatsapp-cancelamento-{cliente_id}"
            )

    except Exception as e:
        print(f"⚠️ Erro ao enviar notificação de cancelamento: {e}")


@router.get("/cliente/sair")
async def cliente_logout(request: Request):
    limpar_sessao_cliente(request)
    return RedirectResponse(url="/cliente", status_code=303)
