"""Serviço de Alerta Diário simples de promoções no WhatsApp (disparo matinal às 08:00)."""
from __future__ import annotations

import asyncio
from datetime import date, datetime, time, timezone
from decimal import Decimal
import logging
import re
from typing import Any, Awaitable, Callable, Sequence

import pytz
from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError

from app.models import Barbeiro, Cliente, Configuracao, Produto, Servico
from app.models.alerta_diario_promocao import PromocaoAlertaConfig, PromocaoAlertaDiario
from app.models.promocao import Promocao
from app.services.promocao_admin_service import vinculos_promocoes
from app.services.resultado_whatsapp import EstadoEnvioWhatsApp, ResultadoEnvioWhatsApp
from app.utils.phone_utils import format_phone_for_storage

logger = logging.getLogger(__name__)

TZ_SAO_PAULO = pytz.timezone("America/Sao_Paulo")
HORA_INICIO_PADRAO = time(8, 0)
HORA_REPESCAGEM_PADRAO = time(10, 0)
HORA_FIM_PADRAO = time(12, 0)


def _agora_sp(relogio: Callable[[], datetime] | None = None) -> datetime:
    agora = relogio() if relogio is not None else datetime.now(TZ_SAO_PAULO)
    if agora.tzinfo is None or agora.utcoffset() is None:
        return TZ_SAO_PAULO.localize(agora)
    return agora.astimezone(TZ_SAO_PAULO)


def normalizar_telefone_br(telefone: str | None) -> str | None:
    """Normaliza telefone brasileiro para 55 + DDD + número (12 ou 13 dígitos) ou retorna None."""
    if not isinstance(telefone, str):
        return None
    digits = re.sub(r"\D", "", telefone).lstrip("0")
    if not digits:
        return None

    if len(digits) in (10, 11):
        # Trata DDD 55 (RS) sem DDI: format_phone_for_storage omitiria 55 se já começasse com 55.
        canonico = ("55" + digits) if digits.startswith("55") else format_phone_for_storage(digits)
    elif len(digits) in (12, 13) and digits.startswith("55"):
        canonico = format_phone_for_storage(digits)
    else:
        return None

    if len(canonico) not in (12, 13) or not canonico.startswith("55"):
        return None
    ddd = canonico[2:4]
    if ddd[0] == "0" or ddd[1] == "0":
        return None
    numero = canonico[4:]
    if len(set(numero)) <= 1:
        return None
    return canonico


def promocao_valida_no_dia(
    promocao: Any,
    data_local: date,
    *,
    dias_semana: Sequence[int] | None = None,
) -> bool:
    """Retorna True se a promoção estiver ativa e válida na data local informada."""
    if not isinstance(data_local, date) or isinstance(data_local, datetime):
        raise ValueError("Informe uma data local válida.")
    if getattr(promocao, "ativa", False) is not True:
        return False
    if getattr(promocao, "requer_revisao", False):
        return False

    data_inicio = getattr(promocao, "data_inicio", None)
    data_fim = getattr(promocao, "data_fim", None)
    if data_inicio is not None and data_local < data_inicio:
        return False
    if data_fim is not None and data_local > data_fim:
        return False

    dias = (
        tuple(dias_semana)
        if dias_semana is not None
        else tuple(getattr(promocao, "dias_semana", None) or ())
    )
    if dias and data_local.weekday() not in dias:
        return False
    return True


def _fmt_reais(valor: Decimal | int | str) -> str:
    return f"{Decimal(valor):.2f}".replace(".", ",")


def _fmt_percentual(valor: Decimal | int | str) -> str:
    dec = Decimal(valor)
    if dec == dec.to_integral_value():
        return str(int(dec))
    return f"{dec:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def _fmt_beneficio(tipo_desconto: str, valor_beneficio: Decimal | int | str) -> str:
    if tipo_desconto == "PRECO_FIXO":
        return f"R$ {_fmt_reais(valor_beneficio)}"
    if tipo_desconto == "PERCENTUAL":
        return f"{_fmt_percentual(valor_beneficio)}% OFF"
    if tipo_desconto == "VALOR_DESCONTO":
        return f"R$ {_fmt_reais(valor_beneficio)} de desconto"
    return str(valor_beneficio)


def _fmt_faixa_horario(hora_inicio: time | None, hora_fim: time | None) -> str | None:
    if hora_inicio is not None and hora_fim is not None:
        return f"das {hora_inicio.strftime('%H:%M')} às {hora_fim.strftime('%H:%M')}"
    if hora_inicio is not None:
        return f"a partir das {hora_inicio.strftime('%H:%M')}"
    if hora_fim is not None:
        return f"até às {hora_fim.strftime('%H:%M')}"
    return None


def _fmt_alvo_texto(tipo_alvo: str, escopo_produtos: str | None, itens: Sequence[str]) -> str:
    if tipo_alvo == "SERVICO":
        return f"Serviço: {', '.join(itens)}" if itens else "Serviço em promoção"
    if tipo_alvo == "COMBO":
        return f"Combo: {' + '.join(itens)}" if itens else "Combo de serviços"
    if tipo_alvo == "PRODUTO":
        if escopo_produtos == "TODOS":
            return "Todos os produtos"
        if itens:
            return f"Produtos: {', '.join(itens)}"
        return "Produtos selecionados"
    return str(tipo_alvo)


def _extrair_entrada_formatacao(entrada: Any) -> tuple[Any, list[str], list[str]]:
    if isinstance(entrada, dict) and "promocao" in entrada:
        return (
            entrada["promocao"],
            list(entrada.get("itens") or entrada.get("nomes_itens") or ()),
            list(entrada.get("barbeiros") or entrada.get("nomes_barbeiros") or ()),
        )
    if isinstance(entrada, tuple) and len(entrada) >= 2:
        barbeiros = list(entrada[2]) if len(entrada) >= 3 and entrada[2] else []
        return entrada[0], list(entrada[1] or ()), barbeiros
    return entrada, list(getattr(entrada, "itens", ()) or ()), list(getattr(entrada, "barbeiros", ()) or ())


