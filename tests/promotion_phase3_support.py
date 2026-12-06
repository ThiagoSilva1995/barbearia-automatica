"""Caixa/financeiro da Fase3 apenas em fixtures descartáveis."""
from datetime import date,time,datetime,timezone
from decimal import Decimal
import json
from urllib.parse import quote
from sqlalchemy import select,update
from sqlalchemy.orm import selectinload
from promotion_phase2_support import Phase2Fixtures

class Phase3Fixtures(Phase2Fixtures):
    async def preparar_caixa(self):
        await self.preparar_fase2()
        from migrar_historico_financeiro import criar_estrutura_financeira
        from app.services.promocao_caixa_service import CaixaPromocoes
        from app.routers.promocoes_caixa import router
        from app.routers import cadastros,relatorios
        from app.core.auth import require_staff_page
        from fastapi import Depends
        from fastapi.staticfiles import StaticFiles
        from app.models import Servico
        from app.services.promocao_service import RegraPromocao
        from app.services.promocao_admin_service import salvar_promocao
        async with self.engine.begin() as conn:await criar_estrutura_financeira(conn,autorizado=True)
        self.phase_app.state.promocoes_caixa=CaixaPromocoes('chave-caixa-ficticia-descartavel-mais-de32')
        self.phase_app.include_router(router)
        self.phase_app.include_router(cadastros.router,dependencies=[Depends(require_staff_page)])
        self.phase_app.include_router(relatorios.router,dependencies=[Depends(require_staff_page)])
        self.phase_app.mount('/static',StaticFiles(directory='app/static'),name='static')
        async with self.sessions() as db:
            await db.execute(update(Servico).where(Servico.id==1).values(preco=Decimal('80')))
            self.promo=await salvar_promocao(db,RegraPromocao(self.promo.id,'Reserva40','SERVICO','PRECO_FIXO',Decimal('40'),servico_ids=(1,)),
                identifier=self.promo.id,chave=self.promo.chave,versao=1)
            await db.commit()

    async def garantir(self):
        from app.services.promocao_service import calcular_promocoes,ItemPreco
        from app.services.promocao_admin_service import regra_do_modelo,vinculos_promocoes,snapshot_do_resultado
        from app.models import Agendamento,Servico
        async with self.sessions() as db:
            agd=await db.get(Agendamento,1);svc=await db.get(Servico,1)
            regra=regra_do_modelo(self.promo,(await vinculos_promocoes(db,[self.promo.id]))[self.promo.id])
            result=calcular_promocoes([ItemPreco('SERVICO',1,svc.nome,svc.preco)],[regra],data=agd.data,hora=agd.hora,barbeiro_id=1)
            root=snapshot_do_resultado(result,agendamento_id=1,revisao=1,data=agd.data,hora=agd.hora,
                barbeiro_id=1,barbeiro_nome='Profissional fictício',garantida_em=datetime.now(timezone.utc))
            db.add(root);await db.commit();return root.id

    async def cotar(self,*,services=(1,),products=None,retirar=False,motivo=''):
        products={} if products is None else products
        params=[('produtos_qtd',json.dumps(products)),('retirada_garantia','1' if retirar else '0'),('motivo_retirada',motivo)]
        if services is not None:
            params.extend([('servicos_explicitos','1'),*(('servico_ids',str(i)) for i in services)])
        r=await self.phase_client.get('/api/agendamentos/1/promocoes-caixa',params=params)
        self.assertEqual(r.status_code,200,r.text);return r.json()

    async def pagar(self,q=None,*,api=False,services=(1,),products=None,retirar=False,motivo='',extra=None):
        products={} if products is None else products
        if api:
            headers={'X-Promocoes-Retirada-Garantia':'1' if retirar else '0','X-Promocoes-Motivo-Retirada':quote(motivo)}
            if q:headers.update({'X-Promocoes-Caixa-Cotacao':q['caixa_cotacao'],'X-Promocoes-Caixa-Aceite':'1'})
            return await self.phase_client.post('/api/agendamentos/1/pagar',params=[*(('servico_ids',str(i)) for i in services),
                ('produtos_qtd',json.dumps(products))],headers=headers)
        data={'servico':[str(i) for i in services],'produto_id':[str(i) for i in products],
            'quantidade':[str(i) for i in products.values()],'retirada_garantia':'1' if retirar else '0','motivo_retirada':motivo}
        if q:data.update(caixa_cotacao=q['caixa_cotacao'],caixa_aceite='1')
        if extra:data.update(extra)
        return await self.phase_client.post('/confirmar-pagamento/1',data=data)

    async def registro(self):
        from app.models.pagamento_registrado import PagamentoRegistrado
        async with self.sessions() as db:
            return await db.scalar(select(PagamentoRegistrado).options(selectinload(PagamentoRegistrado.itens)))

    async def regra(self,regra):
        from app.services.promocao_admin_service import salvar_promocao
        async with self.sessions() as db:
            obj=await salvar_promocao(db,regra);await db.commit();return obj.id

    async def estado(self):
        from app.models import Produto
        from app.models.pagamento_registrado import PagamentoRegistrado
        from sqlalchemy import func
        agd=await self.booking()
        async with self.sessions() as db:
            estoque=list((await db.execute(select(Produto.id,Produto.estoque).order_by(Produto.id))).all())
            count=await db.scalar(select(func.count()).select_from(PagamentoRegistrado))
        return agd.pago,agd.is_confirmed,estoque,count
