"""Router dedicado e opt-in para Dependentes e Agendamento em Família (não registrado em app/main.py)."""
from datetime import date, datetime, time
import json
from typing import Literal, Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, Response, status
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.promocao_grupo_service import aceite_grupo
from app.services.promocao_integracao import resposta_cotacao
from app.core.auth import require_staff_page
from app.core.cliente_auth import obter_cliente_autenticado, require_cliente_api
from app.database import get_db
from app.models import Barbeiro, Cliente, Configuracao, Servico
from app.services import whatsapp_service
from app.services.familia_agendamento_service import (
    criar_agendamento_grupo,
    criar_dependente,
    desativar_dependente,
    formatar_confirmacao_grupo_barbearia,
    formatar_confirmacao_grupo_cliente,
    gerar_horarios_livres_sequencia_cliente,
    listar_dependentes,
)
from app.services.notificacao_service import NotificacaoService
from app.utils.horarios import gerar_horarios_livres_cliente

router = APIRouter()


def _prefere_json(request: Request) -> bool:
    accept = (request.headers.get("accept") or "").lower()
    content_type = (request.headers.get("content-type") or "").lower()
    return (
        "application/json" in accept
        or "application/json" in content_type
        or request.headers.get("x-requested-with", "").lower() == "xmlhttprequest"
    )


def _serializar_dependente(dep) -> dict:
    return {
        "id": dep.id,
        "nome": dep.nome,
        "parentesco": dep.parentesco,
        "data_nascimento": dep.data_nascimento.isoformat() if dep.data_nascimento else None,
    }


def _serializar_item_criado(item: dict) -> dict:
    return {
        "agendamento_id": item["agendamento_id"],
        "ordem": item["ordem"],
        "dependente_id": item["dependente_id"],
        "eh_dependente": item["eh_dependente"],
        "nome_atendido": item["nome_atendido"],
        "barbeiro_id": item["barbeiro_id"],
        "barbeiro_nome": item["barbeiro_nome"],
        "data": item["data"].isoformat() if isinstance(item["data"], date) else str(item["data"]),
        "hora": item["hora"].strftime("%H:%M") if isinstance(item["hora"], time) else str(item["hora"]),
        "duracao_minutos": item["duracao_minutos"],
        "servicos_nomes": list(item["servicos_nomes"]),
    }


