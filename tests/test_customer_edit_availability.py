"""Consulta pública da edição: ASGI, SQLite descartável e rede bloqueada."""
from datetime import date, time
import unittest
from unittest.mock import AsyncMock, patch
from sqlalchemy import event, select
import test_auth_access as base

setUpModule = base.setUpModule
PATH = '/cliente/editar/{}/horarios-disponiveis'

class CustomerEditAvailabilityTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await base.PaymentRollbackTests.asyncSetUp(self)
        self.session({'cliente_id':1,'cliente_autenticado':True})

    def session(self, data):
        self.client.cookies.clear()
        if data is not None:
            self.client.cookies.set('session',base.session_cookie(data),domain='testserver.local',path='/')

    async def query(self, *, booking=1, day='2030-01-02', barber=1, services=(1,), extra=()):
        params = [('data',day),('barbeiro',str(barber))]
        params.extend(('servico',str(item)) for item in services)
        params.extend(extra)
        return await self.client.get(PATH.format(booking),params=params)

    async def slots(self, **kwargs):
        response = await self.query(**kwargs)
        self.assertEqual(response.status_code,200,response.text)
        return response.json()['horarios_disponiveis']

    async def change(self, **changes):
        from app.models import Agendamento
        async with self.sessions() as db:
            booking = await db.get(Agendamento,1)
            for key,value in changes.items():
                setattr(booking,key,value)
            await db.commit()

    async def professional(self):
        from app.models import Barbeiro
        async with self.sessions() as db:
            db.add(Barbeiro(id=2,nome='Outro profissional fictício',telefone='5500000000002'))
            await db.commit()

    async def booking(self, *, day='2030-01-02', hour='10:00', duration=20, barber=1):
        from app.models import Agendamento
        async with self.sessions() as db:
            booking = Agendamento(cliente_id=1,barbeiro_id=barber,data=date.fromisoformat(day),
                hora=time.fromisoformat(hour),duracao_minutos=duration,pago=False,is_confirmed=False)
            db.add(booking)
            await db.commit()
            return booking.id

    async def test_contract_excludes_only_own_origin(self):
        response = await self.query()
        self.assertEqual(response.status_code,200,response.text)
        body = response.json()
        self.assertEqual(set(body),{'agendamento_id','data','barbeiro_id','servico_ids',
            'duracao_minutos','passo_minutos','buffer_minutos','horarios_disponiveis'})
        self.assertEqual((body['agendamento_id'],body['barbeiro_id'],body['servico_ids']), (1,1,[1]))
        self.assertEqual((body['duracao_minutos'],body['passo_minutos'],body['buffer_minutos']),(20,10,10))
        self.assertEqual(response.headers['cache-control'],'no-store')
        self.assertIn('09:00',body['horarios_disponiveis'])
        self.assertEqual(body['horarios_disponiveis'],sorted(set(body['horarios_disponiveis'])))
        self.assertNotIn('cliente',body)
        self.assertNotIn('telefone',body)

    async def test_invalid_sessions_fail_before_database_even_without_valid_query(self):
        calls = []
        async def forbidden():
            calls.append(True)
            raise AssertionError('Banco não deve ser consultado')
        base.application.dependency_overrides[base.database.get_db] = forbidden
        self.addCleanup(base.application.dependency_overrides.clear)
        for data in (None,{'cliente_id':1},{'cliente_id':1,'cliente_autenticado':False},
            {'cliente_id':1,'cliente_autenticado':'true'}, {'cliente_id':True,'cliente_autenticado':True},
            {'cliente_id':'1','cliente_autenticado':True},{'cliente_id':0,'cliente_autenticado':True},
            {'is_logged':True,'user_role':'admin'}):
            with self.subTest(session=data):
                self.session(data)
                for url in (PATH.format(1),PATH.format('invalido')):
                    response = await self.client.get(url)
                    self.assertEqual(response.status_code,401,response.text)
                    self.assertEqual(response.headers['cache-control'],'no-store')
        self.assertEqual(calls,[])

    async def test_missing_and_other_customer_origins_are_indistinguishable(self):
        from app.models import Cliente
        absent = await self.query(booking=999)
        async with self.sessions() as db:
            db.add(Cliente(id=2,nome='Outro cliente fictício',telefone='5500000000002',data_nascimento=date(2000,1,1)))
            await db.commit()
        await self.change(cliente_id=2)
        other = await self.query()
        self.assertEqual((absent.status_code,other.status_code),(404,404))
        self.assertEqual(absent.json(),other.json())
        self.assertEqual(other.headers['cache-control'],'no-store')

    async def test_paid_and_past_origins_are_unavailable(self):
        for changes in ({'pago':True},{'pago':False,'data':date(2000,1,1)}):
            await self.change(**changes)
            before = await base.PaymentRollbackTests.snapshot(self)
            response = await self.query(day='2030-01-03')
            self.assertEqual(response.status_code,409,response.text)
            self.assertEqual(response.headers['cache-control'],'no-store')
            self.assertEqual(await base.PaymentRollbackTests.snapshot(self),before)

    async def test_missing_or_invalid_parameters_return_422(self):
        for params in ({},{'data':'2030-01-02'},{'barbeiro':'1'},
            {'data':'2030-02-30','barbeiro':'1'},{'data':'2030-01-02','barbeiro':'0'},
            {'data':'2030-01-02','barbeiro':'abc'},{'data':'2030-01-02','barbeiro':'1','servico':'abc'},
            {'data':'2030-01-02','barbeiro':'1','servico':''}):
            response = await self.client.get(PATH.format(1),params=params)
            self.assertEqual(response.status_code,422,response.text)
        for identifier in (0,-1,'abc'):
            self.assertEqual((await self.query(booking=identifier)).status_code,422)
        for services in ((0,),(-1,),(1,0)):
            self.assertEqual((await self.query(services=services)).status_code,422)

    async def test_unknown_professional_or_any_unknown_service_is_404(self):
        for kwargs in ({'barber':999},{'services':(999,)},{'services':(1,999)}):
            response = await self.query(**kwargs)
            self.assertEqual(response.status_code,404,response.text)
            self.assertEqual(response.headers['cache-control'],'no-store')

    async def test_changed_date_recalculates_occupations(self):
        await self.booking(hour='09:10')
        await self.booking(day='2030-01-03',hour='10:00')
        self.assertNotIn('09:00',await self.slots())
        changed = await self.slots(day='2030-01-03')
        self.assertIn('09:00',changed)
        self.assertNotIn('10:00',changed)

    async def test_changed_professional_uses_only_the_selected_professional(self):
        await self.professional()
        await self.booking(hour='09:10')
        await self.booking(barber=2,hour='10:00')
        self.assertNotIn('09:00',await self.slots())
        changed = await self.slots(barber=2)
        self.assertIn('09:00',changed)
        self.assertNotIn('10:00',changed)

    async def test_services_change_duration_once_each(self):
        await self.booking(hour='10:00')
        self.assertIn('09:00',await self.slots())
        response = await self.query(services=(1,2,1))
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(response.json()['servico_ids'],[1,2])
        self.assertEqual(response.json()['duracao_minutos'],65)
        self.assertNotIn('09:00',response.json()['horarios_disponiveis'])

    async def test_no_services_uses_public_thirty_minute_fallback(self):
        await self.change(duracao_minutos=100)
        response = await self.query(services=())
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual((response.json()['servico_ids'],response.json()['duracao_minutos']),([],30))
        self.assertIn('09:00',response.json()['horarios_disponiveis'])

    async def test_nonpositive_selected_duration_keeps_public_empty_result(self):
        from app.models import Servico
        for duration in (0,-5):
            async with self.sessions() as db:
                (await db.get(Servico,1)).duracao_minutos = duration
                await db.commit()
            response = await self.query()
            self.assertEqual(response.status_code,200,response.text)
            self.assertEqual(response.json()['duracao_minutos'],duration)
            self.assertEqual(response.json()['horarios_disponiveis'],[])

    async def test_public_ten_minute_buffer_and_exact_boundary(self):
        await self.booking(hour='09:30')
        slots = await self.slots()
        self.assertIn('09:00',slots)
        self.assertNotIn('09:10',slots)
        self.assertNotIn('09:50',slots)
        self.assertIn('10:00',slots)

    async def test_client_cannot_choose_another_booking_to_exclude(self):
        other = await self.booking(hour='09:10')
        response = await self.query(extra=[('exclude_id',str(other)),('cliente_id','2')])
        self.assertEqual(response.status_code,200,response.text)
        self.assertNotIn('09:00',response.json()['horarios_disponiveis'])
        self.assertEqual(response.json()['agendamento_id'],1)

    async def test_initially_empty_closed_day_recovers_on_new_date(self):
        from app.models.bloqueio import BloqueioHorario
        async with self.sessions() as db:
            db.add(BloqueioHorario(data=date(2030,1,2),tipo='FECHADO',motivo='Fechamento fictício'))
            await db.commit()
        self.assertEqual(await self.slots(),[])
        self.assertIn('09:00',await self.slots(day='2030-01-03'))

    async def test_saturday_morning_and_sunday_closure_are_preserved(self):
        saturday = await self.slots(day='2030-01-05')
        self.assertTrue(saturday)
        self.assertTrue(all(item < '12:00' for item in saturday))
        self.assertEqual(await self.slots(day='2030-01-06'),[])

    async def test_past_target_day_has_empty_list_instead_of_false_error(self):
        response = await self.query(day='2000-01-03')
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(response.json()['horarios_disponiveis'],[])

    async def test_configured_working_hours_are_preserved(self):
        from app.models import Configuracao
        async with self.sessions() as db:
            db.add(Configuracao(admin_senha='admin-ficticio',horario_inicio_manha='10:00',
                horario_fim_manha='11:00',horario_inicio_tarde='14:00',horario_fim_tarde='15:00'))
            await db.commit()
        slots = await self.slots()
        self.assertEqual(slots[0],'10:00')
        self.assertNotIn('09:00',slots)
        self.assertNotIn('10:50',slots)
        self.assertIn('14:00',slots)
        self.assertNotIn('15:00',slots)

    async def test_duration_cannot_cross_lunch_or_closing_time(self):
        short = await self.slots()
        long = await self.slots(services=(1,2))
        self.assertIn('11:00',short)
        self.assertNotIn('11:00',long)
        self.assertNotIn('12:00',long)
        self.assertIn('17:20',long)
        self.assertNotIn('17:30',long)

    async def test_saved_minute_outside_grid_is_offered_if_valid(self):
        await self.change(hora=time(9,7))
        slots = await self.slots()
        self.assertIn('09:07',slots)
        self.assertEqual(slots,sorted(set(slots)))

    async def test_saved_minute_is_revalidated_after_service_change(self):
        await self.change(hora=time(9,7))
        await self.booking(hour='09:40')
        self.assertIn('09:07',await self.slots())
        self.assertNotIn('09:07',await self.slots(services=(2,)))

    async def test_saved_minute_is_not_carried_to_another_day_or_professional(self):
        await self.change(hora=time(9,7))
        await self.professional()
        self.assertNotIn('09:07',await self.slots(day='2030-01-03'))
        self.assertNotIn('09:07',await self.slots(barber=2))

    async def test_previous_date_occupation_keeps_its_duration_and_buffer(self):
        await self.booking(day='2030-01-01',hour='23:30',duration=600)
        slots = await self.slots()
        self.assertNotIn('09:00',slots)
        self.assertNotIn('09:30',slots)
        self.assertIn('09:40',slots)

    async def test_query_is_select_only_and_never_sends_messages(self):
        from app.models.notificacao import Notificacao
        from sqlalchemy import func
        before = await base.PaymentRollbackTests.snapshot(self)
        statements = []
        def capture(conn,cursor,statement,parameters,context,executemany):
            statements.append(statement)
        event.listen(self.engine.sync_engine,'before_cursor_execute',capture)
        try:
            with patch('app.services.whatsapp_service.enviar_mensagem_automatica',new=AsyncMock()) as sender:
                response = await self.query()
                self.assertEqual(response.status_code,200,response.text)
                sender.assert_not_awaited()
        finally:
            event.remove(self.engine.sync_engine,'before_cursor_execute',capture)
        self.assertTrue(statements)
        self.assertTrue(all(s.lstrip().upper().startswith('SELECT') for s in statements))
        self.assertEqual(await base.PaymentRollbackTests.snapshot(self),before)
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(Notificacao)),0)

    async def test_query_failure_is_generic_500_instead_of_empty_success(self):
        with patch('app.routers.cliente_publico.gerar_horarios_livres_cliente',new=AsyncMock(side_effect=RuntimeError('marcador SQL interno fictício'))):
            response = await self.query()
        self.assertEqual(response.status_code,500,response.text)
        self.assertNotIn('marcador',response.text)
        self.assertNotIn('SQL',response.text)
        self.assertEqual(response.headers['cache-control'],'no-store')

    async def test_post_rechecks_a_slot_occupied_after_query(self):
        self.assertIn('09:00',await self.slots())
        await self.booking(hour='09:10',duration=30)
        before = await base.PaymentRollbackTests.snapshot(self)
        with patch('app.routers.cliente_publico.enviar_notificacoes_alteracao',new=AsyncMock()) as sender:
            response = await self.client.post('/cliente/editar/1',data={
                'data':'2030-01-02','hora':'09:00','barbeiro':'1','servico':'1'})
            sender.assert_not_awaited()
        self.assertEqual(response.status_code,303,response.text)
        self.assertIn('erro=',response.headers['location'])
        self.assertEqual(await base.PaymentRollbackTests.snapshot(self),before)
        self.assertNotIn('09:00',await self.slots())

    async def test_queried_day_professional_services_can_be_saved_by_existing_post(self):
        from app.models import Agendamento
        from sqlalchemy.orm import selectinload
        await self.professional()
        self.assertIn('14:00',await self.slots(day='2030-01-03',barber=2,services=(1,2)))
        with patch('app.routers.cliente_publico.enviar_notificacoes_alteracao',new=AsyncMock()) as sender:
            response = await self.client.post('/cliente/editar/1',data={
                'data':'2030-01-03','hora':'14:00','barbeiro':'2','servico':['1','2']})
            sender.assert_awaited_once()
        self.assertEqual(response.status_code,303,response.text)
        self.assertIn('msg=',response.headers['location'])
        async with self.sessions() as db:
            booking = await db.scalar(select(Agendamento).where(Agendamento.id == 1).options(selectinload(Agendamento.servicos)))
            self.assertEqual((booking.data,booking.hora,booking.barbeiro_id,booking.duracao_minutos),
                             (date(2030,1,3),time(14),2,65))
            self.assertEqual({s.id for s in booking.servicos},{1,2})

    async def test_existing_html_route_and_form_contract_are_preserved(self):
        response = await self.client.get('/cliente/editar/1')
        self.assertEqual(response.status_code,200,response.text)
        self.assertIn('text/html',response.headers['content-type'])
        self.assertIn('action="/cliente/editar/1"',response.text)
        for field in ('data','barbeiro','servico','hora'):
            self.assertIn('name="'+field+'"',response.text)
        self.session(None)
        response = await self.client.get('/cliente/editar/1')
        self.assertEqual((response.status_code,response.headers['location']),(303,'/cliente'))
