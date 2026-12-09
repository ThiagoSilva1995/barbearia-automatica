from app.core.csrf_exclusoes import confirmar_exclusao, validar_exclusao
from fastapi import APIRouter, Request, Depends, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime, time, timedelta, date
import logging
from urllib.parse import quote, quote_plus
import pytz
from sqlalchemy import select, extract
from sqlalchemy.orm import selectinload
from sqlalchemy import delete, insert
from app.models.servico import agendamento_servico


from app.services.whatsapp_service import (
    enviar_parabens_aniversariantes,
    gerar_mensagem_aniversario,
    gerar_link_whatsapp,
)

from app.database import get_db
from app.models import Cliente, Barbeiro, Servico, Produto, Agendamento
from app.models.configuracao import Configuracao
from app.schemas.agendamento import AgendamentoCreate
from app.services.agendamento_service import (
    criar_agendamento,
    remover_agendamento,
    confirmar_pagamento_e_baixar_estoque,
    verificar_disponibilidade,
    reiniciar_lembretes_remarcacao,
    bloquear_remarcacao_agendamento,
)
from app.services.auditoria_service import registrar_auditoria

from app.services.notificacao_service import NotificacaoService
from app.services import whatsapp_service
import asyncio

from app.utils.horarios import (
    gerar_slots_disponiveis,
    filtrar_conflitos,
    gerar_slots_admin,
)

from app.utils.retorno_agenda import (
    ler_retorno_agenda, contexto_retorno_agenda, url_com_retorno_agenda,
)

from app.services.promocao_integracao import iniciar, preparar_destino, resposta_cotacao, resposta_formulario, caixa_do_request, erro_caixa

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")
tz_br = pytz.timezone("America/Sao_Paulo")
logger = logging.getLogger(__name__)


def calcular_horario_fim(hora_inicio: time, duracao_min: int) -> str:
    """Calcula horário de término baseado na duração"""
    if not duracao_min:
        duracao_min = 30

    dt_inicio = datetime.combine(date.today(), hora_inicio)
    dt_fim = dt_inicio + timedelta(minutes=duracao_min)
    return dt_fim.strftime("%H:%M")


