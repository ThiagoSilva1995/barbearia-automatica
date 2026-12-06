"""Contrato público de clique final: HTTP real em app/banco descartáveis, sem navegador."""
from datetime import date,time,datetime,timezone
from decimal import Decimal
import unittest
from unittest.mock import patch,AsyncMock
from sqlalchemy import select,update,event
from promotion_phase2_support import Phase2Fixtures
import test_auth_access as base
setUpModule=base.setUpModule

class OneClickFixtures(Phase2Fixtures):
    async def prepare_public(self):
        await self.preparar_fase2()
        from app.models import Servico
        from app.services.promocao_service import RegraPromocao
        from app.services.promocao_admin_service import salvar_promocao
        async with self.sessions() as db:
            await db.execute(update(Servico).where(Servico.id==1).values(preco=Decimal('80')))
            self.promo=await salvar_promocao(db,RegraPromocao(self.promo.id,'Oferta Fictícia40','SERVICO','PRECO_FIXO',Decimal('40'),servico_ids=(1,)),
                identifier=self.promo.id,chave=self.promo.chave,versao=1)
            await db.commit()
        self.set_role('cliente')
        self.sent_create=AsyncMock();self.sent_edit=AsyncMock()
        for path,replacement in (('app.routers.cliente_publico.enviar_notificacoes_agendamento',self.sent_create),
                                  ('app.routers.cliente_publico.enviar_notificacoes_alteracao',self.sent_edit)):
            patched=patch(path,new=replacement);patched.start();self.addCleanup(patched.stop)
        self.requests=[]
        @self.phase_app.middleware('http')
        async def count(request,call_next):
            self.requests.append((request.method,request.url.path));return await call_next(request)

    async def seed_guarantee(self):
        from app.services.promocao_cotacao_service import Selecao
        from app.services.promocao_admin_service import snapshot_do_resultado
        async with self.sessions() as db:
            terms=await self.phase_app.state.promocoes.cotar(db,Selecao(1,1,date(2030,1,2),time(9),(1,)),'cliente:1','f'*43)
            root=snapshot_do_resultado(terms.resultado,agendamento_id=1,revisao=1,data=date(2030,1,2),hora=time(9),
                barbeiro_id=1,barbeiro_nome='Fictício',garantida_em=datetime.now(timezone.utc))
            db.add(root);await db.commit();return root.id

    async def final_click(self,q=None,*,edit=False,hour='10:00',fields=None):
        data={'data':'2030-01-02','barbeiro':'1','hora':hour,'servico':['1']}
        if q:data.update(self.accepted(q))
        if fields:data.update(fields)
        return await self.phase_client.post('/cliente/editar/1' if edit else '/cliente/agendar/confirmar',
            data=data,headers={'X-Promocoes-Resposta':'destino-v1'})

    async def state(self):
        from app.models import Agendamento
        from app.models.servico import agendamento_servico
        from app.models.promocao import SnapshotPromocoes
        async with self.sessions() as db:
            bookings=[tuple(row) for row in (await db.execute(select(Agendamento.id,Agendamento.cliente_id,Agendamento.barbeiro_id,
                Agendamento.data,Agendamento.hora,Agendamento.duracao_minutos,Agendamento.pago,Agendamento.is_confirmed).order_by(Agendamento.id))).all()]
            services=[tuple(row) for row in (await db.execute(select(agendamento_servico).order_by(agendamento_servico.c.agendamento_id,agendamento_servico.c.servico_id))).all()]
            roots=[tuple(row) for row in (await db.execute(select(SnapshotPromocoes.id,SnapshotPromocoes.agendamento_id,
                SnapshotPromocoes.revisao,SnapshotPromocoes.vigente,SnapshotPromocoes.valor_bruto,SnapshotPromocoes.valor_liquido)
                .order_by(SnapshotPromocoes.agendamento_id,SnapshotPromocoes.revisao))).all()]
        return bookings,services,roots

    def navigates(self,response):
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(response.json()['codigo'],'navegar')
        self.assertNotIn('erro=',response.json()['destino'])
        self.assertNotIn('location',response.headers)
        self.assertTrue(response.json()['destino'].startswith('/cliente/meus-agendamentos'))

