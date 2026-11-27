"""Regressões entre datas, com SQLite temporário e integrações simuladas."""
from datetime import date, time
import unittest
from unittest.mock import AsyncMock, patch
import test_auth_access as base

setUpModule = base.setUpModule


class CrossDateBookingTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await base.PublicAvailabilityTests.asyncSetUp(self)
        for target in ('app.services.whatsapp_service.enviar_mensagem_automatica',
                       'app.routers.cliente_publico.enviar_notificacoes_agendamento',
                       'app.routers.cliente_publico.enviar_notificacoes_alteracao'):
            mocker = patch(target, new=AsyncMock(return_value=True))
            mocker.start()
            self.addCleanup(mocker.stop)

    async def other(self, day='2030-01-02', hour='23:50', duration=45, barber=1):
        from app.models import Agendamento, Barbeiro, Servico
        async with self.sessions() as db:
            if barber != 1:
                db.add(Barbeiro(id=barber, nome='Outro profissional fictício', telefone='5500000000002'))
                await db.flush()
            service = await db.get(Servico, 1)
            db.add(Agendamento(id=2, cliente_id=1, barbeiro_id=barber,
                               data=date.fromisoformat(day), hora=time.fromisoformat(hour),
                               duracao_minutos=duration, servicos=[service]))
            await db.commit()

    async def state(self):
        return await base.PaymentConcurrencyTests.snapshot(self)

    def staff(self):
        self.client.cookies.clear()
        self.client.cookies.set('session', base.session_cookie({'is_logged': True, 'user_role': 'admin'}))

    def customer(self):
        self.client.cookies.clear()
        self.client.cookies.set('session', base.session_cookie({'cliente_id': 1, 'cliente_autenticado': True}))

    async def admin_create(self, day, hour, service=1):
        self.staff()
        return await self.client.post('/marcar-horario', data={
            'cliente': '1', 'barbeiro': '1', 'data': day, 'hora': hour, 'servico': str(service)})

    async def public_slots(self):
        from app.models import Configuracao
        from app.utils.horarios import gerar_horarios_livres_cliente
        from sqlalchemy import select
        async with self.sessions() as db:
            config = (await db.execute(select(Configuracao).limit(1))).scalars().first()
            return await gerar_horarios_livres_cliente(db, config, date(2030, 1, 3), 20, 1)

    async def test_admin_creation_detects_occupation_from_previous_date(self):
        await self.other()
        before = await self.state()
        response = await self.admin_create('2030-01-03', '00:10')
        self.assertEqual(response.status_code, 303)
        self.assertIn('erro=', response.headers['location'])
        self.assertEqual(await self.state(), before)

    async def test_admin_creation_crossing_midnight_detects_next_date(self):
        await self.other(day='2030-01-03', hour='00:10', duration=20)
        before = await self.state()
        response = await self.admin_create('2030-01-02', '23:50', service=2)
        self.assertIn('erro=', response.headers['location'])
        self.assertEqual(await self.state(), before)

    async def test_api_update_checks_previous_date_and_rolls_back(self):
        await self.other()
        before = await self.state()
        self.staff()
        response = await self.client.put('/api/agendamentos/1', json={
            'data': '2030-01-03', 'hora': '00:10', 'servico_ids': [1]})
        self.assertEqual(response.status_code, 409, response.text)
        self.assertEqual(await self.state(), before)

    async def test_admin_edit_checks_previous_date_and_rolls_back(self):
        await self.other()
        before = await self.state()
        self.staff()
        response = await self.client.post('/editar-agendamento/1', data={
            'cliente': '1', 'barbeiro': '1', 'data': '2030-01-03', 'hora': '00:10', 'servico': '1'})
        self.assertEqual(response.status_code, 303)
        self.assertIn('erro=', response.headers['location'])
        self.assertEqual(await self.state(), before)

    async def test_direct_reschedule_checks_previous_date_and_releases_transaction(self):
        from app.services.agendamento_service import atualizar_agendamento
        await self.other()
        before = await self.state()
        async with self.sessions() as db:
            with self.assertRaises(ValueError):
                await atualizar_agendamento(db, 1, date(2030, 1, 3), time(0, 10), 1, [1])
            self.assertFalse(db.in_transaction())
        self.assertEqual(await self.state(), before)

    async def test_public_slots_respect_previous_night_and_ten_minute_buffer(self):
        await self.other(hour='23:00', duration=600)
        slots = await self.public_slots()
        for hour in ('08:30', '08:40', '08:50', '09:00'):
            self.assertNotIn(hour, slots)
        self.assertIn('09:10', slots)

    async def test_public_creation_rechecks_previous_night(self):
        await self.other(hour='23:00', duration=600)
        before = await self.state()
        self.staff()
        response = await self.client.post('/api/agendamentos/', json={
            'cliente_id': 1, 'barbeiro_id': 1, 'data': '2030-01-03',
            'hora': '08:30', 'servico_ids': [1]})
        self.assertEqual(response.status_code, 409, response.text)
        self.assertEqual(await self.state(), before)

    async def test_customer_edit_rechecks_previous_night(self):
        await self.other(hour='23:00', duration=600)
        before = await self.state()
        self.customer()
        response = await self.client.post('/cliente/editar/1', data={
            'barbeiro': '1', 'data': '2030-01-03', 'hora': '08:30', 'servico': '1'})
        self.assertEqual(response.status_code, 303)
        self.assertIn('erro=', response.headers['location'])
        self.assertEqual(await self.state(), before)

    async def test_admin_suggestions_detect_next_date(self):
        from app.utils.horarios import gerar_slots_admin
        await self.other(day='2030-01-03', hour='00:10', duration=20)
        async with self.sessions() as db:
            slots = await gerar_slots_admin(db, date(2030, 1, 2), duracao_necessaria=90,
                                            barbeiro_id=1, buffer=10)
        self.assertNotIn('23:00', slots)
        self.assertIn('22:30', slots)

    async def test_admin_suggestions_detect_previous_date(self):
        from app.utils.horarios import gerar_slots_admin
        await self.other()
        async with self.sessions() as db:
            slots = await gerar_slots_admin(db, date(2030, 1, 3), duracao_necessaria=20,
                                            barbeiro_id=1, buffer=10)
        self.assertNotIn('00:10', slots)
        self.assertNotIn('00:40', slots)
        self.assertIn('00:50', slots)

    async def test_own_previous_date_booking_is_excluded_from_suggestions(self):
        from sqlalchemy import update
        from app.models import Agendamento
        from app.utils.horarios import gerar_horarios_livres_cliente
        async with self.sessions() as db:
            await db.execute(update(Agendamento).where(Agendamento.id == 1).values(
                hora=time(23), duracao_minutos=600))
            await db.commit()
            slots = await gerar_horarios_livres_cliente(db, None, date(2030, 1, 3), 20, 1, exclude_id=1)
        self.assertIn('08:30', slots)

    async def test_other_professional_previous_night_does_not_block(self):
        await self.other(hour='23:00', duration=600, barber=2)
        self.assertIn('08:30', await self.public_slots())

    async def test_booking_started_two_dates_earlier_is_considered(self):
        await self.other(day='2030-01-01', hour='23:00', duration=2040)
        slots = await self.public_slots()
        self.assertNotIn('08:30', slots)
        self.assertIn('09:10', slots)

    async def test_administrative_adjacency_after_midnight_needs_no_extra_buffer(self):
        await self.other(duration=20)
        response = await self.admin_create('2030-01-03', '00:10')
        self.assertEqual(response.status_code, 303)
        self.assertNotIn('erro=', response.headers['location'])
        self.assertEqual(len((await self.state())['bookings']), 3)

    async def test_existing_buffer_parameter_is_preserved_across_dates(self):
        from app.services.agendamento_service import verificar_disponibilidade
        await self.other(duration=20)
        async with self.sessions() as db:
            self.assertTrue(await verificar_disponibilidade(
                db, 1, date(2030, 1, 3), time(0, 15), 20, buffer=10))
            self.assertFalse(await verificar_disponibilidade(
                db, 1, date(2030, 1, 3), time(0, 20), 20, buffer=10))
