# app/services/reminder_service.py
import asyncio
import httpx
from datetime import datetime, timedelta, time, date
import pytz
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.models import Agendamento, Cliente, Configuracao
from app.services.whatsapp_service import (
    enviar_mensagem_automatica,
    gerar_mensagem_aniversario,
    verificar_instancia_conectada,
)

tz_br = pytz.timezone("America/Sao_Paulo")


def _primeiro_nome_seguro(nome: str | None) -> str:
    partes = (nome or "").strip().split()
    return partes[0] if partes else "Cliente"

HORA_INICIO_ANIVERSARIO = time(8, 0)
HORA_FIM_ANIVERSARIO = time(23, 0)
HORA_RESET_DIARIO = time(8, 0)


async def _reset_aniversariantes_diario(db: AsyncSession, hoje: date):
    """Reseta o flag parabens_enviado APENAS para aniversariantes de hoje."""
    stmt_check = select(Cliente).where(
        Cliente.data_nascimento != None,
        Cliente.parabens_enviado == True,
    )
    result = await db.execute(stmt_check)
    clientes_com_flag = result.scalars().all()

    aniversariantes_hoje_com_flag = [
        c
        for c in clientes_com_flag
        if c.data_nascimento.day == hoje.day and c.data_nascimento.month == hoje.month
    ]

    if aniversariantes_hoje_com_flag:
        for c in aniversariantes_hoje_com_flag:
            c.parabens_enviado = False
        await db.commit()
        print(f"🔄 Reset diário: {len(aniversariantes_hoje_com_flag)} flags resetadas.")


async def verificar_e_enviar_aniversariantes(
    db: AsyncSession, *, envios_duraveis=None, verificar_conexao_fn=None
):
    """Verifica aniversariantes e envia APENAS UMA VEZ no dia."""
    agora = datetime.now(tz_br)
    if envios_duraveis is not None:
        return await envios_duraveis.preparar_aniversarios(db, agora=agora)
    hoje = agora.date()
    hora_atual = agora.time()

    if hora_atual < HORA_INICIO_ANIVERSARIO or hora_atual >= HORA_FIM_ANIVERSARIO:
        return

    if hora_atual.hour == HORA_RESET_DIARIO.hour and hora_atual.minute < 5:
        await _reset_aniversariantes_diario(db, hoje)
        return

    stmt = select(Cliente).where(Cliente.data_nascimento != None, Cliente.parabens_enviado == False)
    result = await db.execute(stmt)
    clientes = result.scalars().all()

    pendentes = []
    for c in clientes:
        if c.data_nascimento.day != hoje.day or c.data_nascimento.month != hoje.month:
            continue
        if (
            not c.telefone
            or len(str(c.telefone).replace(" ", "").replace("-", "")) < 10
        ):
            continue
        # Extrai dados primitivos antes de qualquer envio/rollback para nunca causar MissingGreenlet.
        pendentes.append((c.id, c.nome, c.telefone, gerar_mensagem_aniversario(c)))

    if not pendentes:
        return

    if verificar_conexao_fn is not None:
        try:
            conectado = await verificar_conexao_fn()
        except Exception:
            conectado = False
        if not conectado:
            print("⚠️ WhatsApp desconectado: adiando envio de aniversariantes para o próximo ciclo.")
            return

    print(f"🎂 Encontrados {len(pendentes)} aniversariantes.")

    for cliente_id, cliente_nome, cliente_telefone, msg in pendentes:
        try:
            sucesso = await enviar_mensagem_automatica(cliente_telefone, msg)

            if sucesso:
                print(f"✅ Parabéns enviado para {cliente_nome}")
                await db.execute(
                    update(Cliente)
                    .where(Cliente.id == cliente_id)
                    .values(parabens_enviado=True)
                )
                await db.commit()
            else:
                print(f"❌ Falha ao enviar para {cliente_nome}")
        except Exception as e:
            print(f"❌ Erro no processo de {cliente_nome}: {e}")
            try:
                await db.rollback()
            except Exception:
                pass


# app/services/reminder_service.py


