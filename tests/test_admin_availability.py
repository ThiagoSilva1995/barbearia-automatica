"""Consulta administrativa em ASGI, SQLite em memória e integrações bloqueadas."""
from datetime import date, time
import unittest
from unittest.mock import AsyncMock, patch
import test_auth_access as base

setUpModule = base.setUpModule
PATH = '/api/agendamentos/horarios-disponiveis'


class AdminAvailabilityTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await base.PaymentRollbackTests.asyncSetUp(self)

    def session(self, data):
        self.client.cookies.clear()
        if data is not None:
            self.client.cookies.set('session', base.session_cookie(data))

    async def query(self, day='2030-01-02', barber=1, services=(1,)):
        return await self.client.get(PATH, params=[
            ('data', day), ('barbeiro_id', str(barber)),
            *(('servico_ids', str(item)) for item in services)])

    async def slots(self, **kwargs):
        response = await self.query(**kwargs)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()['horarios_disponiveis']

    async def booking(self, day, hour, duration, barber=1):
        from app.models import Agendamento, Barbeiro
        async with self.sessions() as db:
            if barber != 1 and await db.get(Barbeiro, barber) is None:
                db.add(Barbeiro(id=barber, nome='Outro profissional fictício', telefone='5500000000002'))
                await db.flush()
            db.add(Agendamento(cliente_id=1, barbeiro_id=barber,
                               data=date.fromisoformat(day), hora=time.fromisoformat(hour),
                               duracao_minutos=duration, pago=False, is_confirmed=False))
            await db.commit()

    async def test_static_route_returns_only_availability_metadata(self):
        response = await self.query()
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(set(body), {'data', 'barbeiro_id', 'servico_ids', 'duracao_minutos',
                                     'passo_minutos', 'buffer_minutos', 'horarios_disponiveis'})
        self.assertEqual((body['data'], body['barbeiro_id'], body['servico_ids']), ('2030-01-02', 1, [1]))
        self.assertEqual((body['duracao_minutos'], body['passo_minutos'], body['buffer_minutos']), (20, 10, 0))
        self.assertEqual(response.headers['cache-control'], 'no-store')
        slots = body['horarios_disponiveis']
        self.assertEqual(slots, sorted(set(slots)))
        self.assertEqual((slots[0], slots[-1]), ('00:00', '23:50'))
        self.assertTrue(all(len(item) == 5 and int(item[3:]) % 10 == 0 for item in slots))

    async def test_all_existing_staff_roles_can_query(self):
        for role in ('admin', 'recepcao', 'super_admin'):
            with self.subTest(role=role):
                self.session({'is_logged': True, 'user_role': role})
                self.assertEqual((await self.query()).status_code, 200)

    async def test_invalid_sessions_are_rejected_before_any_database_access(self):
        calls = []
        async def forbidden_database():
            calls.append(True)
            raise AssertionError('Consulta não autorizada alcançou o banco')
        base.application.dependency_overrides[base.database.get_db] = forbidden_database
        self.addCleanup(base.application.dependency_overrides.clear)
        for session in (None, {'cliente_id': 1, 'cliente_autenticado': True},
                        {'is_logged': True, 'user_role': 'cliente'},
                        {'is_logged': 'true', 'user_role': 'admin'},
                        {'is_logged': False, 'user_role': 'recepcao'}):
            with self.subTest(session=session):
                self.session(session)
                response = await self.query()
                self.assertEqual(response.status_code, 401)
        self.assertEqual(calls, [])

    async def test_required_or_invalid_query_parameters_return_422(self):
        normal = {'data': '2030-01-02', 'barbeiro_id': '1', 'servico_ids': '1'}
        cases = [{key: value for key, value in normal.items() if key != missing}
                 for missing in normal]
        for key, value in (('data', '02/01/2030'), ('data', '2030-02-30'),
                           ('barbeiro_id', '0'), ('barbeiro_id', '-1'),
                           ('barbeiro_id', 'abc'), ('servico_ids', '0'),
                           ('servico_ids', '-1'), ('servico_ids', 'abc')):
            cases.append({**normal, key: value})
        for params in cases:
            with self.subTest(params=params):
                self.assertEqual((await self.client.get(PATH, params=params)).status_code, 422)

    async def test_unknown_professional_or_any_unknown_service_returns_404(self):
        self.assertEqual((await self.query(barber=999)).status_code, 404)
        self.assertEqual((await self.query(services=(999,))).status_code, 404)
        self.assertEqual((await self.query(services=(1, 999))).status_code, 404)

    async def test_selected_services_change_duration_and_availability(self):
        short = await self.query()
        long = await self.query(services=(1, 2))
        self.assertEqual(long.status_code, 200, long.text)
        self.assertEqual(long.json()['duracao_minutos'], 65)
        self.assertIn('08:00', short.json()['horarios_disponiveis'])
        self.assertNotIn('08:00', long.json()['horarios_disponiveis'])
        self.assertIn('07:50', long.json()['horarios_disponiveis'])

    async def test_duplicate_service_ids_do_not_multiply_duration(self):
        response = await self.query(services=(1, 2, 1))
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()['servico_ids'], [1, 2])
        self.assertEqual(response.json()['duracao_minutos'], 65)

    async def test_zero_service_duration_retains_save_fallback(self):
        from app.models import Servico
        from app.services.agendamento_service import _get_duracao_total
        async with self.sessions() as db:
            (await db.get(Servico, 1)).duracao_minutos = 0
            await db.commit()
            expected = await _get_duracao_total(db, [1])
        response = await self.query()
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()['duracao_minutos'], expected)
        self.assertEqual(expected, 30)

    async def test_changing_date_removes_only_that_dates_conflicts(self):
        self.assertNotIn('09:00', await self.slots())
        self.assertIn('09:00', await self.slots(day='2030-01-03'))

    async def test_other_professional_does_not_block_requested_professional(self):
        from app.models import Barbeiro
        async with self.sessions() as db:
            db.add(Barbeiro(id=2, nome='Outro profissional fictício', telefone='5500000000002'))
            await db.commit()
        self.assertNotIn('09:00', await self.slots(barber=1))
        self.assertIn('09:00', await self.slots(barber=2))

    async def test_paid_and_unconfirmed_bookings_both_occupy_time(self):
        from app.models import Agendamento
        for paid in (False, True):
            async with self.sessions() as db:
                booking = await db.get(Agendamento, 1)
                booking.pago = paid
                booking.is_confirmed = False
                await db.commit()
            self.assertNotIn('09:00', await self.slots())

    async def test_adjacent_times_match_administrative_save_without_buffer(self):
        from app.services.agendamento_service import verificar_disponibilidade
        slots = await self.slots()
        async with self.sessions() as db:
            for value in ('08:40', '08:50', '09:00', '09:10', '09:20'):
                with self.subTest(hour=value):
                    conflict = await verificar_disponibilidade(db, 1, date(2030, 1, 2),
                                                              time.fromisoformat(value), 20)
                    self.assertEqual(value in slots, not conflict)
        self.assertIn('08:40', slots)
        self.assertIn('09:20', slots)

    async def test_sunday_closed_day_off_hours_and_past_are_preserved(self):
        from app.models.bloqueio import BloqueioHorario
        async with self.sessions() as db:
            db.add(BloqueioHorario(data=date(2030, 1, 6), tipo='FECHADO'))
            await db.commit()
        self.assertEqual(date(2030, 1, 6).weekday(), 6)
        slots = await self.slots(day='2030-01-06')
        self.assertEqual(len(slots), 144)
        self.assertIn('03:10', slots)
        self.assertIn('23:50', slots)
        self.assertIn('00:00', await self.slots(day='2000-01-02'))

    async def test_previous_night_booking_blocks_until_its_real_end(self):
        await self.booking('2030-01-01', '23:50', 40)
        slots = await self.slots()
        for value in ('00:00', '00:10', '00:20'):
            self.assertNotIn(value, slots)
        self.assertIn('00:30', slots)

    async def test_service_crossing_midnight_checks_next_day_and_adjacency(self):
        await self.booking('2030-01-03', '00:00', 20)
        slots = await self.slots()
        self.assertIn('23:40', slots)
        self.assertNotIn('23:50', slots)

    async def test_existing_generator_callers_keep_their_default_end_and_buffer(self):
        from app.utils.horarios import gerar_slots_admin
        async with self.sessions() as db:
            slots = await gerar_slots_admin(db, date(2030, 1, 2),
                                           duracao_necessaria=20, barbeiro_id=1)
        self.assertEqual(slots[-1], '23:00')
        self.assertNotIn('23:10', slots)
        self.assertNotIn('09:20', slots)
        self.assertIn('09:30', slots)

    async def test_query_is_select_only_and_does_not_send_messages(self):
        from sqlalchemy import event
        statements = []
        def capture(conn, cursor, statement, parameters, context, executemany):
            statements.append(statement.strip().split()[0].upper())
        before = await base.PaymentRollbackTests.snapshot(self)
        event.listen(self.engine.sync_engine, 'before_cursor_execute', capture)
        try:
            with patch('app.services.whatsapp_service.enviar_mensagem_automatica',
                       new=AsyncMock(return_value=True)) as whatsapp:
                self.assertEqual((await self.query()).status_code, 200)
                whatsapp.assert_not_awaited()
        finally:
            event.remove(self.engine.sync_engine, 'before_cursor_execute', capture)
        self.assertTrue(statements)
        self.assertEqual(set(statements), {'SELECT'})
        self.assertEqual(await base.PaymentRollbackTests.snapshot(self), before)

    async def test_save_rechecks_an_initially_free_time_and_query_refreshes(self):
        from app.schemas.agendamento import AgendamentoCreate
        from app.services.agendamento_service import criar_agendamento
        self.assertIn('09:20', await self.slots())
        data = AgendamentoCreate(cliente_id=1, barbeiro_id=1, data=date(2030, 1, 2),
                                 hora=time(9, 20), servico_ids=[1])
        async with self.sessions() as db:
            await criar_agendamento(db, data, ignorar_regras_horario=True)
        self.assertNotIn('09:20', await self.slots())
        async with self.sessions() as db:
            with self.assertRaises(ValueError):
                await criar_agendamento(db, data, ignorar_regras_horario=True)
        from sqlalchemy import func, select
        from app.models import Agendamento
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count(Agendamento.id))), 2)