@router.get("/agendamentos", response_class=HTMLResponse)
async def listar_agendamentos(request: Request, db: AsyncSession = Depends(get_db)):
    hoje = datetime.now(tz_br).date()
    envios_duraveis = getattr(request.app.state, 'envios_duraveis', None)
    data_filter_param = request.query_params.get("data")
    barbeiro_filter = request.query_params.get("barbeiro")
    try:
        barbeiro_id = int(barbeiro_filter) if barbeiro_filter else None
        if barbeiro_id is not None and not 1 <= barbeiro_id <= 2147483647:
            barbeiro_id = None
    except ValueError:
        barbeiro_id = None
    barbeiro_filter = str(barbeiro_id) if barbeiro_id is not None else None

    if not data_filter_param:
        data_obj = hoje
        data_filter_str = str(hoje)
    else:
        try:
            data_obj = datetime.strptime(data_filter_param, "%Y-%m-%d").date()
            data_filter_str = data_filter_param
        except ValueError:
            data_obj = hoje
            data_filter_str = str(hoje)

    query = (
        select(Agendamento)
        .options(
            selectinload(Agendamento.cliente),
            selectinload(Agendamento.barbeiro),
            selectinload(Agendamento.servicos),
        )
        .where(Agendamento.data == data_obj)
        .order_by(Agendamento.data, Agendamento.hora)
    )

    if barbeiro_id is not None:
        query = query.where(Agendamento.barbeiro_id == barbeiro_id)

    result = await db.execute(query)
    agendamentos = result.scalars().all()

    # ✅ CALCULAR HORÁRIO DE INÍCIO E FIM PARA CADA AGENDAMENTO
    for agd in agendamentos:
        agd.hora_inicio_str = agd.hora.strftime("%H:%M")
        agd.hora_fim_str = calcular_horario_fim(agd.hora, agd.duracao_minutos or 30)
        agd.data_str = agd.data.strftime("%d/%m")

    barbeiros_res = await db.execute(select(Barbeiro).order_by(Barbeiro.nome))

    lista_aniversariantes_com_link = []
    msg_personalizada = None

    if data_obj == hoje:
        stmt_config = select(Configuracao).limit(1)
        res_config = await db.execute(stmt_config)
        config = res_config.scalars().first()
        if config and config.msg_aniversario:
            msg_personalizada = config.msg_aniversario

        stmt_aniv = select(Cliente).where(
            Cliente.data_nascimento.is_not(None),
            extract("month", Cliente.data_nascimento) == hoje.month,
            extract("day", Cliente.data_nascimento) == hoje.day,
        )
        if envios_duraveis is None:
            stmt_aniv = stmt_aniv.where(Cliente.parabens_enviado == False)
        clientes_res = await db.execute(stmt_aniv)
        aniversariantes_raw = list(clientes_res.scalars().all())

        if aniversariantes_raw:
            if envios_duraveis is not None:
                lista_aniversariantes_com_link = await enviar_parabens_aniversariantes(
                    db, aniversariantes_raw, texto_personalizado=msg_personalizada,
                    envios_duraveis=envios_duraveis)
            else:
                lista_aniversariantes_com_link = await enviar_parabens_aniversariantes(
                    db, aniversariantes_raw, texto_personalizado=msg_personalizada)

    retorno = ler_retorno_agenda({"retorno_data": data_obj.isoformat(),
                                   "retorno_barbeiro": barbeiro_filter})
    exibir_familia = bool(getattr(request.app.state, "familia_agendamentos", False))
    grupos_mapa = {}
    if exibir_familia and agendamentos:
        from app.services.familia_agendamento_service import obter_mapa_grupo_por_agendamentos

        grupos_mapa = await obter_mapa_grupo_por_agendamentos(
            db, [agd.id for agd in agendamentos]
        )

    return templates.TemplateResponse(
        "agendamentos/agendamentos.html",
        {
            **contexto_retorno_agenda(retorno),
            "request": request,
            "agendamentos": agendamentos,
            "exibir_familia": exibir_familia,
            "grupos_mapa": grupos_mapa,
            "barbeiros": barbeiros_res.scalars().all(),
            "aniversariantes_do_dia": lista_aniversariantes_com_link,
            "envios_duraveis_ativo": envios_duraveis is not None,
            "data_filter": data_filter_str,
            "barbeiro_selecionado": barbeiro_id,
            "eh_hoje": data_obj == hoje,
        },
    )


@router.get("/marcar-horario", response_class=HTMLResponse)
async def marcar_horario_form(request: Request, db: AsyncSession = Depends(get_db)):
    retorno = ler_retorno_agenda(request.query_params)
    hoje = datetime.now(tz_br).date()

    horarios_livres = await gerar_slots_admin(db, hoje, passo_minutos=60)

    clientes_res = await db.execute(select(Cliente).order_by(Cliente.nome))
    barbeiros_res = await db.execute(select(Barbeiro).order_by(Barbeiro.nome))
    servicos_res = await db.execute(select(Servico).order_by(Servico.nome))

    return templates.TemplateResponse(
        "marcar_horario.html",
        {
            **contexto_retorno_agenda(retorno),
            "request": request,
            "exibir_promocoes_admin": getattr(request.app.state,"promocoes",None) is not None,
            "exibir_familia": bool(getattr(request.app.state, "familia_agendamentos", False)),
            "horarios_disponiveis": horarios_livres,
            "clientes": clientes_res.scalars().all(),
            "barbeiros": barbeiros_res.scalars().all(),
            "servicos": servicos_res.scalars().all(),
            "data_inicial": hoje.strftime("%Y-%m-%d"),
            "erro": None,
            "msg_domingo": None,
        },
    )


