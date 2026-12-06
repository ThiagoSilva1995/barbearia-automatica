from fastapi import APIRouter, Depends, Request, Query, HTTPException
from fastapi.responses import HTMLResponse, FileResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from fastapi import status
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.core.auth import require_audit_access
from app.services.auditoria_service import buscar_auditoria, resumir_auditoria
from datetime import datetime, timedelta
import pytz
from pathlib import Path

router = APIRouter(prefix="/auditoria", tags=["Auditoria"])
tz_br = pytz.timezone("America/Sao_Paulo")
templates = Jinja2Templates(directory="app/templates")


def check_admin_session(request: Request):
    """Interrompe a requisição quando o acesso à auditoria é negado."""
    return require_audit_access(request)


@router.get("", response_class=HTMLResponse)
async def pagina_auditoria(
    request: Request,
    db: AsyncSession = Depends(get_db),
    _=Depends(check_admin_session),
    dias: int = Query(default=7, ge=1, le=90),
    acao: str = Query(default=None),
    pagina: int = Query(default=1, ge=1, le=2147483647)
):
    """Página de visualização da auditoria de agendamentos"""
    
    data_fim = datetime.now(tz_br)
    data_inicio = data_fim - timedelta(days=dias)
    
    try:
        contadores_totais = await resumir_auditoria(db, data_inicio=data_inicio, data_fim=data_fim, acao=acao)
        total = sum(contadores_totais.values())
        total_paginas = max(1, (total + 499) // 500)
        pagina_efetiva = min(pagina, total_paginas)
        registros = await buscar_auditoria(
            db=db, data_inicio=data_inicio, data_fim=data_fim, acao=acao,
            limite=500, deslocamento=(pagina_efetiva - 1) * 500)
    except Exception:
        raise HTTPException(status_code=500, detail="Não foi possível carregar a auditoria.") from None
    paginacao = {"pagina": pagina_efetiva, "limite": 500, "total": total,
                 "total_paginas": total_paginas, "tem_anterior": pagina_efetiva > 1,
                 "tem_proxima": pagina_efetiva < total_paginas}

    # Contadores por tipo de ação
    contadores = {}
    for reg in registros:
        contadores[reg.acao] = contadores.get(reg.acao, 0) + 1
    
    return templates.TemplateResponse(
        "admin/auditoria.html",
        {
            "request": request,
            "registros": registros,
            "dias": dias,
            "acao": acao,
            "contadores": contadores,
            "contadores_totais": contadores_totais,
            "paginacao": paginacao,
            "tz_br": tz_br
        }
    )



@router.get("/download/{tipo}")
async def baixar_log(
    tipo: str,  # "app" ou "errors"
    request: Request,
    _=Depends(check_admin_session)
):
    """Baixa o arquivo de log atual"""
    if tipo not in {"app", "errors"}:
        raise HTTPException(status_code=400, detail="Tipo de log inválido.")
    log_file = Path("logs") / f"{tipo}.log"
    if not log_file.exists():
        return {"erro": "Arquivo não encontrado"}
    return FileResponse(
        log_file,
        media_type="text/plain",
        filename=f"{tipo}_{datetime.now(tz_br).strftime('%Y%m%d')}.log"
    )
