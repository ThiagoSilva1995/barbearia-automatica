"""Ciclos explícitos; nenhum loop é registrado no lifespan de produção."""
import asyncio
import logging
from sqlalchemy import select
from app.models.envio_whatsapp import EnvioWhatsApp
from app.services.origem_whatsapp_service import TIPOS_LEMBRETE


async def executar_ciclo_duravel(sessions, adaptador, enviar, *, limite_envios=25, agora=None):
    if type(limite_envios) is not int or not 1 <= limite_envios <= 200:
        raise ValueError('Limite de trabalho inválido.')
    async with sessions() as db:
        async with db.begin():
            await adaptador.preparar_aniversarios(db, agora=agora)
            await adaptador.preparar_lembretes(db, agora=agora)
    processados = 0
    for _ in range(limite_envios):
        identifier = await adaptador.processar(sessions, enviar, agora=agora)
        if identifier is not None:
            processados += 1
            continue
        # None pode significar candidato invalidado. Não deixar esse candidato
        # adiar todos os demais; continuar só se ainda houver trabalho elegível.
        async with sessions() as db:
            pendente = await db.scalar(select(EnvioWhatsApp.id).where(
                EnvioWhatsApp.estado == 'pendente', EnvioWhatsApp.disponivel_em <= adaptador.agora(agora),
                EnvioWhatsApp.tipo.in_((*TIPOS_LEMBRETE, 'aniversario'))).limit(1))
        if pendente is None:
            break
    return processados


async def loop_automacoes_duraveis(sessions, adaptador, enviar, parar, *, intervalo=60, limite_envios=25):
    if intervalo <= 0:
        raise ValueError('Intervalo de verificação inválido.')
    while not parar.is_set():
        try:
            await executar_ciclo_duravel(sessions, adaptador, enviar, limite_envios=limite_envios)
        except asyncio.CancelledError:
            raise
        except Exception:
            # Exceções SQL/HTTP podem conter destinatário, mensagem ou parâmetros.
            logging.getLogger(__name__).error('Falha no ciclo de automações; operação não confirmada.')
        try:
            await asyncio.wait_for(parar.wait(), timeout=intervalo)
        except asyncio.TimeoutError:
            pass