@router.post("/marcar-horario")
async def marcar_horario_action(request: Request, db: AsyncSession = Depends(get_db)):
    form_data = await request.form()
    retorno = ler_retorno_agenda(request.query_params, form_data)
    try:
        cotacao = await iniciar(request,db,form_data)
        servico_ids = [int(x) for x in form_data.getlist("servico")]
        if not servico_ids:
            raise ValueError("Selecione pelo menos um serviço.")

        data_escolhida = datetime.strptime(form_data["data"], "%Y-%m-%d").date()

        # Prioriza hora manual se preenchida, senão usa o select
        hora_str = form_data.get("hora_manual") or form_data.get("hora")
        if not hora_str:
            raise ValueError("Selecione ou digite um horário.")

        dados = AgendamentoCreate(
            cliente_id=int(form_data["cliente"]),
            barbeiro_id=int(form_data["barbeiro"]),
            data=data_escolhida,
            hora=datetime.strptime(hora_str, "%H:%M").time(),
            servico_ids=servico_ids,
        )
        # ✅ Admin: ignora regras de horário de funcionamento e domingo
        # (Mas mantém validação de conflito com outros agendamentos do mesmo barbeiro)
        novo_agd = await criar_agendamento(db, dados, ignorar_regras_horario=True, **({"cotacao":cotacao} if cotacao is not None else {}))
        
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
                
                # 🔍 Registrar auditoria
                await registrar_auditoria(
                    db=db,
                    acao="criado",
                    agendamento=agd_completo,
                    usuario_tipo="admin",
                    usuario_nome="Admin",
                    ip_origem=request.client.host if request.client else None
                )
                
                # 📤 ENVIAR NOTIFICAÇÃO WHATSAPP (Background)
                try:
                    # Extrair TODOS os dados necessários ANTES de criar a task assíncrona
                    # para evitar erros de greenlet_spawn (acesso ao banco fora do contexto)
                    stmt_cfg = select(Configuracao).limit(1)
                    cfg = (await db.execute(stmt_cfg)).scalars().first()
                    tel_barbearia = cfg.telefone_barbearia if cfg else None
                    
                    servicos_nomes = [s.nome for s in agd_completo.servicos]
                    data_str = agd_completo.data.strftime("%d/%m/%Y")
                    hora_str = agd_completo.hora.strftime("%H:%M")
                    barbeiro_nome = agd_completo.barbeiro.nome if agd_completo.barbeiro else "Equipe"
                    cliente_nome = agd_completo.cliente.nome
                    cliente_telefone = agd_completo.cliente.telefone
                    
                    mensagens_whatsapp = []
                    # 1. Enviar para a barbearia
                    if tel_barbearia:
                        msg_barb = whatsapp_service.gerar_mensagem_novo_agendamento(
                            cliente_nome,
                            servicos_nomes,
                            data_str,
                            hora_str,
                            barbeiro_nome,
                        )
                        mensagens_whatsapp.append((tel_barbearia, msg_barb))

                    # 2. Enviar para o cliente
                    if cliente_telefone:
                        partes_nome = (cliente_nome or "").strip().split()
                        primeiro_nome = partes_nome[0] if partes_nome else "Cliente"
                        msg_cliente = whatsapp_service.gerar_mensagem_confirmacao_cliente(
                            primeiro_nome,
                            data_str,
                            hora_str,
                            barbeiro_nome,
                            servicos_nomes,
                        )
                        mensagens_whatsapp.append((cliente_telefone, msg_cliente))

                    if mensagens_whatsapp:
                        await whatsapp_service.agendar_envios_em_lote(
                            mensagens_whatsapp, nome="whatsapp-admin-novo"
                        )
                    
                except Exception as e:
                    print(f"⚠️ Erro ao preparar/enviar WhatsApp de novo agendamento (admin): {e}")
                    
        except Exception as e:
            print(f"⚠️ Erro ao criar notificação/auditoria in-app: {e}")
        
        return resposta_formulario(request,
            url=url_com_retorno_agenda("/agendamentos?msg=sucesso", retorno, para_agenda=True), status_code=status.HTTP_303_SEE_OTHER
        )
    except ValueError as e:
        await db.rollback()
        resposta = resposta_cotacao(e)
        if resposta is not None:
            return resposta
        return resposta_formulario(request,
            url=url_com_retorno_agenda(f"/marcar-horario?erro={quote_plus(str(e))}", retorno, para_agenda=False), status_code=status.HTTP_303_SEE_OTHER
        )
    except Exception:
        await db.rollback()
        return resposta_formulario(request,
            url=url_com_retorno_agenda("/marcar-horario?erro=Erro+interno", retorno, para_agenda=False),
            status_code=status.HTTP_303_SEE_OTHER,
        )