def selecionar_conteudo_lembrete(agd, agora, *, tipo_fixo=None):
    """Compartilha texto e regras; tipo_fixo serve apenas para conferir um evento."""
    if not agd.cliente or not agd.cliente.telefone:
        return None

    dt_agendamento = tz_br.localize(datetime.combine(agd.data, agd.hora))
    diferenca = dt_agendamento - agora
    minutos_restantes = diferenca.total_seconds() / 60

    # Pula se já passou ou se é muito distante (> 25 horas / 1500 min)
    if tipo_fixo is None and (minutos_restantes < 0 or minutos_restantes > 1500):
        return None

    mensagem = ""
    tipo_lembrete = ""
    deve_enviar = False

    primeiro_nome = _primeiro_nome_seguro(agd.cliente.nome)

    if tipo_fixo == "24h" or (tipo_fixo is None and 1380 <= minutos_restantes <= 1500 and not agd.lembrete_24h_enviado):
        lista_servicos = ", ".join([s.nome for s in agd.servicos])
        mensagem = (
            f"📅 *LEMBRETE: Seu horário é amanhã!*\n\n"
            f"Olá, *{primeiro_nome}*! 👋\n\n"
            f"Passando para lembrar do seu horário na Barbearia:\n"
            f"✂️ *Serviços:* {lista_servicos}\n"
            f"📅 *Data:* {agd.data.strftime('%d/%m')}\n"
            f"⏰ *Horário:* {agd.hora.strftime('%H:%M')}\n"
            f"💇‍♂️ *Barbeiro:* {agd.barbeiro.nome if agd.barbeiro else 'Equipe'}\n\n"
            f"Te esperamos! 💈✨"
        )
        tipo_lembrete = "24h"
        deve_enviar = True

    elif tipo_fixo == "1h" or (tipo_fixo is None and 50 <= minutos_restantes <= 70 and not agd.lembrete_1h_enviado):
        lista_servicos = ", ".join([s.nome for s in agd.servicos])
        mensagem = (
            f"⏰ *LEMBRETE: Seu horário é em ~1 hora!*\n\n"
            f"Olá, *{primeiro_nome}*! 👋\n\n"
            f"✂️ *Serviços:* {lista_servicos}\n"
            f"📅 *Data:* {agd.data.strftime('%d/%m')}\n"
            f"⏰ *Horário:* {agd.hora.strftime('%H:%M')}\n"
            f"💇‍♂️ *Barbeiro:* {agd.barbeiro.nome if agd.barbeiro else 'Equipe'}\n\n"
            f"Te esperamos! 💈✨"
        )
        tipo_lembrete = "1h"
        deve_enviar = True

    elif tipo_fixo == "30min" or (tipo_fixo is None and 20 <= minutos_restantes <= 40 and not agd.lembrete_30min_enviado):
        mensagem = (
            f"🚨 *FALTA POUCO!*\n\n"
            f"Olá, *{primeiro_nome}*!\n\n"
            f"Seu horário na Barbearia é daqui a *~30 minutos*:\n"
            f"⏰ {agd.hora.strftime('%H:%M')}\n"
            f"📍 {agd.barbeiro.nome if agd.barbeiro else 'Equipe'}\n\n"
            f"Já estamos te esperando! 💈✂️"
        )
        tipo_lembrete = "30min"
        deve_enviar = True

    return (tipo_lembrete, mensagem, minutos_restantes) if deve_enviar and mensagem else None


async def _carregar_mapa_grupos_seguro(db: AsyncSession, agendamento_ids: list[int]) -> dict:
    """Lê metadados de grupos em família sem falhar caso as tabelas aditivas não existam."""
    if not agendamento_ids:
        return {}
    from sqlalchemy.exc import OperationalError, ProgrammingError
    from app.services.familia_agendamento_service import obter_mapa_grupo_por_agendamentos

    try:
        async with db.begin_nested():
            return await obter_mapa_grupo_por_agendamentos(db, agendamento_ids)
    except (OperationalError, ProgrammingError):
        return {}


def _flag_lembrete_enviado(agd: Agendamento, tipo_lembrete: str) -> bool:
    if tipo_lembrete == "24h":
        return bool(agd.lembrete_24h_enviado)
    if tipo_lembrete == "1h":
        return bool(agd.lembrete_1h_enviado)
    if tipo_lembrete == "30min":
        return bool(agd.lembrete_30min_enviado)
    return False


def _marcar_flag_lembrete(agd: Agendamento, tipo_lembrete: str) -> None:
    if tipo_lembrete == "24h":
        agd.lembrete_24h_enviado = True
    elif tipo_lembrete == "1h":
        agd.lembrete_1h_enviado = True
    elif tipo_lembrete == "30min":
        agd.lembrete_30min_enviado = True


