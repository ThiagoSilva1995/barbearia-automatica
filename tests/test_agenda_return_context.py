"""Origem da Agenda: parâmetros de navegação sem alterar os dados da reserva."""
from exclusoes_test_support import excluir_com_csrf
from datetime import date, time
from urllib.parse import parse_qs, urlsplit
import unittest
from unittest.mock import AsyncMock, patch
from sqlalchemy import select, func
import test_auth_access as base

setUpModule = base.setUpModule
ORIGIN = {'retorno_data':'2030-02-10','retorno_barbeiro':'2'}

def location(response):
    return urlsplit(response.headers['location'])

def parameters(response):
    return parse_qs(location(response).query)

class AgendaReturnParametersTests(unittest.TestCase):
    def test_valid_parameters_are_canonical_and_business_fields_are_ignored(self):
        from app.utils.retorno_agenda import ler_retorno_agenda
        self.assertEqual(ler_retorno_agenda({'retorno_data':'2032-02-29','retorno_barbeiro':'0002',
            'data':'2020-01-01','barbeiro':'9','next':'https://invalido.invalid'}),
            {'retorno_data':'2032-02-29','retorno_barbeiro':'2'})

    def test_invalid_dates_and_professionals_are_discarded(self):
        from app.utils.retorno_agenda import ler_retorno_agenda
        for day in ('','2030-02-29','2030-2-01','20300102','0000-01-01','hoje','2030-01-02<script>',None,object()):
            self.assertEqual(ler_retorno_agenda({'retorno_data':day}),{})
        for barber in ('','0','-1','+1','1.5',' 1','١','2147483648','9'*5000,None,True,object()):
            self.assertEqual(ler_retorno_agenda({'retorno_barbeiro':barber}),{})

    def test_form_precedence_is_per_field_and_empty_means_all(self):
        from app.utils.retorno_agenda import ler_retorno_agenda
        self.assertEqual(ler_retorno_agenda(ORIGIN,{'retorno_barbeiro':''}),{'retorno_data':'2030-02-10'})
        self.assertEqual(ler_retorno_agenda(ORIGIN,{'retorno_data':'invalida'}),{'retorno_barbeiro':'2'})
        self.assertEqual(ler_retorno_agenda(ORIGIN,{'retorno_data':'2030-01-03','retorno_barbeiro':'1'}),
            {'retorno_data':'2030-01-03','retorno_barbeiro':'1'})

    def test_legacy_urls_are_exactly_preserved_without_valid_context(self):
        from app.utils.retorno_agenda import url_com_retorno_agenda
        for target in ('/agendamentos?erro=Não+encontrado','/agendamentos?msg=salvo',
            '/editar-agendamento/1?erro=Horário+indisponível','/confirmar-pagamento/1?erro=Erro+interno','/marcar-horario'):
            self.assertEqual(url_com_retorno_agenda(target,{}),target)

    def test_only_internal_destinations_are_accepted(self):
        from app.utils.retorno_agenda import url_com_retorno_agenda
        for target in ('https://invalido.invalid','//invalido.invalid','javascript:alert(1)',
            '/home','/agendamentos/../../externo','agendamentos','/\\invalido.invalid'):
            with self.assertRaises(ValueError):
                url_com_retorno_agenda(target,ORIGIN,para_agenda=True)

    def test_notice_is_preserved_and_filters_cannot_be_overridden_by_old_query(self):
        from app.utils.retorno_agenda import url_com_retorno_agenda
        target = url_com_retorno_agenda('/agendamentos?msg=A%26B&data=2000-01-01&barbeiro=9',ORIGIN,para_agenda=True)
        query = parse_qs(urlsplit(target).query)
        self.assertEqual(query,{'msg':['A&B'],'data':['2030-02-10'],'barbeiro':['2']})
        form = url_com_retorno_agenda('/editar-agendamento/1?erro=Falha',ORIGIN)
        self.assertEqual(parse_qs(urlsplit(form).query),{'erro':['Falha'],'retorno_data':['2030-02-10'],'retorno_barbeiro':['2']})

    def test_template_context_has_only_normalized_navigation_fields(self):
        from app.utils.retorno_agenda import contexto_retorno_agenda
        context = contexto_retorno_agenda({**ORIGIN,'url_retorno':'https://invalido.invalid'})
        self.assertEqual(set(context),{'retorno_data','retorno_barbeiro','query_retorno','url_retorno'})
        self.assertEqual(context['retorno_barbeiro'],2)
        self.assertEqual(context['url_retorno'],'/agendamentos?data=2030-02-10&barbeiro=2')
        self.assertEqual(contexto_retorno_agenda({})['url_retorno'],'/agendamentos')

class AgendaReturnContextTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await base.PaymentRollbackTests.asyncSetUp(self)
        sender = patch('app.services.whatsapp_service.enviar_mensagem_automatica',new=AsyncMock(return_value=True))
        self.sender = sender.start()
        self.addCleanup(sender.stop)

    async def snapshot(self):
        return await base.PaymentRollbackTests.snapshot(self)

    def assert_agenda(self,response,*,day='2030-02-10',barber='2',notice='msg'):
        self.assertEqual(response.status_code,303,response.text)
        self.assertEqual(location(response).path,'/agendamentos')
        self.assertEqual(location(response).netloc,'')
        query = parameters(response)
        self.assertEqual(query['data'],[day])
        if barber is None:
            self.assertNotIn('barbeiro',query)
        else:
            self.assertEqual(query['barbeiro'],[barber])
        self.assertIn(notice,query)
        self.assertNotIn('retorno_data',query)

    def assert_form(self,response,path):
        self.assertEqual(response.status_code,303,response.text)
        self.assertEqual(location(response).path,path)
        self.assertEqual(parameters(response)['retorno_data'],['2030-02-10'])
        self.assertEqual(parameters(response)['retorno_barbeiro'],['2'])
        self.assertIn('erro',parameters(response))
        self.assertNotIn('data',parameters(response))

    async def render_context(self,path,params):
        from app.routers import agenda
        with patch.object(agenda.templates,'TemplateResponse',wraps=agenda.templates.TemplateResponse) as render:
            response = await self.client.get(path,params=params)
        self.assertEqual(response.status_code,200,response.text)
        return render.call_args.args[1]

    async def pay(self,*,data=None,params=None):
        values = {'servico':'1','produto_id':'1','quantidade':'2'}
        values.update(data or {})
        return await self.client.post('/confirmar-pagamento/1',data=values,params=params)

    async def create(self,*,metadata=None,services='1'):
        values = {'cliente':'1','barbeiro':'1','data':'2030-01-03','hora':'09:00','servico':services}
        values.update(metadata or {})
        return await self.client.post('/marcar-horario',data=values)

    async def edit(self,*,metadata=None):
        values = {'cliente':'1','barbeiro':'1','data':'2030-01-03','hora':'10:00','servico':'2'}
        values.update(metadata or {})
        return await self.client.post('/editar-agendamento/1',data=values)

    async def test_agenda_provides_effective_origin_and_all_professionals(self):
        for params in ({'data':'2030-01-02'},{'data':'invalida'}):
            context = await self.render_context('/agendamentos',params)
            self.assertEqual(context['retorno_data'],context['data_filter'])
            self.assertIsNone(context['retorno_barbeiro'])
            self.assertEqual(context['url_retorno'],'/agendamentos?data='+context['data_filter'])
            self.assertNotIn('retorno_barbeiro',parse_qs(context['query_retorno']))

    async def test_agenda_professional_filter_is_normalized_for_navigation(self):
        context = await self.render_context('/agendamentos',{'data':'2030-01-02','barbeiro':'0001'})
        self.assertEqual(context['retorno_barbeiro'],1)
        self.assertEqual(parse_qs(context['query_retorno']),{'retorno_data':['2030-01-02'],'retorno_barbeiro':['1']})

    async def test_three_get_forms_provide_origin_without_replacing_booking_fields(self):
        for path in ('/marcar-horario','/editar-agendamento/1','/confirmar-pagamento/1'):
            context = await self.render_context(path,ORIGIN)
            self.assertEqual(context['retorno_data'],'2030-02-10')
            self.assertEqual(context['retorno_barbeiro'],2)
            self.assertEqual(context['url_retorno'],'/agendamentos?data=2030-02-10&barbeiro=2')
            if 'agendamento' in context:
                self.assertEqual(context['agendamento'].data,date(2030,1,2))
                self.assertEqual(context['agendamento'].barbeiro_id,1)

    async def test_direct_form_access_keeps_legacy_return(self):
        for path in ('/marcar-horario','/editar-agendamento/1','/confirmar-pagamento/1'):
            context = await self.render_context(path,{})
            self.assertEqual(context['url_retorno'],'/agendamentos')
            self.assertEqual(context['query_retorno'],'')

    async def test_invalid_origin_does_not_break_form_or_create_external_link(self):
        context = await self.render_context('/confirmar-pagamento/1',{
            'retorno_data':'https://invalido.invalid','retorno_barbeiro':'../2','url_retorno':'//invalido.invalid'})
        self.assertEqual(context['url_retorno'],'/agendamentos')
        self.assertIsNone(context['retorno_data'])
        self.assertIsNone(context['retorno_barbeiro'])

    async def test_create_success_returns_origin_instead_of_appointment_date(self):
        from app.models import Agendamento, Produto
        response = await self.create(metadata=ORIGIN)
        self.assert_agenda(response)
        async with self.sessions() as db:
            created = await db.scalar(select(Agendamento).where(Agendamento.id != 1))
            self.assertEqual((created.data,created.barbeiro_id),(date(2030,1,3),1))
            self.assertEqual((await db.get(Produto,1)).estoque,5)

    async def test_create_validation_failure_keeps_context_and_no_partial_write(self):
        before = await self.snapshot()
        response = await self.create(metadata=ORIGIN,services=[])
        self.assert_form(response,'/marcar-horario')
        self.assertEqual(await self.snapshot(),before)

    async def test_create_unexpected_failure_keeps_context(self):
        with patch('app.routers.agenda.criar_agendamento',new=AsyncMock(side_effect=RuntimeError('Falha fictícia'))):
            response = await self.create(metadata=ORIGIN)
        self.assert_form(response,'/marcar-horario')
        self.assertEqual(parameters(response)['erro'],['Erro interno'])

    async def test_edit_success_returns_origin_and_saves_requested_business_values(self):
        from app.models import Agendamento
        response = await self.edit(metadata=ORIGIN)
        self.assert_agenda(response)
        async with self.sessions() as db:
            booking = await db.get(Agendamento,1)
            self.assertEqual((booking.data,booking.hora,booking.barbeiro_id,booking.duracao_minutos),
                             (date(2030,1,3),time(10),1,45))

    async def test_edit_conflict_keeps_context_and_original_record(self):
        from app.models import Agendamento
        async with self.sessions() as db:
            db.add(Agendamento(cliente_id=1,barbeiro_id=1,data=date(2030,1,3),hora=time(10),duracao_minutos=30))
            await db.commit()
        before = await self.snapshot()
        response = await self.edit(metadata=ORIGIN)
        self.assert_form(response,'/editar-agendamento/1')
        self.assertEqual(await self.snapshot(),before)

    async def test_paid_edit_guard_keeps_priority_and_origin(self):
        from app.models import Agendamento
        async with self.sessions() as db:
            (await db.get(Agendamento,1)).pago = True
            await db.commit()
        before = await self.snapshot()
        response = await self.client.post('/editar-agendamento/1',data={**ORIGIN,'barbeiro':'invalido'})
        self.assert_form(response,'/editar-agendamento/1')
        self.assertIn('Agendamento pago',parameters(response)['erro'][0])
        self.assertEqual(await self.snapshot(),before)

    async def test_payment_success_and_retry_keep_origin_without_second_stock_decrease(self):
        response = await self.pay(data=ORIGIN)
        self.assert_agenda(response)
        self.assertIn('50.00',parameters(response)['msg'][0])
        state = await self.snapshot()
        self.assertTrue(state['pago'])
        self.assertEqual(state['estoque'][0],(1,3))
        retry = await self.pay(data=ORIGIN)
        self.assert_form(retry,'/confirmar-pagamento/1')
        self.assertEqual(await self.snapshot(),state)
        invalid_form = await self.client.get(retry.headers['location'])
        self.assert_agenda(invalid_form,notice='erro')

    async def test_insufficient_stock_keeps_context_and_rollback(self):
        before = await self.snapshot()
        response = await self.pay(data={**ORIGIN,'quantidade':'99'})
        self.assert_form(response,'/confirmar-pagamento/1')
        self.assertEqual(await self.snapshot(),before)

    async def test_unexpected_payment_failure_keeps_context(self):
        with patch('app.routers.agenda.confirmar_pagamento_e_baixar_estoque',new=AsyncMock(side_effect=RuntimeError('Falha fictícia'))):
            response = await self.pay(data=ORIGIN)
        self.assert_form(response,'/confirmar-pagamento/1')
        self.assertEqual(parameters(response)['erro'],['Erro interno'])

    async def test_query_is_fallback_when_post_has_no_navigation_fields(self):
        self.assert_agenda(await self.pay(params=ORIGIN))

    async def test_form_overrides_query_without_using_payment_values_as_origin(self):
        response = await self.pay(params=ORIGIN,data={'retorno_data':'2030-01-03','retorno_barbeiro':'0001'})
        self.assert_agenda(response,day='2030-01-03',barber='1')

    async def test_empty_form_professional_means_all_even_when_query_has_one(self):
        response = await self.pay(params=ORIGIN,data={'retorno_barbeiro':''})
        self.assert_agenda(response,barber=None)

    async def test_invalid_metadata_and_untrusted_urls_do_not_block_payment(self):
        response = await self.pay(data={'retorno_data':'2030-99-99','retorno_barbeiro':'2147483648',
            'url_retorno':'https://invalido.invalid','next':'//invalido.invalid'})
        self.assertEqual(response.status_code,303)
        self.assertEqual(location(response).path,'/agendamentos')
        self.assertEqual(set(parameters(response)),{'msg'})
        self.assertTrue((await self.snapshot())['pago'])

    async def test_removal_success_keeps_origin_and_stock(self):
        from app.models import Agendamento, Produto
        response = await excluir_com_csrf(self.client,'/remover-agendamento/1',params=ORIGIN)
        self.assert_agenda(response)
        async with self.sessions() as db:
            self.assertIsNone(await db.get(Agendamento,1))
            self.assertEqual((await db.get(Produto,1)).estoque,5)

    async def test_paid_or_missing_forms_and_removal_keep_origin(self):
        from app.models import Agendamento
        async with self.sessions() as db:
            (await db.get(Agendamento,1)).pago = True
            await db.commit()
        before = await self.snapshot()
        for path in ('/editar-agendamento/1','/confirmar-pagamento/1','/remover-agendamento/1',
                     '/editar-agendamento/999','/confirmar-pagamento/999','/remover-agendamento/999'):
            self.assert_agenda(await self.client.get(path,params=ORIGIN),notice='erro')
        self.assertEqual(await self.snapshot(),before)

    async def test_invalid_sessions_are_still_denied_before_effects(self):
        calls = []
        async def forbidden():
            calls.append(True)
            raise AssertionError('Banco não autorizado')
        base.application.dependency_overrides[base.database.get_db] = forbidden
        self.addCleanup(base.application.dependency_overrides.clear)
        self.client.cookies.clear()
        for path in ('/marcar-horario','/editar-agendamento/1','/confirmar-pagamento/1','/remover-agendamento/1'):
            response = await self.client.get(path,params=ORIGIN)
            self.assertEqual(response.status_code,303)
        for path in ('/marcar-horario','/editar-agendamento/1','/confirmar-pagamento/1'):
            response = await self.client.post(path,data=ORIGIN)
            self.assertEqual(response.status_code,303)
        self.assertEqual(calls,[])
