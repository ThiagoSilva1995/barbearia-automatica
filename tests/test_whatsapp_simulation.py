"""Agenda/manual/worker em fixtures descartáveis; launcher validado em subprocesso."""
import asyncio
from datetime import datetime, time
import os
from pathlib import Path
import subprocess
import sys
import textwrap
import unittest
from unittest.mock import AsyncMock, patch
from sqlalchemy import select
import test_auth_access as base
import test_whatsapp_producers as producers

setUpModule = base.setUpModule
ROOT = Path(__file__).resolve().parents[1]


class DurableBirthdayRoutesTests(unittest.IsolatedAsyncioTestCase):
    events = producers.WhatsAppProducerTests.events
    accepted = producers.WhatsAppProducerTests.accepted
    birthday = producers.WhatsAppProducerTests.birthday
    prepare_birthdays = producers.WhatsAppProducerTests.prepare_birthdays

    async def asyncSetUp(self):
        await producers.WhatsAppProducerTests.asyncSetUp(self)
        await self.birthday()
        from app.routers import agenda
        missing = object()
        previous = getattr(base.application.state, 'envios_duraveis', missing)
        base.application.state.envios_duraveis = self.adapter
        def restore():
            if previous is missing:
                del base.application.state.envios_duraveis
            else:
                base.application.state.envios_duraveis = previous
        self.addCleanup(restore)
        clock_patch = patch.object(agenda, 'datetime', wraps=datetime)
        clock = clock_patch.start()
        clock.now.side_effect = lambda tz=None: self.now.astimezone(tz) if tz else self.now.replace(tzinfo=None)
        self.addCleanup(clock_patch.stop)
        link_patch = patch.object(agenda, 'gerar_link_whatsapp', return_value='/link-ficticio-sem-envio')
        self.link = link_patch.start()
        self.addCleanup(link_patch.stop)

    async def customer_flag(self):
        from app.models import Cliente
        async with self.sessions() as db:
            return (await db.get(Cliente, 1)).parabens_enviado

    async def assert_blocked(self, path):
        response = await self.client.get(path)
        self.assertEqual(response.status_code, 303)
        self.assertTrue(response.headers['location'].startswith('/agendamentos?erro='))
        self.link.assert_not_called()

    async def test_schedule_exposes_annual_state_without_sending(self):
        from app.models import Cliente
        from app.routers import agenda
        async with self.sessions() as db:
            (await db.get(Cliente, 1)).parabens_enviado = True
            await db.commit()
        with patch.object(agenda.templates, 'TemplateResponse', wraps=agenda.templates.TemplateResponse) as render, patch(
                'app.services.whatsapp_service.enviar_mensagem_automatica', new=AsyncMock()) as sender:
            response = await self.client.get('/agendamentos')
        self.assertEqual(response.status_code, 200)
        context = render.call_args.args[1]
        self.assertTrue(context['envios_duraveis_ativo'])
        item = context['aniversariantes_do_dia'][0]
        self.assertEqual(item['estado_envio'], 'pendente')
        self.assertTrue(item['pode_enviar_manual'])
        self.assertTrue(item['pode_marcar_manual'])
        self.assertIn('id="aniv-item-1"', response.text)
        sender.assert_not_awaited()
        self.assertEqual(len(await self.events()), 1)

    async def test_invalid_phone_is_not_reported_as_closed_window(self):
        from app.models import Cliente
        from app.routers import agenda
        async with self.sessions() as db:
            (await db.get(Cliente, 1)).telefone = 'invalido'
            await db.commit()
        with patch.object(agenda.templates, 'TemplateResponse', wraps=agenda.templates.TemplateResponse) as render:
            self.assertEqual((await self.client.get('/agendamentos')).status_code, 200)
        item = render.call_args.args[1]['aniversariantes_do_dia'][0]
        self.assertEqual(item['estado_envio'], 'telefone_invalido')
        self.assertFalse(item['pode_enviar_manual'])
        self.assertFalse(item['pode_marcar_manual'])
        await self.assert_blocked('/enviar-parabens-whatsapp/1')
        self.assertEqual(await self.events(), [])

    async def test_manual_link_cancels_pending_automatic_event(self):
        await self.prepare_birthdays()
        response = await self.client.get('/enviar-parabens-whatsapp/1')
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers['location'], '/link-ficticio-sem-envio')
        event = (await self.events())[0]
        self.assertEqual((event.estado, event.ultimo_erro), ('cancelado', 'manual_iniciado'))
        self.assertTrue(await self.customer_flag())
        sender = AsyncMock(return_value=self.accepted())
        self.assertIsNone(await self.adapter.processar(self.sessions, sender, agora=self.now))
        sender.assert_not_awaited()
        self.link.assert_called_once()

    async def test_manual_action_can_revoke_reserved_event_before_intent(self):
        from app.services.envio_whatsapp_service import reservar_proximo, marcar_envio_iniciado
        await self.prepare_birthdays()
        async with self.sessions() as db:
            async with db.begin():
                reservation = await reservar_proximo(db, agora=self.now)
        response = await self.client.get('/enviar-parabens-whatsapp/1')
        self.assertEqual(response.headers['location'], '/link-ficticio-sem-envio')
        async with self.sessions() as db:
            async with db.begin():
                self.assertFalse(await marcar_envio_iniciado(db, reservation, agora=self.now))

    async def test_inflight_blocks_both_manual_actions(self):
        from app.services.envio_whatsapp_service import reservar_proximo, marcar_envio_iniciado
        await self.prepare_birthdays()
        async with self.sessions() as db:
            async with db.begin():
                reservation = await reservar_proximo(db, agora=self.now)
                await marcar_envio_iniciado(db, reservation, agora=self.now)
        for path in ('/enviar-parabens-whatsapp/1', '/marcar-parabens-enviado/1'):
            await self.assert_blocked(path)
        self.assertFalse(await self.customer_flag())
        self.assertEqual((await self.events())[0].estado, 'enviando')

    async def test_accepted_event_blocks_new_manual_message(self):
        await self.prepare_birthdays()
        await self.adapter.processar(self.sessions, AsyncMock(return_value=self.accepted()), agora=self.now)
        for path in ('/enviar-parabens-whatsapp/1', '/marcar-parabens-enviado/1'):
            await self.assert_blocked(path)
        self.assertEqual((await self.events())[0].estado, 'aceito_api')

    async def test_uncertain_event_blocks_both_actions_and_keeps_history(self):
        from app.services.resultado_whatsapp import EstadoEnvioWhatsApp, ResultadoEnvioWhatsApp
        await self.prepare_birthdays()
        await self.adapter.processar(self.sessions, AsyncMock(return_value=ResultadoEnvioWhatsApp(
            EstadoEnvioWhatsApp.INCERTO, 'transporte_incerto')), agora=self.now)
        for path in ('/enviar-parabens-whatsapp/1', '/marcar-parabens-enviado/1'):
            await self.assert_blocked(path)
        self.assertFalse(await self.customer_flag())
        self.assertEqual((await self.events())[0].estado, 'incerto')

    async def test_manual_handoff_can_be_declared_and_marking_is_idempotent(self):
        await self.client.get('/enviar-parabens-whatsapp/1')
        for _ in range(2):
            response = await self.client.get('/marcar-parabens-enviado/1')
            self.assertEqual(response.headers['location'], '/agendamentos?msg=Parab%C3%A9ns+enviados!')
        self.assertEqual(len(await self.events()), 1)
        self.assertEqual((await self.events())[0].ultimo_erro, 'manual_declarado')
        self.link.assert_called_once()

    async def test_manual_outside_automatic_window_is_preserved(self):
        self.now = self.now.replace(hour=3)
        response = await self.client.get('/enviar-parabens-whatsapp/1')
        self.assertEqual(response.headers['location'], '/link-ficticio-sem-envio')
        self.assertEqual((await self.events())[0].ultimo_erro, 'manual_iniciado')

    async def test_next_year_is_available_after_previous_manual_declaration(self):
        await self.client.get('/marcar-parabens-enviado/1')
        self.now = self.now.replace(year=2031)
        response = await self.client.get('/agendamentos')
        self.assertEqual(response.status_code, 200)
        years = {item.referencia: item for item in await self.events()}
        self.assertEqual(years['2030'].ultimo_erro, 'manual_declarado')
        self.assertEqual(years['2031'].estado, 'pendente')

    async def test_unauthenticated_requests_do_not_record_manual_events(self):
        self.client.cookies.clear()
        for path in ('/agendamentos', '/enviar-parabens-whatsapp/1', '/marcar-parabens-enviado/1'):
            response = await self.client.get(path)
            self.assertEqual(response.status_code, 303)
            self.assertEqual(response.headers['location'], '/login')
        self.assertEqual(await self.events(), [])
        self.link.assert_not_called()

    async def test_missing_customer_does_not_create_success_or_link(self):
        for path in ('/enviar-parabens-whatsapp/999', '/marcar-parabens-enviado/999'):
            await self.assert_blocked(path)
        self.assertEqual(await self.events(), [])

    async def test_failed_manual_commit_rolls_back_marker_and_flag(self):
        from sqlalchemy.ext.asyncio import AsyncSession
        await self.prepare_birthdays()
        with patch.object(AsyncSession, 'commit', new=AsyncMock(side_effect=RuntimeError('Falha fictícia'))):
            with self.assertRaises(RuntimeError):
                await self.client.get('/enviar-parabens-whatsapp/1')
        self.assertEqual((await self.events())[0].estado, 'pendente')
        self.assertFalse(await self.customer_flag())


class DurableWorkerTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = producers.WhatsAppProducerTests.asyncSetUp
    events = producers.WhatsAppProducerTests.events
    accepted = producers.WhatsAppProducerTests.accepted

    async def test_cycle_sends_once_and_repetition_does_not_duplicate(self):
        from app.services.worker_whatsapp_service import executar_ciclo_duravel
        sender = AsyncMock(return_value=self.accepted())
        self.assertEqual(await executar_ciclo_duravel(self.sessions, self.adapter, sender, agora=self.now), 1)
        self.assertEqual(await executar_ciclo_duravel(self.sessions, self.adapter, sender, agora=self.now), 0)
        sender.assert_awaited_once()

    async def test_invalid_candidate_does_not_starve_next_event(self):
        from app.models import Agendamento, Barbeiro
        from app.services.worker_whatsapp_service import executar_ciclo_duravel
        async with self.sessions() as db:
            db.add(Barbeiro(id=2, nome='Outro fictício', telefone='5500000000002'))
            await db.flush()
            db.add(Agendamento(cliente_id=1, barbeiro_id=2, data=self.now.date(), hora=time(9),
                               duracao_minutos=20, pago=False))
            await db.commit()
        original = self.adapter.validar_reserva
        first = True
        async def validate(*args, **kwargs):
            nonlocal first
            if first:
                first = False
                return False
            return await original(*args, **kwargs)
        sender = AsyncMock(return_value=self.accepted())
        with patch.object(self.adapter, 'validar_reserva', side_effect=validate):
            self.assertEqual(await executar_ciclo_duravel(self.sessions, self.adapter, sender, agora=self.now), 1)
        self.assertEqual({event.estado for event in await self.events()}, {'cancelado', 'aceito_api'})
        sender.assert_awaited_once()

    async def test_cancel_during_transport_leaves_recoverable_uncertainty(self):
        from app.services.worker_whatsapp_service import loop_automacoes_duraveis
        entered = asyncio.Event()
        release = asyncio.Event()
        async def send(phone, message):
            entered.set()
            await release.wait()
        task = asyncio.create_task(loop_automacoes_duraveis(self.sessions, self.adapter, send, asyncio.Event()))
        try:
            await asyncio.wait_for(entered.wait(), timeout=10)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
        finally:
            if not task.done():
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
        self.assertEqual((await self.events())[0].estado, 'enviando')
        from datetime import timedelta
        sender = AsyncMock(return_value=self.accepted())
        self.assertIsNone(await self.adapter.processar(self.sessions, sender, agora=self.now + timedelta(seconds=121)))
        self.assertEqual((await self.events())[0].estado, 'incerto')
        sender.assert_not_awaited()

    async def test_loop_logs_only_generic_failure_and_stops(self):
        from app.services import worker_whatsapp_service as worker
        stop = asyncio.Event()
        async def fail(*args, **kwargs):
            stop.set()
            raise RuntimeError('segredo-ficticio-proibido-no-log')
        with patch.object(worker, 'executar_ciclo_duravel', side_effect=fail), self.assertLogs(
                'app.services.worker_whatsapp_service', level='ERROR') as logs:
            await worker.loop_automacoes_duraveis(self.sessions, self.adapter, AsyncMock(), stop)
        self.assertNotIn('segredo-ficticio', str(logs.output))


