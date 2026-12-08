r"""Integração real e descartável: Python 3.11 + PostgreSQL 15 no Docker local.

Executar da raiz: .\.venv\compat311\Scripts\python.exe -B tests/run_postgresql_validation.py
Não aceita DATABASE_URL, container existente, credencial ou banco informados pelo usuário.
Não faz pull, não usa Compose, não inicia lifespan e não altera volumes persistentes.
"""
import asyncio
import argparse
import base64
from contextlib import ExitStack
from datetime import date, time
from decimal import Decimal
import importlib
import inspect
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import time as clock
import unittest
from unittest.mock import AsyncMock, patch
import uuid

ROOT = Path(__file__).resolve().parents[1]
DOCKER = ['docker', '--context', 'desktop-linux']
IMAGE = 'postgres:15-alpine'
PASSWORD = 'senha-ficticia-exclusiva-do-container-descartavel'
KEY = 'chave-ficticia-da-validacao-postgresql'
STATE = {}


def docker(*args, check=True):
    result = subprocess.run(DOCKER + list(args), capture_output=True, text=True, timeout=45)
    if check and result.returncode:
        raise RuntimeError('Comando Docker da validação falhou: ' + result.stderr.strip())
    return result.stdout.strip()


def engine(schema=None):
    from sqlalchemy.ext.asyncio import create_async_engine
    from sqlalchemy.pool import NullPool
    settings = {'application_name': 'agenda_validacao_backend',
                'statement_timeout': '8000', 'lock_timeout': '8000'}
    if schema:
        if not re.fullmatch(r'agenda_teste_[a-f0-9]{32}', schema):
            raise ValueError('Schema não pertence à validação.')
        settings['search_path'] = schema
    return create_async_engine(STATE['url'], poolclass=NullPool,
                               connect_args={'timeout': 15, 'command_timeout': 10,
                                             'server_settings': settings})


class PostgreSQLValidationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        import httpx
        from itsdangerous import TimestampSigner
        from sqlalchemy import insert, text
        from sqlalchemy.ext.asyncio import async_sessionmaker
        from app.models import Agendamento, Barbeiro, Cliente, Produto, Servico
        from app.models.produto import agendamento_produto
        self.schema = 'agenda_teste_' + uuid.uuid4().hex
        self.bootstrap = engine()
        self.addAsyncCleanup(self.bootstrap.dispose)
        async with self.bootstrap.begin() as conn:
            await conn.execute(text('CREATE SCHEMA "' + self.schema + '"'))
        self.addAsyncCleanup(self.remove_schema)
        self.engine = engine(self.schema)
        self.addAsyncCleanup(self.engine.dispose)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.engine.begin() as conn:
            await conn.run_sync(STATE['database'].Base.metadata.create_all)
        async with self.sessions() as db:
            customer = Cliente(nome='Cliente fictício', telefone='5500000000000',
                               data_nascimento=date(2000, 1, 1))
            barbers = [Barbeiro(nome='Profissional fictício ' + str(i),
                               telefone='550000000000' + str(i)) for i in (1, 2)]
            services = [Servico(nome='Original', preco=Decimal('20'), duracao_minutos=20),
                        Servico(nome='Longo', preco=Decimal('40'), duracao_minutos=45)]
            products = [Produto(nome='Produto fictício ' + str(i), preco=Decimal('15'),
                                estoque=5) for i in (1, 2)]
            db.add_all([customer, *barbers, *services, *products])
            await db.flush()
            for barber in barbers:
                booking = Agendamento(cliente=customer, barbeiro=barber,
                                      data=date(2030, 1, 2), hora=time(9),
                                      duracao_minutos=20, pago=False, is_confirmed=False,
                                      servicos=[services[0]])
                db.add(booking)
                await db.flush()
                await db.execute(insert(agendamento_produto).values(
                    agendamento_id=booking.id, produto_id=products[0].id, quantidade=1))
            await db.commit()
        replacement = patch.object(STATE['database'], 'AsyncSessionLocal', self.sessions)
        replacement.start()
        self.addCleanup(replacement.stop)
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=STATE['app']),
                                       base_url='http://testserver', follow_redirects=False)
        self.addAsyncCleanup(self.client.aclose)
        cookie = TimestampSigner(KEY).sign(base64.b64encode(json.dumps({
            'is_logged': True, 'user_role': 'admin'}).encode())).decode()
        self.client.cookies.set('session', cookie)

    async def remove_schema(self):
        from sqlalchemy import text
        async with self.bootstrap.begin() as conn:
            await conn.execute(text('DROP SCHEMA "' + self.schema + '" CASCADE'))

    async def snapshot(self):
        from sqlalchemy import select
        from app.models import Agendamento, Cliente, Produto
        from app.models.produto import agendamento_produto
        from app.models.servico import agendamento_servico
        async with self.sessions() as db:
            bookings = (await db.execute(select(Agendamento).order_by(Agendamento.id))).scalars().all()
            return {
                'bookings': {a.id: (a.cliente_id, a.barbeiro_id, a.data, a.hora,
                                    a.duracao_minutos, a.pago, a.is_confirmed) for a in bookings},
                'clients': list((await db.execute(select(Cliente.id).order_by(Cliente.id))).scalars()),
                'stock': dict((await db.execute(select(Produto.id, Produto.estoque))).all()),
                'services': [tuple(row) for row in (await db.execute(select(agendamento_servico)
                    .order_by(agendamento_servico.c.agendamento_id, agendamento_servico.c.servico_id))).all()],
                'products': [tuple(row) for row in (await db.execute(select(agendamento_produto)
                    .order_by(agendamento_produto.c.agendamento_id, agendamento_produto.c.produto_id))).all()],
            }

    async def create(self, db, hour='09:00', barber=1, day='2030-01-03'):
        from app.schemas.agendamento import AgendamentoCreate
        return await STATE['service'].criar_agendamento(db, AgendamentoCreate(
            cliente_id=1, barbeiro_id=barber, data=date.fromisoformat(day),
            hora=time.fromisoformat(hour), servico_ids=[1]), ignorar_regras_horario=True)

    async def pay(self, db, booking=1, services=None, products=None):
        return await STATE['service'].confirmar_pagamento_e_baixar_estoque(
            db, booking, [1] if services is None else services,
            {1: 1} if products is None else products)

    async def edit(self, db):
        return await STATE['service'].atualizar_agendamento(
            db, 2, date(2030, 1, 3), time(9), 1, [1])

    async def cancel(self, db):
        return await STATE['service'].remover_agendamento(db, 1)

    async def delete_customer(self, db):
        return await STATE['admin'].excluir_cliente(db, 1)

    async def race(self, first_action, second_action, hook='_get_duracao_total', module='service'):
        """Segunda sessão deve realmente aguardar um lock, observado em pg_locks."""
        from sqlalchemy import text
        ready, second_ready, release = asyncio.Event(), asyncio.Event(), asyncio.Event()
        target = STATE[module]
        original = getattr(target, hook)
        pid = None

        async def pause_first(*args, **kwargs):
            result = await original(*args, **kwargs)
            if not ready.is_set():
                ready.set()
                await release.wait()
            return result

        async def run_second(db):
            nonlocal pid
            pid = await db.scalar(text('SELECT pg_backend_pid()'))
            second_ready.set()
            return await second_action(db)

        tasks = []
        async with self.sessions() as first_db, self.sessions() as second_db:
            try:
                with patch.object(target, hook, new=pause_first):
                    tasks.append(asyncio.create_task(first_action(first_db)))
                    await asyncio.wait_for(ready.wait(), 6)
                    tasks.append(asyncio.create_task(run_second(second_db)))
                    await asyncio.wait_for(second_ready.wait(), 6)
                    async with self.sessions() as monitor:
                        async with asyncio.timeout(6):
                            while not await monitor.scalar(text(
                                'SELECT EXISTS (SELECT 1 FROM pg_locks '
                                'WHERE pid = :pid AND NOT granted)'), {'pid': pid}):
                                if tasks[1].done():
                                    self.fail('A segunda operação terminou sem aguardar o bloqueio: '
                                              + repr(tasks[1].exception()))
                                await asyncio.sleep(0.02)
                    release.set()
                    return await asyncio.wait_for(asyncio.gather(*tasks, return_exceptions=True), 12)
            finally:
                release.set()
                for task in tasks:
                    if not task.done():
                        task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)

    async def test_duplicate_creation_is_rejected_after_waiting(self):
        results = await self.race(self.create, self.create)
        self.assertNotIsInstance(results[0], Exception)
        self.assertIsInstance(results[1], ValueError)
        self.assertEqual(len((await self.snapshot())['bookings']), 3)

    async def test_overlapping_creation_is_rejected_after_waiting(self):
        results = await self.race(self.create, lambda db: self.create(db, hour='09:10'))
        self.assertIsInstance(results[1], ValueError)
        self.assertEqual(len((await self.snapshot())['bookings']), 3)

    async def test_adjacent_creations_both_succeed(self):
        results = await self.race(self.create, lambda db: self.create(db, hour='09:20'))
        self.assertFalse(any(isinstance(result, Exception) for result in results))
        self.assertEqual(len((await self.snapshot())['bookings']), 4)

    async def test_creation_prevents_conflicting_reschedule(self):
        results = await self.race(self.create, self.edit)
        self.assertIsInstance(results[1], ValueError)
        self.assertEqual((await self.snapshot())['bookings'][2][1], 2)

    async def test_reschedule_prevents_conflicting_creation(self):
        results = await self.race(self.edit, self.create)
        self.assertIsInstance(results[1], ValueError)
        self.assertEqual(len((await self.snapshot())['bookings']), 2)

    async def test_duplicate_payment_reduces_stock_only_once(self):
        results = await self.race(self.pay, self.pay)
        self.assertIsInstance(results[0], dict)
        self.assertIsInstance(results[1], ValueError)
        state = await self.snapshot()
        self.assertEqual(state['stock'][1], 4)
        self.assertTrue(state['bookings'][1][5])

    async def test_payment_prevents_cancel(self):
        results = await self.race(self.pay, self.cancel)
        self.assertIsInstance(results[1], ValueError)
        self.assertTrue((await self.snapshot())['bookings'][1][5])

    async def test_cancel_prevents_payment(self):
        results = await self.race(self.cancel, self.pay, hook='bloquear_remarcacao_agendamento')
        self.assertIs(results[0], True)
        self.assertIsInstance(results[1], ValueError)
        state = await self.snapshot()
        self.assertNotIn(1, state['bookings'])
        self.assertEqual(state['stock'][1], 5)

    async def test_last_unit_is_not_sold_twice_by_different_professionals(self):
        from sqlalchemy import update
        from app.models import Produto
        async with self.sessions() as db:
            await db.execute(update(Produto).where(Produto.id == 1).values(estoque=1))
            await db.commit()
        results = await self.race(self.pay, lambda db: self.pay(db, booking=2),
                                  hook='_buscar_produto_para_pagamento')
        self.assertIsInstance(results[1], ValueError)
        state = await self.snapshot()
        self.assertEqual(state['stock'][1], 0)
        self.assertFalse(state['bookings'][2][5])

    async def test_reversed_product_orders_do_not_deadlock(self):
        results = await self.race(lambda db: self.pay(db, products={2: 1, 1: 1}),
                                  lambda db: self.pay(db, booking=2, products={1: 1, 2: 1}),
                                  hook='_buscar_produto_para_pagamento')
        self.assertTrue(all(isinstance(result, dict) for result in results))
        self.assertEqual((await self.snapshot())['stock'], {1: 3, 2: 3})

    async def test_extension_prevents_waiting_conflicting_creation(self):
        results = await self.race(lambda db: self.pay(db, services=[2]),
                                  lambda db: self.create(db, hour='09:30', day='2030-01-02'))
        self.assertIsInstance(results[1], ValueError)
        self.assertEqual((await self.snapshot())['bookings'][1][4], 45)

    async def test_creation_prevents_waiting_payment_extension(self):
        results = await self.race(lambda db: self.create(db, hour='09:30', day='2030-01-02'),
                                  lambda db: self.pay(db, services=[2]))
        self.assertIsInstance(results[1], ValueError)
        state = await self.snapshot()
        self.assertEqual(state['bookings'][1][4:], (20, False, False))
        self.assertEqual(state['stock'][1], 5)

    async def test_payment_prevents_client_cascade_deletion(self):
        results = await self.race(self.pay, self.delete_customer)
        self.assertIsInstance(results[1], ValueError)
        self.assertEqual((await self.snapshot())['clients'], [1])

    async def test_client_deletion_prevents_payment(self):
        results = await self.race(self.delete_customer, self.pay,
                                  hook='bloquear_exclusao_cliente', module='admin')
        self.assertIs(results[0], True)
        self.assertIsInstance(results[1], ValueError)
        state = await self.snapshot()
        self.assertEqual(state['clients'], [])
        self.assertEqual(state['bookings'], {})
        self.assertEqual(state['stock'][1], 5)

    async def test_client_deletion_prevents_orphan_creation(self):
        results = await self.race(self.delete_customer, self.create,
                                  hook='bloquear_exclusao_cliente', module='admin')
        self.assertIs(results[0], True)
        self.assertIsInstance(results[1], ValueError)
        self.assertEqual((await self.snapshot())['bookings'], {})

    async def test_cached_unpaid_booking_is_reloaded_before_payment(self):
        from app.models import Agendamento
        async with self.sessions() as stale:
            cached = await stale.get(Agendamento, 1)
            async with self.sessions() as fresh:
                await self.pay(fresh)
            self.assertFalse(cached.pago)
            with self.assertRaisesRegex(ValueError, 'pago'):
                await self.pay(stale)
            self.assertFalse(stale.in_transaction())
        self.assertEqual((await self.snapshot())['stock'][1], 4)

    async def test_missing_product_rolls_back_all_changes(self):
        before = await self.snapshot()
        async with self.sessions() as db:
            with self.assertRaises(ValueError):
                await self.pay(db, services=[2], products={1: 2, 999: 1})
            self.assertFalse(db.in_transaction())
        self.assertEqual(await self.snapshot(), before)

    async def test_different_professionals_can_write_without_global_exclusion(self):
        ready, release = asyncio.Event(), asyncio.Event()
        original = STATE['service']._get_duracao_total
        async def hold_first(*args, **kwargs):
            result = await original(*args, **kwargs)
            if not ready.is_set():
                ready.set()
                await release.wait()
            return result
        tasks = []
        async with self.sessions() as a, self.sessions() as b:
            try:
                with patch.object(STATE['service'], '_get_duracao_total', new=hold_first):
                    tasks.append(asyncio.create_task(self.create(a)))
                    await asyncio.wait_for(ready.wait(), 6)
                    result = await asyncio.wait_for(self.create(b, barber=2), 6)
                    self.assertEqual(result.barbeiro_id, 2)
                    release.set()
                    await asyncio.wait_for(tasks[0], 6)
            finally:
                release.set()
                for task in tasks:
                    if not task.done():
                        task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
        self.assertEqual(len((await self.snapshot())['bookings']), 4)

    async def test_api_payment_serializes_real_postgresql_state(self):
        response = await self.client.post('/api/agendamentos/1/pagar', params={
            'servico_ids': '2', 'produtos_qtd': json.dumps({1: 2})})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertTrue(response.json()['pago'])
        self.assertEqual(response.json()['duracao_minutos'], 45)
        self.assertEqual((await self.snapshot())['stock'][1], 3)

    async def test_panel_payment_preserves_rollback_on_real_postgresql(self):
        before = await self.snapshot()
        response = await self.client.post('/confirmar-pagamento/1', data={
            'servico': '2', 'produto_id': ['1', '999'], 'quantidade': ['2', '1']})
        self.assertEqual(response.status_code, 303)
        self.assertIn('erro=', response.headers['location'])
        self.assertEqual(await self.snapshot(), before)


    async def test_manual_birthday_and_worker_coordination_on_postgresql(self):
        from datetime import datetime
        import pytz
        from sqlalchemy import select, text
        from migrar_envios_whatsapp import criar_estrutura_envios, criar_identidades_envios
        from app.models import Cliente
        from app.models.envio_whatsapp import EnvioWhatsApp
        from app.services.automacao_whatsapp_service import AutomacaoWhatsAppDuravel, AcaoManualBloqueada
        from app.services.envio_whatsapp_service import reservar_proximo, marcar_envio_iniciado
        async with self.sessions() as db:
            (await db.get(Cliente, 1)).data_nascimento = date(2000, 1, 2)
            await db.commit()
        before = await self.snapshot()
        async with self.engine.begin() as conn:
            await criar_estrutura_envios(conn, autorizado=True)
            await criar_identidades_envios(conn, autorizado=True)
        now = pytz.timezone('America/Sao_Paulo').localize(datetime(2030, 1, 2, 9))
        adapter = AutomacaoWhatsAppDuravel(pular_aniversario_legado=False, relogio=lambda: now)
        async def manual():
            try:
                async with self.sessions() as db:
                    async with db.begin():
                        await adapter.registrar_acao_manual(db, 1, acao='enviar', agora=now)
                return True
            except AcaoManualBloqueada:
                return False
        results = await asyncio.gather(manual(), manual())
        self.assertEqual(sorted(results), [False, True])
        async with self.sessions() as db:
            rows = list((await db.execute(select(EnvioWhatsApp))).scalars())
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0].ultimo_erro, 'manual_iniciado')
        now = pytz.timezone('America/Sao_Paulo').localize(datetime(2031, 1, 2, 9))
        async with self.sessions() as db:
            async with db.begin():
                await adapter.preparar_aniversarios(db, agora=now)
        async with self.sessions() as db:
            async with db.begin():
                reservation = await reservar_proximo(db, agora=now, tipos=('aniversario',))
        ready = asyncio.Event()
        pid = None
        async def late_manual():
            nonlocal pid
            async with self.sessions() as db:
                async with db.begin():
                    pid = await db.scalar(text('SELECT pg_backend_pid()'))
                    ready.set()
                    await adapter.registrar_acao_manual(db, 1, acao='enviar', agora=now)
        task = None
        try:
            async with self.sessions() as worker:
                async with worker.begin():
                    self.assertTrue(await adapter.validar_reserva(worker, reservation, agora=now))
                    task = asyncio.create_task(late_manual())
                    await asyncio.wait_for(ready.wait(), timeout=5)
                    deadline = asyncio.get_running_loop().time() + 5
                    async with self.sessions() as observer:
                        while not await observer.scalar(text(
                                'SELECT EXISTS (SELECT 1 FROM pg_locks WHERE pid = :pid AND NOT granted)'),
                                {'pid': pid}):
                            if asyncio.get_running_loop().time() > deadline:
                                self.fail('A ação manual não aguardou a origem bloqueada.')
                            await asyncio.sleep(0.02)
                    self.assertTrue(await marcar_envio_iniciado(worker, reservation, agora=now))
            with self.assertRaises(AcaoManualBloqueada):
                await asyncio.wait_for(task, timeout=5)
        finally:
            if task is not None and not task.done():
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
        async with self.sessions() as db:
            event = await db.get(EnvioWhatsApp, reservation.id)
            self.assertEqual(event.estado, 'enviando')
            self.assertFalse((await db.get(Cliente, 1)).parabens_enviado)
        self.assertEqual(await self.snapshot(), before)


    async def test_customer_edit_and_send_intent_use_same_lock_order_on_postgresql(self):
        from datetime import datetime
        import pytz
        from sqlalchemy import text
        from migrar_envios_whatsapp import criar_estrutura_envios, criar_identidades_envios
        from app.models import Cliente
        from app.services.automacao_whatsapp_service import AutomacaoWhatsAppDuravel
        from app.services.envio_whatsapp_service import reservar_proximo, marcar_envio_iniciado
        async with self.sessions() as db:
            customer = await db.get(Cliente, 1)
            customer.data_nascimento = date(2000, 1, 2)
            await db.commit()
        async with self.engine.begin() as conn:
            await criar_estrutura_envios(conn, autorizado=True)
            await criar_identidades_envios(conn, autorizado=True)
        now = pytz.timezone('America/Sao_Paulo').localize(datetime(2030, 1, 2, 9))
        adapter = AutomacaoWhatsAppDuravel(pular_aniversario_legado=False, relogio=lambda: now)
        async with self.sessions() as db:
            async with db.begin():
                await adapter.preparar_aniversarios(db, agora=now)
        async with self.sessions() as db:
            async with db.begin():
                reservation = await reservar_proximo(db, agora=now)
        ready = asyncio.Event()
        editor_pid = None
        async def edit():
            nonlocal editor_pid
            async with self.sessions() as db:
                adapter.preparar_sessao(db)
                async with db.begin():
                    editor_pid = await db.scalar(text('SELECT pg_backend_pid()'))
                    (await db.get(Cliente, 1)).nome = 'Cliente fictício editado'
                    ready.set()
                    await db.flush()
        editor = None
        try:
            async with self.sessions() as worker:
                async with worker.begin():
                    self.assertTrue(await adapter.validar_reserva(worker, reservation, agora=now))
                    editor = asyncio.create_task(edit())
                    await asyncio.wait_for(ready.wait(), timeout=5)
                    deadline = asyncio.get_running_loop().time() + 5
                    async with self.sessions() as observer:
                        while not await observer.scalar(text(
                                'SELECT EXISTS (SELECT 1 FROM pg_locks WHERE pid = :pid AND NOT granted)'),
                                {'pid': editor_pid}):
                            if asyncio.get_running_loop().time() > deadline:
                                self.fail('A segunda transação não aguardou o lock da origem.')
                            await asyncio.sleep(0.02)
                    self.assertTrue(await asyncio.wait_for(
                        marcar_envio_iniciado(worker, reservation, agora=now), timeout=4))
            await asyncio.wait_for(editor, timeout=5)
        finally:
            if editor is not None and not editor.done():
                editor.cancel()
                await asyncio.gather(editor, return_exceptions=True)


    async def test_durable_reminder_producers_and_revisions_on_postgresql(self):
        from datetime import datetime
        import pytz
        from sqlalchemy import func, select
        from migrar_envios_whatsapp import criar_estrutura_envios, criar_identidades_envios, reverter_identidades_envios
        from app.models import Agendamento
        from app.models.envio_whatsapp import EnvioWhatsApp
        from app.services.automacao_whatsapp_service import AutomacaoWhatsAppDuravel
        from app.services.origem_whatsapp_service import obter_uuid_origem
        from app.services.resultado_whatsapp import EstadoEnvioWhatsApp, ResultadoEnvioWhatsApp
        async with self.sessions() as db:
            (await db.get(Agendamento, 2)).data = date(2030, 1, 4)
            await db.commit()
        before = await self.snapshot()
        async with self.engine.begin() as conn:
            await criar_estrutura_envios(conn, autorizado=True)
            await criar_identidades_envios(conn, autorizado=True)
            await reverter_identidades_envios(conn, autorizado=True)
            await criar_identidades_envios(conn, autorizado=True)
        now = pytz.timezone('America/Sao_Paulo').localize(datetime(2030, 1, 2, 8))
        adapter = AutomacaoWhatsAppDuravel(pular_aniversario_legado=False, relogio=lambda: now)
        async def collect():
            async with self.sessions() as db:
                async with db.begin():
                    return await adapter.preparar_lembretes(db, agora=now)
        results = await asyncio.gather(collect(), collect())
        self.assertEqual(results[0], results[1])
        self.assertEqual(len(results[0]), 1)
        async with self.sessions() as db:
            first_origin = await obter_uuid_origem(db, 'agendamento', 1)
            self.assertEqual(await db.scalar(select(func.count(EnvioWhatsApp.id))), 1)
        sender = AsyncMock(return_value=ResultadoEnvioWhatsApp(EstadoEnvioWhatsApp.ACEITO, status_http=201))
        await adapter.processar(self.sessions, sender, agora=now)
        async with self.sessions() as db:
            self.assertTrue((await db.get(Agendamento, 1)).lembrete_1h_enviado)
        for hour in (time(10), time(9)):
            async with self.sessions() as db:
                adapter.preparar_sessao(db)
                await STATE['service'].atualizar_agendamento(db, 1, date(2030, 1, 2), hour, 1, [1])
        await collect()
        async with self.sessions() as db:
            self.assertNotEqual(await obter_uuid_origem(db, 'agendamento', 1), first_origin)
        await adapter.processar(self.sessions, sender, agora=now)
        self.assertEqual(sender.await_count, 2)
        self.assertEqual(await self.snapshot(), before)

    async def test_durable_birthdays_send_once_each_year_on_postgresql(self):
        from datetime import datetime
        import pytz
        from sqlalchemy import select
        from migrar_envios_whatsapp import criar_estrutura_envios, criar_identidades_envios
        from app.models import Cliente
        from app.models.envio_whatsapp import EnvioWhatsApp
        from app.services.automacao_whatsapp_service import AutomacaoWhatsAppDuravel
        from app.services.resultado_whatsapp import EstadoEnvioWhatsApp, ResultadoEnvioWhatsApp
        async with self.sessions() as db:
            customer = await db.get(Cliente, 1)
            customer.data_nascimento = date(2000, 1, 2)
            customer.parabens_enviado = True
            await db.commit()
        before = await self.snapshot()
        async with self.engine.begin() as conn:
            await criar_estrutura_envios(conn, autorizado=True)
            await criar_identidades_envios(conn, autorizado=True)
        now = pytz.timezone('America/Sao_Paulo').localize(datetime(2030, 1, 2, 9))
        adapter = AutomacaoWhatsAppDuravel(pular_aniversario_legado=False, relogio=lambda: now)
        async def collect():
            async with self.sessions() as db:
                async with db.begin():
                    return await adapter.preparar_aniversarios(db, agora=now)
        await asyncio.gather(collect(), collect())
        sender = AsyncMock(return_value=ResultadoEnvioWhatsApp(EstadoEnvioWhatsApp.ACEITO, status_http=201))
        await adapter.processar(self.sessions, sender, agora=now)
        await collect()
        self.assertIsNone(await adapter.processar(self.sessions, sender, agora=now))
        now = pytz.timezone('America/Sao_Paulo').localize(datetime(2031, 1, 2, 9))
        await collect()
        await adapter.processar(self.sessions, sender, agora=now)
        await collect()
        self.assertIsNone(await adapter.processar(self.sessions, sender, agora=now))
        self.assertEqual(sender.await_count, 2)
        async with self.sessions() as db:
            years = list((await db.execute(select(EnvioWhatsApp.referencia))).scalars())
            self.assertEqual(sorted(years), ['2030', '2031'])
            self.assertTrue((await db.get(Cliente, 1)).parabens_enviado)
        self.assertEqual(await self.snapshot(), before)


    async def test_whatsapp_registry_and_claims_are_atomic_on_postgresql(self):
        from datetime import datetime, timezone
        from sqlalchemy import func, select
        from migrar_envios_whatsapp import criar_estrutura_envios, reverter_estrutura_envios
        from app.models.envio_whatsapp import EnvioWhatsApp
        from app.services.envio_whatsapp_service import registrar_envio, reservar_proximo, marcar_envio_iniciado, finalizar_envio
        from app.services.resultado_whatsapp import EstadoEnvioWhatsApp, ResultadoEnvioWhatsApp
        before = await self.snapshot()
        async with self.engine.begin() as conn:
            await criar_estrutura_envios(conn, autorizado=True)
            await reverter_estrutura_envios(conn, autorizado=True)
            await criar_estrutura_envios(conn, autorizado=True)
        now = datetime(2030, 1, 2, 12, tzinfo=timezone.utc)
        origin = str(uuid.uuid4())
        async def register():
            async with self.sessions() as db:
                async with db.begin():
                    row = await registrar_envio(db, origem_uuid=origin, tipo='lembrete_1h',
                        referencia='2030-01-02T13:00', destinatario='5500000000001',
                        mensagem='Lembrete fictício', agora=now)
                    return row.id
        identifiers = await asyncio.gather(register(), register())
        self.assertEqual(identifiers[0], identifiers[1])
        barrier = asyncio.Event()
        reached = 0
        async def claim():
            nonlocal reached
            async with self.sessions() as db:
                async with db.begin():
                    item = await reservar_proximo(db, agora=now)
                    reached += 1
                    if reached == 2:
                        barrier.set()
                    await asyncio.wait_for(barrier.wait(), timeout=4)
                    return item
        # A primeira transação fica aberta: a segunda precisa saltar o lock.
        claims = await asyncio.wait_for(asyncio.gather(claim(), claim()), timeout=7)
        self.assertEqual(sum(item is None for item in claims), 1)
        reservation = next(item for item in claims if item is not None)
        async with self.sessions() as db:
            async with db.begin():
                self.assertTrue(await marcar_envio_iniciado(db, reservation, agora=now))
        async with self.sessions() as db:
            async with db.begin():
                self.assertTrue(await finalizar_envio(db, reservation,
                    ResultadoEnvioWhatsApp(EstadoEnvioWhatsApp.ACEITO, status_http=201), agora=now))
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count(EnvioWhatsApp.id))), 1)
            row = await db.get(EnvioWhatsApp, identifiers[0])
            self.assertEqual((row.estado, row.tentativas), ('aceito_api', 1))
        self.assertEqual(await self.snapshot(), before)

    async def test_whatsapp_uncertain_result_is_not_retried_on_postgresql(self):
        from datetime import datetime, timedelta, timezone
        from migrar_envios_whatsapp import criar_estrutura_envios
        from app.models.envio_whatsapp import EnvioWhatsApp
        from app.services.envio_whatsapp_service import registrar_envio, processar_proximo
        from app.services.resultado_whatsapp import EstadoEnvioWhatsApp, ResultadoEnvioWhatsApp
        before = await self.snapshot()
        async with self.engine.begin() as conn:
            await criar_estrutura_envios(conn, autorizado=True)
        now = datetime(2030, 1, 2, 12, tzinfo=timezone.utc)
        async with self.sessions() as db:
            async with db.begin():
                row = await registrar_envio(db, origem_uuid=str(uuid.uuid4()), tipo='aniversario',
                    referencia='2030', destinatario='5500000000001', mensagem='Fictício', agora=now)
                identifier = row.id
        sender = AsyncMock(return_value=ResultadoEnvioWhatsApp(
            EstadoEnvioWhatsApp.INCERTO, 'transporte_incerto'))
        self.assertEqual(await processar_proximo(self.sessions, sender, agora=now), identifier)
        self.assertIsNone(await processar_proximo(self.sessions, sender, agora=now + timedelta(days=1)))
        sender.assert_awaited_once()
        async with self.sessions() as db:
            row = await db.get(EnvioWhatsApp, identifier)
            self.assertEqual((row.estado, row.tentativas), ('incerto', 1))
        self.assertEqual(await self.snapshot(), before)


    async def test_administrative_availability_query_on_real_postgresql(self):
        from app.models import Agendamento
        async with self.sessions() as db:
            booking = await db.get(Agendamento, 1)
            booking.hora = time(23, 50)
            booking.duracao_minutos = 40
            await db.commit()
        before = await self.snapshot()
        params = [('data', '2030-01-03'), ('barbeiro_id', '1'), ('servico_ids', '1')]
        response = await self.client.get('/api/agendamentos/horarios-disponiveis', params=params)
        self.assertEqual(response.status_code, 200, response.text)
        data = response.json()
        self.assertEqual(data['duracao_minutos'], 20)
        self.assertEqual(data['buffer_minutos'], 0)
        self.assertEqual(response.headers['cache-control'], 'no-store')
        self.assertNotIn('00:20', data['horarios_disponiveis'])
        self.assertIn('00:30', data['horarios_disponiveis'])
        self.assertIn('23:50', data['horarios_disponiveis'])
        response = await self.client.get('/api/agendamentos/horarios-disponiveis', params={
            'data': '2030-01-03', 'barbeiro_id': 2, 'servico_ids': 1})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertIn('00:00', response.json()['horarios_disponiveis'])
        response = await self.client.get('/api/agendamentos/horarios-disponiveis', params=[
            ('data', '2030-01-03'), ('barbeiro_id', '1'),
            ('servico_ids', '1'), ('servico_ids', '2'), ('servico_ids', '1')])
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()['duracao_minutos'], 65)
        self.assertEqual(response.json()['servico_ids'], [1, 2])
        self.assertEqual(await self.snapshot(), before)


    async def test_administrative_edit_availability_on_real_postgresql(self):
        from app.models import Agendamento
        async with self.sessions() as db:
            (await db.get(Agendamento, 1)).hora = time(9, 7)
            db.add(Agendamento(cliente_id=1, barbeiro_id=1, data=date(2030, 1, 2),
                               hora=time(9, 40), duracao_minutos=20, pago=False, is_confirmed=False))
            await db.commit()
        before = await self.snapshot()
        path = '/api/agendamentos/horarios-disponiveis'
        params = {'data': '2030-01-02', 'barbeiro_id': 1, 'servico_ids': 1, 'agendamento_id': 1}
        response = await self.client.get(path, params=params)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.headers['cache-control'], 'no-store')
        self.assertEqual(response.json()['agendamento_id'], 1)
        self.assertIn('09:07', response.json()['horarios_disponiveis'])
        self.assertIn('09:20', response.json()['horarios_disponiveis'])
        self.assertNotIn('09:30', response.json()['horarios_disponiveis'])
        self.assertNotIn('09:40', response.json()['horarios_disponiveis'])
        response = await self.client.get(path, params={**params, 'servico_ids': 2})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()['duracao_minutos'], 45)
        self.assertNotIn('09:07', response.json()['horarios_disponiveis'])
        response = await self.client.get(path, params={k: v for k, v in params.items() if k != 'servico_ids'})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()['duracao_minutos'], 30)
        self.assertEqual(response.json()['servico_ids'], [])
        self.assertIn('09:07', response.json()['horarios_disponiveis'])
        self.assertIn('09:10', response.json()['horarios_disponiveis'])
        response = await self.client.get(path, params={**params, 'barbeiro_id': 2})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertNotIn('09:07', response.json()['horarios_disponiveis'])
        self.assertIn('09:20', response.json()['horarios_disponiveis'])
        self.assertEqual((await self.client.get(path, params={**params, 'agendamento_id': 999})).status_code, 404)
        self.assertEqual(await self.snapshot(), before)
        async with self.sessions() as db:
            (await db.get(Agendamento, 1)).pago = True
            await db.commit()
        paid = await self.snapshot()
        self.assertEqual((await self.client.get(path, params=params)).status_code, 409)
        self.assertEqual(await self.snapshot(), paid)


    async def test_customer_list_search_pagination_and_history_on_postgresql(self):
        from datetime import timedelta
        from urllib.parse import parse_qs, urlsplit
        from app.models import Agendamento, Cliente
        from app.routers import cadastros
        from app.services import admin_service
        class FixedDate(date):
            @classmethod
            def today(cls):
                return date(2030, 1, 2)
        async with self.sessions() as db:
            db.add_all([Cliente(id=100+i, nome=f'Lote {i:02}', telefone=f'55110000{i:05}',
                                data_nascimento=date(2000, 1, 1)) for i in range(30)])
            db.add(Cliente(id=200, nome='Nome_100%', telefone='5500000000004', data_nascimento=date(2000, 1, 1)))
            for i, delta in enumerate((-365, -7, 1)):
                db.add(Agendamento(cliente_id=1, barbeiro_id=1, data=date(2030, 1, 2)+timedelta(days=delta),
                                   hora=time(12, i), duracao_minutos=20, pago=bool(i%2), is_confirmed=False))
            await db.commit()
        before = await self.snapshot()
        with patch.object(admin_service, 'date', FixedDate):
            with patch.object(cadastros.templates, 'TemplateResponse', wraps=cadastros.templates.TemplateResponse) as render:
                response = await self.client.get('/lista-clientes', params={'q': 'lote', 'pagina': 2})
                self.assertEqual(response.status_code, 200, response.text)
                context = render.call_args.args[1]
                self.assertEqual((context['total_clientes'], context['total_paginas'], context['inicio'], context['fim']), (30, 2, 26, 30))
                self.assertEqual([c['cliente'].id for c in context['clientes']], list(range(125, 130)))
                response = await self.client.get('/lista-clientes', params={'q': '+55 (00) 00000-0000'})
                self.assertEqual(response.status_code, 200, response.text)
                context = render.call_args.args[1]
                self.assertEqual(context['total_clientes'], 1)
                self.assertEqual((context['clientes'][0]['visitas_total'], context['clientes'][0]['visitas_ultima_semana']), (4, 3))
                response = await self.client.get('/lista-clientes', params={'q': '%'})
                self.assertEqual(response.status_code, 200, response.text)
                self.assertEqual([c['cliente'].id for c in render.call_args.args[1]['clientes']], [200])
                response = await self.client.get('/lista-clientes', params={'q': 'Lote', 'pagina': 10**30})
                self.assertEqual(response.status_code, 200, response.text)
                self.assertEqual(render.call_args.args[1]['pagina'], 2)
        self.assertEqual(await self.snapshot(), before)
        response = await self.client.post('/editar-cliente/1', data={
            'nome': 'Cliente fictício', 'telefone': '5500000000000', 'data_nascimento': '2000-01-01',
            'origem': 'lista', 'q': 'Lote & Nome', 'pagina': '2'})
        self.assertEqual(response.status_code, 303)
        url = urlsplit(response.headers['location'])
        self.assertEqual(url.path, '/lista-clientes')
        self.assertEqual((parse_qs(url.query)['q'], parse_qs(url.query)['pagina']), (['Lote & Nome'], ['2']))
        self.assertEqual(await self.snapshot(), before)


    async def test_financial_schema_migration_on_postgresql(self):
        from sqlalchemy import event, inspect
        from sqlalchemy.schema import CreateTable
        from migrar_historico_financeiro import criar_estrutura_financeira, reverter_estrutura_financeira
        before = await self.snapshot()
        def fail(conn, clause, multiparams, params, options):
            if isinstance(clause, CreateTable) and clause.element.name == 'pagamento_itens':
                raise RuntimeError('Falha DDL fictícia')
        event.listen(self.engine.sync_engine, 'before_execute', fail)
        try:
            async with self.engine.begin() as conn:
                with self.assertRaises(RuntimeError):
                    await criar_estrutura_financeira(conn, autorizado=True)
                self.assertFalse(await conn.run_sync(lambda c: inspect(c).has_table('pagamentos_registrados')))
        finally:
            event.remove(self.engine.sync_engine, 'before_execute', fail)
        async with self.engine.connect() as conn:
            transaction = await conn.begin()
            await criar_estrutura_financeira(conn, autorizado=True)
            await transaction.rollback()
        async with self.engine.begin() as conn:
            self.assertFalse(await conn.run_sync(lambda c: inspect(c).has_table('pagamentos_registrados')))
            await criar_estrutura_financeira(conn, autorizado=True)
            with self.assertRaises(RuntimeError):
                await criar_estrutura_financeira(conn, autorizado=True)
            await reverter_estrutura_financeira(conn, autorizado=True)
            self.assertFalse(await conn.run_sync(lambda c: inspect(c).has_table('pagamento_itens')))
            self.assertFalse(await conn.run_sync(lambda c: inspect(c).has_table('pagamentos_registrados')))
        self.assertEqual(await self.snapshot(), before)


    async def test_financial_records_precision_and_unique_origin_on_postgresql(self):
        from decimal import Decimal
        from sqlalchemy import func, select
        from sqlalchemy.exc import IntegrityError
        from app.models.pagamento_registrado import PagamentoRegistrado, PagamentoItem
        from migrar_historico_financeiro import criar_estrutura_financeira, reverter_estrutura_financeira
        from test_financial_structure import pagamento_ficticio, NOW
        async with self.engine.begin() as conn:
            await criar_estrutura_financeira(conn, autorizado=True)
        before = await self.snapshot()
        payment = pagamento_ficticio()
        payment.itens = [PagamentoItem(posicao=1, tipo='produto', referencia_id=1, nome='Valor fictício',
            quantidade=3, preco_unitario=Decimal('123456789012345678.91'), subtotal=Decimal('370370367037037036.73'))]
        payment.total_servicos, payment.total_produtos, payment.total_geral = Decimal('0'), payment.itens[0].subtotal, payment.itens[0].subtotal
        async with self.sessions() as db:
            db.add(payment)
            await db.commit()
        async with self.sessions() as db:
            record = await db.get(PagamentoRegistrado, payment.id)
            self.assertEqual(record.total_geral, Decimal('370370367037037036.73'))
            self.assertEqual(record.confirmado_em, NOW)
            record.total_geral = Decimal('1')
            with self.assertRaises(ValueError):
                await db.commit()
            await db.rollback()
        async def candidate():
            async with self.sessions() as db:
                value = pagamento_ficticio(2)
                value.barbeiro_id, value.barbeiro_nome = 2, 'Profissional fictício 2'
                db.add(value)
                try:
                    await db.commit()
                    return True
                except IntegrityError:
                    await db.rollback()
                    return False
        outcomes = await asyncio.wait_for(asyncio.gather(candidate(), candidate()), timeout=12)
        self.assertEqual(sorted(outcomes), [False, True])
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(PagamentoRegistrado)), 2)
            self.assertEqual(await db.scalar(select(func.count()).select_from(PagamentoItem)), 3)
        async with self.engine.begin() as conn:
            with self.assertRaises(RuntimeError):
                await reverter_estrutura_financeira(conn, autorizado=True)
        self.assertEqual(await self.snapshot(), before)


    async def _preparar_financeiro(self):
        from app.services.registro_financeiro_service import RegistroFinanceiro
        from migrar_historico_financeiro import criar_estrutura_financeira
        from test_financial_structure import NOW
        async with self.engine.begin() as conn:
            await criar_estrutura_financeira(conn, autorizado=True)
        registry = RegistroFinanceiro(relogio=lambda: NOW)
        state = STATE['app'].state
        present, previous = hasattr(state, 'registro_financeiro'), getattr(state, 'registro_financeiro', None)
        def restore():
            if present:
                state.registro_financeiro = previous
            elif hasattr(state, 'registro_financeiro'):
                del state.registro_financeiro
            STATE.pop('registro_financeiro_teste', None)
        self.addCleanup(restore)
        state.registro_financeiro = registry
        STATE['registro_financeiro_teste'] = registry
        return registry

    async def _pagar_financeiro(self, db, booking=1, products=None):
        return await STATE['service'].confirmar_pagamento_e_baixar_estoque(
            db, booking, [1], {1: 2} if products is None else products,
            registro_financeiro=STATE['registro_financeiro_teste'])

    async def test_financial_payment_atomicity_on_postgresql(self):
        from app.models.pagamento_registrado import PagamentoRegistrado, PagamentoItem
        from sqlalchemy import func, select
        registry = await self._preparar_financeiro()
        results = await self.race(self._pagar_financeiro, self._pagar_financeiro,
                                 hook='preparar', module='registro_financeiro_teste')
        self.assertIsInstance(results[0], dict)
        self.assertEqual(results[0]['total_geral'], 50.0)
        self.assertIsInstance(results[1], ValueError)
        self.assertEqual((await self.snapshot())['stock'][1], 3)
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(PagamentoRegistrado)), 1)
            self.assertEqual(await db.scalar(select(func.count()).select_from(PagamentoItem)), 2)
        response = await self.client.post('/api/agendamentos/1/pagar', params={'servico_ids': 1})
        self.assertEqual(response.status_code, 400)
        before = await self.snapshot()
        original = registry.registrar
        async def fail(*args, **kwargs):
            await original(*args, **kwargs)
            raise RuntimeError('marcador_interno_ficticio')
        with patch.object(registry, 'registrar', new=fail):
            response = await self.client.post('/api/agendamentos/2/pagar', params={
                'servico_ids': 1, 'produtos_qtd': '{"1":2}'})
        self.assertEqual(response.status_code, 500)
        self.assertNotIn('marcador_interno', response.text)
        self.assertEqual(await self.snapshot(), before)
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(PagamentoRegistrado)), 1)
            self.assertEqual(await db.scalar(select(func.count()).select_from(PagamentoItem)), 2)

    async def test_financial_payment_blocks_catalog_price_changes_on_postgresql(self):
        from app.models import Servico, Produto
        from app.models.pagamento_registrado import PagamentoRegistrado, PagamentoItem
        from sqlalchemy import select, update
        await self._preparar_financeiro()
        async def change_prices(db):
            await db.execute(update(Servico).where(Servico.id == 1).values(preco=Decimal('80'), duracao_minutos=45))
            await db.execute(update(Produto).where(Produto.id == 1).values(preco=Decimal('25')))
            await db.commit()
            return 'alterado'
        results = await self.race(self._pagar_financeiro, change_prices,
                                 hook='preparar', module='registro_financeiro_teste')
        self.assertIsInstance(results[0], dict)
        self.assertEqual(results[0]['total_geral'], 50.0)
        self.assertEqual(results[1], 'alterado')
        async with self.sessions() as db:
            record = await db.scalar(select(PagamentoRegistrado))
            prices = (await db.execute(select(PagamentoItem.preco_unitario).order_by(PagamentoItem.posicao))).scalars().all()
            self.assertEqual(record.total_geral, Decimal('50'))
            self.assertEqual(prices, [Decimal('20'), Decimal('15')])
            self.assertEqual((await db.get(Servico, 1)).preco, Decimal('80'))
            self.assertEqual((await db.get(Produto, 1)).preco, Decimal('25'))

    async def _disputar_exclusao_catalogo_financeiro(self, tipo):
        from starlette.requests import Request
        from sqlalchemy import select
        from app.models import Produto, Servico
        from app.models.pagamento_registrado import PagamentoRegistrado, PagamentoItem
        from app.routers import cadastros
        await self._preparar_financeiro()
        async def remove(db):
            path = '/excluir-servico/1' if tipo == 'servico' else '/excluir-produto/1'
            request = Request({'type': 'http', 'method': 'GET', 'path': path, 'headers': [],
                'app': STATE['app'], 'session': {'is_logged': True, 'user_role': 'admin'}})
            action = cadastros.excluir_servico if tipo == 'servico' else cadastros.excluir_produto
            return await action(1, request, db)
        results = await self.race(self._pagar_financeiro, remove,
                                 hook='preparar', module='registro_financeiro_teste')
        self.assertIsInstance(results[0], dict)
        self.assertEqual(results[0]['total_geral'], 50.0)
        self.assertEqual(results[1].status_code, 303)
        self.assertIn('msg=excluido', results[1].headers['location'])
        async with self.sessions() as db:
            self.assertIsNone(await db.get(Servico if tipo == 'servico' else Produto, 1))
            record = await db.scalar(select(PagamentoRegistrado))
            items = (await db.execute(select(PagamentoItem).order_by(PagamentoItem.posicao))).scalars().all()
            self.assertEqual(record.total_geral, Decimal('50'))
            self.assertEqual([i.subtotal for i in items], [Decimal('20'), Decimal('30')])

    async def test_legacy_payment_rejects_missing_services_on_postgresql(self):
        before = await self.snapshot()
        async with self.sessions() as db:
            with self.assertRaisesRegex(ValueError, 'não foram encontrados'):
                await self.pay(db, services=[1, 999], products={1: 2})
            await db.commit()
        self.assertEqual(await self.snapshot(), before)

    async def test_legacy_service_deletion_waits_for_payment_on_postgresql(self):
        from starlette.requests import Request
        from app.models import Servico, Agendamento
        from app.routers import cadastros
        async def remove(db):
            request = Request({'type': 'http', 'method': 'GET', 'path': '/excluir-servico/1',
                'headers': [], 'app': STATE['app'],
                'session': {'is_logged': True, 'user_role': 'admin'}})
            return await cadastros.excluir_servico(1, request, db)
        # A pausa ocorre após ler/validar os serviços com FOR SHARE.
        # race exige lock não concedido real em pg_locks antes de liberar.
        results = await self.race(self.pay, remove)
        self.assertIsInstance(results[0], dict)
        self.assertEqual(results[0]['total_geral'], 35.0)
        self.assertEqual(results[1].status_code, 303)
        self.assertIn('msg=excluido', results[1].headers['location'])
        async with self.sessions() as db:
            self.assertTrue((await db.get(Agendamento, 1)).pago)
            self.assertIsNone(await db.get(Servico, 1))

    async def test_financial_service_deletion_waits_for_payment_on_postgresql(self):
        await self._disputar_exclusao_catalogo_financeiro('servico')

    async def test_financial_product_deletion_waits_for_payment_on_postgresql(self):
        await self._disputar_exclusao_catalogo_financeiro('produto')

    async def test_financial_payments_different_barbers_share_catalog_on_postgresql(self):
        from sqlalchemy import delete, select, func
        from app.models.produto import agendamento_produto
        from app.models.pagamento_registrado import PagamentoRegistrado
        registry = await self._preparar_financeiro()
        async with self.sessions() as db:
            # Nenhum produto compartilhado a disputar; apenas o serviço em comum.
            await db.execute(delete(agendamento_produto))
            await db.commit()
        ready, release = asyncio.Event(), asyncio.Event()
        original = registry.preparar
        async def hold(*args, **kwargs):
            result = await original(*args, **kwargs)
            if not ready.is_set():
                ready.set()
                await release.wait()
            return result
        tasks = []
        async with self.sessions() as first, self.sessions() as second:
            try:
                with patch.object(registry, 'preparar', new=hold):
                    tasks.append(asyncio.create_task(self._pagar_financeiro(first, 1, {})))
                    await asyncio.wait_for(ready.wait(), 6)
                    tasks.append(asyncio.create_task(self._pagar_financeiro(second, 2, {})))
                    completed = await asyncio.wait_for(asyncio.shield(tasks[1]), 6)
                    self.assertEqual(completed['total_geral'], 20.0)
                    self.assertFalse(tasks[0].done())
                    release.set()
                    self.assertEqual((await asyncio.wait_for(tasks[0], 6))['total_geral'], 20.0)
            finally:
                release.set()
                for task in tasks:
                    if not task.done():
                        task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(PagamentoRegistrado)), 2)
        self.assertEqual((await self.snapshot())['stock'][1], 5)


    async def test_financial_stock_contention_rolls_back_loser_on_postgresql(self):
        from sqlalchemy import select, func
        from app.models.pagamento_registrado import PagamentoRegistrado, PagamentoItem
        await self._preparar_financeiro()
        async def first(db):
            return await self._pagar_financeiro(db, 1, {2: 3, 1: 3})
        async def second(db):
            return await self._pagar_financeiro(db, 2, {1: 3, 2: 3})
        results = await self.race(first, second,
                                 hook='preparar', module='registro_financeiro_teste')
        self.assertIsInstance(results[0], dict)
        self.assertEqual(results[0]['total_geral'], 110.0)
        self.assertIsInstance(results[1], ValueError)
        self.assertIn('Estoque insuficiente', str(results[1]))
        state = await self.snapshot()
        self.assertEqual(state['stock'], {1: 2, 2: 2})
        self.assertTrue(state['bookings'][1][5])
        self.assertFalse(state['bookings'][2][5])
        self.assertFalse(state['bookings'][2][6])
        self.assertIn((2, 1, 1), state['products'])
        self.assertIn((2, 1), state['services'])
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(PagamentoRegistrado)), 1)
            self.assertEqual(await db.scalar(select(func.count()).select_from(PagamentoItem)), 3)

    async def test_customer_birth_date_login_on_real_postgresql(self):
        from app.models import Cliente
        async with self.sessions() as db:
            customer = await db.get(Cliente, 1)
            customer.data_nascimento = date(2000, 5, 16)
            await db.commit()
        before = await self.snapshot()
        response = await self.client.post('/cliente/acessar', data={
            'telefone': '5500000000000', 'data_nascimento': '2000'})
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers['location'], '/cliente/meus-agendamentos')
        self.assertEqual((await self.client.get('/cliente/meus-agendamentos')).status_code, 200)
        self.assertEqual(await self.snapshot(), before)
        async with self.sessions() as db:
            self.assertEqual((await db.get(Cliente, 1)).data_nascimento, date(2000, 5, 16))

    async def test_wrong_customer_birth_date_is_rejected_on_real_postgresql(self):
        before = await self.snapshot()
        response = await self.client.post('/cliente/acessar', data={
            'telefone': '5500000000000', 'data_nascimento': '2001'})
        self.assertEqual(response.status_code, 303)
        self.assertIn('/cliente?erro=', response.headers['location'])
        response = await self.client.get('/cliente/meus-agendamentos')
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers['location'], '/cliente')
        self.assertEqual(await self.snapshot(), before)


    async def test_cross_date_creation_waits_and_detects_previous_night(self):
        results = await self.race(
            lambda db: self.create(db, hour='23:50', day='2030-01-03'),
            lambda db: self.create(db, hour='00:00', day='2030-01-04'))
        self.assertNotIsInstance(results[0], Exception)
        self.assertIsInstance(results[1], ValueError)
        self.assertEqual(len((await self.snapshot())['bookings']), 3)

    async def test_cross_date_creation_waits_and_detects_next_date(self):
        results = await self.race(
            lambda db: self.create(db, hour='00:00', day='2030-01-04'),
            lambda db: self.create(db, hour='23:50', day='2030-01-03'))
        self.assertNotIsInstance(results[0], Exception)
        self.assertIsInstance(results[1], ValueError)
        self.assertEqual(len((await self.snapshot())['bookings']), 3)

    async def test_cross_date_adjacent_creations_remain_allowed(self):
        results = await self.race(
            lambda db: self.create(db, hour='23:40', day='2030-01-03'),
            lambda db: self.create(db, hour='00:00', day='2030-01-04'))
        self.assertFalse(any(isinstance(result, Exception) for result in results))
        self.assertEqual(len((await self.snapshot())['bookings']), 4)


    async def test_notification_missing_ids_are_not_successful_on_postgresql(self):
        from app.services.notificacao_service import NotificacaoService
        async with self.sessions() as db:
            self.assertFalse(await NotificacaoService.marcar_como_lida(db, 999))
            self.assertFalse(await NotificacaoService.excluir_notificacao(db, 999))

    async def test_notification_cleanup_uses_utc_cutoff_on_postgresql(self):
        from datetime import datetime, timedelta, timezone
        from sqlalchemy import select
        from app.models.notificacao import Notificacao
        from app.services.notificacao_service import NotificacaoService
        now = datetime.now(timezone.utc)
        async with self.sessions() as db:
            db.add_all([Notificacao(tipo='sistema', titulo='Antiga fictícia', criada_em=now-timedelta(days=45)),
                        Notificacao(tipo='sistema', titulo='Recente fictícia', criada_em=now-timedelta(days=1))])
            await db.commit()
            self.assertEqual(await NotificacaoService.limpar_notificacoes_antigas(db, 30), 1)
            self.assertEqual(list((await db.execute(select(Notificacao.titulo))).scalars()), ['Recente fictícia'])

    async def test_notification_api_fields_and_read_state_on_postgresql(self):
        from app.models.notificacao import Notificacao
        async with self.sessions() as db:
            db.add(Notificacao(tipo='sistema', titulo='Aviso fictício', lida=False))
            await db.commit()
        response = await self.client.get('/notificacoes/api/notificacoes')
        self.assertTrue(response.json()['sucesso'])
        self.assertEqual(len(response.json()['notificacoes'][0]), 12)
        self.assertEqual((await self.client.get('/notificacoes/api/notificacoes/nao-lidas')).json()['count'], 1)
        self.assertTrue((await self.client.post('/notificacoes/api/notificacoes/ler-todas')).json()['sucesso'])
        self.assertEqual((await self.client.get('/notificacoes/api/notificacoes/nao-lidas')).json()['count'], 0)


    async def block_csrf(self):
        from http.cookies import SimpleCookie
        from itsdangerous import TimestampSigner
        response = await self.client.get('/admin/bloqueios')
        self.assertEqual(response.status_code, 200)
        cookies = SimpleCookie()
        cookies.load(response.headers['set-cookie'])
        value = TimestampSigner(KEY).unsign(cookies['session'].value)
        return json.loads(base64.b64decode(value))['bloqueios_csrf_token']

    async def test_blocks_duplicate_date_rolls_back_on_postgresql(self):
        from sqlalchemy import func, select
        from app.models.bloqueio import BloqueioHorario
        token = await self.block_csrf()
        payload = {'data': '2030-01-03', 'tipo': 'FECHADO', 'csrf_token': token}
        response = await self.client.post('/admin/bloqueios/adicionar', data=payload)
        self.assertIn('msg=sucesso', response.headers['location'])
        response = await self.client.post('/admin/bloqueios/adicionar', data=payload)
        self.assertEqual(response.status_code, 303)
        self.assertIn('erro=', response.headers['location'])
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count(BloqueioHorario.id))), 1)
        self.assertEqual(len((await self.snapshot())['bookings']), 2)

    async def test_blocks_get_confirmation_and_post_csrf_on_postgresql(self):
        from sqlalchemy import func, select
        from app.models.bloqueio import BloqueioHorario
        token = await self.block_csrf()
        await self.client.post('/admin/bloqueios/adicionar', data={
            'data': '2030-01-03', 'tipo': 'FECHADO', 'csrf_token': token})
        self.assertEqual((await self.client.get('/admin/bloqueios/remover/1')).status_code, 200)
        self.assertEqual((await self.client.post('/admin/bloqueios/remover/1')).status_code, 403)
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count(BloqueioHorario.id))), 1)
        response = await self.client.post('/admin/bloqueios/remover/1', data={'csrf_token': token})
        self.assertIn('msg=removido', response.headers['location'])
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count(BloqueioHorario.id))), 0)

    async def test_reception_has_notifications_but_not_blocks_on_postgresql(self):
        from itsdangerous import TimestampSigner
        def staff(role):
            self.client.cookies.clear()
            value = TimestampSigner(KEY).sign(base64.b64encode(json.dumps({
                'is_logged': True, 'user_role': role}).encode())).decode()
            self.client.cookies.set('session', value)
        staff('recepcao')
        self.assertEqual((await self.client.get('/admin/bloqueios')).status_code, 403)
        self.assertTrue((await self.client.get('/notificacoes/api/notificacoes')).json()['sucesso'])
        staff('super_admin')
        self.assertEqual((await self.client.get('/admin/bloqueios')).status_code, 200)


