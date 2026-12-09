"""Cotação do caixa somente no app descartável; não montada no main/local_dev."""
from typing import Literal
from fastapi import APIRouter,Request,Depends,HTTPException,Query
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from app.database import get_db
from app.core.auth import require_staff_api
from app.models import Agendamento
from app.models.produto import agendamento_produto
from app.services.agendamento_service import bloquear_remarcacao_agendamento
from app.services.promocao_integracao import caixa_do_request,erro_caixa
from app.services.promocao_caixa_service import ler_produtos_json

router=APIRouter(dependencies=[Depends(require_staff_api)])

@router.get('/api/agendamentos/{agendamento_id}/promocoes-caixa')
async def cotar_caixa(agendamento_id:int,request:Request,db=Depends(get_db),
    servico_ids:list[int]|None=Query(None),produtos_qtd:str|None=None,
    servicos_explicitos:Literal["0","1"]="0"):
    if getattr(request.app.state,'promocoes_caixa',None) is None:
        raise HTTPException(404,'Módulo indisponível.',headers={'Cache-Control':'no-store'})
    try:
        opcoes={'retirada_garantia':request.query_params.get('retirada_garantia','0'),
                'motivo_retirada':request.query_params.get('motivo_retirada','')}
        writer=caixa_do_request(request,opcoes,exigir_aceite=False)
        await writer.bloquear(db)
        await bloquear_remarcacao_agendamento(db,agendamento_id)
        agd=await db.scalar(select(Agendamento).where(Agendamento.id==agendamento_id)
            .options(selectinload(Agendamento.barbeiro),selectinload(Agendamento.servicos)))
        if agd is None:raise HTTPException(404,'Agendamento não encontrado.')
        ids=servico_ids if servico_ids is not None else ([] if servicos_explicitos=="1" else [s.id for s in agd.servicos])
        produtos=ler_produtos_json(produtos_qtd) if produtos_qtd is not None else dict((await db.execute(
            select(agendamento_produto.c.produto_id,agendamento_produto.c.quantidade).where(agendamento_produto.c.agendamento_id==agd.id))).all())
        prep=await writer.preparar(db,agd,ids,produtos)
        return JSONResponse(prep.publico,headers={'Cache-Control':'no-store'})
    except HTTPException:
        await db.rollback();raise
    except ValueError as exc:
        await db.rollback();response=erro_caixa(exc)
        if response is not None:return response
        raise HTTPException(422,str(exc),headers={'Cache-Control':'no-store'}) from None
    except Exception:
        await db.rollback();raise HTTPException(503,'Não foi possível consultar os valores do caixa.',headers={'Cache-Control':'no-store'}) from None
