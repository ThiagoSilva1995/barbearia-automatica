# app/routers/admin_bloqueios.py
from datetime import datetime
import hmac
import logging
import secrets
from urllib.parse import quote_plus
from fastapi import APIRouter, Request, Depends, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select, delete
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.models.bloqueio import BloqueioHorario

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")
logger = logging.getLogger(__name__)


def _token_csrf(request: Request) -> str:
    token = request.session.get("bloqueios_csrf_token")
    if not isinstance(token, str) or len(token) < 32 or not token.isascii():
        token = secrets.token_urlsafe(32)
        request.session["bloqueios_csrf_token"] = token
    return token


def _validar_csrf(request: Request, recebido) -> None:
    esperado = request.session.get("bloqueios_csrf_token")
    if (not isinstance(esperado, str) or not isinstance(recebido, str)
            or not esperado or not esperado.isascii() or not recebido.isascii()
            or not hmac.compare_digest(esperado, recebido)):
        raise HTTPException(status_code=403, detail="Formulário inválido ou expirado. Atualize a página.")


def _erro(mensagem: str):
    return RedirectResponse(url="/admin/bloqueios?erro=" + quote_plus(mensagem), status_code=303)


async def _pagina_bloqueios(request: Request, db: AsyncSession, confirmar=None):
    try:
        bloqueios = (await db.execute(select(BloqueioHorario).order_by(BloqueioHorario.data))).scalars().all()
    except Exception:
        await db.rollback()
        logger.error("Erro ao listar bloqueios")
        raise HTTPException(status_code=500, detail="Não foi possível carregar os bloqueios.")
    return templates.TemplateResponse("admin/bloqueios.html", {
        "request": request, "bloqueios": bloqueios,
        "csrf_token": _token_csrf(request), "bloqueio_confirmar": confirmar,
    })


@router.get("/admin/bloqueios", response_class=HTMLResponse)
async def listar_bloqueios(request: Request, db: AsyncSession = Depends(get_db)):
    return await _pagina_bloqueios(request, db)


@router.post("/admin/bloqueios/adicionar")
async def adicionar_bloqueio(
    request: Request,
    db: AsyncSession = Depends(get_db),
    data: str = Form(...),
    tipo: str = Form(...),
    inicio_m: str = Form(None),
    fim_m: str = Form(None),
    inicio_t: str = Form(None),
    fim_t: str = Form(None),
    motivo: str = Form(None),
    csrf_token: str = Form(None),
):
    _validar_csrf(request, csrf_token)
    try:
        if tipo not in {"FECHADO", "SO_MANHA", "SO_TARDE", "PERSONALIZADO"}:
            raise ValueError("Tipo de bloqueio inválido.")
        try:
            data_obj = datetime.strptime(data, "%Y-%m-%d").date()
        except ValueError:
            raise ValueError("Data de bloqueio inválida.")
        try:
            horarios = [datetime.strptime(valor, "%H:%M").time() if valor else None
                        for valor in (inicio_m, fim_m, inicio_t, fim_t)]
        except ValueError:
            raise ValueError("Horário de bloqueio inválido.")
        h_im, h_fm, h_it, h_ft = horarios
        if tipo == "PERSONALIZADO":
            for inicio, fim in ((h_im, h_fm), (h_it, h_ft)):
                if (inicio is None) != (fim is None):
                    raise ValueError("Preencha início e fim de cada turno utilizado.")
                if inicio is not None and inicio >= fim:
                    raise ValueError("O início deve ser anterior ao fim do turno.")
            if h_im is None and h_it is None:
                raise ValueError("Informe ao menos um turno de funcionamento.")
            if h_fm is not None and h_it is not None and h_fm > h_it:
                raise ValueError("Os turnos personalizados não podem se sobrepor.")
        novo_bloqueio = BloqueioHorario(
            data=data_obj, tipo=tipo, horario_inicio_manha=h_im, horario_fim_manha=h_fm,
            horario_inicio_tarde=h_it, horario_fim_tarde=h_ft, motivo=motivo,
        )
        db.add(novo_bloqueio)
        await db.commit()
    except IntegrityError:
        await db.rollback()
        return _erro("Já existe um bloqueio para esta data.")
    except ValueError as exc:
        await db.rollback()
        return _erro(str(exc))
    except Exception:
        await db.rollback()
        logger.error("Erro ao adicionar bloqueio")
        return _erro("Não foi possível salvar o bloqueio.")
    return RedirectResponse(url="/admin/bloqueios?msg=sucesso", status_code=303)


@router.get("/admin/bloqueios/remover/{id}", response_class=HTMLResponse)
async def remover_bloqueio(id: int, request: Request, db: AsyncSession = Depends(get_db)):
    try:
        bloqueio = await db.get(BloqueioHorario, id)
    except Exception:
        await db.rollback()
        logger.error("Erro ao consultar bloqueio para confirmação")
        raise HTTPException(status_code=500, detail="Não foi possível carregar o bloqueio.")
    if bloqueio is None:
        raise HTTPException(status_code=404, detail="Bloqueio não encontrado.")
    return await _pagina_bloqueios(request, db, confirmar=bloqueio)


@router.post("/admin/bloqueios/remover/{id}")
async def confirmar_remocao_bloqueio(
    id: int, request: Request, db: AsyncSession = Depends(get_db), csrf_token: str = Form(None),
):
    _validar_csrf(request, csrf_token)
    try:
        result = await db.execute(delete(BloqueioHorario).where(BloqueioHorario.id == id))
        if not result.rowcount:
            await db.rollback()
            raise HTTPException(status_code=404, detail="Bloqueio não encontrado.")
        await db.commit()
    except HTTPException:
        raise
    except Exception:
        await db.rollback()
        logger.error("Erro ao remover bloqueio")
        return _erro("Não foi possível remover o bloqueio.")
    return RedirectResponse(url="/admin/bloqueios?msg=removido", status_code=303)
