"""Integração opt-in, somente dados fictícios/SQLite em memória e transporte simulado."""
from datetime import date, datetime, time, timedelta
import unittest
from unittest.mock import AsyncMock, patch
import pytz
from sqlalchemy import func, inspect, select, text, update
import test_auth_access as base

setUpModule = base.setUpModule
TZ = pytz.timezone('America/Sao_Paulo')


class WhatsAppProducerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await base.PaymentRollbackTests.asyncSetUp(self)
        from migrar_envios_whatsapp import criar_estrutura_envios, criar_identidades_envios
        from app.services.automacao_whatsapp_service import AutomacaoWhatsAppDuravel
        async with self.engine.begin() as conn:
            await criar_estrutura_envios(conn, autorizado=True)
            await criar_identidades_envios(conn, autorizado=True)
        self.now = TZ.localize(datetime(2030, 1, 2, 8))
        self.adapter = AutomacaoWhatsAppDuravel(pular_aniversario_legado=False, relogio=lambda: self.now)

    async def events(self):
        from app.models.envio_whatsapp import EnvioWhatsApp
        async with self.sessions() as db:
            return list((await db.execute(select(EnvioWhatsApp).order_by(EnvioWhatsApp.criado_em,
                                                                        EnvioWhatsApp.id))).scalars())

    async def prepare(self):
        from app.services import reminder_service
        with patch.object(reminder_service, 'datetime', wraps=datetime) as clock:
            clock.now.return_value = self.now
            async with self.sessions() as db:
                async with db.begin():
                    return await reminder_service.verificar_e_enviar_lembretes_agendamento(
                        db, envios_duraveis=self.adapter)

    def accepted(self):
        from app.services.resultado_whatsapp import EstadoEnvioWhatsApp, ResultadoEnvioWhatsApp
        return ResultadoEnvioWhatsApp(EstadoEnvioWhatsApp.ACEITO, status_http=201)

    async def flag(self):
        from app.models import Agendamento
        async with self.sessions() as db:
            row = await db.get(Agendamento, 1)
            return row.lembrete_24h_enviado, row.lembrete_1h_enviado, row.lembrete_30min_enviado

    async def uuid(self, kind='agendamento', identifier=1):
        from app.services.origem_whatsapp_service import obter_uuid_origem
        async with self.sessions() as db:
            return await obter_uuid_origem(db, kind, identifier)

    async def edit(self, hour):
        from app.services.agendamento_service import atualizar_agendamento
        async with self.sessions() as db:
            self.adapter.preparar_sessao(db)
            await atualizar_agendamento(db, 1, date(2030, 1, 2), time.fromisoformat(hour), 1, [1])

    async def birthday(self, *, marked=False):
        from app.models import Cliente
        self.now = TZ.localize(datetime(2030, 1, 2, 9))
        async with self.sessions() as db:
            customer = await db.get(Cliente, 1)
            customer.data_nascimento = date(2000, 1, 2)
            customer.parabens_enviado = marked
            await db.commit()

    async def prepare_birthdays(self):
        from app.services import reminder_service
        with patch.object(reminder_service, 'datetime', wraps=datetime) as clock:
            clock.now.return_value = self.now
            async with self.sessions() as db:
                async with db.begin():
                    return await reminder_service.verificar_e_enviar_aniversariantes(
                        db, envios_duraveis=self.adapter)

    async def test_uuid_column_is_not_part_of_existing_orm_contract(self):
        from app.models import Agendamento, Cliente
        self.assertNotIn('whatsapp_origem_uuid', Agendamento.__table__.c)
        self.assertNotIn('whatsapp_origem_uuid', Cliente.__table__.c)
        async with self.engine.connect() as conn:
            columns = await conn.run_sync(lambda sync: {item['name'] for item in inspect(sync).get_columns('clientes')})
        self.assertIn('whatsapp_origem_uuid', columns)
        self.assertIsNone(await self.uuid())

    async def test_identity_migration_rolls_back_without_changing_original_data(self):
        from migrar_envios_whatsapp import reverter_identidades_envios, criar_identidades_envios
        before = await base.PaymentRollbackTests.snapshot(self)
        async with self.engine.begin() as conn:
            await reverter_identidades_envios(conn, autorizado=True)
            await criar_identidades_envios(conn, autorizado=True)
        self.assertEqual(await base.PaymentRollbackTests.snapshot(self), before)

    async def test_identity_migration_refuses_missing_permission_or_prepared_schema(self):
        from migrar_envios_whatsapp import criar_identidades_envios, reverter_identidades_envios
        async with self.engine.begin() as conn:
            with self.assertRaises(PermissionError):
                await reverter_identidades_envios(conn)
            with self.assertRaises(PermissionError):
                await criar_identidades_envios(conn)
            with self.assertRaises(RuntimeError):
                await criar_identidades_envios(conn, autorizado=True)

    async def test_used_identity_cannot_be_removed_by_rollback(self):
        from migrar_envios_whatsapp import reverter_identidades_envios
        await self.prepare()
        origin = await self.uuid()
        async with self.engine.begin() as conn:
            with self.assertRaises(RuntimeError):
                await reverter_identidades_envios(conn, autorizado=True)
        self.assertEqual(await self.uuid(), origin)

    async def test_unmigrated_legacy_reminder_still_uses_original_signature(self):
        from migrar_envios_whatsapp import reverter_identidades_envios
        from app.services import reminder_service
        async with self.engine.begin() as conn:
            await reverter_identidades_envios(conn, autorizado=True)
        sender = AsyncMock(return_value=True)
        with patch.object(reminder_service, 'datetime', wraps=datetime) as clock, patch.object(
                reminder_service, 'enviar_mensagem_automatica', sender):
            clock.now.return_value = self.now
            async with self.sessions() as db:
                await reminder_service.verificar_e_enviar_lembretes_agendamento(db)
        sender.assert_awaited_once()
        self.assertEqual(await self.flag(), (False, True, False))

    async def test_collection_is_idempotent_and_does_not_send_or_mark_flags(self):
        with patch('app.services.reminder_service.enviar_mensagem_automatica', new=AsyncMock()) as sender:
            first = await self.prepare()
            self.assertEqual(await self.prepare(), first)
            sender.assert_not_awaited()
        self.assertEqual(len(await self.events()), 1)
        self.assertEqual(await self.flag(), (False, False, False))
        self.assertIsNotNone(await self.uuid())

    async def test_event_and_new_uuid_rollback_with_producer_transaction(self):
        async with self.sessions() as db:
            with self.assertRaises(RuntimeError):
                async with db.begin():
                    await self.adapter.preparar_lembretes(db, agora=self.now)
                    raise RuntimeError('Falha fictícia antes do commit')
        self.assertEqual(await self.events(), [])
        self.assertIsNone(await self.uuid())

    async def test_three_windows_keep_original_text_and_service_names(self):
        from app.services.reminder_service import selecionar_conteudo_lembrete
        from app.models import Agendamento
        from sqlalchemy.orm import selectinload
        for moment, kind in ((datetime(2030, 1, 1, 9), '24h'),
                             (datetime(2030, 1, 2, 8), '1h'), (datetime(2030, 1, 2, 8, 30), '30min')):
            self.now = TZ.localize(moment)
            await self.prepare()
            event = next(item for item in await self.events() if item.tipo == 'lembrete_' + kind)
            async with self.sessions() as db:
                row = (await db.execute(select(Agendamento).where(Agendamento.id == 1).options(
                    selectinload(Agendamento.cliente), selectinload(Agendamento.barbeiro),
                    selectinload(Agendamento.servicos)))).scalar_one()
                expected = selecionar_conteudo_lembrete(row, self.now)[1]
            self.assertEqual(event.mensagem, expected)
        self.assertEqual(len(await self.events()), 3)

    async def test_acceptance_marks_only_matching_flag_and_prevents_second_send(self):
        await self.prepare()
        sender = AsyncMock(return_value=self.accepted())
        await self.adapter.processar(self.sessions, sender, agora=self.now)
        self.assertEqual(await self.flag(), (False, True, False))
        self.assertEqual(await self.prepare(), [])
        self.assertIsNone(await self.adapter.processar(self.sessions, sender, agora=self.now))
        sender.assert_awaited_once()
        self.assertEqual((await self.events())[0].estado, 'aceito_api')

    async def test_uncertain_result_keeps_flags_false_and_does_not_resend(self):
        from app.services.resultado_whatsapp import EstadoEnvioWhatsApp, ResultadoEnvioWhatsApp
        await self.prepare()
        sender = AsyncMock(return_value=ResultadoEnvioWhatsApp(EstadoEnvioWhatsApp.INCERTO, 'transporte_incerto'))
        await self.adapter.processar(self.sessions, sender, agora=self.now)
        self.assertEqual(await self.flag(), (False, False, False))
        await self.prepare()
        self.assertIsNone(await self.adapter.processar(self.sessions, sender, agora=self.now))
        sender.assert_awaited_once()

    async def test_reschedule_cancels_old_pending_event_in_same_transaction(self):
        await self.prepare()
        await self.edit('10:00')
        self.assertEqual((await self.events())[0].estado, 'cancelado')
        self.assertIsNone(await self.uuid())
        sender = AsyncMock(return_value=self.accepted())
        self.assertIsNone(await self.adapter.processar(self.sessions, sender, agora=self.now))
        sender.assert_not_awaited()

    async def test_returning_to_original_hour_uses_new_revision_and_can_remind_again(self):
        await self.prepare()
        first = await self.uuid()
        sender = AsyncMock(return_value=self.accepted())
        await self.adapter.processar(self.sessions, sender, agora=self.now)
        await self.edit('10:00')
        await self.edit('09:00')
        await self.prepare()
        self.assertNotEqual(await self.uuid(), first)
        await self.adapter.processar(self.sessions, sender, agora=self.now)
        self.assertEqual(sender.await_count, 2)
        self.assertEqual(len(await self.events()), 2)
        self.assertEqual(await self.flag(), (False, True, False))

    async def test_failed_reschedule_rolls_back_revision_and_pending_cancel(self):
        from app.models import Agendamento
        await self.prepare()
        first = await self.uuid()
        async with self.sessions() as db:
            self.adapter.preparar_sessao(db)
            with self.assertRaises(RuntimeError):
                async with db.begin():
                    (await db.get(Agendamento, 1)).hora = time(10)
                    await db.flush()
                    raise RuntimeError('Rollback fictício')
        self.assertEqual(await self.uuid(), first)
        self.assertEqual((await self.events())[0].estado, 'pendente')

    async def test_payment_cancels_pending_reminder(self):
        from app.services.agendamento_service import confirmar_pagamento_e_baixar_estoque
        await self.prepare()
        async with self.sessions() as db:
            self.adapter.preparar_sessao(db)
            await confirmar_pagamento_e_baixar_estoque(db, 1, [1], {})
        self.assertEqual((await self.events())[0].estado, 'cancelado')
        sender = AsyncMock(return_value=self.accepted())
        self.assertIsNone(await self.adapter.processar(self.sessions, sender, agora=self.now))
        sender.assert_not_awaited()

    async def test_changed_phone_refreshes_before_first_attempt(self):
        from app.models import Cliente
        await self.prepare()
        async with self.sessions() as db:
            self.adapter.preparar_sessao(db)
            (await db.get(Cliente, 1)).telefone = '5500000000002'
            await db.commit()
        await self.prepare()
        sender = AsyncMock(return_value=self.accepted())
        await self.adapter.processar(self.sessions, sender, agora=self.now)
        self.assertEqual(sender.call_args.args[0], '5500000000002')
        sender.assert_awaited_once()
        self.assertEqual(len(await self.events()), 1)

    async def test_bulk_change_without_hook_is_still_rejected_before_http(self):
        from app.models import Agendamento
        await self.prepare()
        async with self.sessions() as db:
            await db.execute(update(Agendamento).where(Agendamento.id == 1).values(hora=time(10)))
            await db.commit()
        sender = AsyncMock(return_value=self.accepted())
        self.assertIsNone(await self.adapter.processar(self.sessions, sender, agora=self.now))
        sender.assert_not_awaited()
        self.assertEqual((await self.events())[0].estado, 'cancelado')

    async def test_deleted_origin_does_not_erase_or_consume_cancellation_event(self):
        from app.models import Agendamento
        from app.services.envio_whatsapp_service import registrar_envio
        await self.prepare()
        async with self.sessions() as db:
            async with db.begin():
                await registrar_envio(db, origem_uuid=await self.uuid(), tipo='cancelamento', referencia='teste',
                    destinatario='5500000000000', mensagem='Cancelamento fictício', agendamento_id=1, agora=self.now)
        async with self.sessions() as db:
            self.adapter.preparar_sessao(db)
            await db.delete(await db.get(Agendamento, 1))
            await db.commit()
        states = {item.tipo: item.estado for item in await self.events()}
        self.assertEqual(states, {'lembrete_1h': 'cancelado', 'cancelamento': 'pendente'})
        sender = AsyncMock(return_value=self.accepted())
        self.assertIsNone(await self.adapter.processar(self.sessions, sender, agora=self.now))
        sender.assert_not_awaited()
        self.assertEqual(next(item for item in await self.events() if item.tipo == 'cancelamento').estado, 'pendente')

    async def test_reused_booking_id_gets_a_new_origin(self):
        from app.models import Agendamento
        await self.prepare()
        old = await self.uuid()
        async with self.sessions() as db:
            self.adapter.preparar_sessao(db)
            await db.delete(await db.get(Agendamento, 1))
            await db.commit()
        async with self.sessions() as db:
            db.add(Agendamento(id=1, cliente_id=1, barbeiro_id=1, data=date(2030, 1, 2),
                               hora=time(9), duracao_minutos=20, pago=False))
            await db.commit()
        await self.prepare()
        self.assertNotEqual(await self.uuid(), old)

    async def test_ack_after_reschedule_does_not_mark_new_time_as_sent(self):
        await self.prepare()
        async def send(phone, message):
            await self.edit('10:00')
            return self.accepted()
        sender = AsyncMock(side_effect=send)
        await self.adapter.processar(self.sessions, sender, agora=self.now)
        self.assertEqual((await self.events())[0].estado, 'aceito_api')
        self.assertEqual(await self.flag(), (False, False, False))

    async def test_birthday_first_legacy_flag_and_following_year_each_send_once(self):
        await self.birthday(marked=True)
        sender = AsyncMock(return_value=self.accepted())
        await self.prepare_birthdays()
        await self.adapter.processar(self.sessions, sender, agora=self.now)
        await self.prepare_birthdays()
        self.assertIsNone(await self.adapter.processar(self.sessions, sender, agora=self.now))
        self.now = TZ.localize(datetime(2031, 1, 2, 9))
        await self.prepare_birthdays()
        await self.adapter.processar(self.sessions, sender, agora=self.now)
        await self.prepare_birthdays()
        self.assertIsNone(await self.adapter.processar(self.sessions, sender, agora=self.now))
        self.assertEqual(sender.await_count, 2)
        self.assertEqual({row.referencia for row in await self.events()}, {'2030', '2031'})

    async def test_robot_and_page_birthday_service_share_one_event_and_custom_message(self):
        from app.models import Cliente, Configuracao
        from app.services.whatsapp_service import enviar_parabens_aniversariantes
        await self.birthday()
        async with self.sessions() as db:
            db.add(Configuracao(admin_senha='senha-ficticia-de-teste', msg_aniversario='Parabéns, {nome}!'))
            await db.commit()
        await self.prepare_birthdays()
        async with self.sessions() as db:
            async with db.begin():
                customer = await db.get(Cliente, 1)
                result = await enviar_parabens_aniversariantes(db, [customer],
                    texto_personalizado='Parabéns, {nome}!', envios_duraveis=self.adapter)
        self.assertEqual(result[0]['status'], 'pendente')
        self.assertEqual(len(await self.events()), 1)
        self.assertEqual((await self.events())[0].mensagem, 'Parabéns, Cliente!')
        sender = AsyncMock(return_value=self.accepted())
        await self.adapter.processar(self.sessions, sender, agora=self.now)
        sender.assert_awaited_once()

    async def test_birthday_outside_window_does_not_reset_or_enqueue(self):
        await self.birthday(marked=True)
        for hour, minute in ((8, 2), (23, 0)):
            self.now = TZ.localize(datetime(2030, 1, 2, hour, minute))
            self.assertEqual(await self.prepare_birthdays(), [])
        self.assertEqual(await self.events(), [])
        from app.models import Cliente
        async with self.sessions() as db:
            self.assertTrue((await db.get(Cliente, 1)).parabens_enviado)

    async def test_manual_flag_after_queue_prevents_automatic_duplicate(self):
        from app.models import Cliente
        await self.birthday()
        await self.prepare_birthdays()
        async with self.sessions() as db:
            (await db.get(Cliente, 1)).parabens_enviado = True
            await db.commit()
        sender = AsyncMock(return_value=self.accepted())
        self.assertIsNone(await self.adapter.processar(self.sessions, sender, agora=self.now))
        sender.assert_not_awaited()