def isolated_python(port):
    """Somente a porta do container criado aqui pode receber conexão da aplicação."""
    stack = ExitStack()
    replacements = {
        'DATABASE_URL': 'sqlite+aiosqlite:///:memory:', 'SECRET_KEY': KEY,
        'ADMIN_PASSWORD': 'admin-ficticio', 'RECEPCAO_PASSWORD': 'recepcao-ficticia',
        'SUPER_ADMIN_PASSWORD': 'super-ficticio', 'EVOLUTION_API_KEY': 'sem-credencial-real',
        'EVOLUTION_API_URL': 'http://whatsapp.invalid', 'EVOLUTION_INSTANCE_NAME': 'teste',
        'INSTANCE_NAME': 'teste', 'BASE_URL': 'http://testserver',
    }
    original_connect = socket.socket.connect
    original_async_connect = asyncio.BaseEventLoop.create_connection
    def connect(sock, address):
        caller = inspect.currentframe().f_back.f_code
        if (
            caller.co_filename == socket.__file__
            and caller.co_name in ('socketpair', '_fallback_socketpair')
            and isinstance(address, tuple)
            and address
            and address[0] in ('127.0.0.1', '::1')
        ):
            return original_connect(sock, address)
        if address == ('127.0.0.1', port):
            return original_connect(sock, address)
        raise AssertionError('Conexão externa proibida na validação PostgreSQL.')
    async def async_connect(loop, protocol_factory, host=None, port=None, **kwargs):
        if host != '127.0.0.1' or port != STATE['port']:
            raise AssertionError('Destino não pertence ao container descartável.')
        return await original_async_connect(loop, protocol_factory, host=host, port=port, **kwargs)
    try:
        stack.enter_context(patch.dict(os.environ, replacements))
        stack.enter_context(patch.object(socket.socket, 'connect', new=connect))
        stack.enter_context(patch.object(asyncio.BaseEventLoop, 'create_connection', new=async_connect))
        stack.enter_context(patch('socket.create_connection', side_effect=AssertionError('Rede proibida')))
        stack.enter_context(patch('app.core.logging_config.setup_logging'))
        stack.enter_context(patch('httpx.AsyncHTTPTransport.handle_async_request',
                                  side_effect=AssertionError('HTTP externo proibido')))
        stack.enter_context(patch('httpx.HTTPTransport.handle_request',
                                  side_effect=AssertionError('HTTP externo proibido')))
        STATE['app'] = importlib.import_module('app.main').app
        STATE['database'] = importlib.import_module('app.database')
        STATE['service'] = importlib.import_module('app.services.agendamento_service')
        STATE['admin'] = importlib.import_module('app.services.admin_service')
        stack.enter_context(patch('app.services.whatsapp_service.enviar_mensagem_automatica',
                                  new=AsyncMock(return_value=True)))
        return stack
    except BaseException:
        stack.close()
        raise