@router.get("/remover-agendamento/{agendamento_id}")
async def confirmar_remocao_agendamento(agendamento_id: int, request: Request, db: AsyncSession = Depends(get_db)):
    retorno = ler_retorno_agenda(request.query_params)
    agendamento = await db.scalar(select(Agendamento).where(Agendamento.id == agendamento_id))
    if agendamento is None:
        return RedirectResponse(url=url_com_retorno_agenda("/agendamentos?erro=Não+encontrado", retorno, para_agenda=True), status_code=303)
    if agendamento.pago:
        return RedirectResponse(url=url_com_retorno_agenda("/agendamentos?erro=Agendamento+pago:+alteração+ou+exclusão+bloqueada", retorno, para_agenda=True), status_code=303)
    return confirmar_exclusao(request, titulo="Remover agendamento",
        descricao=f"Remover o atendimento de {agendamento.data:%d/%m/%Y} às {agendamento.hora:%H:%M}?",
        cancelar_url=url_com_retorno_agenda("/agendamentos", retorno, para_agenda=True), campos_retorno=retorno)


@router.post("/remover-agendamento/{agendamento_id}")
async def remover_agendamento_route(
    agendamento_id: int, request: Request, db: AsyncSession = Depends(get_db)
):
    form = await validar_exclusao(request)
    retorno = ler_retorno_agenda(request.query_params, form)
    await bloquear_remarcacao_agendamento(db, agendamento_id)
    # Buscar agendamento antes de remover (para notificação)
    stmt = (
        select(Agendamento)
        .options(
            selectinload(Agendamento.cliente),
            selectinload(Agendamento.barbeiro),
            selectinload(Agendamento.servicos),
        )
        .where(Agendamento.id == agendamento_id)
    )
    res = await db.execute(stmt)
    agendamento = res.scalars().first()
    
    if agendamento and agendamento.pago:
        return RedirectResponse(url=url_com_retorno_agenda("/agendamentos?erro=Agendamento+pago:+alteração+ou+exclusão+bloqueada", retorno, para_agenda=True), status_code=303)

    if agendamento:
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
        if await remover_agendamento(db, agendamento_id):
            # 🔔 Criar notificação in-app de cancelamento APÓS excluir o agendamento
            try:
                await NotificacaoService.criar_notificacao(
                    db=db,
                    tipo="agendamento",
                    titulo=f"❌ Agendamento Cancelado: {cliente_nome}",
                    mensagem=f"""
❌ Agendamento cancelado pelo admin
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

            # 🔍 Registrar auditoria de remoção (usa snapshot extraído antes do delete/commit)
            try:
                await registrar_auditoria(
                    db=db,
                    acao="removido",
                    agendamento_id=agendamento_id_para_notificacao,
                    usuario_tipo="admin",
                    usuario_nome="Admin",
                    ip_origem=request.client.host if request.client else None,
                    snapshot=snapshot_auditoria,
                )
            except Exception as e:
                print(f"⚠️ Erro ao registrar auditoria de remoção: {e}")
            
            return RedirectResponse(
                url=url_com_retorno_agenda("/agendamentos?msg=removido", retorno, para_agenda=True), status_code=status.HTTP_303_SEE_OTHER
            )
    
    return RedirectResponse(
        url=url_com_retorno_agenda("/agendamentos?erro=Não+encontrado", retorno, para_agenda=True), status_code=status.HTTP_303_SEE_OTHER
    )


@router.get("/confirmar-pagamento/{agendamento_id}", response_class=HTMLResponse)
async def confirmar_pagamento_form(
    agendamento_id: int, request: Request, db: AsyncSession = Depends(get_db)
):
    retorno = ler_retorno_agenda(request.query_params)
    stmt = (
        select(Agendamento)
        .options(
            selectinload(Agendamento.cliente),
            selectinload(Agendamento.barbeiro),
            selectinload(Agendamento.servicos),
            selectinload(Agendamento.produtos),
        )
        .where(Agendamento.id == agendamento_id)
    )
    res = await db.execute(stmt)
    agd = res.scalars().first()

    if not agd or agd.pago:
        return RedirectResponse(
            url=url_com_retorno_agenda("/agendamentos?erro=Inválido+ou+Já+pago", retorno, para_agenda=True),
            status_code=status.HTTP_303_SEE_OTHER,
        )

    servicos_res = await db.execute(select(Servico).order_by(Servico.nome))
    produtos_res = await db.execute(
        select(Produto).where(Produto.estoque > 0).order_by(Produto.nome)
    )
    valor_inicial = sum(float(s.preco) for s in agd.servicos)

    return templates.TemplateResponse(
        "agendamentos/confirmar_pagamento.html",
        {
            **contexto_retorno_agenda(retorno),
            "request": request,
            "exibir_promocoes_pagamento":getattr(request.app.state,"promocoes_caixa",None) is not None,
            "agendamento": agd,
            "servicos": servicos_res.scalars().all(),
            "produtos": produtos_res.scalars().all(),
            "valor_inicial_cortes": f"{valor_inicial:.2f}",
        },
    )


@router.post("/confirmar-pagamento/{agendamento_id}")
async def confirmar_pagamento_action(
    agendamento_id: int, request: Request, db: AsyncSession = Depends(get_db)
):
    form_data = await request.form()
    retorno = ler_retorno_agenda(request.query_params, form_data)
    try:
        servico_ids = [int(x) for x in form_data.getlist("servico")]
        produtos_qtd = {}
        p_ids = form_data.getlist("produto_id")
        p_qtds = form_data.getlist("quantidade")
        if getattr(request.app.state,'promocoes_caixa',None) is not None:
            if len(p_ids)!=len(p_qtds) or len(set(map(int,p_ids)))!=len(p_ids):raise ValueError('Seleção de produtos inválida.')
            if any(not 1<=int(pid)<=2147483647 for pid in p_ids):raise ValueError('Referência de produto inválida.')
            if any(not 0<=int(q)<=2147483647 for q in p_qtds):raise ValueError('Quantidade de produto inválida.')
        for pid, qtd in zip(p_ids, p_qtds):
            if int(qtd) > 0:
                produtos_qtd[int(pid)] = int(qtd)

        opcoes_financeiras = {}
        registro = getattr(request.app.state, 'registro_financeiro', None)
        caixa=caixa_do_request(request,form_data)
        if caixa is not None:
            registro=caixa
        if registro is not None:
            opcoes_financeiras['registro_financeiro'] = registro
        resultado = await confirmar_pagamento_e_baixar_estoque(
            db, agendamento_id, servico_ids, produtos_qtd, **opcoes_financeiras
        )
        valor_exato=resultado.get("caixa",{}).get("liquido")
        msg = "Pagamento confirmado! Total: R$ " + (valor_exato if valor_exato is not None else f"{resultado['total_geral']:.2f}")
        return resposta_formulario(request,
            url=url_com_retorno_agenda(f"/agendamentos?msg={msg}", retorno, para_agenda=True), status_code=status.HTTP_303_SEE_OTHER
        )
    except ValueError as e:
        resposta=erro_caixa(e)
        if resposta is not None:
            await db.rollback()
            return resposta
        await db.rollback()
        return resposta_formulario(request,
            url=url_com_retorno_agenda(f"/confirmar-pagamento/{agendamento_id}?erro={quote_plus(str(e))}", retorno, para_agenda=False),
            status_code=status.HTTP_303_SEE_OTHER,
        )
    except Exception as e:
        await db.rollback()
        print(f"Erro crítico pagamento: {e}")
        return resposta_formulario(request,
            url=url_com_retorno_agenda(f"/confirmar-pagamento/{agendamento_id}?erro=Erro+interno", retorno, para_agenda=False),
            status_code=status.HTTP_303_SEE_OTHER,
        )


async def _acao_aniversario_duravel(request, db, cliente_id, acao):
    adaptador = getattr(request.app.state, 'envios_duraveis', None)
    if adaptador is None:
        return None
    from app.services.automacao_whatsapp_service import AcaoManualBloqueada
    try:
        cliente, mensagem = await adaptador.registrar_acao_manual(db, cliente_id, acao=acao)
        destino = (gerar_link_whatsapp(cliente.telefone, mensagem) if acao == 'enviar'
                   else '/agendamentos?msg=Parabéns+enviados!')
        await db.commit()
        return resposta_formulario(request,url=destino, status_code=status.HTTP_303_SEE_OTHER)
    except (AcaoManualBloqueada, LookupError) as erro:
        await db.rollback()
        return resposta_formulario(request,url='/agendamentos?erro=' + quote(str(erro)),
                                status_code=status.HTTP_303_SEE_OTHER)


@router.get("/marcar-parabens-enviado/{cliente_id}")
async def marcar_parabens_enviado(
    cliente_id: int, request: Request, db: AsyncSession = Depends(get_db)
):
    resposta_duravel = await _acao_aniversario_duravel(request, db, cliente_id, 'marcar')
    if resposta_duravel is not None:
        return resposta_duravel
    stmt = select(Cliente).where(Cliente.id == cliente_id)
    res = await db.execute(stmt)
    cliente = res.scalars().first()
    if cliente:
        cliente.parabens_enviado = True
        await db.commit()
    return RedirectResponse(
        url="/agendamentos?msg=Parabéns+enviados!",
        status_code=status.HTTP_303_SEE_OTHER,
    )


@router.get("/enviar-parabens-whatsapp/{cliente_id}")
async def enviar_parabens_whatsapp(
    cliente_id: int, request: Request, db: AsyncSession = Depends(get_db)
):
    resposta_duravel = await _acao_aniversario_duravel(request, db, cliente_id, 'enviar')
    if resposta_duravel is not None:
        return resposta_duravel
    stmt = select(Cliente).where(Cliente.id == cliente_id)
    res = await db.execute(stmt)
    cliente = res.scalars().first()
    if not cliente:
        return RedirectResponse(
            url="/agendamentos?erro=Cliente+não+encontrado",
            status_code=status.HTTP_303_SEE_OTHER,
        )

    cliente.parabens_enviado = True
    await db.commit()

    stmt_config = select(Configuracao).limit(1)
    res_config = await db.execute(stmt_config)
    config = res_config.scalars().first()
    msg_text = config.msg_aniversario if config and config.msg_aniversario else None

    msg = gerar_mensagem_aniversario(cliente, texto_personalizado=msg_text)
    link_zap = gerar_link_whatsapp(cliente.telefone, msg)
    return RedirectResponse(url=link_zap, status_code=status.HTTP_303_SEE_OTHER)


@router.get("/editar-agendamento/{agendamento_id}", response_class=HTMLResponse)
async def editar_agendamento_form(
    agendamento_id: int, request: Request, db: AsyncSession = Depends(get_db)
):
    retorno = ler_retorno_agenda(request.query_params)
    stmt = (
        select(Agendamento)
        .options(
            selectinload(Agendamento.cliente),
            selectinload(Agendamento.barbeiro),
            selectinload(Agendamento.servicos),
        )
        .where(Agendamento.id == agendamento_id)
    )

    res = await db.execute(stmt)
    agd = res.scalars().first()

    if not agd:
        return RedirectResponse(
            url=url_com_retorno_agenda("/agendamentos?erro=Não+encontrado", retorno, para_agenda=True),
            status_code=status.HTTP_303_SEE_OTHER,
        )

    if agd.pago:
        return RedirectResponse(url=url_com_retorno_agenda("/agendamentos?erro=Agendamento+pago:+alteração+ou+exclusão+bloqueada", retorno, para_agenda=True), status_code=303)

    # ✅ ADMIN: pode editar para QUALQUER dia e horário (00:00 às 23:00)
    # Gera todos os slots do dia, validando APENAS conflitos com outros agendamentos
    # do mesmo barbeiro (não aplica regras de fechamento nem bloqueia domingos)
    duracao_atual = agd.duracao_minutos or 30

    horarios_livres = await gerar_slots_admin(
        db,
        agd.data,
        passo_minutos=10,
        duracao_necessaria=duracao_atual,
        buffer=10,
        barbeiro_id=agd.barbeiro_id,
        exclude_id=agendamento_id,
    )

    clientes_res = await db.execute(select(Cliente).order_by(Cliente.nome))
    barbeiros_res = await db.execute(select(Barbeiro).order_by(Barbeiro.nome))
    servicos_res = await db.execute(select(Servico).order_by(Servico.nome))
    servicos_atuais_ids = [s.id for s in agd.servicos]

    return templates.TemplateResponse(
        "agendamentos/editar_agendamento.html",
        {
            **contexto_retorno_agenda(retorno),
            "request": request,
            "exibir_promocoes_admin": getattr(request.app.state,"promocoes",None) is not None,
            "agendamento": agd,
            "clientes": clientes_res.scalars().all(),
            "barbeiros": barbeiros_res.scalars().all(),
            "servicos": servicos_res.scalars().all(),
            "servicos_atuais_ids": servicos_atuais_ids,
            "horarios_disponiveis": horarios_livres,
            "erro": None,
        },
    )


@router.post("/editar-agendamento/{agendamento_id}")
async def editar_agendamento_action(
    agendamento_id: int, request: Request, db: AsyncSession = Depends(get_db)
):
    form_data = await request.form()
    retorno = ler_retorno_agenda(request.query_params, form_data)
    try:
        cotacao = await iniciar(request,db,form_data)
        await bloquear_remarcacao_agendamento(
            db, agendamento_id,
            form_data.get("barbeiro") or None,
        )
        stmt = select(Agendamento).where(Agendamento.id == agendamento_id)
        res = await db.execute(stmt)
        agd = res.scalars().first()
        if not agd:
            raise ValueError("Agendamento não encontrado.")
        if agd.pago:
            raise ValueError("Agendamento pago não pode ser alterado ou excluído.")

        nova_data = datetime.strptime(form_data["data"], "%Y-%m-%d").date()
        nova_hora = datetime.strptime(form_data["hora"], "%H:%M").time()
        novo_cliente_id = int(form_data["cliente"])
        cliente_existe = (await db.execute(select(Cliente.id).where(
            Cliente.id == novo_cliente_id))).scalar_one_or_none()
        if cliente_existe is None:
            raise ValueError("Cliente não encontrado.")
        novo_barbeiro_id = int(form_data["barbeiro"])
        novos_servico_ids = list(
            dict.fromkeys(int(x) for x in form_data.getlist("servico") if str(x).strip())
        )

        nova_duracao = 0
        if novos_servico_ids:
            duracoes_res = await db.execute(
                select(Servico.duracao_minutos).where(Servico.id.in_(novos_servico_ids))
            )
            nova_duracao = sum(d for d in duracoes_res.scalars().all() if d)
        if nova_duracao <= 0:
            nova_duracao = 30

        # Valida o intervalo completo, ignorando apenas o próprio agendamento.
        if await verificar_disponibilidade(
            db, novo_barbeiro_id, nova_data, nova_hora,
            duracao_minutos=nova_duracao, exclude_id=agendamento_id,
        ):
            raise ValueError("Horário indisponível para a duração selecionada.")

        await preparar_destino(cotacao,db,cliente_id=novo_cliente_id,barbeiro_id=novo_barbeiro_id,
            data=nova_data,hora=nova_hora,servico_ids=novos_servico_ids,original=agd)

        # Admin mantém a possibilidade de editar fora do expediente e aos domingos.
        agd.cliente_id = novo_cliente_id
        agd.barbeiro_id = novo_barbeiro_id
        reiniciar_lembretes_remarcacao(agd, nova_data, nova_hora)
        agd.data = nova_data
        agd.hora = nova_hora
        agd.duracao_minutos = nova_duracao

        stmt_atual = select(agendamento_servico.c.servico_id).where(
            agendamento_servico.c.agendamento_id == agendamento_id
        )
        res_atual = await db.execute(stmt_atual)
        ids_atuais_no_banco = set(row[0] for row in res_atual.fetchall())

        novos_servico_set = set(novos_servico_ids)
        servicos_para_remover = ids_atuais_no_banco - novos_servico_set
        servicos_para_adicionar = [
            s_id for s_id in novos_servico_ids if s_id not in ids_atuais_no_banco
        ]

        if servicos_para_remover:
            stmt_delete = delete(agendamento_servico).where(
                agendamento_servico.c.agendamento_id == agendamento_id,
                agendamento_servico.c.servico_id.in_(servicos_para_remover),
            )
            await db.execute(stmt_delete)

        if servicos_para_adicionar:
            for s_id in servicos_para_adicionar:
                await db.execute(
                    insert(agendamento_servico).values(
                        agendamento_id=agendamento_id, servico_id=s_id
                    )
                )

        if cotacao is not None:
            await cotacao.gravar(db,agd)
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
                servicos_nomes = [s.nome for s in agd_atualizado.servicos]
                await NotificacaoService.criar_notificacao_agendamento(
                    db=db,
                    agendamento=agd_atualizado,
                    cliente_nome=agd_atualizado.cliente.nome,
                    barbeiro_nome=agd_atualizado.barbeiro.nome if agd_atualizado.barbeiro else "Equipe",
                    servicos_nomes=servicos_nomes,
                    acao="alterado"
                )
                
                # 🔍 Registrar auditoria
                await registrar_auditoria(
                    db=db,
                    acao="editado",
                    agendamento=agd_atualizado,
                    usuario_tipo="admin",
                    usuario_nome="Admin",
                    ip_origem=request.client.host if request.client else None
                )
        except Exception as e:
            print(f"⚠️ Erro ao criar notificação/auditoria de alteração: {e}")
        
        return resposta_formulario(request,
            url=url_com_retorno_agenda("/agendamentos?msg=Agendamento+atualizado+com+sucesso", retorno, para_agenda=True),
            status_code=status.HTTP_303_SEE_OTHER,
        )
    except ValueError as e:
        await db.rollback()
        resposta = resposta_cotacao(e)
        if resposta is not None:
            return resposta
        return resposta_formulario(request,
            url=url_com_retorno_agenda(f"/editar-agendamento/{agendamento_id}?erro={quote_plus(str(e))}", retorno, para_agenda=False),
            status_code=status.HTTP_303_SEE_OTHER,
        )
    except (KeyError, TypeError):
        await db.rollback()
        return resposta_formulario(request,
            url=url_com_retorno_agenda(f"/editar-agendamento/{agendamento_id}?erro={quote_plus('Dados inválidos para atualizar o agendamento.')}", retorno, para_agenda=False),
            status_code=status.HTTP_303_SEE_OTHER,
        )
    except Exception:
        await db.rollback()
        logger.exception("Erro inesperado ao editar agendamento %s (admin)", agendamento_id)
        return resposta_formulario(request,
            url=url_com_retorno_agenda(f"/editar-agendamento/{agendamento_id}?erro={quote_plus('Erro interno ao atualizar agendamento.')}", retorno, para_agenda=False),
            status_code=status.HTTP_303_SEE_OTHER,
        )