class OneClickCases:
    async def test_one_final_post_creates_booking_and_guaranteed40(self):
        q=await self.quote();self.assertFalse(q['estimativa']);self.assertEqual(q['liquido'],'40.00')
        self.requests.clear();response=await self.final_click(q);self.navigates(response)
        self.assertEqual(self.requests,[('POST','/cliente/agendar/confirmar')])
        roots=await self.snapshots();self.assertEqual(len(roots),1)
        self.assertEqual((roots[0].id,roots[0].valor_liquido),(q['cotacao_id'],Decimal('40')))
        self.sent_create.assert_awaited_once();self.sent_edit.assert_not_awaited()

    async def test_one_final_post_reschedules_and_replaces_snapshot_atomically(self):
        old=await self.seed_guarantee();q=await self.quote(agendamento_id=1)
        self.requests.clear();response=await self.final_click(q,edit=True);self.navigates(response)
        self.assertEqual(self.requests,[('POST','/cliente/editar/1')]);self.assertEqual((await self.booking()).hora,time(10))
        roots=await self.snapshots(1)
        self.assertEqual([(r.id,r.revisao,r.vigente,r.valor_liquido) for r in roots],
            [(old,1,False,Decimal('40')),(q['cotacao_id'],2,True,Decimal('40'))])
        self.sent_edit.assert_awaited_once();self.sent_create.assert_not_awaited()

    async def test_create_409_keeps_booking_empty_until_next_explicit_final_click(self):
        from app.models import Servico
        q=await self.quote();before=await self.state()
        async with self.sessions() as db:
            await db.execute(update(Servico).where(Servico.id==1).values(preco=Decimal('100')));await db.commit()
        self.requests.clear();response=await self.final_click(q)
        self.assertEqual(response.status_code,409,response.text);self.assertEqual(response.json()['codigo'],'cotacao_desatualizada')
        self.assertEqual(await self.state(),before);self.sent_create.assert_not_awaited()
        self.assertEqual(self.requests,[('POST','/cliente/agendar/confirmar')])
        self.assertNotIn('destino',response.json());self.assertNotIn('location',response.headers)
        fresh=response.json()['cotacao'];self.assertEqual((fresh['bruto'],fresh['liquido']),('100.00','40.00'))
        self.navigates(await self.final_click(fresh))
        root=(await self.snapshots())[0];self.assertEqual((root.id,root.valor_bruto,root.valor_liquido),(fresh['cotacao_id'],Decimal('100'),Decimal('40')))
        self.assertEqual(len(self.requests),2);self.sent_create.assert_awaited_once()

    async def test_reschedule_409_preserves_original_guarantee_until_new_click(self):
        from app.services.promocao_admin_service import definir_estado
        old=await self.seed_guarantee();q=await self.quote(agendamento_id=1);before=await self.state()
        async with self.sessions() as db:
            await definir_estado(db,self.promo.id,chave=self.promo.chave,versao=2,ativa=False);await db.commit()
        self.requests.clear();response=await self.final_click(q,edit=True)
        self.assertEqual(response.status_code,409,response.text);self.assertEqual(await self.state(),before)
        self.assertEqual(self.requests,[('POST','/cliente/editar/1')]);self.sent_edit.assert_not_awaited()
        fresh=response.json()['cotacao'];self.assertEqual(fresh['liquido'],'80.00')
        self.navigates(await self.final_click(fresh,edit=True))
        roots=await self.snapshots(1)
        self.assertEqual([(r.id,r.vigente,r.valor_liquido) for r in roots],[(old,False,Decimal('40')),(fresh['cotacao_id'],True,Decimal('80'))])
        self.assertEqual((await self.booking()).hora,time(10));self.sent_edit.assert_awaited_once()

    async def test_estimate_missing_acceptance_bad_token_session_and_expiry_are_rejected(self):
        q=await self.quote();estimate=await self.quote(hora=None);before=await self.state()
        self.assertTrue(estimate['estimativa']);self.assertIsNone(estimate['cotacao_token'])
        modulo=self.phase_app.state.promocoes
        with patch('itsdangerous.timed.TimestampSigner.get_timestamp',return_value=0):
            expired=modulo.signer.dumps(modulo.signer.loads(q['cotacao_token']))
        for fields,hour in (({'promocoes_cotacao':'','promocoes_aceite':'1'},'10:00'),
                            ({'promocoes_cotacao':q['cotacao_token'],'promocoes_aceite':'0'},'10:00'),
                            ({'promocoes_cotacao':q['cotacao_token']+'x','promocoes_aceite':'1'},'10:00'),
                            ({'promocoes_cotacao':expired,'promocoes_aceite':'1'},'10:00'),
                            ({'promocoes_cotacao':q['cotacao_token'],'promocoes_aceite':'1'},'11:00')):
            response=await self.final_click(fields=fields,hour=hour)
            self.assertEqual(response.status_code,409,response.text);self.assertEqual(await self.state(),before)
        self.set_role('cliente');response=await self.final_click(q)
        self.assertEqual(response.status_code,409,response.text);self.assertEqual(await self.state(),before)
        self.sent_create.assert_not_awaited();self.sent_edit.assert_not_awaited()

    async def test_snapshot_failure_rolls_back_public_creation_and_reschedule(self):
        await self.seed_guarantee();before=await self.state()
        for edit,hour in ((False,'10:00'),(True,'11:00')):
            q=await self.quote(hora=hour,agendamento_id=1 if edit else None)
            def fail(conn,cursor,statement,parameters,context,executemany):
                if statement.lstrip().upper().startswith('INSERT INTO AGENDAMENTO_PROMOCOES_SNAPSHOT'):
                    raise RuntimeError('Falha de snapshot fictícia')
            event.listen(self.engine.sync_engine,'before_cursor_execute',fail)
            try:response=await self.final_click(q,edit=edit,hour=hour)
            finally:event.remove(self.engine.sync_engine,'before_cursor_execute',fail)
            self.assertEqual(response.status_code,200,response.text);self.assertIn('erro=',response.json()['destino'])
            self.assertEqual(await self.state(),before)
        self.sent_create.assert_not_awaited();self.sent_edit.assert_not_awaited()

    async def test_equivalent_edit_keeps40_without_repricing_or_extra_acceptance(self):
        from app.models import Servico
        from app.services.promocao_admin_service import definir_estado
        old=await self.seed_guarantee()
        async with self.sessions() as db:
            await definir_estado(db,self.promo.id,chave=self.promo.chave,versao=2,ativa=False)
            await db.execute(update(Servico).where(Servico.id==1).values(preco=Decimal('200')));await db.commit()
        q=await self.quote(agendamento_id=1,hora='09:00');self.assertTrue(q['garantia_preservada']);self.assertEqual(q['liquido'],'40.00')
        before=await self.state();self.navigates(await self.final_click(edit=True,hour='09:00'))
        self.assertEqual(await self.state(),before);self.assertEqual((await self.snapshots(1))[0].id,old)

    async def test_repeated_final_post_does_not_create_duplicate_or_send_again(self):
        q=await self.quote();self.navigates(await self.final_click(q));after=await self.state()
        response=await self.final_click(q)
        self.assertEqual(response.status_code,200,response.text);self.assertIn('erro=',response.json()['destino'])
        self.assertEqual(await self.state(),after);self.sent_create.assert_awaited_once()

    async def test_disabled_mode_keeps_legacy303_without_optional_queries(self):
        del self.phase_app.state.promocoes
        statements=[]
        def watch(conn,cursor,statement,parameters,context,executemany):statements.append(statement.lower())
        event.listen(self.engine.sync_engine,'before_cursor_execute',watch)
        try:response=await self.final_click()
        finally:event.remove(self.engine.sync_engine,'before_cursor_execute',watch)
        self.assertEqual(response.status_code,303,response.text);self.assertNotIn('erro=',response.headers['location'])
        self.assertFalse(any('promoco' in sql for sql in statements));self.assertEqual(await self.snapshots(),[])
        self.sent_create.assert_awaited_once()

class ClientOneClickTests(OneClickCases,OneClickFixtures,unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await base.PaymentRollbackTests.asyncSetUp(self)
        await self.prepare_public()
