import asyncio
import base64
from contextlib import suppress
import urllib.parse
import logging
from typing import Iterable, Sequence
from app.services.resultado_whatsapp import EstadoEnvioWhatsApp, ResultadoEnvioWhatsApp
import httpx
from app.models.cliente import Cliente

# ==========================================================
# CONFIGURAÇÕES DA EVOLUTION API (LOCAL)
# ==========================================================


import os

API_KEY = os.getenv("EVOLUTION_API_KEY", "iOS8d66fEr6Ou2M8nhJZRz6SKAmOGQkF")
EVOLUTION_API_URL = os.getenv("EVOLUTION_API_URL", "http://evolution_api:8080")
INSTANCE_NAME = os.getenv("EVOLUTION_INSTANCE_NAME") or os.getenv("INSTANCE_NAME") or "Barbearia_Dev"
EVOLUTION_API_VERSION = (os.getenv("EVOLUTION_API_VERSION") or "v1").strip().lower()


def _usar_evolution_v2() -> bool:
    versao = (os.getenv("EVOLUTION_API_VERSION") or EVOLUTION_API_VERSION or "v1").strip().lower()
    return versao in ("2", "v2")


def _normalizar_telefone_envio(telefone: str) -> str:
    """Normaliza telefone para envio na Evolution API preservando DDD 55 e evitando 55 duplicado."""
    tel_limpo = "".join(filter(str.isdigit, telefone or "")).lstrip("0")
    if not tel_limpo:
        return ""
    if len(tel_limpo) in (10, 11):
        return "55" + tel_limpo
    if not tel_limpo.startswith("55"):
        return "55" + tel_limpo
    return tel_limpo

_TASKS_BACKGROUND: set[asyncio.Task] = set()


def _limpar_task_background(task: asyncio.Task) -> None:
    _TASKS_BACKGROUND.discard(task)
    if task.cancelled():
        return
    exc = task.exception()
    if exc is not None:
        logging.getLogger(__name__).warning(
            "WhatsApp background: falha não tratada (%s)", type(exc).__name__
        )


async def agendar_envio_background(
    coro,
    *,
    nome: str = "whatsapp-bg",
    aguardar_ate: float = 0.05,
) -> asyncio.Task:
    """Agenda envio em segundo plano com referência forte e resposta HTTP rápida."""
    task = asyncio.create_task(coro, name=nome)
    _TASKS_BACKGROUND.add(task)
    task.add_done_callback(_limpar_task_background)
    if aguardar_ate and aguardar_ate > 0:
        await asyncio.wait({task}, timeout=aguardar_ate)
    return task


async def agendar_envios_em_lote(
    mensagens: Sequence[tuple[str, str]],
    *,
    nome: str = "whatsapp-lote-bg",
    aguardar_ate: float = 0.05,
) -> asyncio.Task | None:
    """Envia mensagens sequencialmente em segundo plano sem travar a requisição HTTP."""
    pares = [(tel, msg) for tel, msg in mensagens if tel and msg]
    if not pares:
        return None

    async def _executar() -> None:
        for tel, msg in pares:
            try:
                await enviar_mensagem_automatica(tel, msg)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logging.getLogger(__name__).warning(
                    "WhatsApp background: erro ao enviar mensagem (%s)",
                    type(exc).__name__,
                )

    return await agendar_envio_background(_executar(), nome=nome, aguardar_ate=aguardar_ate)


async def aguardar_envios_background(timeout: float = 5.0) -> None:
    """Drena ou cancela envios de WhatsApp em andamento no encerramento da aplicação."""
    pendentes = [t for t in list(_TASKS_BACKGROUND) if not t.done()]
    if not pendentes:
        return
    done, still_pending = await asyncio.wait(pendentes, timeout=timeout)
    for task in still_pending:
        task.cancel()
    if still_pending:
        with suppress(Exception):
            await asyncio.gather(*still_pending, return_exceptions=True)


