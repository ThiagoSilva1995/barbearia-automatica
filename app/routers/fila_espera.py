from fastapi import APIRouter, Request, Depends, HTTPException, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from sqlalchemy.orm import selectinload
from app.database import get_db
from app.core.cliente_auth import obter_cliente_autenticado
from app.services.agendamento_service import (
    reiniciar_lembretes_remarcacao, bloquear_remarcacao_agendamento, verificar_disponibilidade,
)
from app.models import FilaEspera, Agendamento, Cliente
from app.models.configuracao import Configuracao
from app.services.fila_inteligente_service import FilaInteligenteService
from app.services.whatsapp_service import enviar_mensagem_automatica  # ← Adicionado
from datetime import datetime
import os
import logging
import asyncio  # ← Adicionado para background tasks

logger = logging.getLogger(__name__)

from app.services.promocao_integracao import iniciar, preparar_destino, resposta_cotacao, resposta_formulario

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")
BASE_URL = os.getenv("BASE_URL", "http://localhost:8000")


async def _preparar_remarcacao_fila(db, agendamento, fila, cliente_id, cotacao=None):
    atual = await bloquear_remarcacao_agendamento(db, agendamento.id, cliente_id=cliente_id)
    if atual is None or atual.data != fila.horario_vago.date():
        raise ValueError("Oferta inválida para o agendamento atual.")
    if atual.pago:
        raise ValueError("Agendamento pago: alteração ou exclusão bloqueada.")
    # Preserva as exceções de expediente da fila; verifica o intervalo completo.
    if await verificar_disponibilidade(
        db, atual.barbeiro_id, atual.data, fila.horario_vago.time(),
        duracao_minutos=atual.duracao_minutos or 30, exclude_id=atual.id,
    ):
        raise ValueError("Horário indisponível para a duração selecionada.")
    if cotacao is not None:
        from app.services.promocao_cotacao_service import selecao_original
        selecao=await selecao_original(db,atual)
        await preparar_destino(cotacao,db,cliente_id=cliente_id,barbeiro_id=atual.barbeiro_id,
            data=atual.data,hora=fila.horario_vago.time(),servico_ids=selecao.servico_ids,original=atual,fila=fila)
    return atual