def main():
    if sys.version_info[:2] != (3, 11):
        raise SystemExit('Use o ambiente isolado Python 3.11 para esta validação.')
    if os.getenv('FLY_APP_NAME') or os.getenv('FLY_MACHINE_ID'):
        raise SystemExit('Recusado: ambiente Fly.io.')
    parser = argparse.ArgumentParser(description='PostgreSQL descartável, sem URL externa.')
    parser.add_argument('--somente', choices=unittest.defaultTestLoader.getTestCaseNames(PostgreSQLValidationTests),
                        help='Executa apenas um dos cenários existentes, mantendo todo o isolamento.')
    args = parser.parse_args()
    sys.path.insert(0, str(ROOT))
    os.chdir(ROOT)
    host = docker('context', 'inspect', 'desktop-linux', '--format', '{{.Endpoints.docker.Host}}')
    if host != 'npipe:////./pipe/dockerDesktopLinuxEngine':
        raise SystemExit('Recusado: o contexto Docker deve usar o engine local do Desktop.')
    docker('image', 'inspect', IMAGE, '--format', '{{.Id}}')  # Sem pull automático.
    owner = uuid.uuid4().hex
    cid = None
    try:
        cid = docker('run', '--pull=never', '--rm', '--detach',
                     '--name', 'agenda-validacao-' + owner,
                     '--label', 'agenda.validation=' + owner,
                     '--publish', '127.0.0.1::5432',
                     '--tmpfs', '/var/lib/postgresql/data:rw',
                     '--env', 'POSTGRES_USER=agenda_teste', '--env', 'POSTGRES_DB=agenda_teste',
                     '--env', 'POSTGRES_PASSWORD=' + PASSWORD, IMAGE)
        if not re.fullmatch(r'[a-f0-9]{64}', cid):
            raise RuntimeError('Docker não retornou o ID esperado do container criado.')
        bindings = json.loads(docker('inspect', cid, '--format', '{{json .NetworkSettings.Ports}}'))
        endpoints = bindings['5432/tcp']
        if len(endpoints) != 1 or endpoints[0]['HostIp'] != '127.0.0.1':
            raise RuntimeError('Container sem isolamento da porta no loopback.')
        STATE['port'] = int(endpoints[0]['HostPort'])
        STATE['url'] = ('postgresql+asyncpg://agenda_teste:' + PASSWORD
                        + '@127.0.0.1:' + str(STATE['port']) + '/agenda_teste')
        deadline = clock.monotonic() + 40
        while docker('exec', cid, 'pg_isready', '-h', '127.0.0.1', '-U', 'agenda_teste', '-d', 'agenda_teste',
                     check=False).endswith('accepting connections') is False:
            if clock.monotonic() >= deadline:
                raise RuntimeError('PostgreSQL descartável não ficou pronto.')
            clock.sleep(0.2)
        print('Python:', sys.version.split()[0], flush=True)
        print('PostgreSQL:', docker('exec', cid, 'postgres', '--version'), flush=True)
        print('Banco descartável em loopback; WhatsApp e HTTP externo bloqueados.', flush=True)
        with isolated_python(STATE['port']):
            suite = (unittest.TestSuite([PostgreSQLValidationTests(args.somente)]) if args.somente
                     else unittest.defaultTestLoader.loadTestsFromTestCase(PostgreSQLValidationTests))
            result = unittest.TextTestRunner(verbosity=2).run(suite)
        return 0 if result.wasSuccessful() else 1
    finally:
        if cid and re.fullmatch(r'[a-f0-9]{64}', cid):
            label = docker('inspect', cid, '--format', '{{index .Config.Labels "agenda.validation"}}')
            if label != owner:
                raise RuntimeError('Recusada limpeza de container sem o marcador da execução.')
            docker('rm', '--force', cid)
            print('Container e dados descartáveis removidos.', flush=True)


if __name__ == '__main__':
    raise SystemExit(main())