async def enviar_mensagem_detalhada(telefone: str, mensagem: str) -> ResultadoEnvioWhatsApp:
    """Classifica a resposta sem registrar destinatário, texto, corpo ou credenciais."""
    if not isinstance(telefone, str) or not telefone.strip():
        return ResultadoEnvioWhatsApp(EstadoEnvioWhatsApp.REJEITADO, "erro_inesperado")
    tel_limpo = _normalizar_telefone_envio(telefone)
    if not tel_limpo:
        return ResultadoEnvioWhatsApp(EstadoEnvioWhatsApp.REJEITADO, "erro_inesperado")
    if _usar_evolution_v2():
        payload = {"number": tel_limpo, "text": mensagem}
    else:
        payload = {"number": tel_limpo, "textMessage": {"text": mensagem},
                   "options": {"presence": "composing"}}
    headers = {"apikey": API_KEY, "Content-Type": "application/json"}
    resultado = None
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            try:
                response = await client.post(
                    f"{EVOLUTION_API_URL}/message/sendText/{INSTANCE_NAME}",
                    json=payload, headers=headers)
            except (httpx.ConnectTimeout, httpx.PoolTimeout, httpx.ConnectError) as error:
                codigo = ('connect_timeout' if isinstance(error, httpx.ConnectTimeout)
                          else 'pool_timeout' if isinstance(error, httpx.PoolTimeout) else 'conexao')
                resultado = ResultadoEnvioWhatsApp(EstadoEnvioWhatsApp.NAO_ENVIADO, codigo, retentativa_segura=True)
            except httpx.TransportError:
                resultado = ResultadoEnvioWhatsApp(EstadoEnvioWhatsApp.INCERTO, 'transporte_incerto')
            except Exception:
                resultado = ResultadoEnvioWhatsApp(EstadoEnvioWhatsApp.INCERTO, 'erro_inesperado')
            else:
                if response.status_code in (200, 201, 202):
                    resultado = ResultadoEnvioWhatsApp(EstadoEnvioWhatsApp.ACEITO, status_http=response.status_code)
                elif 400 <= response.status_code < 500:
                    resultado = ResultadoEnvioWhatsApp(EstadoEnvioWhatsApp.REJEITADO, 'resposta_http', response.status_code)
                else:
                    # Erro do servidor pode ocorrer depois de encaminhar a mensagem.
                    resultado = ResultadoEnvioWhatsApp(EstadoEnvioWhatsApp.INCERTO, 'resposta_http', response.status_code)
    except Exception:
        # Falha no contexto/encerramento não torna seguro repetir o POST.
        # Havendo resposta já classificada, conservar seu resultado conhecido.
        if resultado is None:
            resultado = ResultadoEnvioWhatsApp(EstadoEnvioWhatsApp.INCERTO, 'erro_inesperado')
    logging.getLogger(__name__).info(
        'WhatsApp: resultado=%s status_http=%s codigo=%s',
        resultado.estado.value, resultado.status_http, resultado.codigo_erro)
    return resultado


async def enviar_mensagem_automatica(telefone: str, mensagem: str) -> bool:
    """Mantém o contrato bool: True somente para HTTP 200, 201 ou 202."""
    return (await enviar_mensagem_detalhada(telefone, mensagem)).aceito


