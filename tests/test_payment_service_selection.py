"""Pagamento legado recusa serviço ausente sem efeitos; SQLite descartável."""
from decimal import Decimal
from urllib.parse import parse_qs, urlsplit
import unittest
from sqlalchemy import delete, event, select
import test_auth_access as base

setUpModule=base.setUpModule

class PaymentServiceSelectionTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):await base.PaymentRollbackTests.asyncSetUp(self)

    async def state(self):
        from app.models import Agendamento,Produto
        from app.models.servico import agendamento_servico
        from app.models.produto import agendamento_produto
        async with self.sessions() as db:
            return [[tuple(r) for r in (await db.execute(select(t).order_by(*t.primary_key.columns))).all()]
                for t in (Agendamento.__table__,Produto.__table__,agendamento_servico,agendamento_produto)]

    async def pay(self,services,*,api=False):
        if api:
            return await self.client.post('/api/agendamentos/1/pagar',params=[
                *(('servico_ids',str(i)) for i in services),('produtos_qtd','{"1":2}')])
        return await self.client.post('/confirmar-pagamento/1',data={'servico':[str(i) for i in services],
            'produto_id':'1','quantidade':'2','retorno_data':'2030-02-10','retorno_barbeiro':'1'})

    async def test_html_mixed_valid_missing_selection_is_refused_without_partial_payment(self):
        before=await self.state();r=await self.pay((2,999))
        self.assertEqual(r.status_code,303,r.text)
        q=parse_qs(urlsplit(r.headers['location']).query)
        self.assertIn('não foram encontrados',q.get('erro',[''])[0])
        self.assertEqual(urlsplit(r.headers['location']).path,'/confirmar-pagamento/1')
        self.assertEqual(q['retorno_data'],['2030-02-10'])
        self.assertEqual(q['retorno_barbeiro'],['1'])
        self.assertEqual(await self.state(),before)

    async def test_api_mixed_and_all_missing_selection_are_400_without_changes(self):
        for services in ((2,999),(999,),(-1,2)):
            before=await self.state();r=await self.pay(services,api=True)
            self.assertEqual(r.status_code,400,r.text)
            self.assertIn('não foram encontrados',r.json()['detail'])
            self.assertEqual(await self.state(),before)

    async def test_catalog_deleted_since_opening_payment_form_is_refused(self):
        from app.models import Servico
        self.assertEqual((await self.client.get('/confirmar-pagamento/1')).status_code,200)
        async with self.sessions() as db:
            await db.execute(delete(Servico).where(Servico.id==2));await db.commit()
        before=await self.state();r=await self.pay((1,2),api=True)
        self.assertEqual(r.status_code,400,r.text)
        self.assertEqual(await self.state(),before)

    async def test_direct_service_rejects_before_association_or_stock_writes(self):
        from app.services.agendamento_service import confirmar_pagamento_e_baixar_estoque
        statements=[]
        def capture(conn,cursor,statement,parameters,context,executemany):statements.append(statement.lower())
        before=await self.state();event.listen(self.engine.sync_engine,'before_cursor_execute',capture)
        try:
            async with self.sessions() as db:
                with self.assertRaisesRegex(ValueError,'não foram encontrados'):
                    await confirmar_pagamento_e_baixar_estoque(db,1,[1,999],{1:2})
                await db.commit()  # O serviço já desfez a falha; nada deve ficar pendente.
        finally:event.remove(self.engine.sync_engine,'before_cursor_execute',capture)
        self.assertFalse(any(s.lstrip().startswith(('insert','delete')) for s in statements),statements)
        self.assertFalse(any(s.lstrip().startswith('update produtos') for s in statements),statements)
        self.assertEqual(await self.state(),before)

    async def test_duplicates_charge_each_existing_service_once(self):
        r=await self.pay((1,2,2),api=True)
        self.assertEqual(r.status_code,200,r.text)
        state=await base.PaymentRollbackTests.snapshot(self)
        self.assertTrue(state['pago']);self.assertEqual(state['duracao'],65)
        self.assertEqual(state['servicos'],[(1,1),(1,2)])
        self.assertEqual(state['estoque'][0],(1,3))

    async def test_empty_direct_selection_keeps_existing_zero_service_rule(self):
        from app.services.agendamento_service import confirmar_pagamento_e_baixar_estoque
        async with self.sessions() as db:
            r=await confirmar_pagamento_e_baixar_estoque(db,1,[],{})
        self.assertEqual(r['total_geral'],0.0)
        state=await base.PaymentRollbackTests.snapshot(self)
        self.assertTrue(state['pago']);self.assertEqual(state['servicos'],[])
        self.assertEqual(state['duracao'],30);self.assertEqual(state['estoque'][0],(1,5))

    async def test_valid_catalog_prices_and_duration_are_used(self):
        from app.models import Servico
        async with self.sessions() as db:
            service=await db.get(Servico,2);service.preco=Decimal('45.00');service.duracao_minutos=35
            await db.commit()
        r=await self.pay((2,))
        self.assertEqual(r.status_code,303,r.text)
        self.assertIn('75.00',parse_qs(urlsplit(r.headers['location']).query)['msg'][0])
        self.assertEqual((await base.PaymentRollbackTests.snapshot(self))['duracao'],35)
