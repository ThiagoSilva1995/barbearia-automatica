"""Filtro de profissional da Agenda: entrada inválida não deve causar 500."""
import unittest
from urllib.parse import parse_qs,urlsplit
from unittest.mock import patch
from sqlalchemy import event
import test_auth_access as base

setUpModule=base.setUpModule

class AgendaProfessionalFilterTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await base.PaymentRollbackTests.asyncSetUp(self)
        from app.models import Barbeiro,Agendamento
        from datetime import date,time
        async with self.sessions() as db:
            db.add(Barbeiro(id=2,nome='Outro profissional fictício',telefone='5500000000002'))
            await db.flush()
            db.add(Agendamento(id=2,cliente_id=1,barbeiro_id=2,data=date(2030,1,2),hora=time(10),duracao_minutos=30,pago=False))
            await db.commit()

    async def context(self,value=None):
        from app.routers import agenda
        params={'data':'2030-01-02'}
        if value is not None:params['barbeiro']=value
        with patch.object(agenda.templates,'TemplateResponse',wraps=agenda.templates.TemplateResponse) as render:
            response=await self.client.get('/agendamentos',params=params)
        self.assertEqual(response.status_code,200,response.text)
        return render.call_args.args[1]

    async def test_invalid_text_and_out_of_range_ids_fall_back_to_all(self):
        for value in ('abc','1.5','-1','0','2147483648','9223372036854775808','9'*5000,'   '):
            with self.subTest(value=value[:30]):
                c=await self.context(value)
                self.assertEqual([b.id for b in c['agendamentos']],[1,2])
                self.assertIsNone(c['barbeiro_selecionado'])
                self.assertIsNone(c['retorno_barbeiro'])
                self.assertNotIn('barbeiro',parse_qs(urlsplit(c['url_retorno']).query))

    async def test_existing_integer_forms_keep_the_same_professional(self):
        for value in ('1','0001','+1',' 1 ','١'):
            c=await self.context(value)
            self.assertEqual([b.id for b in c['agendamentos']],[1])
            self.assertEqual((c['barbeiro_selecionado'],c['retorno_barbeiro']),(1,1))
            self.assertEqual(parse_qs(c['query_retorno'])['retorno_barbeiro'],['1'])

    async def test_second_professional_and_return_context_are_preserved(self):
        c=await self.context('2')
        self.assertEqual([b.id for b in c['agendamentos']],[2])
        self.assertEqual(c['barbeiro_selecionado'],2)
        self.assertEqual(c['url_retorno'],'/agendamentos?data=2030-01-02&barbeiro=2')

    async def test_valid_but_missing_professional_still_has_empty_result(self):
        c=await self.context('999')
        self.assertEqual(c['agendamentos'],[])
        self.assertEqual(c['barbeiro_selecionado'],999)

    async def test_missing_and_empty_filter_keep_all(self):
        for value in (None,''):
            c=await self.context(value)
            self.assertEqual(len(c['agendamentos']),2)
            self.assertIsNone(c['barbeiro_selecionado'])

    async def test_invalid_filter_uses_only_select_without_changes(self):
        before=await base.PaymentRollbackTests.snapshot(self)
        statements=[]
        def capture(conn,cursor,statement,parameters,context,executemany):statements.append(statement)
        event.listen(self.engine.sync_engine,'before_cursor_execute',capture)
        try:await self.context('inválido')
        finally:event.remove(self.engine.sync_engine,'before_cursor_execute',capture)
        self.assertTrue(statements)
        self.assertTrue(all(s.lstrip().upper().startswith('SELECT') for s in statements))
        self.assertEqual(await base.PaymentRollbackTests.snapshot(self),before)

    async def test_unauthorized_session_is_rejected_before_database(self):
        calls=[]
        async def forbidden():calls.append(True);raise AssertionError('Banco não autorizado')
        base.application.dependency_overrides[base.database.get_db]=forbidden
        self.addCleanup(base.application.dependency_overrides.clear)
        self.client.cookies.clear()
        r=await self.client.get('/agendamentos',params={'barbeiro':'inválido'})
        self.assertEqual(r.status_code,303)
        self.assertEqual(r.headers['location'],'/login')
        self.assertEqual(calls,[])