def _coluna_flag_lembrete(tipo_lembrete: str) -> str | None:
    if tipo_lembrete == "24h":
        return "lembrete_24h_enviado"
    if tipo_lembrete == "1h":
        return "lembrete_1h_enviado"
    if tipo_lembrete == "30min":
        return "lembrete_30min_enviado"
    return None


async def verificar_e_enviar_lembretes_agendamento(
    db: AsyncSession,
    *,
    envios_duraveis=None,
    usar_grupos_familia: bool = False,
    verificar_conexao_fn=None,
):
    """
    Envia lembretes automáticos: 24h, 1h e 30min antes do agendamento.
    CORREÇÃO: Usa flags no banco para garantir envio único e extrai dados primitivos
    antes dos envios para evitar MissingGreenlet caso algum item falhe ou dê rollback.
    Quando `usar_grupos_familia=True`, consolida 2+ agendamentos do mesmo grupo
    na mesma data em 1 única mensagem no WhatsApp assim que o 1º entra na janela.
    """
    agora = datetime.now(tz_br)
    if envios_duraveis is not None:
        return await envios_duraveis.preparar_lembretes(db, agora=agora)
    hoje = agora.date()
    amanha = hoje + timedelta(days=1)

    # Busca agendamentos de hoje e amanhã
    stmt = (
        select(Agendamento)
        .options(
            selectinload(Agendamento.cliente),
            selectinload(Agendamento.barbeiro),
            selectinload(Agendamento.servicos),
        )
        .where(
            Agendamento.data.between(hoje, amanha),
            Agendamento.pago == False,
        )
    )
    result = await db.execute(stmt)
    agendamentos = result.scalars().all()

    elegiveis = []
    for agd in agendamentos:
        conteudo = selecionar_conteudo_lembrete(agd, agora)
        if conteudo is None:
            continue
        tipo_lembrete, mensagem, minutos_restantes = conteudo
        elegiveis.append((agd, tipo_lembrete, mensagem, minutos_restantes))

    if not elegiveis:
        return

    grupos_mapa = {}
    if usar_grupos_familia:
        grupos_mapa = await _carregar_mapa_grupos_seguro(
            db, [agd.id for agd in agendamentos]
        )

    lotes_grupo = {}
    individuais = []
    if grupos_mapa:
        por_grupo_data = {}
        for agd in agendamentos:
            info = grupos_mapa.get(agd.id)
            if info is not None:
                por_grupo_data.setdefault((info["grupo_id"], agd.data), []).append((agd, info))

        chaves_vistas = set()
        for item in elegiveis:
            agd, tipo_lembrete, _, _ = item
            info = grupos_mapa.get(agd.id)
            if info is None:
                individuais.append(item)
                continue

            chave = (info["grupo_id"], agd.data, tipo_lembrete)
            if chave in chaves_vistas:
                continue
            chaves_vistas.add(chave)

            colegas = [
                (colega, info_colega)
                for colega, info_colega in por_grupo_data.get((info["grupo_id"], agd.data), ())
                if not colega.pago
                and not _flag_lembrete_enviado(colega, tipo_lembrete)
                and colega.cliente is not None
                and bool(colega.cliente.telefone)
                and tz_br.localize(datetime.combine(colega.data, colega.hora)) > agora
            ]
            colegas.sort(key=lambda par: (par[0].hora, par[1]["ordem"], par[0].id))

            if len(colegas) >= 2:
                lotes_grupo[chave] = colegas
            else:
                individuais.append(item)
    else:
        individuais = elegiveis

    # Extrai TODOS os payloads primitivos antes de qualquer chamada externa / commit / rollback.
    envios_grupo_plan = []
    if lotes_grupo:
        from app.services.familia_agendamento_service import formatar_lembrete_grupo_cliente

        for (_, _, tipo_lembrete), entradas in lotes_grupo.items():
            agds_lote = [par[0] for par in entradas]
            titular = agds_lote[0].cliente
            itens_msg = [
                {
                    "nome_atendido": info["nome_atendido"],
                    "data": agd.data,
                    "hora": agd.hora,
                    "barbeiro_nome": agd.barbeiro.nome if agd.barbeiro else "Equipe",
                    "servicos_nomes": [s.nome for s in agd.servicos],
                }
                for agd, info in entradas
            ]
            mensagem_consolidada = formatar_lembrete_grupo_cliente(
                titular.nome, tipo_lembrete, itens_msg
            )
            envios_grupo_plan.append(
                (
                    [agd.id for agd in agds_lote],
                    tipo_lembrete,
                    titular.nome,
                    titular.telefone,
                    mensagem_consolidada,
                )
            )

    envios_individuais_plan = [
        (
            agd.id,
            tipo_lembrete,
            agd.cliente.nome,
            agd.cliente.telefone,
            mensagem,
            minutos_restantes,
        )
        for agd, tipo_lembrete, mensagem, minutos_restantes in individuais
    ]

    if not envios_grupo_plan and not envios_individuais_plan:
        return

    if verificar_conexao_fn is not None:
        try:
            conectado = await verificar_conexao_fn()
        except Exception:
            conectado = False
        if not conectado:
            print("⚠️ WhatsApp desconectado: adiando envio de lembretes para o próximo ciclo.")
            return

    for ids_lote, tipo_lembrete, titular_nome, titular_telefone, mensagem_consolidada in envios_grupo_plan:
        try:
            sucesso = await enviar_mensagem_automatica(
                titular_telefone, mensagem_consolidada
            )
            if sucesso:
                coluna = _coluna_flag_lembrete(tipo_lembrete)
                if coluna:
                    await db.execute(
                        update(Agendamento)
                        .where(Agendamento.id.in_(ids_lote))
                        .values(**{coluna: True})
                    )
                    await db.commit()
            else:
                print(f"❌ Falha ao enviar lembrete consolidado para {titular_nome}")
        except Exception as e:
            print(f"❌ Erro ao enviar lembrete consolidado: {e}")
            try:
                await db.rollback()
            except Exception:
                pass

    for agd_id, tipo_lembrete, cliente_nome, cliente_telefone, mensagem, minutos_restantes in envios_individuais_plan:
        try:
            sucesso = await enviar_mensagem_automatica(cliente_telefone, mensagem)

            if sucesso:
                print(
                    f"✅ Lembrete ({tipo_lembrete}) enviado para {cliente_nome} ({minutos_restantes:.0f}min restantes)"
                )
                coluna = _coluna_flag_lembrete(tipo_lembrete)
                if coluna:
                    await db.execute(
                        update(Agendamento)
                        .where(Agendamento.id == agd_id)
                        .values(**{coluna: True})
                    )
                    await db.commit()
            else:
                print(f"❌ Falha ao enviar lembrete para {cliente_nome}")
        except Exception as e:
            print(f"❌ Erro ao enviar lembrete: {e}")
            try:
                await db.rollback()
            except Exception:
                pass


