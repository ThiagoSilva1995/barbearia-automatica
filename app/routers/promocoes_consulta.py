"""Consulta autenticada opcional. Montagem somente no app descartável autorizado."""
from datetime import date, time, datetime
from fastapi import APIRouter, Request, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from sqlalchemy import select
from app.database import get_db
from app.core.cliente_auth import require_cliente_api
from app.core.auth import require_staff_api
from app.models import Agendamento, FilaEspera
from app.services.promocao_cotacao_service import Selecao, selecao_original

router=APIRouter()


async def consultar(request,db,*,cliente_id,data,hora,barbeiro,servico,agendamento_id,fila_id=None):
    modulo=getattr(request.app.state,'promocoes',None)
    if modulo is None:raise HTTPException(404,'Módulo indisponível.',headers={'Cache-Control':'no-store'})
    try:
        from app.services.promocao_admin_service import _escrita
        await _escrita(db)
        original=None;fila=None
        if fila_id is not None:
            fila=await db.scalar(select(FilaEspera).where(FilaEspera.id==fila_id,FilaEspera.proximo_cliente_id==cliente_id))
            if fila is None:raise HTTPException(404,'Oferta não encontrada.')
            if fila.status!='aguardando' or (fila.expira_em is not None and fila.expira_em<datetime.now()):
                raise HTTPException(409,'Oferta expirada ou respondida.')
            stmt=select(Agendamento).where(Agendamento.cliente_id==cliente_id,Agendamento.data==fila.horario_vago.date())
            original=await db.scalar(stmt.where(Agendamento.hora!=fila.horario_vago.time()))
            if original is None:original=await db.scalar(stmt)
            if original is None:raise HTTPException(404,'Agendamento não encontrado.')
            anterior=await selecao_original(db,original)
            selecao=Selecao(cliente_id,anterior.barbeiro_id,anterior.data,fila.horario_vago.time(),anterior.servico_ids)
        else:
            if agendamento_id is not None:
                stmt=select(Agendamento).where(Agendamento.id==agendamento_id)
                if request.url.path.startswith('/cliente/'):
                    stmt=stmt.where(Agendamento.cliente_id==cliente_id)
                original=await db.scalar(stmt)
                if original is None:raise HTTPException(404,'Agendamento não encontrado.')
            selecao=Selecao(cliente_id,barbeiro,data,hora,tuple(servico))
        ator,nonce=modulo.identidade(request)
        result=await modulo.cotar(db,selecao,ator,nonce,original=original,fila=fila)
        return JSONResponse(result.publico,headers={'Cache-Control':'no-store'})
    except HTTPException:
        await db.rollback();raise
    except ValueError as exc:
        await db.rollback();raise HTTPException(422,str(exc),headers={'Cache-Control':'no-store'}) from None
    except Exception:
        await db.rollback();raise HTTPException(503,'Não foi possível consultar os preços.',headers={'Cache-Control':'no-store'}) from None


@router.get('/cliente/promocoes-aplicaveis')
async def cliente(request:Request,cliente_id:int=Depends(require_cliente_api),db=Depends(get_db),
    data:date|None=None,hora:time|None=None,barbeiro:int|None=Query(None,ge=1,le=2147483647),
    servico:list[int]=Query(default=[]),agendamento_id:int|None=Query(None,ge=1,le=2147483647),
    fila_id:int|None=Query(None,ge=1,le=2147483647)):
    return await consultar(request,db,cliente_id=cliente_id,data=data,hora=hora,barbeiro=barbeiro,
                           servico=servico,agendamento_id=agendamento_id,fila_id=fila_id)


@router.get('/api/agendamentos/promocoes/cotacao',dependencies=[Depends(require_staff_api)])
async def equipe(request:Request,db=Depends(get_db),cliente:int=Query(...,ge=1,le=2147483647),
    data:date|None=None,hora:time|None=None,barbeiro:int|None=Query(None,ge=1,le=2147483647),
    servico:list[int]=Query(default=[]),agendamento_id:int|None=Query(None,ge=1,le=2147483647)):
    return await consultar(request,db,cliente_id=cliente,data=data,hora=hora,barbeiro=barbeiro,
                           servico=servico,agendamento_id=agendamento_id)
