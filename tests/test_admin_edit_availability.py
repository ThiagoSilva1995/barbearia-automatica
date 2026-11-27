"""Disponibilidade da edição: ASGI, banco descartável e rede bloqueada."""
from datetime import date, time
import unittest
from unittest.mock import AsyncMock, patch
import test_auth_access as base
import test_admin_availability as availability

setUpModule = base.setUpModule
PATH = availability.PATH


class AdminEditAvailabilityTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await base.PaymentRollbackTests.asyncSetUp(self)

    session = availability.AdminAvailabilityTests.session
    booking = availability.AdminAvailabilityTests.booking

    async def query(self, *, day='2030-01-02', barber=1, services=(1,), booking=1):
        params = [('data', day), ('barbeiro_id', str(barber))]
        params.extend(('servico_ids', str(item)) for item in services)
        if booking is not None:
            params.append(('agendamento_id', str(booking)))
        return await self.client.get(PATH, params=params)

    async def slots(self, **kwargs):
        response = await self.query(**kwargs)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()['horarios_disponiveis']

    async def change_booking(self, **changes):
        from app.models import Agendamento
        async with self.sessions() as db:
            booking = await db.get(Agendamento, 1)
            for key, value in changes.items():
                setattr(booking, key, value)
            await db.commit()

    async def test_edit_excludes_self_and_creation_contract_is_preserved(self):
        creation = await self.query(booking=None)
        edit = await self.query()
        self.assertEqual(creation.status_code, 200, creation.text)
        self.assertEqual(edit.status_code, 200, edit.text)
        self.assertNotIn('09:00', creation.json()['horarios_disponiveis'])
        self.assertIn('09:00', edit.json()['horarios_disponiveis'])
        self.assertEqual(set(edit.json()), set(creation.json()) | {'agendamento_id'})
        self.assertEqual(edit.json()['agendamento_id'], 1)
        self.assertEqual(edit.headers['cache-control'], 'no-store')

    async def test_other_bookings_remain_conflicts_and_adjacency_has_zero_buffer(self):
        await self.booking('2030-01-02', '09:20', 20)
        slots = await self.slots()
        self.assertIn('09:00', slots)
        self.assertNotIn('09:10', slots)
        self.assertNotIn('09:20', slots)
        self.assertIn('09:40', slots)

    async def test_no_services_uses_thirty_minutes_instead_of_stored_duration(self):
        await self.change_booking(duracao_minutos=65)
        await self.booking('2030-01-02', '09:30', 20)
        response = await self.query(services=())
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()['servico_ids'], [])
        self.assertEqual(response.json()['duracao_minutos'], 30)
        self.assertIn('09:00', response.json()['horarios_disponiveis'])
        self.assertNotIn('09:10', response.json()['horarios_disponiveis'])
        missing = await self.query(booking=None, services=())
        self.assertEqual(missing.status_code, 422)
        self.assertEqual(missing.json()['detail'], [{
            'type': 'missing', 'loc': ['query', 'servico_ids'], 'msg': 'Field required', 'input': None}])

    async def test_services_are_recalculated_once_each(self):
        await self.booking('2030-01-02', '10:00', 20)
        self.assertIn('09:00', await self.slots())
        response = await self.query(services=(1, 2, 1))
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()['servico_ids'], [1, 2])
        self.assertEqual(response.json()['duracao_minutos'], 65)
        self.assertNotIn('09:00', response.json()['horarios_disponiveis'])

    async def test_zero_service_duration_keeps_thirty_minute_fallback(self):
        from app.models import Servico
        async with self.sessions() as db:
            (await db.get(Servico, 1)).duracao_minutos = 0
            await db.commit()
        response = await self.query()
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()['duracao_minutos'], 30)

    async def test_all_existing_staff_roles_can_query_edit(self):
        for role in ('admin', 'recepcao', 'super_admin'):
            with self.subTest(role=role):
                self.session({'is_logged': True, 'user_role': role})
                response = await self.query()
                self.assertEqual(response.status_code, 200, response.text)
                self.assertIn('09:00', response.json()['horarios_disponiveis'])

    async def test_invalid_sessions_are_rejected_before_database_access(self):
        calls = []
        async def forbidden_database():
            calls.append(True)
            raise AssertionError('Consulta não autorizada alcançou o banco')
        base.application.dependency_overrides[base.database.get_db] = forbidden_database
        self.addCleanup(base.application.dependency_overrides.clear)
        for session in (None, {'cliente_id': 1, 'cliente_autenticado': True},
                        {'is_logged': True, 'user_role': 'cliente'},
                        {'is_logged': 'true', 'user_role': 'admin'}):
            self.session(session)
            self.assertEqual((await self.query()).status_code, 401)
        self.assertEqual(calls, [])

    async def test_invalid_or_missing_sources_never_exclude_another_booking(self):
        for identifier in (0, -1, 'abc', ''):
            with self.subTest(identifier=identifier):
                self.assertEqual((await self.query(booking=identifier)).status_code, 422)
        self.assertEqual((await self.query(booking=999)).status_code, 404)
        self.assertEqual((await self.query(barber=999)).status_code, 404)
        self.assertEqual((await self.query(services=(1, 999))).status_code, 404)
        for identifier in (0, -1, 'abc', ''):
            self.assertEqual((await self.query(services=(identifier,))).status_code, 422)

    async def test_paid_booking_is_rejected_without_changing_payment_or_stock(self):
        await self.change_booking(pago=True, is_confirmed=False)
        before = await base.PaymentRollbackTests.snapshot(self)
        response = await self.query()
        self.assertEqual(response.status_code, 409, response.text)
        self.assertEqual(await base.PaymentRollbackTests.snapshot(self), before)

    async def test_saved_minute_is_sorted_unique_and_checked_with_new_duration(self):
        await self.change_booking(hora=time(9, 7, 59))
        await self.booking('2030-01-02', '09:40', 20)
        short = await self.slots()
        self.assertIn('09:07', short)
        self.assertEqual(short, sorted(set(short)))
        self.assertNotIn('09:07', await self.slots(services=(2,)))

    async def test_saved_minute_is_not_carried_to_changed_date_or_professional(self):
        await self.change_booking(hora=time(23, 57))
        await self.booking('2030-01-03', '12:00', 20, barber=2)
        self.assertIn('23:57', await self.slots())
        for kwargs in ({'day': '2030-01-03'}, {'barber': 2}):
            with self.subTest(kwargs=kwargs):
                slots = await self.slots(**kwargs)
                self.assertNotIn('23:57', slots)
                self.assertIn('23:50', slots)

    async def test_previous_date_occupation_is_not_lost_when_excluding_self(self):
        await self.booking('2030-01-01', '23:50', 40)
        slots = await self.slots()
        self.assertNotIn('00:20', slots)
        self.assertIn('00:30', slots)

    async def test_saved_minute_crossing_midnight_checks_next_date(self):
        await self.change_booking(hora=time(23, 57))
        await self.booking('2030-01-03', '00:30', 20)
        self.assertIn('23:57', await self.slots())
        self.assertNotIn('23:57', await self.slots(services=(2,)))
        self.assertIn('23:10', await self.slots(services=(2,)))

    async def test_sunday_closed_days_and_past_keep_administrative_exception(self):
        from app.models.bloqueio import BloqueioHorario
        async with self.sessions() as db:
            db.add(BloqueioHorario(data=date(2030, 1, 6), tipo='FECHADO'))
            await db.commit()
        slots = await self.slots(day='2030-01-06')
        self.assertEqual((len(slots), slots[0], slots[-1]), (144, '00:00', '23:50'))
        self.assertIn('00:00', await self.slots(day='2000-01-02'))

    async def test_query_is_select_only_without_messages_or_persistent_changes(self):
        from sqlalchemy import event
        statements = []
        def capture(conn, cursor, statement, parameters, context, executemany):
            statements.append(statement.strip().split()[0].upper())
        await self.change_booking(hora=time(9, 7))
        before = await base.PaymentRollbackTests.snapshot(self)
        event.listen(self.engine.sync_engine, 'before_cursor_execute', capture)
        try:
            with patch('app.services.whatsapp_service.enviar_mensagem_automatica',
                       new=AsyncMock(return_value=True)) as whatsapp:
                response = await self.query()
                self.assertEqual(response.status_code, 200, response.text)
                whatsapp.assert_not_awaited()
        finally:
            event.remove(self.engine.sync_engine, 'before_cursor_execute', capture)
        self.assertTrue(statements)
        self.assertEqual(set(statements), {'SELECT'})
        self.assertEqual(await base.PaymentRollbackTests.snapshot(self), before)
        self.assertEqual(set(response.json()), {'data', 'barbeiro_id', 'servico_ids',
            'duracao_minutos', 'passo_minutos', 'buffer_minutos', 'horarios_disponiveis', 'agendamento_id'})

    async def test_post_rechecks_time_occupied_after_query(self):
        from app.models import Agendamento
        self.assertIn('10:00', await self.slots())
        await self.booking('2030-01-02', '10:00', 20)
        before = await base.PaymentRollbackTests.snapshot(self)
        response = await self.client.post('/editar-agendamento/1', data={
            'cliente': '1', 'barbeiro': '1', 'data': '2030-01-02', 'hora': '10:00', 'servico': '1'})
        self.assertEqual(response.status_code, 303)
        self.assertIn('erro=', response.headers['location'])
        self.assertNotIn('10:00', await self.slots())
        self.assertEqual(await base.PaymentRollbackTests.snapshot(self), before)
        async with self.sessions() as db:
            self.assertEqual((await db.get(Agendamento, 1)).hora, time(9))