async def enviar_imagem_detalhada(
    telefone: str,
    imagem_bytes: bytes,
    legenda: str = "",
    *,
    nome_arquivo: str = "promocao.png",
    mimetype: str = "image/png",
) -> ResultadoEnvioWhatsApp:
    """Envia imagem via Evolution API v1.8.0 (/message/sendMedia) sem logar PII, mídia ou credenciais."""
    if not isinstance(telefone, str) or not telefone.strip():
        return ResultadoEnvioWhatsApp(EstadoEnvioWhatsApp.REJEITADO, "erro_inesperado")
    tel_limpo = _normalizar_telefone_envio(telefone)
    if not tel_limpo:
        return ResultadoEnvioWhatsApp(EstadoEnvioWhatsApp.REJEITADO, "erro_inesperado")
    media_msg = {
        "mediatype": "image",
        "mimetype": mimetype,
        "media": base64.b64encode(imagem_bytes).decode("ascii"),
    }
    if legenda:
        media_msg["caption"] = legenda
    if nome_arquivo:
        media_msg["fileName"] = nome_arquivo
    if _usar_evolution_v2():
        payload = {"number": tel_limpo, **media_msg}
    else:
        payload = {
            "number": tel_limpo,
            "options": {"delay": 1200, "presence": "composing"},
            "mediaMessage": media_msg,
        }
    headers = {"apikey": API_KEY, "Content-Type": "application/json"}
    resultado = None
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            try:
                response = await client.post(
                    f"{EVOLUTION_API_URL}/message/sendMedia/{INSTANCE_NAME}",
                    json=payload,
                    headers=headers,
                )
            except (httpx.ConnectTimeout, httpx.PoolTimeout, httpx.ConnectError) as error:
                codigo = (
                    "connect_timeout"
                    if isinstance(error, httpx.ConnectTimeout)
                    else "pool_timeout"
                    if isinstance(error, httpx.PoolTimeout)
                    else "conexao"
                )
                resultado = ResultadoEnvioWhatsApp(
                    EstadoEnvioWhatsApp.NAO_ENVIADO, codigo, retentativa_segura=True
                )
            except httpx.TransportError:
                resultado = ResultadoEnvioWhatsApp(EstadoEnvioWhatsApp.INCERTO, "transporte_incerto")
            except Exception:
                resultado = ResultadoEnvioWhatsApp(EstadoEnvioWhatsApp.INCERTO, "erro_inesperado")
            else:
                if response.status_code in (200, 201, 202):
                    resultado = ResultadoEnvioWhatsApp(
                        EstadoEnvioWhatsApp.ACEITO, status_http=response.status_code
                    )
                elif 400 <= response.status_code < 500:
                    resultado = ResultadoEnvioWhatsApp(
                        EstadoEnvioWhatsApp.REJEITADO, "resposta_http", response.status_code
                    )
                else:
                    resultado = ResultadoEnvioWhatsApp(
                        EstadoEnvioWhatsApp.INCERTO, "resposta_http", response.status_code
                    )
    except Exception:
        if resultado is None:
            resultado = ResultadoEnvioWhatsApp(EstadoEnvioWhatsApp.INCERTO, "erro_inesperado")
    logging.getLogger(__name__).info(
        "WhatsApp media: resultado=%s status_http=%s codigo=%s",
        resultado.estado.value,
        resultado.status_http,
        resultado.codigo_erro,
    )
    return resultado


async def verificar_instancia_conectada(*, timeout: float = 8.0) -> bool:
    """Confirma se a instância da Evolution API está com conexão aberta ('open'), sem logar segredos."""
    url = (EVOLUTION_API_URL or "").rstrip("/")
    instancia = (INSTANCE_NAME or "").strip()
    if not url or not instancia or not API_KEY:
        return False
    headers = {"apikey": API_KEY}
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.get(
                f"{url}/instance/connectionState/{instancia}",
                headers=headers,
            )
        if response.status_code != 200:
            logging.getLogger(__name__).warning(
                "WhatsApp status: falha ao consultar connectionState status_http=%s",
                response.status_code,
            )
            return False
        dados = response.json()
        estado = (
            (dados.get("instance") or {}).get("state")
            if isinstance(dados, dict)
            else None
        ) or (dados.get("state") if isinstance(dados, dict) else None)
        conectado = isinstance(estado, str) and estado.strip().lower() == "open"
        if not conectado:
            logging.getLogger(__name__).warning(
                "WhatsApp status: instancia fora do estado open (estado=%s)",
                estado if isinstance(estado, str) else "desconhecido",
            )
        return conectado
    except Exception as exc:
        logging.getLogger(__name__).warning(
            "WhatsApp status: erro ao consultar connectionState (%s)",
            type(exc).__name__,
        )
        return False


def gerar_link_whatsapp(telefone: str, mensagem: str) -> str:
    """Gera link manual."""
    tel_limpo = _normalizar_telefone_envio(telefone or "")
    msg_codificada = urllib.parse.quote(mensagem)
    return f"https://wa.me/{tel_limpo}?text={msg_codificada}"


def gerar_mensagem_aniversario(
    cliente: Cliente, texto_personalizado: str = None
) -> str:
    """Gera mensagem de aniversário."""
    partes = (getattr(cliente, "nome", None) or "").strip().split()
    primeiro_nome = partes[0] if partes else "Cliente"
    if texto_personalizado:
        return texto_personalizado.replace("{nome}", primeiro_nome)
    return (
        f"🎉 Feliz Aniversário, *{primeiro_nome}*! 🎉\n\n"
        f"A *Barbearia do Thales* te deseja um dia incrível!\n\n"
        f"Um grande abraço!\n💈"
    )


