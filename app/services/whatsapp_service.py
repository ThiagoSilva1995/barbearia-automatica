import urllib.parse
import logging
from app.services.resultado_whatsapp import EstadoEnvioWhatsApp, ResultadoEnvioWhatsApp
import httpx
from app.models.cliente import Cliente

# ==========================================================
# CONFIGURAÇÕES DA EVOLUTION API (LOCAL)
# ==========================================================


import os

API_KEY = os.getenv("EVOLUTION_API_KEY", "iOS8d66fEr6Ou2M8nhJZRz6SKAmOGQkF")
EVOLUTION_API_URL = os.getenv("EVOLUTION_API_URL", "http://evolution_api:8080")
INSTANCE_NAME = os.getenv("EVOLUTION_INSTANCE_NAME", os.getenv("INSTANCE_NAME", "Barbearia_Dev"))


async def enviar_mensagem_detalhada(telefone: str, mensagem: str) -> ResultadoEnvioWhatsApp:
    """Classifica a resposta sem registrar destinatário, texto, corpo ou credenciais."""
    tel_limpo = "".join(filter(str.isdigit, telefone))
    if not tel_limpo.startswith("55"):
        tel_limpo = "55" + tel_limpo.lstrip("0")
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


def gerar_link_whatsapp(telefone: str, mensagem: str) -> str:
    """Gera link manual."""
    tel_limpo = "".join(filter(str.isdigit, telefone))
    if not tel_limpo.startswith("55"):
        tel_limpo = "55" + tel_limpo.lstrip("0")
    msg_codificada = urllib.parse.quote(mensagem)
    return f"https://wa.me/{tel_limpo}?text={msg_codificada}"


def gerar_mensagem_aniversario(
    cliente: Cliente, texto_personalizado: str = None
) -> str:
    """Gera mensagem de aniversário."""
    primeiro_nome = cliente.nome.split()[0]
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
    """Envia parabéns; o adaptador opcional apenas registra na transação atual."""
    if envios_duraveis is not None:
        return await envios_duraveis.listar_aniversarios_painel(
            db, aniversariantes, texto_personalizado=texto_personalizado)
    resultados = []
    for cliente in aniversariantes:
        msg = gerar_mensagem_aniversario(cliente, texto_personalizado)

        # Tenta envio automático
        sucesso = await enviar_mensagem_automatica(cliente.telefone, msg)

        if sucesso:
            resultados.append(
                {"cliente": cliente, "status": "enviado_auto", "mensagem": msg}
            )
        else:
            # Fallback: gera link manual se falhar
            link = gerar_link_whatsapp(cliente.telefone, msg)
            resultados.append(
                {
                    "cliente": cliente,
                    "status": "falha_manual",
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
