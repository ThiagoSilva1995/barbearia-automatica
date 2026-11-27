from fastapi import APIRouter, Depends, HTTPException, status, Request, Query
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.services.notificacao_service import NotificacaoService
from typing import Optional
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/notificacoes", tags=["🔔 Notificações"])
templates = Jinja2Templates(directory="app/templates")


@router.get("/", response_class=HTMLResponse)
async def notificacoes_page(request: Request, db: AsyncSession = Depends(get_db),
                            pagina: int = Query(1, ge=1, le=2147483647)):
    """Página completa de notificações"""
    # A sessão e os três papéis são verificados pela dependência central do router.
    try:
        resultado = await NotificacaoService.paginar_notificacoes(db, pagina=pagina, limite=100)
        notificacoes = resultado["notificacoes"]
    except Exception:
        logger.error("Erro ao carregar a página de notificações")
        raise HTTPException(status_code=500, detail="Não foi possível carregar as notificações.")
    
    return templates.TemplateResponse(
        "notificacoes.html",
        {
            "request": request,
            "notificacoes": notificacoes,
            "paginacao": resultado["paginacao"],
            "user": {"name": request.session.get("user_name") or "Equipe",
                     "role": request.session.get("user_role")},
        }
    )


@router.get("/api/notificacoes")
async def api_listar_notificacoes(
    limite: int = Query(10, ge=1, le=200),
    pagina: Optional[int] = Query(None, ge=1, le=2147483647),
    apenas_nao_lidas: bool = False,
    tipo: Optional[str] = None,
    db: AsyncSession = Depends(get_db)
):
    """API: Lista notificações"""
    try:
        paginacao = None
        if pagina is None:
            # O polling existente mantém seu contrato e não acrescenta COUNT.
            notificacoes = await NotificacaoService.listar_notificacoes(
                db, limite=limite, apenas_nao_lidas=apenas_nao_lidas, tipo=tipo)
        else:
            resultado = await NotificacaoService.paginar_notificacoes(
                db, pagina=pagina, limite=limite, apenas_nao_lidas=apenas_nao_lidas, tipo=tipo)
            notificacoes, paginacao = resultado["notificacoes"], resultado["paginacao"]

        return {
            "sucesso": True,
            **({"paginacao": paginacao} if paginacao is not None else {}),
            "notificacoes": [
                {
                    "id": n.id,
                    "tipo": n.tipo,
                    "titulo": n.titulo,
                    "mensagem": n.mensagem,
                    "icone": n.icone,
                    "cor": n.cor,
                    "link": n.link,
                    "agendamento_id": n.agendamento_id,
                    "data_agendamento": n.data_agendamento,
                    "lida": n.lida,
                    "criada_em": n.criada_em.isoformat() if n.criada_em else None,
                    "lida_em": n.lida_em.isoformat() if n.lida_em else None,
                }
                for n in notificacoes
            ]
        }
    except Exception as e:
        logger.error("Erro ao listar notificações")
        return {"sucesso": False, "erro": "Não foi possível listar as notificações."}


@router.get("/api/notificacoes/nao-lidas")
async def api_contar_nao_lidas(db: AsyncSession = Depends(get_db)):
    """API: Conta notificações não lidas"""
    try:
        count = await NotificacaoService.contar_nao_lidas(db)
        return {"sucesso": True, "count": count}
    except Exception as e:
        logger.error("Erro ao contar notificações não lidas")
        return {"sucesso": False, "count": 0}


@router.post("/api/notificacoes/{notificacao_id}/ler")
async def api_marcar_como_lida(
    notificacao_id: int,
    db: AsyncSession = Depends(get_db)
):
    """API: Marca uma notificação como lida"""
    try:
        sucesso = await NotificacaoService.marcar_como_lida(db, notificacao_id)
        if sucesso:
            return {"sucesso": True, "mensagem": "Notificação marcada como lida"}
        else:
            raise HTTPException(status_code=400, detail="Erro ao marcar como lida")
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Erro ao marcar notificação como lida")
        raise HTTPException(status_code=500, detail="Não foi possível concluir a operação de notificação.")


@router.post("/api/notificacoes/ler-todas")
async def api_marcar_todas_como_lidas(db: AsyncSession = Depends(get_db)):
    """API: Marca todas as notificações como lidas"""
    try:
        sucesso = await NotificacaoService.marcar_todas_como_lidas(db)
        if sucesso:
            return {"sucesso": True, "mensagem": "Todas as notificações marcadas como lidas"}
        else:
            raise HTTPException(status_code=400, detail="Erro ao marcar todas como lidas")
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Erro ao marcar todas como lidas")
        raise HTTPException(status_code=500, detail="Não foi possível concluir a operação de notificação.")


@router.delete("/api/notificacoes/{notificacao_id}")
async def api_excluir_notificacao(
    notificacao_id: int,
    db: AsyncSession = Depends(get_db)
):
    """API: Exclui uma notificação"""
    try:
        sucesso = await NotificacaoService.excluir_notificacao(db, notificacao_id)
        if sucesso:
            return {"sucesso": True, "mensagem": "Notificação excluída"}
        else:
            raise HTTPException(status_code=400, detail="Erro ao excluir notificação")
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Erro ao excluir notificação")
        raise HTTPException(status_code=500, detail="Não foi possível concluir a operação de notificação.")


@router.post("/api/notificacoes/limpar-antigas")
async def api_limpar_antigas(
    dias: int = Query(30, ge=1, le=3650),
    db: AsyncSession = Depends(get_db)
):
    """API: Limpa notificações antigas"""
    try:
        quantidade = await NotificacaoService.limpar_notificacoes_antigas(db, dias)
        return {
            "sucesso": True, 
            "mensagem": f"{quantidade} notificações antigas removidas",
            "quantidade": quantidade
        }
    except Exception as e:
        logger.error("Erro ao limpar notificações antigas")
        raise HTTPException(status_code=500, detail="Não foi possível concluir a operação de notificação.")