# --- FUNÇÃO QUE ESTAVA FALTANDO ---
async def enviar_parabens_aniversariantes(
    db, aniversariantes, texto_personalizado=None, *, envios_duraveis=None
):
    """Lista aniversariantes para o painel sem disparar WhatsApp repetido durante um GET.

    O disparo automático de aniversários é feito pelo robô periódico (reminder_service).
    Quando `envios_duraveis` está ativo, delega ao adaptador durável.
    """
    if envios_duraveis is not None:
        return await envios_duraveis.listar_aniversarios_painel(
            db, aniversariantes, texto_personalizado=texto_personalizado)
    resultados = []
    for cliente in aniversariantes:
        msg = gerar_mensagem_aniversario(cliente, texto_personalizado)
        link = gerar_link_whatsapp(cliente.telefone, msg)
        resultados.append(
            {
                "cliente": cliente,
                "status": "pendente_manual",
                "link": link,
                "mensagem": msg,
            }
        )

    return resultados


def gerar_mensagem_novo_agendamento(
    cliente_nome, servicos_nomes, data_str, hora_str, barbeiro_nome
):
    """Gera mensagem de novo agendamento."""
    lista_servicos = ", ".join(servicos_nomes)
    return (
        f"💈 *NOVO AGENDAMENTO REALIZADO!* 💈\n\n"
        f"👤 *Cliente:* {cliente_nome}\n"
        f"✂️ *Serviços:* {lista_servicos}\n"
        f"📅 *Data:* {data_str}\n"
        f"⏰ *Horário:* {hora_str}\n"
        f"💇‍️ *Barbeiro:* {barbeiro_nome}\n\n"
        f"_Aguardando confirmação._"
    )


def gerar_mensagem_alteracao_agendamento(
    cliente_nome, data_antiga, hora_antiga, data_nova, hora_nova, servicos_nomes
):
    """Gera mensagem de alteração de agendamento."""
    lista_servicos = ", ".join(servicos_nomes)
    return (
        f"⚠️ *ALTERAÇÃO DE AGENDAMENTO!* ⚠️\n\n"
        f"👤 *Cliente:* {cliente_nome}\n"
        f"✂️ *Serviços:* {lista_servicos}\n\n"
        f"❌ *ANTIGO:* {data_antiga} às {hora_antiga}\n"
        f"✅ *NOVO:* {data_nova} às {hora_nova}\n\n"
        f"_Por favor, confirme._"
    )


def gerar_mensagem_cancelamento(
    cliente_nome, data_str, hora_str, barbeiro_nome, servicos_nomes
):
    """Gera mensagem de cancelamento."""
    lista_servicos = ", ".join(servicos_nomes)
    return (
        f"❌ *CANCELAMENTO DE AGENDAMENTO* ❌\n\n"
        f"👤 *Cliente:* {cliente_nome}\n"
        f"✂️ *Serviços:* {lista_servicos}\n"
        f"📅 *Data:* {data_str}\n"
        f"⏰ *Horário:* {hora_str}\n"
        f"💇‍♂️ *Barbeiro:* {barbeiro_nome}\n\n"
        f"_O horário foi liberado._"
    )


def gerar_mensagem_confirmacao_cliente(
    cliente_nome, data_str, hora_str, barbeiro_nome, servicos_nomes
):
    """Gera a mensagem de confirmação enviada PARA O CLIENTE."""
    lista_servicos = ", ".join(servicos_nomes)

    mensagem = (
        f"✅ *AGENDAMENTO CONFIRMADO!* ✅\n\n"
        f"Olá, *{cliente_nome}*! Seu horário na Barbearia está garantido.\n\n"
        f"✂️ *Serviços:* {lista_servicos}\n"
        f"📅 *Data:* {data_str}\n"
        f"⏰ *Horário:* {hora_str}\n"
        f"💇‍♂️ *Barbeiro:* {barbeiro_nome}\n\n"
        f"Chegue com 5 minutos de antecedência. Qualquer imprevisto, nos avise!\n"
        f"Te esperamos! 💈✨"
    )
    return mensagem