_USAR_GRUPOS_FAMILIA_LOOP = False


def definir_usar_grupos_familia(ativo: bool) -> None:
    """Ativa ou desativa consolidação de lembretes por grupo familiar no loop."""
    global _USAR_GRUPOS_FAMILIA_LOOP
    _USAR_GRUPOS_FAMILIA_LOOP = bool(ativo)


async def loop_de_verificacao(
    db_session_maker, *, usar_grupos_familia=None, verificar_conexao_fn=None
):
    """Loop infinito que roda a cada 1 minuto com encerramento limpo em cancelamento."""
    print("🤖 Robô de Lembretes e Aniversários Iniciado...")
    checar_conexao = (
        verificar_instancia_conectada
        if verificar_conexao_fn is None
        else (None if verificar_conexao_fn is False else verificar_conexao_fn)
    )
    while True:
        try:
            # Cria uma nova sessão a cada execução para evitar conexões mortas do pool
            async with db_session_maker() as db:
                try:
                    await verificar_e_enviar_aniversariantes(
                        db, verificar_conexao_fn=checar_conexao
                    )
                    agrupar = _USAR_GRUPOS_FAMILIA_LOOP if usar_grupos_familia is None else bool(usar_grupos_familia)
                    await verificar_e_enviar_lembretes_agendamento(
                        db,
                        usar_grupos_familia=agrupar,
                        verificar_conexao_fn=checar_conexao,
                    )
                except asyncio.CancelledError:
                    raise
                except Exception as e:
                    print(f"❌ Erro ao executar tarefas de fundo: {e}")
                    # Não faz rollback se a conexão já foi perdida
                    try:
                        await db.rollback()
                    except Exception:
                        pass
        except asyncio.CancelledError:
            raise
        except Exception as e:
            # Captura erros de criação de sessão (ex: pool esgotado)
            print(f"❌ Erro crítico ao criar sessão no loop de fundo: {e}")

        # Espera 60 segundos
        await asyncio.sleep(60)