def _campo(obj: Any, nome: str, padrao: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(nome, padrao)
    return getattr(obj, nome, padrao)


def formatar_mensagem_dia(
    nome_barbearia: str,
    data_local: date,
    promocoes_com_itens: Sequence[Any],
    *,
    novidade: bool = False,
) -> str:
    """Formata 1 mensagem única agrupando todas as promoções válidas do dia."""
    if not promocoes_com_itens:
        raise ValueError("Informe ao menos uma promoção para formatar a mensagem do dia.")

    nome = (nome_barbearia or "").strip() or "Barbearia"
    data_fmt = data_local.strftime("%d/%m/%Y")
    if novidade:
        cabecalho = (
            f"Novidade de hoje ({data_fmt}) na {nome}:"
            if len(promocoes_com_itens) == 1
            else f"Novidades de hoje ({data_fmt}) na {nome}:"
        )
    else:
        cabecalho = (
            f"Bom dia! Confira a promoção de hoje ({data_fmt}) na {nome}:"
            if len(promocoes_com_itens) == 1
            else f"Bom dia! Confira as promoções de hoje ({data_fmt}) na {nome}:"
        )

    blocos: list[str] = [cabecalho]
    for entrada in promocoes_com_itens:
        promo, itens, barbeiros = _extrair_entrada_formatacao(entrada)
        titulo = str(_campo(promo, "titulo", "")).strip()
        tipo_alvo = _campo(promo, "tipo_alvo", "")
        tipo_desconto = _campo(promo, "tipo_desconto", "")
        valor_beneficio = _campo(promo, "valor_beneficio", Decimal("0.00"))
        escopo_produtos = _campo(promo, "escopo_produtos", None)
        escopo_barbeiros = _campo(promo, "escopo_barbeiros", "TODOS")
        hora_inicio = _campo(promo, "hora_inicio", None)
        hora_fim = _campo(promo, "hora_fim", None)
        descricao = _campo(promo, "descricao", None)

        beneficio_txt = _fmt_beneficio(tipo_desconto, valor_beneficio)
        linhas = [f"• *{titulo}* — {beneficio_txt}"]

        alvo_txt = _fmt_alvo_texto(tipo_alvo, escopo_produtos, itens)
        linhas.append(f"  {alvo_txt}")

        faixa = _fmt_faixa_horario(hora_inicio, hora_fim)
        if faixa:
            linhas.append(f"  Horário: {faixa}")

        if escopo_barbeiros == "SELECIONADOS" and barbeiros:
            linhas.append(f"  Profissionais: {', '.join(barbeiros)}")

        if isinstance(descricao, str) and descricao.strip():
            desc_limpa = re.sub(r"\s+", " ", descricao.strip())
            if len(desc_limpa) > 160:
                desc_limpa = desc_limpa[:157].rstrip() + "..."
            linhas.append(f"  {desc_limpa}")

        blocos.append("\n".join(linhas))

    blocos.append("Aproveite e agende já o seu horário!")
    return "\n\n".join(blocos)


async def listar_telefones_unicos_clientes(db) -> tuple[list[str], int, int]:
    """Lê todos os clientes, normaliza telefones válidos e deduplica em ordem determinística.

    Retorna `(telefones_unicos, qtd_invalidos, qtd_duplicados)`.
    """
    rows = (await db.scalars(select(Cliente.telefone).order_by(Cliente.id.asc()))).all()
    telefones_unicos: list[str] = []
    vistos: set[str] = set()
    invalidos = 0
    duplicados = 0
    for tel in rows:
        canonico = normalizar_telefone_br(tel)
        if canonico is None:
            invalidos += 1
            continue
        if canonico in vistos:
            duplicados += 1
            continue
        vistos.add(canonico)
        telefones_unicos.append(canonico)
    return telefones_unicos, invalidos, duplicados


async def obter_mapa_notificar_whatsapp(db, promocao_ids: Sequence[int]) -> dict[int, bool]:
    """Retorna `{promocao_id: bool}` assumindo `True` quando não houver registro específico."""
    ids_unicos = list(dict.fromkeys(promocao_ids))
    mapa = {pid: True for pid in ids_unicos}
    if not ids_unicos:
        return mapa
    rows = (
        await db.execute(
            select(PromocaoAlertaConfig.promocao_id, PromocaoAlertaConfig.notificar_whatsapp).where(
                PromocaoAlertaConfig.promocao_id.in_(ids_unicos)
            )
        )
    ).all()
    for pid, notificar in rows:
        mapa[pid] = bool(notificar)
    return mapa


async def salvar_config_notificar_whatsapp(
    db,
    promocao_id: int,
    notificar_whatsapp: bool,
) -> PromocaoAlertaConfig:
    """Cria ou atualiza a preferência `notificar_whatsapp` sem efetuar commit próprio."""
    if type(notificar_whatsapp) is not bool:
        raise ValueError("Opção de aviso no WhatsApp inválida.")
    agora = datetime.now(timezone.utc)
    cfg = await db.get(PromocaoAlertaConfig, promocao_id)
    if cfg is None:
        cfg = PromocaoAlertaConfig(
            promocao_id=promocao_id,
            notificar_whatsapp=notificar_whatsapp,
            atualizado_em=agora,
        )
        db.add(cfg)
    else:
        cfg.notificar_whatsapp = notificar_whatsapp
        cfg.atualizado_em = agora
    await db.flush()
    return cfg


async def buscar_promocoes_validas_hoje(db, data_local: date) -> list[dict[str, Any]]:
    """Retorna promoções ativas válidas na data local com `notificar_whatsapp == True` (default True)."""
    stmt = (
        select(Promocao)
        .outerjoin(PromocaoAlertaConfig, PromocaoAlertaConfig.promocao_id == Promocao.id)
        .where(
            Promocao.ativa == True,  # noqa: E712
            Promocao.requer_revisao == False,  # noqa: E712
            or_(
                PromocaoAlertaConfig.notificar_whatsapp == True,  # noqa: E712
                PromocaoAlertaConfig.promocao_id.is_(None),
            ),
        )
        .order_by(Promocao.id.asc())
    )
    candidatas = (await db.scalars(stmt)).all()
    if not candidatas:
        return []

    links_mapa = await vinculos_promocoes(db, [p.id for p in candidatas])
    validas: list[tuple[Promocao, dict[str, list[int]]]] = []
    servico_ids: set[int] = set()
    produto_ids: set[int] = set()
    barbeiro_ids: set[int] = set()

    for promo in candidatas:
        links = links_mapa.get(promo.id, {})
        if not promocao_valida_no_dia(promo, data_local, dias_semana=links.get("dias_semana", ())):
            continue
        validas.append((promo, links))
        servico_ids.update(links.get("servico_ids", ()))
        produto_ids.update(links.get("produto_ids", ()))
        barbeiro_ids.update(links.get("barbeiro_ids", ()))

    if not validas:
        return []

    nomes_servicos = (
        dict((await db.execute(select(Servico.id, Servico.nome).where(Servico.id.in_(servico_ids)))).all())
        if servico_ids
        else {}
    )
    nomes_produtos = (
        dict((await db.execute(select(Produto.id, Produto.nome).where(Produto.id.in_(produto_ids)))).all())
        if produto_ids
        else {}
    )
    nomes_barbeiros = (
        dict((await db.execute(select(Barbeiro.id, Barbeiro.nome).where(Barbeiro.id.in_(barbeiro_ids)))).all())
        if barbeiro_ids
        else {}
    )

    resultado: list[dict[str, Any]] = []
    for promo, links in validas:
        if promo.tipo_alvo in ("SERVICO", "COMBO"):
            itens = sorted(nomes_servicos[i] for i in links.get("servico_ids", ()) if i in nomes_servicos)
        elif promo.tipo_alvo == "PRODUTO" and promo.escopo_produtos == "SELECIONADOS":
            itens = sorted(nomes_produtos[i] for i in links.get("produto_ids", ()) if i in nomes_produtos)
        else:
            itens = []
        barbeiros = (
            sorted(nomes_barbeiros[i] for i in links.get("barbeiro_ids", ()) if i in nomes_barbeiros)
            if promo.escopo_barbeiros == "SELECIONADOS"
            else []
        )
        resultado.append({"promocao": promo, "itens": itens, "barbeiros": barbeiros})
    return resultado


async def _obter_dados_barbearia(db) -> tuple[str, str | None]:
    row = (await db.execute(select(Configuracao.nome_fantasia, Configuracao.endereco).limit(1))).first()
    if row is None:
        return "Barbearia", None
    nome = (row[0] or "").strip() or "Barbearia"
    endereco = (row[1] or "").strip() or None
    return nome, endereco


async def _obter_nome_barbearia(db) -> str:
    nome, _ = await _obter_dados_barbearia(db)
    return nome


async def _aguardar_espacamento(
    segundos: float, stop_event: asyncio.Event | None
) -> bool:
    """Aguarda `segundos` respeitando `stop_event`. Retorna True se deve interromper."""
    if stop_event is not None and stop_event.is_set():
        return True
    if segundos <= 0:
        return False
    if stop_event is None:
        await asyncio.sleep(segundos)
        return False
    try:
        await asyncio.wait_for(stop_event.wait(), timeout=segundos)
        return True
    except asyncio.TimeoutError:
        return False


async def _atualizar_estado_envio_com_retry(
    session_factory, model_cls, registro_id: int, estado_final: str
) -> bool:
    """Atualiza estado final com 1 retry leve para não abortar o lote em falha transitória."""
    for tentativa in range(2):
        try:
            async with session_factory() as db:
                await db.execute(
                    update(model_cls)
                    .where(model_cls.id == registro_id)
                    .values(estado=estado_final, atualizado_em=datetime.now(timezone.utc))
                )
                await db.commit()
            return True
        except Exception as exc:
            logger.warning(
                "Alerta promoções: erro ao gravar estado final (tentativa %s/2, %s)",
                tentativa + 1,
                type(exc).__name__,
            )
            if tentativa == 0:
                await asyncio.sleep(0.2)
    return False


async def gerar_banner_hoje_png(
    db,
    *,
    relogio: Callable[[], datetime] | None = None,
) -> tuple[bytes, str] | None:
    """Gera (png_bytes, legenda_curta) das promoções válidas hoje, somente leitura e sem PII."""
    from app.services.banner_promocoes_service import (
        formatar_legenda_banner_dia,
        gerar_banner_promocoes_png_async,
    )

    hoje = _agora_sp(relogio).date()
    nome_barbearia, endereco = await _obter_dados_barbearia(db)
    promocoes_hoje = await buscar_promocoes_validas_hoje(db, hoje)
    if not promocoes_hoje:
        return None
    png_bytes = await gerar_banner_promocoes_png_async(
        nome_barbearia,
        hoje,
        promocoes_hoje,
        endereco=endereco,
    )
    legenda = formatar_legenda_banner_dia(nome_barbearia, hoje, len(promocoes_hoje))
    return png_bytes, legenda


async def obter_resumo_alerta_hoje(
    db,
    *,
    relogio: Callable[[], datetime] | None = None,
    incluir_repescagem_10h: bool = False,
) -> dict[str, Any]:
    """Monta resumo somente leitura do alerta matinal de hoje, sem nenhum dado individual de cliente."""
    from app.services.banner_promocoes_service import formatar_legenda_banner_dia

    hoje = _agora_sp(relogio).date()
    nome_barbearia = await _obter_nome_barbearia(db)
    promocoes_hoje = await buscar_promocoes_validas_hoje(db, hoje)
    telefones_unicos, _, _ = await listar_telefones_unicos_clientes(db)
    qtd_enviados_hoje = await db.scalar(
        select(func.count())
        .select_from(PromocaoAlertaDiario)
        .where(
            PromocaoAlertaDiario.data_envio == hoje,
            PromocaoAlertaDiario.estado == "aceito_api",
        )
    )
    tem_promocoes = bool(promocoes_hoje)
    mensagem_preview = (
        formatar_mensagem_dia(nome_barbearia, hoje, promocoes_hoje) if tem_promocoes else None
    )
    legenda_banner_preview = (
        formatar_legenda_banner_dia(nome_barbearia, hoje, len(promocoes_hoje))
        if tem_promocoes
        else None
    )
    resumo = {
        "data_hoje": hoje.strftime("%d/%m/%Y"),
        "horario_disparo": HORA_INICIO_PADRAO.strftime("%H:%M"),
        "qtd_promocoes_hoje": len(promocoes_hoje),
        "qtd_destinatarios_validos": len(telefones_unicos),
        "qtd_enviados_hoje": int(qtd_enviados_hoje or 0),
        "mensagem_preview": mensagem_preview,
        "legenda_banner_preview": legenda_banner_preview,
        "tem_banner_hoje": tem_promocoes,
        "repescagem_10h_ativa": bool(incluir_repescagem_10h),
    }
    if incluir_repescagem_10h:
        resumo["horario_repescagem"] = HORA_REPESCAGEM_PADRAO.strftime("%H:%M")
    return resumo


def _classificar_resultado_envio(resultado: Any) -> str:
    if isinstance(resultado, ResultadoEnvioWhatsApp):
        if resultado.estado is EstadoEnvioWhatsApp.ACEITO:
            return "aceito_api"
        if resultado.estado is EstadoEnvioWhatsApp.INCERTO:
            return "incerto"
        return "falha"
    if resultado is True:
        return "aceito_api"
    if resultado is False:
        return "falha"
    return "incerto"


async def _reservar_envio_diario(
    db,
    *,
    hoje: date,
    telefone: str,
    qtd_promocoes: int,
) -> int | None:
    """Reserva atomicamente `(hoje, telefone)` retornando `id` se inserido, ou `None` se já existir."""
    agora_utc = datetime.now(timezone.utc)
    valores = {
        "data_envio": hoje,
        "telefone_canonico": telefone,
        "estado": "enviando",
        "qtd_promocoes": qtd_promocoes,
        "criado_em": agora_utc,
        "atualizado_em": agora_utc,
    }
    dialect_name = db.get_bind().dialect.name
    if dialect_name == "postgresql":
        from sqlalchemy.dialects.postgresql import insert as pg_insert

        stmt = (
            pg_insert(PromocaoAlertaDiario)
            .values(**valores)
            .on_conflict_do_nothing(index_elements=["data_envio", "telefone_canonico"])
            .returning(PromocaoAlertaDiario.id)
        )
        return await db.scalar(stmt)
    if dialect_name == "sqlite":
        from sqlalchemy.dialects.sqlite import insert as sqlite_insert

        stmt = (
            sqlite_insert(PromocaoAlertaDiario)
            .values(**valores)
            .on_conflict_do_nothing(index_elements=["data_envio", "telefone_canonico"])
            .returning(PromocaoAlertaDiario.id)
        )
        return await db.scalar(stmt)

    registro = PromocaoAlertaDiario(**valores)
    db.add(registro)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        return None
    return registro.id


def _como_utc(instante: datetime | None) -> datetime | None:
    if instante is None:
        return None
    if instante.tzinfo is None or instante.utcoffset() is None:
        return instante.replace(tzinfo=timezone.utc)
    return instante.astimezone(timezone.utc)


async def _registrar_promocoes_enviadas_dia(
    db,
    *,
    hoje: date,
    promocao_ids: Sequence[int],
    rodada: int,
) -> None:
    """Registra promoções já comunicadas hoje (rodada 1 ou 2) com idempotência atômica."""
    ids_unicos = list(dict.fromkeys(int(pid) for pid in promocao_ids))
    if not ids_unicos:
        return

    from app.models.alerta_repescagem_promocao import PromocaoAlertaEnviadaDia

    agora_utc = datetime.now(timezone.utc)
    linhas = [
        {
            "data_envio": hoje,
            "promocao_id": pid,
            "rodada": rodada,
            "criado_em": agora_utc,
        }
        for pid in ids_unicos
    ]
    dialect_name = db.get_bind().dialect.name
    if dialect_name == "postgresql":
        from sqlalchemy.dialects.postgresql import insert as pg_insert

        stmt = (
            pg_insert(PromocaoAlertaEnviadaDia)
            .values(linhas)
            .on_conflict_do_nothing(index_elements=["data_envio", "promocao_id"])
        )
        await db.execute(stmt)
        return
    if dialect_name == "sqlite":
        from sqlalchemy.dialects.sqlite import insert as sqlite_insert

        stmt = (
            sqlite_insert(PromocaoAlertaEnviadaDia)
            .values(linhas)
            .on_conflict_do_nothing(index_elements=["data_envio", "promocao_id"])
        )
        await db.execute(stmt)
        return

    for linha in linhas:
        async with db.begin_nested():
            try:
                db.add(PromocaoAlertaEnviadaDia(**linha))
                await db.flush()
            except IntegrityError:
                pass


async def _reservar_envio_repescagem(
    db,
    *,
    hoje: date,
    telefone: str,
    qtd_promocoes: int,
) -> int | None:
    """Reserva atomicamente `(hoje, telefone)` na repescagem 10h retornando `id` ou `None`."""
    from app.models.alerta_repescagem_promocao import PromocaoAlertaRepescagem

    agora_utc = datetime.now(timezone.utc)
    valores = {
        "data_envio": hoje,
        "telefone_canonico": telefone,
        "estado": "enviando",
        "qtd_promocoes": qtd_promocoes,
        "criado_em": agora_utc,
        "atualizado_em": agora_utc,
    }
    dialect_name = db.get_bind().dialect.name
    if dialect_name == "postgresql":
        from sqlalchemy.dialects.postgresql import insert as pg_insert

        stmt = (
            pg_insert(PromocaoAlertaRepescagem)
            .values(**valores)
            .on_conflict_do_nothing(index_elements=["data_envio", "telefone_canonico"])
            .returning(PromocaoAlertaRepescagem.id)
        )
        return await db.scalar(stmt)
    if dialect_name == "sqlite":
        from sqlalchemy.dialects.sqlite import insert as sqlite_insert

        stmt = (
            sqlite_insert(PromocaoAlertaRepescagem)
            .values(**valores)
            .on_conflict_do_nothing(index_elements=["data_envio", "telefone_canonico"])
            .returning(PromocaoAlertaRepescagem.id)
        )
        return await db.scalar(stmt)

    registro = PromocaoAlertaRepescagem(**valores)
    db.add(registro)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        return None
    return registro.id


async def executar_repescagem_10h(
    session_factory,
    *,
    enviar_fn: Callable[[str, str], Awaitable[Any]],
    enviar_imagem_fn: Callable[[str, bytes, str], Awaitable[Any]] | None = None,
    verificar_conexao_fn: Callable[[], Awaitable[bool]] | None = None,
    relogio: Callable[[], datetime] | None = None,
    espacamento_segundos: float = 2.0,
    hora_repescagem: time = HORA_REPESCAGEM_PADRAO,
    hora_fim: time = HORA_FIM_PADRAO,
    stop_event: asyncio.Event | None = None,
) -> dict[str, Any]:
    """Executa a Rodada 2 (10:00) somente quando surgirem promoções novas após a Rodada 1."""
    from app.models.alerta_repescagem_promocao import (
        PromocaoAlertaEnviadaDia,
        PromocaoAlertaRepescagem,
    )

    agora_sp = _agora_sp(relogio)
    hoje = agora_sp.date()
    hora_atual = agora_sp.time().replace(tzinfo=None)

    if hora_atual < hora_repescagem or hora_atual >= hora_fim:
        return {
            "executado": False,
            "motivo": "fora_da_janela_10h",
            "data": hoje.isoformat(),
            "qtd_promocoes": 0,
            "total_destinatarios": 0,
            "enviados": 0,
            "falhas": 0,
            "incertos": 0,
            "ja_enviados": 0,
        }

    async with session_factory() as db:
        ultimo_envio_r1 = await db.scalar(
            select(func.max(PromocaoAlertaDiario.criado_em)).where(
                PromocaoAlertaDiario.data_envio == hoje
            )
        )
        if ultimo_envio_r1 is None:
            return {
                "executado": False,
                "motivo": "rodada1_nao_executada",
                "data": hoje.isoformat(),
                "qtd_promocoes": 0,
                "total_destinatarios": 0,
                "enviados": 0,
                "falhas": 0,
                "incertos": 0,
                "ja_enviados": 0,
            }

        nome_barbearia, endereco = await _obter_dados_barbearia(db)
        promocoes_hoje = await buscar_promocoes_validas_hoje(db, hoje)
        if not promocoes_hoje:
            return {
                "executado": False,
                "motivo": "sem_novidades_10h",
                "data": hoje.isoformat(),
                "qtd_promocoes": 0,
                "total_destinatarios": 0,
                "enviados": 0,
                "falhas": 0,
                "incertos": 0,
                "ja_enviados": 0,
            }

        enviadas_rows = (
            await db.execute(
                select(
                    PromocaoAlertaEnviadaDia.promocao_id,
                    PromocaoAlertaEnviadaDia.rodada,
                ).where(PromocaoAlertaEnviadaDia.data_envio == hoje)
            )
        ).all()
        ids_r1 = {row[0] for row in enviadas_rows if row[1] == 1}
        ids_r2 = {row[0] for row in enviadas_rows if row[1] == 2}

        telefones, _, _ = await listar_telefones_unicos_clientes(db)
        ja_registrados_r2 = set(
            (
                await db.execute(
                    select(PromocaoAlertaRepescagem.telefone_canonico).where(
                        PromocaoAlertaRepescagem.data_envio == hoje
                    )
                )
            )
            .scalars()
            .all()
        )
        pendentes = [t for t in telefones if t not in ja_registrados_r2]
        ja_enviados = len(telefones) - len(pendentes)

        if ids_r2:
            if not pendentes:
                return {
                    "executado": False,
                    "motivo": "sem_novidades_10h",
                    "data": hoje.isoformat(),
                    "qtd_promocoes": 0,
                    "total_destinatarios": len(telefones),
                    "enviados": 0,
                    "falhas": 0,
                    "incertos": 0,
                    "ja_enviados": ja_enviados,
                }
            novidades = [
                item for item in promocoes_hoje if item["promocao"].id in ids_r2
            ]
        elif ids_r1:
            novidades = [
                item for item in promocoes_hoje if item["promocao"].id not in ids_r1
            ]
        else:
            # Regra de transição: Rodada 1 ocorreu antes da migração hoje.
            corte_r1 = _como_utc(ultimo_envio_r1)
            novidades = []
            for item in promocoes_hoje:
                promo = item["promocao"]
                criada = _como_utc(getattr(promo, "criada_em", None))
                atualizada = _como_utc(getattr(promo, "atualizada_em", None))
                if (criada is not None and criada > corte_r1) or (
                    atualizada is not None and atualizada > corte_r1
                ):
                    novidades.append(item)

        if not novidades:
            return {
                "executado": False,
                "motivo": "sem_novidades_10h",
                "data": hoje.isoformat(),
                "qtd_promocoes": 0,
                "total_destinatarios": 0,
                "enviados": 0,
                "falhas": 0,
                "incertos": 0,
                "ja_enviados": 0,
            }

        texto_novidades = formatar_mensagem_dia(nome_barbearia, hoje, novidades, novidade=True)

    qtd_novidades = len(novidades)
    novidade_ids = [item["promocao"].id for item in novidades]

    if not pendentes:
        return {
            "executado": True,
            "motivo": "concluido",
            "data": hoje.isoformat(),
            "qtd_promocoes": qtd_novidades,
            "total_destinatarios": len(telefones),
            "enviados": 0,
            "falhas": 0,
            "incertos": 0,
            "ja_enviados": ja_enviados,
        }

    if verificar_conexao_fn is not None:
        try:
            conectado = bool(await verificar_conexao_fn())
        except Exception as exc:
            logger.warning(
                "Repescagem 10h promoções: falha ao verificar conexão WhatsApp (%s); aguardando próximo ciclo.",
                type(exc).__name__,
            )
            conectado = False
        if not conectado:
            logger.warning(
                "Repescagem 10h promoções: WhatsApp desconectado em %s; aguardando reconexão (%s pendentes).",
                hoje.isoformat(),
                len(pendentes),
            )
            return {
                "executado": False,
                "motivo": "whatsapp_desconectado",
                "data": hoje.isoformat(),
                "qtd_promocoes": qtd_novidades,
                "total_destinatarios": len(telefones),
                "enviados": 0,
                "falhas": 0,
                "incertos": 0,
                "ja_enviados": ja_enviados,
            }

    banner_png: bytes | None = None
    legenda_banner = ""
    if enviar_imagem_fn is not None:
        try:
            from app.services.banner_promocoes_service import (
                formatar_legenda_banner_dia,
                gerar_banner_promocoes_png_async,
            )

            banner_png = await gerar_banner_promocoes_png_async(
                nome_barbearia,
                hoje,
                novidades,
                endereco=endereco,
            )
            legenda_banner = formatar_legenda_banner_dia(
                nome_barbearia, hoje, qtd_novidades, novidade=True
            )
        except Exception as exc:
            logger.warning(
                "Repescagem 10h promoções: falha ao gerar banner PNG (%s); usando fallback de texto.",
                type(exc).__name__,
            )
            banner_png = None

    enviados = 0
    falhas = 0
    incertos = 0
    tentativas_efetivas = 0
    janela_encerrada = False
    interrompido = False
    r2_registrada = False

    for telefone in pendentes:
        if stop_event is not None and stop_event.is_set():
            interrompido = True
            break
        if tentativas_efetivas > 0 and espacamento_segundos > 0:
            if await _aguardar_espacamento(espacamento_segundos, stop_event):
                interrompido = True
                break

        agora_iter = _agora_sp(relogio)
        hora_iter = agora_iter.time().replace(tzinfo=None)
        if agora_iter.date() != hoje or hora_iter < hora_repescagem or hora_iter >= hora_fim:
            janela_encerrada = True
            break

        async with session_factory() as db:
            try:
                registro_id = await _reservar_envio_repescagem(
                    db, hoje=hoje, telefone=telefone, qtd_promocoes=qtd_novidades
                )
                if registro_id is None:
                    ja_enviados += 1
                    continue
                await db.commit()
            except IntegrityError:
                await db.rollback()
                ja_enviados += 1
                continue

        try:
            if enviar_imagem_fn is not None and banner_png is not None:
                retorno = await enviar_imagem_fn(telefone, banner_png, legenda_banner)
            else:
                retorno = await enviar_fn(telefone, texto_novidades)
            estado_final = _classificar_resultado_envio(retorno)
        except Exception:
            estado_final = "incerto"

        tentativas_efetivas += 1
        if estado_final == "aceito_api":
            enviados += 1
        elif estado_final == "falha":
            falhas += 1
        else:
            incertos += 1

        await _atualizar_estado_envio_com_retry(
            session_factory, PromocaoAlertaRepescagem, registro_id, estado_final
        )

        if not r2_registrada and enviados > 0:
            try:
                async with session_factory() as db:
                    await _registrar_promocoes_enviadas_dia(
                        db, hoje=hoje, promocao_ids=novidade_ids, rodada=2
                    )
                    await db.commit()
                r2_registrada = True
            except Exception as exc:
                logger.warning(
                    "Repescagem 10h promoções: falha ao registrar rodada 2 (%s)",
                    type(exc).__name__,
                )

    if enviados > 0 and not r2_registrada:
        try:
            async with session_factory() as db:
                await _registrar_promocoes_enviadas_dia(
                    db, hoje=hoje, promocao_ids=novidade_ids, rodada=2
                )
                await db.commit()
        except Exception as exc:
            logger.warning(
                "Repescagem 10h promoções: falha ao registrar rodada 2 no fechamento (%s)",
                type(exc).__name__,
            )

    resumo = {
        "executado": True,
        "motivo": (
            "interrompido"
            if interrompido
            else ("janela_encerrada" if janela_encerrada else "concluido")
        ),
        "data": hoje.isoformat(),
        "qtd_promocoes": qtd_novidades,
        "total_destinatarios": len(telefones),
        "enviados": enviados,
        "falhas": falhas,
        "incertos": incertos,
        "ja_enviados": ja_enviados,
    }
    logger.info(
        "Repescagem 10h promoções: data=%s novidades=%s destinatarios=%s enviados=%s falhas=%s incertos=%s ja_enviados=%s",
        resumo["data"],
        resumo["qtd_promocoes"],
        resumo["total_destinatarios"],
        resumo["enviados"],
        resumo["falhas"],
        resumo["incertos"],
        resumo["ja_enviados"],
    )
    return resumo


async def executar_disparo_diario(
    session_factory,
    *,
    enviar_fn: Callable[[str, str], Awaitable[Any]],
    enviar_imagem_fn: Callable[[str, bytes, str], Awaitable[Any]] | None = None,
    verificar_conexao_fn: Callable[[], Awaitable[bool]] | None = None,
    relogio: Callable[[], datetime] | None = None,
    espacamento_segundos: float = 2.0,
    hora_inicio: time = HORA_INICIO_PADRAO,
    hora_fim: time = HORA_FIM_PADRAO,
    habilitar_repescagem_10h: bool = False,
    hora_repescagem: time = HORA_REPESCAGEM_PADRAO,
    stop_event: asyncio.Event | None = None,
) -> dict[str, Any]:
    """Executa o disparo diário matinal com 1 mensagem (ou banner PNG + legenda) por telefone único no dia."""
    agora_sp = _agora_sp(relogio)
    hoje = agora_sp.date()
    hora_atual = agora_sp.time().replace(tzinfo=None)

    if hora_atual < hora_inicio or hora_atual >= hora_fim:
        return {
            "executado": False,
            "motivo": "fora_da_janela",
            "data": hoje.isoformat(),
            "qtd_promocoes": 0,
            "total_destinatarios": 0,
            "enviados": 0,
            "falhas": 0,
            "incertos": 0,
            "ja_enviados": 0,
        }

    async with session_factory() as db:
        nome_barbearia, endereco = await _obter_dados_barbearia(db)
        promocoes_hoje = await buscar_promocoes_validas_hoje(db, hoje)
        if not promocoes_hoje:
            return {
                "executado": False,
                "motivo": "sem_promocoes_hoje",
                "data": hoje.isoformat(),
                "qtd_promocoes": 0,
                "total_destinatarios": 0,
                "enviados": 0,
                "falhas": 0,
                "incertos": 0,
                "ja_enviados": 0,
            }
        telefones, _, _ = await listar_telefones_unicos_clientes(db)
        ja_registrados = set(
            (
                await db.execute(
                    select(PromocaoAlertaDiario.telefone_canonico).where(
                        PromocaoAlertaDiario.data_envio == hoje
                    )
                )
            )
            .scalars()
            .all()
        )
        onda_inicial_r1 = not ja_registrados
        promocoes_r1 = promocoes_hoje
        if habilitar_repescagem_10h and ja_registrados:
            from app.models.alerta_repescagem_promocao import PromocaoAlertaEnviadaDia

            ids_r1_existentes = set(
                (
                    await db.execute(
                        select(PromocaoAlertaEnviadaDia.promocao_id).where(
                            PromocaoAlertaEnviadaDia.data_envio == hoje,
                            PromocaoAlertaEnviadaDia.rodada == 1,
                        )
                    )
                )
                .scalars()
                .all()
            )
            if ids_r1_existentes:
                promocoes_r1 = [
                    item for item in promocoes_hoje if item["promocao"].id in ids_r1_existentes
                ]
            else:
                ultimo_r1 = await db.scalar(
                    select(func.max(PromocaoAlertaDiario.criado_em)).where(
                        PromocaoAlertaDiario.data_envio == hoje
                    )
                )
                corte_r1 = _como_utc(ultimo_r1)
                if corte_r1 is not None:
                    promocoes_r1 = [
                        item
                        for item in promocoes_hoje
                        if (
                            (
                                _como_utc(getattr(item["promocao"], "criada_em", None)) is None
                                or _como_utc(getattr(item["promocao"], "criada_em", None)) <= corte_r1
                            )
                            and (
                                _como_utc(getattr(item["promocao"], "atualizada_em", None)) is None
                                or _como_utc(getattr(item["promocao"], "atualizada_em", None)) <= corte_r1
                            )
                        )
                    ]

        texto_dia = (
            formatar_mensagem_dia(nome_barbearia, hoje, promocoes_r1) if promocoes_r1 else ""
        )

    qtd_promocoes = len(promocoes_r1)
    promocao_ids_r1 = [item["promocao"].id for item in promocoes_r1]
    pendentes = [t for t in telefones if t not in ja_registrados]
    ja_enviados = len(telefones) - len(pendentes)

    if not pendentes or not promocoes_r1:
        resumo = {
            "executado": True,
            "motivo": "concluido",
            "data": hoje.isoformat(),
            "qtd_promocoes": qtd_promocoes,
            "total_destinatarios": len(telefones),
            "enviados": 0,
            "falhas": 0,
            "incertos": 0,
            "ja_enviados": ja_enviados,
        }
        if (
            habilitar_repescagem_10h
            and hora_repescagem <= hora_atual < hora_fim
            and not (stop_event is not None and stop_event.is_set())
        ):
            resumo["repescagem_10h"] = await executar_repescagem_10h(
                session_factory,
                enviar_fn=enviar_fn,
                enviar_imagem_fn=enviar_imagem_fn,
                verificar_conexao_fn=verificar_conexao_fn,
                relogio=relogio,
                espacamento_segundos=espacamento_segundos,
                hora_repescagem=hora_repescagem,
                hora_fim=hora_fim,
                stop_event=stop_event,
            )
        return resumo

    if verificar_conexao_fn is not None:
        try:
            conectado = bool(await verificar_conexao_fn())
        except Exception as exc:
            logger.warning(
                "Alerta diário promoções: falha ao verificar conexão WhatsApp (%s); aguardando próximo ciclo.",
                type(exc).__name__,
            )
            conectado = False
        if not conectado:
            logger.warning(
                "Alerta diário promoções: WhatsApp desconectado em %s; aguardando reconexão na janela (%s pendentes).",
                hoje.isoformat(),
                len(pendentes),
            )
            return {
                "executado": False,
                "motivo": "whatsapp_desconectado",
                "data": hoje.isoformat(),
                "qtd_promocoes": qtd_promocoes,
                "total_destinatarios": len(telefones),
                "enviados": 0,
                "falhas": 0,
                "incertos": 0,
                "ja_enviados": ja_enviados,
            }

    banner_png: bytes | None = None
    legenda_banner = ""
    if enviar_imagem_fn is not None:
        try:
            from app.services.banner_promocoes_service import (
                formatar_legenda_banner_dia,
                gerar_banner_promocoes_png_async,
            )

            banner_png = await gerar_banner_promocoes_png_async(
                nome_barbearia,
                hoje,
                promocoes_r1,
                endereco=endereco,
            )
            legenda_banner = formatar_legenda_banner_dia(
                nome_barbearia, hoje, len(promocoes_r1)
            )
        except Exception as exc:
            logger.warning(
                "Alerta diário promoções: falha ao gerar banner PNG (%s); usando fallback de texto.",
                type(exc).__name__,
            )
            banner_png = None

    enviados = 0
    falhas = 0
    incertos = 0
    tentativas_efetivas = 0
    janela_encerrada = False
    interrompido = False
    r1_registrada = False

    for telefone in pendentes:
        if stop_event is not None and stop_event.is_set():
            interrompido = True
            break

        # 1) Espaçamento fora de qualquer transação e antes da reserva do próximo destinatário.
        if tentativas_efetivas > 0 and espacamento_segundos > 0:
            if await _aguardar_espacamento(espacamento_segundos, stop_event):
                interrompido = True
                break

        # 2) Revalida data e janela [hora_inicio, hora_fim) antes de reservar o próximo destinatário.
        agora_iter = _agora_sp(relogio)
        hora_iter = agora_iter.time().replace(tzinfo=None)
        if agora_iter.date() != hoje or hora_iter < hora_inicio or hora_iter >= hora_fim:
            janela_encerrada = True
            break

        # 3) Reserva atômica em transação curta (UNIQUE(data_envio, telefone_canonico)).
        async with session_factory() as db:
            try:
                registro_id = await _reservar_envio_diario(
                    db, hoje=hoje, telefone=telefone, qtd_promocoes=qtd_promocoes
                )
                if registro_id is None:
                    ja_enviados += 1
                    continue
                await db.commit()
            except IntegrityError:
                await db.rollback()
                ja_enviados += 1
                continue

        # 4) Transporte externo fora de qualquer transação aberta.
        try:
            if enviar_imagem_fn is not None and banner_png is not None:
                retorno = await enviar_imagem_fn(telefone, banner_png, legenda_banner)
            else:
                retorno = await enviar_fn(telefone, texto_dia)
            estado_final = _classificar_resultado_envio(retorno)
        except Exception:
            estado_final = "incerto"

        tentativas_efetivas += 1
        if estado_final == "aceito_api":
            enviados += 1
        elif estado_final == "falha":
            falhas += 1
        else:
            incertos += 1

        # 5) Atualiza estado final em nova transação curta com retry leve.
        await _atualizar_estado_envio_com_retry(
            session_factory, PromocaoAlertaDiario, registro_id, estado_final
        )

        # Registra a Rodada 1 logo no 1º envio aceito da onda inicial para sobreviver a reinícios.
        if habilitar_repescagem_10h and onda_inicial_r1 and not r1_registrada and enviados > 0:
            try:
                async with session_factory() as db:
                    await _registrar_promocoes_enviadas_dia(
                        db, hoje=hoje, promocao_ids=promocao_ids_r1, rodada=1
                    )
                    await db.commit()
                r1_registrada = True
            except Exception as exc:
                logger.warning(
                    "Alerta diário promoções: falha ao registrar rodada 1 (%s)",
                    type(exc).__name__,
                )

    if habilitar_repescagem_10h and onda_inicial_r1 and enviados > 0 and not r1_registrada:
        try:
            async with session_factory() as db:
                await _registrar_promocoes_enviadas_dia(
                    db, hoje=hoje, promocao_ids=promocao_ids_r1, rodada=1
                )
                await db.commit()
        except Exception as exc:
            logger.warning(
                "Alerta diário promoções: falha ao registrar rodada 1 no fechamento (%s)",
                type(exc).__name__,
            )

    resumo = {
        "executado": True,
        "motivo": (
            "interrompido"
            if interrompido
            else ("janela_encerrada" if janela_encerrada else "concluido")
        ),
        "data": hoje.isoformat(),
        "qtd_promocoes": qtd_promocoes,
        "total_destinatarios": len(telefones),
        "enviados": enviados,
        "falhas": falhas,
        "incertos": incertos,
        "ja_enviados": ja_enviados,
    }
    logger.info(
        "Alerta diário promoções: data=%s promocoes=%s destinatarios=%s enviados=%s falhas=%s incertos=%s ja_enviados=%s",
        resumo["data"],
        resumo["qtd_promocoes"],
        resumo["total_destinatarios"],
        resumo["enviados"],
        resumo["falhas"],
        resumo["incertos"],
        resumo["ja_enviados"],
    )

    if habilitar_repescagem_10h and not interrompido:
        agora_pos = _agora_sp(relogio)
        hora_pos = agora_pos.time().replace(tzinfo=None)
        if agora_pos.date() == hoje and hora_repescagem <= hora_pos < hora_fim:
            resumo["repescagem_10h"] = await executar_repescagem_10h(
                session_factory,
                enviar_fn=enviar_fn,
                enviar_imagem_fn=enviar_imagem_fn,
                verificar_conexao_fn=verificar_conexao_fn,
                relogio=relogio,
                espacamento_segundos=espacamento_segundos,
                hora_repescagem=hora_repescagem,
                hora_fim=hora_fim,
                stop_event=stop_event,
            )

    return resumo


async def iniciar_loop_alerta_diario(
    session_factory,
    *,
    enviar_fn: Callable[[str, str], Awaitable[Any]],
    enviar_imagem_fn: Callable[[str, bytes, str], Awaitable[Any]] | None = None,
    verificar_conexao_fn: Callable[[], Awaitable[bool]] | None = None,
    intervalo_segundos: float = 60.0,
    relogio: Callable[[], datetime] | None = None,
    espacamento_segundos: float = 2.0,
    hora_inicio: time = HORA_INICIO_PADRAO,
    hora_fim: time = HORA_FIM_PADRAO,
    habilitar_repescagem_10h: bool = False,
    hora_repescagem: time = HORA_REPESCAGEM_PADRAO,
    stop_event: asyncio.Event | None = None,
) -> None:
    """Loop periódico opcional de disparo diário; não é iniciado por app/main.py."""
    while True:
        if stop_event is not None and stop_event.is_set():
            return
        try:
            await executar_disparo_diario(
                session_factory,
                enviar_fn=enviar_fn,
                enviar_imagem_fn=enviar_imagem_fn,
                verificar_conexao_fn=verificar_conexao_fn,
                relogio=relogio,
                espacamento_segundos=espacamento_segundos,
                hora_inicio=hora_inicio,
                hora_fim=hora_fim,
                habilitar_repescagem_10h=habilitar_repescagem_10h,
                hora_repescagem=hora_repescagem,
                stop_event=stop_event,
            )
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Erro inesperado no ciclo do alerta diário de promoções.")

        if stop_event is not None:
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=intervalo_segundos)
                return
            except asyncio.TimeoutError:
                continue
        else:
            await asyncio.sleep(intervalo_segundos)