def _parse_data_opcional(valor) -> Optional[date]:
    if valor is None or valor == "":
        return None
    if isinstance(valor, date) and not isinstance(valor, datetime):
        return valor
    try:
        return datetime.strptime(str(valor).strip(), "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValueError("Data de nascimento inválida. Use AAAA-MM-DD.") from exc


async def _ler_payload_dependente(request: Request) -> dict:
    content_type = (request.headers.get("content-type") or "").lower()
    if "application/json" in content_type:
        try:
            body = await request.json()
        except Exception as exc:
            raise ValueError("JSON inválido.") from exc
        if not isinstance(body, dict):
            raise ValueError("Corpo JSON deve ser um objeto.")
        return {
            "nome": body.get("nome", ""),
            "parentesco": body.get("parentesco"),
            "data_nascimento": _parse_data_opcional(body.get("data_nascimento")),
        }
    form = await request.form()
    return {
        "nome": form.get("nome", ""),
        "parentesco": form.get("parentesco"),
        "data_nascimento": _parse_data_opcional(form.get("data_nascimento")),
    }


async def _ler_payload_grupo(request: Request, *, exigir_cliente_id: bool = False) -> tuple[Optional[int], list[dict]]:
    content_type = (request.headers.get("content-type") or "").lower()
    if "application/json" in content_type:
        try:
            body = await request.json()
        except Exception as exc:
            raise ValueError("JSON inválido.") from exc
        if not isinstance(body, dict):
            raise ValueError("Corpo JSON deve ser um objeto.")
        participantes = body.get("participantes")
        cid_raw = body.get("cliente_id") if exigir_cliente_id else None
    else:
        form = await request.form()
        bruto_json = form.get("participantes_json") or form.get("participantes")
        if not bruto_json:
            raise ValueError("Informe os participantes do agendamento em família.")
        try:
            participantes = json.loads(str(bruto_json))
        except Exception as exc:
            raise ValueError("Lista de participantes em formato inválido.") from exc
        cid_raw = (form.get("cliente_id") or form.get("cliente")) if exigir_cliente_id else None

    if not isinstance(participantes, list):
        raise ValueError("O campo participantes deve ser uma lista.")

    cliente_id: Optional[int] = None
    if exigir_cliente_id:
        try:
            cliente_id = int(cid_raw)
        except (TypeError, ValueError) as exc:
            raise ValueError("Selecione um cliente titular válido.") from exc
        if cliente_id <= 0:
            raise ValueError("Selecione um cliente titular válido.")

    return cliente_id, participantes


async def _notificar_grupo_criado(
    db: AsyncSession,
    resultado: dict,
    *,
    enviar_whatsapp: bool = True,
) -> None:
    itens = resultado["itens"]
    if not itens:
        return

    if enviar_whatsapp:
        try:
            cfg = (await db.execute(select(Configuracao).limit(1))).scalars().first()
            nome_barbearia = (cfg.nome_fantasia if cfg and cfg.nome_fantasia else "Barbearia")
            tel_barbearia = cfg.telefone_barbearia if cfg else None
            mensagens_whatsapp = []

            if resultado.get("cliente_telefone"):
                msg_cliente = formatar_confirmacao_grupo_cliente(
                    resultado["cliente_nome"], itens, nome_barbearia
                )
                mensagens_whatsapp.append((resultado["cliente_telefone"], msg_cliente))

            if tel_barbearia:
                msg_barbearia = formatar_confirmacao_grupo_barbearia(
                    resultado["cliente_nome"], resultado.get("cliente_telefone"), itens
                )
                mensagens_whatsapp.append((tel_barbearia, msg_barbearia))

            if mensagens_whatsapp:
                await whatsapp_service.agendar_envios_em_lote(
                    mensagens_whatsapp,
                    nome=f"whatsapp-familia-{resultado.get('grupo_id', 'novo')}",
                )
        except Exception as exc:
            print(f"⚠️ Erro ao enviar WhatsApp consolidado de família: {exc}")

    try:
        primeiro = itens[0]
        nomes = ", ".join(item["nome_atendido"] for item in itens)
        data_iso = primeiro["data"].isoformat()
        await NotificacaoService.criar_notificacao(
            db=db,
            tipo="agendamento_criado",
            titulo=f"Agendamento em Família: {resultado['cliente_nome']} ({len(itens)} horários)",
            mensagem=f"Atendidos: {nomes} — a partir de {primeiro['data'].strftime('%d/%m/%Y')} às {primeiro['hora'].strftime('%H:%M')}",
            icone="👨‍👦",
            cor="green",
            link=f"/agendamentos?data={data_iso}",
            agendamento_id=primeiro["agendamento_id"],
            data_agendamento=data_iso,
        )
    except Exception as exc:
        print(f"⚠️ Erro ao criar notificação in-app de grupo: {exc}")


# =============================================================================
# ÁREA DO CLIENTE (AUTENTICADA POR obter_cliente_autenticado / require_cliente_api)
# =============================================================================


@router.post("/cliente/dependentes")
async def cliente_criar_dependente(request: Request, db: AsyncSession = Depends(get_db)):
    cliente_id = obter_cliente_autenticado(request)
    quer_json = _prefere_json(request)
    if not cliente_id:
        if quer_json:
            return JSONResponse(
                {"ok": False, "detail": "Sessão de cliente expirada."},
                status_code=status.HTTP_401_UNAUTHORIZED,
                headers={"Cache-Control": "no-store"},
            )
        return RedirectResponse(url="/cliente", status_code=status.HTTP_303_SEE_OTHER)

    try:
        dados = await _ler_payload_dependente(request)
        dep = await criar_dependente(
            db,
            cliente_id,
            dados["nome"],
            parentesco=dados["parentesco"],
            data_nascimento=dados["data_nascimento"],
        )
    except (ValueError, OverflowError) as exc:
        msg_erro = "Data ou horário fora do intervalo suportado." if isinstance(exc, OverflowError) else str(exc)
        if quer_json:
            return JSONResponse(
                {"ok": False, "erro": msg_erro},
                status_code=status.HTTP_400_BAD_REQUEST,
                headers={"Cache-Control": "no-store"},
            )
        return RedirectResponse(
            url=f"/cliente/agendar?erro={quote(msg_erro)}",
            status_code=status.HTTP_303_SEE_OTHER,
        )

    if quer_json:
        return JSONResponse(
            {"ok": True, "dependente": _serializar_dependente(dep)},
            status_code=status.HTTP_201_CREATED,
            headers={"Cache-Control": "no-store"},
        )
    return RedirectResponse(
        url="/cliente/agendar?msg=Dependente+adicionado+com+sucesso",
        status_code=status.HTTP_303_SEE_OTHER,
    )


@router.post("/cliente/dependentes/{dependente_id}/remover")
async def cliente_remover_dependente(
    request: Request,
    dependente_id: int = Path(..., gt=0),
    db: AsyncSession = Depends(get_db),
):
    cliente_id = obter_cliente_autenticado(request)
    quer_json = _prefere_json(request)
    if not cliente_id:
        if quer_json:
            return JSONResponse(
                {"ok": False, "detail": "Sessão de cliente expirada."},
                status_code=status.HTTP_401_UNAUTHORIZED,
                headers={"Cache-Control": "no-store"},
            )
        return RedirectResponse(url="/cliente", status_code=status.HTTP_303_SEE_OTHER)

    removido = await desativar_dependente(db, cliente_id, dependente_id)
    if not removido:
        if quer_json:
            return JSONResponse(
                {"ok": False, "erro": "Dependente não encontrado."},
                status_code=status.HTTP_404_NOT_FOUND,
                headers={"Cache-Control": "no-store"},
            )
        return RedirectResponse(
            url="/cliente/agendar?erro=Dependente+não+encontrado",
            status_code=status.HTTP_303_SEE_OTHER,
        )

    if quer_json:
        return JSONResponse({"ok": True}, status_code=status.HTTP_200_OK, headers={"Cache-Control": "no-store"})
    return RedirectResponse(
        url="/cliente/agendar?msg=Dependente+removido+com+sucesso",
        status_code=status.HTTP_303_SEE_OTHER,
    )


@router.get("/cliente/agendar/horarios-grupo", dependencies=[Depends(require_cliente_api)])
async def cliente_consultar_horarios_grupo(
    response: Response,
    data: date = Query(...),
    barbeiro_id: int = Query(..., gt=0),
    modo: Literal["mesmo_barbeiro", "individual"] = Query("mesmo_barbeiro"),
    duracoes: Optional[list[int]] = Query(None),
    servico_ids: Optional[list[str]] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """Consulta horários livres em sequência (mesmo barbeiro) ou individuais (barbeiros diferentes)."""
    headers = {"Cache-Control": "no-store"}
    response.headers.update(headers)

    if await db.scalar(select(Barbeiro.id).where(Barbeiro.id == barbeiro_id)) is None:
        raise HTTPException(status_code=404, detail="Profissional não encontrado.", headers=headers)

    duracoes_resolvidas: list[int] = []
    if servico_ids:
        grupos_ids: list[list[int]] = []
        todos_ids: set[int] = set()
        for bloco in servico_ids:
            partes = [p.strip() for p in str(bloco).split(",") if p.strip()]
            if not partes:
                raise HTTPException(
                    status_code=422, detail="Informe ao menos um serviço por participante.", headers=headers
                )
            try:
                ids_bloco = list(dict.fromkeys(int(p) for p in partes))
            except ValueError as exc:
                raise HTTPException(status_code=422, detail="IDs de serviços inválidos.", headers=headers) from exc
            if any(i <= 0 for i in ids_bloco):
                raise HTTPException(status_code=422, detail="IDs de serviços devem ser positivos.", headers=headers)
            grupos_ids.append(ids_bloco)
            todos_ids.update(ids_bloco)

        rows = (
            await db.execute(select(Servico.id, Servico.duracao_minutos).where(Servico.id.in_(todos_ids)))
        ).all()
        mapa_dur = {row.id: (row.duracao_minutos or 30) for row in rows}
        if set(mapa_dur) != todos_ids:
            raise HTTPException(status_code=404, detail="Um ou mais serviços não foram encontrados.", headers=headers)
        duracoes_resolvidas = [sum(mapa_dur[sid] for sid in bloco) or 30 for bloco in grupos_ids]
    elif duracoes:
        duracoes_resolvidas = [int(d) for d in duracoes]
        if any(d <= 0 or d > 720 for d in duracoes_resolvidas):
            raise HTTPException(
                status_code=422,
                detail="Cada duração deve estar entre 1 e 720 minutos.",
                headers=headers,
            )
    else:
        duracoes_resolvidas = [30]

    config = (await db.execute(select(Configuracao).limit(1))).scalars().first()

    if modo == "individual":
        duracao = duracoes_resolvidas[0]
        if duracao <= 0 or duracao > 720:
            raise HTTPException(status_code=422, detail="Duração deve estar entre 1 e 720 minutos.", headers=headers)
        try:
            horarios = await gerar_horarios_livres_cliente(
                db, config, data, duracao, barbeiro_id=barbeiro_id
            )
        except OverflowError as exc:
            raise HTTPException(status_code=422, detail="Data ou duração fora do intervalo suportado.", headers=headers) from exc
        return {
            "modo": "individual",
            "data": data.isoformat(),
            "barbeiro_id": barbeiro_id,
            "duracao": duracao,
            "horarios": horarios,
        }

    try:
        horarios_seq = await gerar_horarios_livres_sequencia_cliente(
            db, config, data, duracoes_resolvidas, barbeiro_id=barbeiro_id
        )
    except (ValueError, OverflowError) as exc:
        raise HTTPException(
            status_code=422,
            detail="Data ou duração fora do intervalo suportado." if isinstance(exc, OverflowError) else str(exc),
            headers=headers,
        ) from exc

    return {
        "modo": "mesmo_barbeiro",
        "data": data.isoformat(),
        "barbeiro_id": barbeiro_id,
        "duracoes": duracoes_resolvidas,
        "duracao_total": sum(duracoes_resolvidas),
        "horarios": horarios_seq,
    }


@router.post("/cliente/agendar/grupo/confirmar")
async def cliente_confirmar_agendamento_grupo(
    request: Request, db: AsyncSession = Depends(get_db)
):
    cliente_id = obter_cliente_autenticado(request)
    quer_json = _prefere_json(request)
    if not cliente_id:
        if quer_json:
            return JSONResponse(
                {"ok": False, "detail": "Sessão de cliente expirada."},
                status_code=status.HTTP_401_UNAUTHORIZED,
                headers={"Cache-Control": "no-store"},
            )
        return RedirectResponse(url="/cliente", status_code=status.HTTP_303_SEE_OTHER)

    try:
        _, participantes = await _ler_payload_grupo(request, exigir_cliente_id=False)
        resultado = await criar_agendamento_grupo(
            db, cliente_id, participantes, ignorar_regras_horario=False,
            promocoes=aceite_grupo(request, await _body_grupo(request)),
        )
    except (ValueError, OverflowError) as exc:
        await db.rollback()
        resposta = resposta_cotacao(exc)
        if resposta is not None:
            return resposta
        msg_erro = "Data ou horário fora do intervalo suportado." if isinstance(exc, OverflowError) else str(exc)
        if quer_json:
            return JSONResponse(
                {"ok": False, "erro": msg_erro},
                status_code=status.HTTP_400_BAD_REQUEST,
                headers={"Cache-Control": "no-store"},
            )
        return RedirectResponse(
            url=f"/cliente/agendar?erro={quote(msg_erro)}",
            status_code=status.HTTP_303_SEE_OTHER,
        )

    await _notificar_grupo_criado(db, resultado, enviar_whatsapp=True)

    destino = "/cliente/meus-agendamentos?msg=Agendamento+em+família+realizado!"
    if quer_json:
        return JSONResponse(
            {
                "ok": True,
                "grupo_id": resultado["grupo_id"],
                "itens": [_serializar_item_criado(i) for i in resultado["itens"]],
                "redirect_url": destino,
            },
            status_code=status.HTTP_201_CREATED,
            headers={"Cache-Control": "no-store"},
        )
    return RedirectResponse(url=destino, status_code=status.HTTP_303_SEE_OTHER)


# =============================================================================
# ÁREA ADMINISTRATIVA (PROTEGIDA POR require_staff_page)
# =============================================================================


@router.get("/admin/clientes/{cliente_id}/dependentes", dependencies=[Depends(require_staff_page)])
async def admin_listar_dependentes_cliente(
    response: Response,
    cliente_id: int = Path(..., gt=0),
    db: AsyncSession = Depends(get_db),
):
    headers = {"Cache-Control": "no-store"}
    response.headers.update(headers)
    cliente = (await db.execute(select(Cliente).where(Cliente.id == cliente_id))).scalars().first()
    if cliente is None:
        raise HTTPException(status_code=404, detail="Cliente não encontrado.", headers=headers)
    deps = await listar_dependentes(db, cliente_id)
    return {
        "cliente_id": cliente.id,
        "cliente_nome": cliente.nome,
        "dependentes": [_serializar_dependente(d) for d in deps],
    }


@router.post("/admin/clientes/{cliente_id}/dependentes", dependencies=[Depends(require_staff_page)])
async def admin_criar_dependente_cliente(
    request: Request,
    cliente_id: int = Path(..., gt=0),
    db: AsyncSession = Depends(get_db),
):
    try:
        dados = await _ler_payload_dependente(request)
        dep = await criar_dependente(
            db,
            cliente_id,
            dados["nome"],
            parentesco=dados["parentesco"],
            data_nascimento=dados["data_nascimento"],
        )
    except ValueError as exc:
        return JSONResponse(
            {"ok": False, "erro": str(exc)},
            status_code=status.HTTP_400_BAD_REQUEST,
            headers={"Cache-Control": "no-store"},
        )
    return JSONResponse(
        {"ok": True, "dependente": _serializar_dependente(dep)},
        status_code=status.HTTP_201_CREATED,
        headers={"Cache-Control": "no-store"},
    )


@router.post("/marcar-horario-grupo", dependencies=[Depends(require_staff_page)])
async def admin_marcar_horario_grupo(request: Request, db: AsyncSession = Depends(get_db)):
    quer_json = _prefere_json(request)
    try:
        cliente_id, participantes = await _ler_payload_grupo(request, exigir_cliente_id=True)
        resultado = await criar_agendamento_grupo(
            db, cliente_id, participantes, ignorar_regras_horario=True,
            promocoes=aceite_grupo(request, await _body_grupo(request)),
        )
    except (ValueError, OverflowError) as exc:
        await db.rollback()
        resposta = resposta_cotacao(exc)
        if resposta is not None:
            return resposta
        msg_erro = "Data ou horário fora do intervalo suportado." if isinstance(exc, OverflowError) else str(exc)
        if quer_json:
            return JSONResponse(
                {"ok": False, "erro": msg_erro},
                status_code=status.HTTP_400_BAD_REQUEST,
                headers={"Cache-Control": "no-store"},
            )
        return RedirectResponse(
            url=f"/marcar-horario?erro={quote(msg_erro)}",
            status_code=status.HTTP_303_SEE_OTHER,
        )

    await _notificar_grupo_criado(db, resultado, enviar_whatsapp=False)

    data_destino = resultado["itens"][0]["data"].isoformat()
    destino = f"/agendamentos?data={data_destino}&msg=Agendamento+em+família+criado!"
    if quer_json:
        return JSONResponse(
            {
                "ok": True,
                "grupo_id": resultado["grupo_id"],
                "itens": [_serializar_item_criado(i) for i in resultado["itens"]],
                "redirect_url": destino,
            },
            status_code=status.HTTP_201_CREATED,
            headers={"Cache-Control": "no-store"},
        )
    return RedirectResponse(url=destino, status_code=status.HTTP_303_SEE_OTHER)


async def _body_grupo(request):
    return await request.json() if "application/json" in request.headers.get("content-type", "").lower() else await request.form()


async def _cotar_grupo(request, db, *, administrativo=False):
    cliente_id = None if administrativo else obter_cliente_autenticado(request)
    if not administrativo and not cliente_id:
        raise HTTPException(401, "Sessão de cliente expirada.")
    if getattr(request.app.state, 'promocoes', None) is None:
        raise HTTPException(404, "Cotação promocional indisponível.")
    try:
        cid, participantes = await _ler_payload_grupo(request, exigir_cliente_id=administrativo)
        cliente_id = cid if administrativo else cliente_id
        aceite = aceite_grupo(request, await _body_grupo(request))
        cotacao, _, _, _ = await aceite.cotar(db, cliente_id, participantes)
        await db.rollback()
        return JSONResponse(cotacao, headers={"Cache-Control": "no-store"})
    except (ValueError, OverflowError) as exc:
        await db.rollback()
        mensagem = "Data ou horário fora do intervalo suportado." if isinstance(exc, OverflowError) else str(exc)
        return JSONResponse({"ok": False, "erro": mensagem}, status_code=400, headers={"Cache-Control": "no-store"})


@router.post("/cliente/agendar/grupo/cotacao")
async def cliente_cotar_grupo(request: Request, db: AsyncSession = Depends(get_db)):
    return await _cotar_grupo(request, db)


@router.post("/marcar-horario-grupo/cotacao", dependencies=[Depends(require_staff_page)])
async def admin_cotar_grupo(request: Request, db: AsyncSession = Depends(get_db)):
    return await _cotar_grupo(request, db, administrativo=True)