@router.get("/fila-espera/confirmar/{fila_id}", response_class=HTMLResponse)
async def pagina_confirmacao_fila(
    fila_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    Página de confirmação para o cliente aceitar/recusar horário vago
    Requer autenticação do cliente
    """
    # ← VERIFICAR SE CLIENTE ESTÁ LOGADO
    cliente_id = obter_cliente_autenticado(request)

    if not cliente_id:
        # ← NÃO LOGADO: Redirecionar para login, salvando URL de retorno
        return RedirectResponse(
            url=f"/cliente?redirect=/fila-espera/confirmar/{fila_id}",
            status_code=status.HTTP_303_SEE_OTHER,
        )

    # ← BUSCAR FILA COM DADOS DO CLIENTE
    stmt = (
        select(FilaEspera)
        .where(FilaEspera.id == fila_id)
        .options(
            selectinload(FilaEspera.proximo_cliente),
            selectinload(FilaEspera.cliente_atual),
        )
    )

    result = await db.execute(stmt)
    fila = result.scalars().first()

    # ← VERIFICAR SE FILA EXISTE
    if not fila:
        raise HTTPException(status_code=404, detail="Oferta não encontrada")

    # ← VERIFICAR SE É O CLIENTE CORRETO
    if fila.proximo_cliente_id != cliente_id:
        return RedirectResponse(
            url="/cliente/meus-agendamentos?erro=Esta+oferta+não+é+para+você",
            status_code=status.HTTP_303_SEE_OTHER,
        )

    # ← VERIFICAR STATUS DA FILA
    if fila.status != "aguardando":
        return templates.TemplateResponse(
            "fila_espera/ja_respondido.html",
            {
                "request": request,
                "mensagem": "Esta oferta já foi respondida ou expirou.",
            },
        )

    # ← VERIFICAR SE AINDA NÃO EXPIROU (10 minutos)
    if fila.expira_em and fila.expira_em < datetime.now():
        return RedirectResponse(
            url="/cliente/meus-agendamentos?erro=Oferta+expirada",
            status_code=status.HTTP_303_SEE_OTHER,
        )

    # Formatar dados para exibição
    horario_str = fila.horario_vago.strftime("%H:%M")
    data_str = fila.horario_vago.strftime("%d/%m/%Y")
    nome_cliente = fila.proximo_cliente.nome.split()[0]

    return templates.TemplateResponse(
        "fila_espera/confirmar.html",
        {
            "request": request,
            "exibir_promocoes_fila": getattr(request.app.state,"promocoes",None) is not None,
            "fila_id": fila_id,
            "horario": horario_str,
            "data": data_str,
            "nome_cliente": nome_cliente,
            "cliente_id": cliente_id,
            "base_url": BASE_URL,
        },
    )


@router.post("/fila-espera/confirmar/{fila_id}/{acao}")
async def processar_resposta_fila(
    fila_id: int,
    acao: str,  # "aceitar" ou "recusar"
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    Processa a resposta do cliente após confirmação na página
    """
    if acao not in ["aceitar", "recusar"]:
        raise HTTPException(status_code=400, detail="Ação inválida")

    # ← VERIFICAR SE CLIENTE ESTÁ LOGADO
    cliente_id = obter_cliente_autenticado(request)
    if not cliente_id:
        return resposta_formulario(request,
            url="/cliente",
            status_code=status.HTTP_303_SEE_OTHER,
        )

    cotacao = await iniciar(request,db,await request.form()) if getattr(request.app.state,'promocoes',None) is not None and acao=='aceitar' else None

    # ← BUSCAR FILA E VERIFICAR SE É O CLIENTE CORRETO
    stmt = (
        select(FilaEspera)
        .where(
            FilaEspera.id == fila_id,
            FilaEspera.proximo_cliente_id == cliente_id,
            FilaEspera.status == "aguardando",
        )
        .options(selectinload(FilaEspera.proximo_cliente))
    )

    if cotacao is not None and db.get_bind().dialect.name=='postgresql':
        stmt=stmt.with_for_update()
    result = await db.execute(stmt)
    fila = result.scalars().first()

    if not fila:
        return resposta_formulario(request,
            url="/cliente/meus-agendamentos?erro=Oferta+inválida+ou+expirada",
            status_code=status.HTTP_303_SEE_OTHER,
        )

    if cotacao is not None and fila.expira_em and fila.expira_em < datetime.now():
        await db.rollback()
        raise HTTPException(409,'Oferta expirada.')

    # ← DEFINIR MENSAGEM PADRÃO (evita UnboundLocalError)
    msg = "Tudo bem! Agradecemos o retorno. 💈"

    horario_salvo = False
    fila_service = FilaInteligenteService()
    aceitou = acao == "aceitar"

    if aceitou:
        # ✅ TENTAR ATUALIZAR AGENDAMENTO DO CLIENTE
        # Buscar: cliente + mesma data + horário DIFERENTE do vago (é o agendamento atual dele)
        stmt_agd = select(Agendamento).where(
            Agendamento.cliente_id == cliente_id,
            Agendamento.data == fila.horario_vago.date(),
            Agendamento.hora != fila.horario_vago.time(),  # Exclui o horário vago
        )
        result_agd = await db.execute(stmt_agd)
        agendamento = result_agd.scalars().first()
        if agendamento:
            try:
                agendamento = await _preparar_remarcacao_fila(db, agendamento, fila, cliente_id, **({"cotacao":cotacao} if cotacao is not None else {}))
            except ValueError as exc:
                await db.rollback()
                resposta=resposta_cotacao(exc)
                if resposta is not None:return resposta
                return resposta_formulario(request, url=f"/cliente/meus-agendamentos?erro={str(exc)}", status_code=303)

        logger.info(
            f"🔍 Buscando agendamento: cliente={cliente_id}, data={fila.horario_vago.date()}"
        )
        logger.info(f"🔍 Agendamento encontrado: {agendamento is not None}")

        if agendamento:
            # Salvar horário antigo para a mensagem da barbearia
            horario_antigo_str = agendamento.hora.strftime("%H:%M")

            logger.info(
                f"🔍 Atualizando: {agendamento.hora} → {fila.horario_vago.time()}"
            )
            # Atualizar para o horário vago
            reiniciar_lembretes_remarcacao(
                agendamento, fila.horario_vago.date(), fila.horario_vago.time()
            )
            agendamento.hora = fila.horario_vago.time()
            if cotacao is not None:
                await cotacao.gravar(db,agendamento)
            await db.commit()
            horario_salvo = True
            logger.info(f"✅ Agendamento {agendamento.id} atualizado!")
            msg = f"✅ Horário confirmado para {fila.horario_vago.strftime('%H:%M')}! Te esperamos! 💈"

            # 🆕 NOTIFICAR A BARBEARIA SOBRE A MUDANÇA
            try:
                # Buscar configuração da barbearia
                stmt_config = select(Configuracao).limit(1)
                config = (await db.execute(stmt_config)).scalars().first()

                if config and config.telefone_barbearia:
                    # Formatar dados para mensagem
                    horario_novo_str = fila.horario_vago.strftime("%H:%M")
                    data_str = fila.horario_vago.strftime("%d/%m/%Y")
                    nome_cliente = fila.proximo_cliente.nome

                    # Mensagem para a barbearia
                    msg_barbearia = (
                        f"🔄 *CLIENTE ALTEROU HORÁRIO VIA FILA* 🔄\n\n"
                        f"👤 *Cliente:* {nome_cliente}\n"
                        f"📅 *Data:* {data_str}\n"
                        f"❌ *Antigo:* {horario_antigo_str}\n"
                        f"✅ *Novo:* {horario_novo_str}\n\n"
                        f"💈 Agenda atualizada automaticamente!"
                    )

                    # Enviar WhatsApp em background (não bloqueia a resposta)
                    asyncio.create_task(
                        enviar_mensagem_automatica(
                            config.telefone_barbearia,
                            msg_barbearia,
                        )
                    )
                    logger.info(
                        f"📤 Notificação enviada para barbearia: {config.telefone_barbearia}"
                    )
            except Exception as e:
                logger.error(f"⚠️ Erro ao notificar barbearia: {e}")
                # Não quebrar o fluxo se notificação falhar

        else:
            # ← FALLBACK: Buscar qualquer agendamento do cliente na data (caso edge)
            logger.warning(
                f"⚠️ Fallback: buscando qualquer agendamento do cliente {cliente_id}"
            )
            stmt_fallback = select(Agendamento).where(
                Agendamento.cliente_id == cliente_id,
                Agendamento.data == fila.horario_vago.date(),
            )
            result_fallback = await db.execute(stmt_fallback)
            agd_fallback = result_fallback.scalars().first()
            if agd_fallback:
                try:
                    agd_fallback = await _preparar_remarcacao_fila(db, agd_fallback, fila, cliente_id, **({"cotacao":cotacao} if cotacao is not None else {}))
                except ValueError as exc:
                    await db.rollback()
                    resposta=resposta_cotacao(exc)
                    if resposta is not None:return resposta
                    return resposta_formulario(request, url=f"/cliente/meus-agendamentos?erro={str(exc)}", status_code=303)

            if agd_fallback:
                # Salvar horário antigo para notificação
                horario_antigo_str = agd_fallback.hora.strftime("%H:%M")

                reiniciar_lembretes_remarcacao(
                    agd_fallback, fila.horario_vago.date(), fila.horario_vago.time()
                )
                agd_fallback.hora = fila.horario_vago.time()
                if cotacao is not None:
                    await cotacao.gravar(db,agd_fallback)
                await db.commit()
                horario_salvo = True
                logger.info(f"✅ Fallback: agendamento {agd_fallback.id} atualizado!")
                msg = f"✅ Horário confirmado para {fila.horario_vago.strftime('%H:%M')}! Te esperamos! 💈"

                # 🆕 NOTIFICAR A BARBEARIA (mesma lógica do bloco principal)
                try:
                    stmt_config = select(Configuracao).limit(1)
                    config = (await db.execute(stmt_config)).scalars().first()

                    if config and config.telefone_barbearia:
                        horario_novo_str = fila.horario_vago.strftime("%H:%M")
                        data_str = fila.horario_vago.strftime("%d/%m/%Y")
                        nome_cliente = fila.proximo_cliente.nome

                        msg_barbearia = (
                            f"🔄 *CLIENTE ALTEROU HORÁRIO VIA FILA* 🔄\n\n"
                            f"👤 *Cliente:* {nome_cliente}\n"
                            f"📅 *Data:* {data_str}\n"
                            f"❌ *Antigo:* {horario_antigo_str}\n"
                            f"✅ *Novo:* {horario_novo_str}\n\n"
                            f"💈 Agenda atualizada automaticamente!"
                        )

                        asyncio.create_task(
                            enviar_mensagem_automatica(
                                config.telefone_barbearia,
                                msg_barbearia,
                            )
                        )
                        logger.info(
                            f"📤 Notificação enviada para barbearia: {config.telefone_barbearia}"
                        )
                except Exception as e:
                    logger.error(f"⚠️ Erro ao notificar barbearia: {e}")
            else:
                logger.error(
                    f"❌ Nenhum agendamento encontrado para cliente {cliente_id} na data {fila.horario_vago.date()}"
                )
                # Não atualiza, mas ainda processa a cascata

    # ← Processar cascata SEMPRE (mesmo se não encontrou agendamento)
    try:
        resposta_processada = await fila_service.processar_resposta(fila_id, aceitou)
    except Exception:
        logger.error("Falha inesperada ao processar resposta da fila.")
        resposta_processada = False

    if resposta_processada is not True:
        await db.rollback()
        mensagem_erro = "Não foi possível processar sua resposta na fila. Tente novamente."
        if horario_salvo:
            mensagem_erro = (
                "Seu horário está salvo, mas houve uma falha no processamento da fila. "
                "Confira seus agendamentos."
            )
        return resposta_formulario(request,
            url=f"/cliente/meus-agendamentos?erro={mensagem_erro}",
            status_code=status.HTTP_303_SEE_OTHER,
        )

    # ← Redirecionar com mensagem (agora sempre definida)
    return resposta_formulario(request,
        url=f"/cliente/meus-agendamentos?msg={msg}",
        status_code=status.HTTP_303_SEE_OTHER,
    )
