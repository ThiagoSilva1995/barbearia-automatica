"""Fila de envio preparada, somente SQLite temporário e transporte injetado."""
import asyncio
from datetime import datetime, timedelta, timezone
from pathlib import Path
import tempfile
import unittest
from unittest.mock import AsyncMock, patch
from uuid import uuid4
from sqlalchemy import func, inspect, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
import test_auth_access as base

setUpModule = base.setUpModule
NOW = datetime(2030, 1, 2, 12, tzinfo=timezone.utc)


class WhatsAppOutboxTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from migrar_envios_whatsapp import criar_estrutura_envios
        self.temp = tempfile.TemporaryDirectory(prefix='whatsapp-descartavel-')
        self.addCleanup(self.temp.cleanup)
        self.url = 'sqlite+aiosqlite:///' + (Path(self.temp.name) / 'teste.db').as_posix()
        self.engine = create_async_engine(self.url, connect_args={'timeout': 10})
        self.addAsyncCleanup(self.engine.dispose)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.engine.begin() as conn:
            await criar_estrutura_envios(conn, autorizado=True)
        self.origin = str(uuid4())

    async def register(self, **kwargs):
        from app.services.envio_whatsapp_service import registrar_envio
        values = dict(origem_uuid=self.origin, tipo='lembrete_1h', referencia='2030-01-02T13:00',
                      destinatario='5500000000001', mensagem='Lembrete fictício',
                      cliente_id=1, agendamento_id=1, agora=NOW)
        values.update(kwargs)
        async with self.sessions() as db:
            async with db.begin():
                row = await registrar_envio(db, **values)
                return row.id

    async def record(self, identifier):
        from app.models.envio_whatsapp import EnvioWhatsApp
        async with self.sessions() as db:
            return await db.get(EnvioWhatsApp, identifier)

    async def count(self):
        from app.models.envio_whatsapp import EnvioWhatsApp
        async with self.sessions() as db:
            return await db.scalar(select(func.count(EnvioWhatsApp.id)))

    def accepted(self):
        from app.services.resultado_whatsapp import EstadoEnvioWhatsApp, ResultadoEnvioWhatsApp
        return ResultadoEnvioWhatsApp(EstadoEnvioWhatsApp.ACEITO, status_http=201)

    async def test_model_stays_out_of_application_metadata(self):
        from app.models.envio_whatsapp import BaseEnviosWhatsApp
        self.assertNotIn('envios_whatsapp', base.database.Base.metadata.tables)
        self.assertEqual(set(BaseEnviosWhatsApp.metadata.tables), {'envios_whatsapp'})

    async def test_migration_requires_explicit_authorization_and_preserves_existing_table(self):
        from migrar_envios_whatsapp import criar_estrutura_envios, reverter_estrutura_envios
        async with self.engine.begin() as conn:
            with self.assertRaises(PermissionError):
                await criar_estrutura_envios(conn)
            with self.assertRaises(PermissionError):
                await reverter_estrutura_envios(conn)
            with self.assertRaises(RuntimeError):
                await criar_estrutura_envios(conn, autorizado=True)
            self.assertTrue(await conn.run_sync(lambda sync: inspect(sync).has_table('envios_whatsapp')))

    async def test_migration_round_trip_keeps_other_tables_and_values(self):
        from migrar_envios_whatsapp import criar_estrutura_envios, reverter_estrutura_envios
        async with self.engine.begin() as conn:
            await conn.execute(text('CREATE TABLE legado_ficticio (id INTEGER PRIMARY KEY)'))
            await conn.execute(text('INSERT INTO legado_ficticio (id) VALUES (1)'))
            await reverter_estrutura_envios(conn, autorizado=True)
            self.assertEqual(await conn.scalar(text('SELECT COUNT(*) FROM legado_ficticio')), 1)
            await criar_estrutura_envios(conn, autorizado=True)
        self.assertEqual(await self.count(), 0)

    async def test_rollback_refuses_to_delete_recorded_events(self):
        from migrar_envios_whatsapp import reverter_estrutura_envios
        identifier = await self.register()
        async with self.engine.begin() as conn:
            with self.assertRaises(RuntimeError):
                await reverter_estrutura_envios(conn, autorizado=True)
        self.assertEqual((await self.record(identifier)).estado, 'pendente')
        self.assertEqual(await self.count(), 1)

    async def test_rollback_refuses_an_unknown_table_structure(self):
        from migrar_envios_whatsapp import reverter_estrutura_envios
        async with self.engine.begin() as conn:
            await reverter_estrutura_envios(conn, autorizado=True)
            await conn.execute(text('CREATE TABLE envios_whatsapp (id INTEGER PRIMARY KEY)'))
            await conn.execute(text('INSERT INTO envios_whatsapp (id) VALUES (1)'))
            with self.assertRaises(RuntimeError):
                await reverter_estrutura_envios(conn, autorizado=True)
            self.assertEqual(await conn.scalar(text('SELECT COUNT(*) FROM envios_whatsapp')), 1)

    async def test_same_event_has_one_row_and_different_payload_does_not_replace_it(self):
        first = await self.register()
        self.assertEqual(await self.register(), first)
        with self.assertRaises(ValueError):
            await self.register(mensagem='Outro texto fictício')
        self.assertEqual(await self.count(), 1)
        self.assertEqual((await self.record(first)).mensagem, 'Lembrete fictício')

    async def test_concurrent_registrations_are_idempotent(self):
        identifiers = await asyncio.gather(self.register(), self.register())
        self.assertEqual(identifiers[0], identifiers[1])
        self.assertEqual(await self.count(), 1)

    async def test_reused_numeric_ids_with_new_origin_and_new_year_are_distinct(self):
        first = await self.register(tipo='aniversario', referencia='2030')
        second = await self.register(tipo='aniversario', referencia='2031')
        third = await self.register(tipo='aniversario', referencia='2030', origem_uuid=str(uuid4()))
        self.assertEqual(len({first, second, third}), 3)
        self.assertEqual(await self.count(), 3)

    async def test_event_and_business_write_rollback_together(self):
        from app.services.envio_whatsapp_service import registrar_envio
        async with self.engine.begin() as conn:
            await conn.execute(text('CREATE TABLE operacao_ficticia (id INTEGER PRIMARY KEY)'))
        async with self.sessions() as db:
            with self.assertRaises(RuntimeError):
                async with db.begin():
                    await db.execute(text('INSERT INTO operacao_ficticia (id) VALUES (1)'))
                    await registrar_envio(db, origem_uuid=self.origin, tipo='aniversario', referencia='2030',
                                          destinatario='5500000000001', mensagem='Fictício', agora=NOW)
                    raise RuntimeError('Falha simulada antes do commit')
        self.assertEqual(await self.count(), 0)
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(text('SELECT COUNT(*) FROM operacao_ficticia')), 0)

    async def test_processing_commits_intent_and_releases_database_before_transport(self):
        from app.services.envio_whatsapp_service import processar_proximo
        identifier = await self.register()
        async def send(phone, message):
            self.assertEqual(self.engine.pool.checkedout(), 0)
            row = await self.record(identifier)
            self.assertEqual(row.estado, 'enviando')
            self.assertEqual(row.tentativas, 1)
            return self.accepted()
        sender = AsyncMock(side_effect=send)
        self.assertEqual(await processar_proximo(self.sessions, sender, agora=NOW), identifier)
        self.assertEqual((await self.record(identifier)).estado, 'aceito_api')
        self.assertIsNone(await processar_proximo(self.sessions, sender, agora=NOW))
        sender.assert_awaited_once()

    async def test_independent_workers_cannot_send_one_event_twice(self):
        from app.services.envio_whatsapp_service import processar_proximo
        identifier = await self.register()
        second_engine = create_async_engine(self.url, connect_args={'timeout': 10})
        self.addAsyncCleanup(second_engine.dispose)
        second_sessions = async_sessionmaker(second_engine, expire_on_commit=False)
        sender = AsyncMock(return_value=self.accepted())
        results = await asyncio.gather(processar_proximo(self.sessions, sender, agora=NOW),
                                       processar_proximo(second_sessions, sender, agora=NOW))
        self.assertEqual(results.count(identifier), 1)
        self.assertEqual(results.count(None), 1)
        sender.assert_awaited_once()
        self.assertEqual((await self.record(identifier)).tentativas, 1)

    async def test_abandoned_reservation_can_be_reclaimed_but_old_token_cannot_start(self):
        from app.services.envio_whatsapp_service import reservar_proximo, recuperar_reservas, marcar_envio_iniciado
        await self.register()
        async with self.sessions() as db:
            async with db.begin():
                old = await reservar_proximo(db, agora=NOW)
        later = NOW + timedelta(seconds=121)
        async with self.sessions() as db:
            async with db.begin():
                await recuperar_reservas(db, agora=later)
                current = await reservar_proximo(db, agora=later)
        self.assertEqual(old.id, current.id)
        self.assertNotEqual(old.token, current.token)
        async with self.sessions() as db:
            async with db.begin():
                self.assertFalse(await marcar_envio_iniciado(db, old, agora=later))
                self.assertTrue(await marcar_envio_iniciado(db, current, agora=later))

    async def test_abandoned_started_send_becomes_uncertain_without_resending(self):
        from app.services.envio_whatsapp_service import reservar_proximo, marcar_envio_iniciado, processar_proximo
        identifier = await self.register()
        async with self.sessions() as db:
            async with db.begin():
                reservation = await reservar_proximo(db, agora=NOW)
                self.assertTrue(await marcar_envio_iniciado(db, reservation, agora=NOW))
        sender = AsyncMock(return_value=self.accepted())
        self.assertIsNone(await processar_proximo(self.sessions, sender, agora=NOW + timedelta(seconds=121)))
        self.assertEqual((await self.record(identifier)).estado, 'incerto')
        sender.assert_not_awaited()

    async def test_late_worker_cannot_overwrite_uncertain_state(self):
        from app.services.envio_whatsapp_service import reservar_proximo, marcar_envio_iniciado, recuperar_reservas, finalizar_envio
        identifier = await self.register()
        async with self.sessions() as db:
            async with db.begin():
                reservation = await reservar_proximo(db, agora=NOW)
                await marcar_envio_iniciado(db, reservation, agora=NOW)
        later = NOW + timedelta(seconds=121)
        async with self.sessions() as db:
            async with db.begin():
                await recuperar_reservas(db, agora=later)
        async with self.sessions() as db:
            async with db.begin():
                self.assertFalse(await finalizar_envio(db, reservation, self.accepted(), agora=later))
        self.assertEqual((await self.record(identifier)).estado, 'incerto')

    async def test_uncertain_http_result_is_terminal(self):
        from app.services.envio_whatsapp_service import processar_proximo
        from app.services.resultado_whatsapp import EstadoEnvioWhatsApp, ResultadoEnvioWhatsApp
        identifier = await self.register()
        sender = AsyncMock(return_value=ResultadoEnvioWhatsApp(EstadoEnvioWhatsApp.INCERTO, 'transporte_incerto'))
        await processar_proximo(self.sessions, sender, agora=NOW)
        self.assertEqual((await self.record(identifier)).estado, 'incerto')
        self.assertIsNone(await processar_proximo(self.sessions, sender, agora=NOW + timedelta(days=1)))
        sender.assert_awaited_once()

    async def test_known_failure_retries_at_most_three_times_with_delay(self):
        from app.services.envio_whatsapp_service import processar_proximo
        from app.services.resultado_whatsapp import EstadoEnvioWhatsApp, ResultadoEnvioWhatsApp
        identifier = await self.register()
        sender = AsyncMock(return_value=ResultadoEnvioWhatsApp(
            EstadoEnvioWhatsApp.NAO_ENVIADO, 'connect_timeout', retentativa_segura=True))
        await processar_proximo(self.sessions, sender, agora=NOW)
        self.assertEqual((await self.record(identifier)).estado, 'pendente')
        self.assertIsNone(await processar_proximo(self.sessions, sender, agora=NOW + timedelta(seconds=59)))
        await processar_proximo(self.sessions, sender, agora=NOW + timedelta(seconds=60))
        await processar_proximo(self.sessions, sender, agora=NOW + timedelta(seconds=180))
        row = await self.record(identifier)
        self.assertEqual((row.estado, row.tentativas), ('rejeitado', 3))
        self.assertIsNone(await processar_proximo(self.sessions, sender, agora=NOW + timedelta(days=1)))
        self.assertEqual(sender.await_count, 3)

    async def test_expired_or_future_events_do_not_reach_transport(self):
        from app.services.envio_whatsapp_service import processar_proximo
        expired = await self.register(expira_em=NOW + timedelta(seconds=30))
        await self.register(origem_uuid=str(uuid4()), disponivel_em=NOW + timedelta(hours=2))
        sender = AsyncMock(return_value=self.accepted())
        self.assertIsNone(await processar_proximo(self.sessions, sender, agora=NOW + timedelta(seconds=31)))
        self.assertEqual((await self.record(expired)).estado, 'cancelado')
        sender.assert_not_awaited()

    async def test_no_retry_when_next_attempt_would_exceed_expiration(self):
        from app.services.envio_whatsapp_service import processar_proximo
        from app.services.resultado_whatsapp import EstadoEnvioWhatsApp, ResultadoEnvioWhatsApp
        identifier = await self.register(expira_em=NOW + timedelta(seconds=30))
        sender = AsyncMock(return_value=ResultadoEnvioWhatsApp(
            EstadoEnvioWhatsApp.NAO_ENVIADO, 'conexao', retentativa_segura=True))
        await processar_proximo(self.sessions, sender, agora=NOW)
        self.assertEqual((await self.record(identifier)).estado, 'rejeitado')

    async def test_failure_to_save_after_transport_does_not_blindly_resend(self):
        from app.services import envio_whatsapp_service as service
        identifier = await self.register()
        sender = AsyncMock(return_value=self.accepted())
        with patch.object(service, 'finalizar_envio', new=AsyncMock(side_effect=RuntimeError('Falha simulada'))):
            with self.assertRaises(RuntimeError):
                await service.processar_proximo(self.sessions, sender, agora=NOW)
        self.assertEqual((await self.record(identifier)).estado, 'enviando')
        self.assertIsNone(await service.processar_proximo(self.sessions, sender, agora=NOW + timedelta(seconds=121)))
        self.assertEqual((await self.record(identifier)).estado, 'incerto')
        sender.assert_awaited_once()

    async def test_unexpected_transport_failure_does_not_store_exception_text(self):
        from app.services.envio_whatsapp_service import processar_proximo
        identifier = await self.register()
        sender = AsyncMock(side_effect=RuntimeError('segredo-ficticio-na-excecao'))
        await processar_proximo(self.sessions, sender, agora=NOW)
        row = await self.record(identifier)
        self.assertEqual((row.estado, row.ultimo_erro), ('incerto', 'erro_inesperado'))

    async def test_naive_times_and_bad_event_identity_are_refused(self):
        for values in ({'agora': NOW.replace(tzinfo=None)}, {'origem_uuid': '1'},
                       {'expira_em': NOW}, {'cliente_id': True}):
            with self.subTest(values=values):
                with self.assertRaises((ValueError, TypeError)):
                    await self.register(**values)
        self.assertEqual(await self.count(), 0)