class DisposableAutomationEnvironmentTests(unittest.TestCase):
    def run_demo(self, args=None, **overrides):
        env = os.environ.copy()
        env.update({'PYTHONIOENCODING': 'utf-8', 'FLY_APP_NAME': '', 'FLY_MACHINE_ID': '',
                    'DATABASE_URL': 'postgresql+asyncpg://bloqueado.invalid/nao_usar',
                    'EVOLUTION_API_URL': 'https://bloqueado.invalid',
                    'EVOLUTION_API_KEY': 'credencial-herdada-ficticia'})
        env.update(overrides)
        command = args or [str(ROOT / 'local_automacoes.py'), '--check']
        return subprocess.run([sys.executable, '-X', 'utf8', '-B', *command], cwd=ROOT, env=env,
                              capture_output=True, encoding='utf-8', timeout=120)

    def test_disposable_simulation_checks_routes_and_cycles(self):
        result = self.run_demo()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('AUTOMAÇÕES CHECK OK', result.stdout)

    def test_launcher_refuses_fly_before_initialization(self):
        result = self.run_demo(FLY_MACHINE_ID='maquina-ficticia')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('recusada em ambiente Fly.io', result.stderr)

    def test_existing_state_is_refused_and_preserved(self):
        program = textwrap.dedent("""
            from pathlib import Path
            import tempfile
            from local_automacoes import criar_simulacao
            with tempfile.TemporaryDirectory() as folder:
                existing = Path(folder) / 'desenvolvimento.db'
                existing.write_bytes(b'banco-ficticio-preservado')
                try:
                    criar_simulacao(Path(folder))
                except RuntimeError as error:
                    assert 'pasta nova e vazia' in str(error)
                else:
                    raise AssertionError('Estado existente foi aceito')
                assert existing.read_bytes() == b'banco-ficticio-preservado'
            print('ESTADO PRESERVADO')
        """)
        result = self.run_demo(args=['-c', program])
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('ESTADO PRESERVADO', result.stdout)

    def test_diagnostic_route_is_absent_from_default_application(self):
        self.assertNotIn('/_simulacao/automacoes', {getattr(route, 'path', None) for route in base.application.routes})
