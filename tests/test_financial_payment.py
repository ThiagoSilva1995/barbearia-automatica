"""Registro financeiro opcional no pagamento, ASGI e SQLite descartável."""
import asyncio
from datetime import date, datetime, time, timezone
from decimal import Decimal
import unittest
from unittest.mock import patch
from sqlalchemy import event, func, select, text
from sqlalchemy.orm import selectinload
import test_auth_access as base

setUpModule = base.setUpModule
NOW = datetime(2030, 1, 2, 12, tzinfo=timezone.utc)


class FinancialPaymentTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await base.PaymentRollbackTests.asyncSetUp(self)
        from app.services.registro_financeiro_service import RegistroFinanceiro
        from migrar_historico_financeiro import criar_estrutura_financeira
        self.registry = RegistroFinanceiro(relogio=lambda: NOW)
        present = hasattr(base.application.state, 'registro_financeiro')
        previous = getattr(base.application.state, 'registro_financeiro', None)
        def restore():
            if present:
                base.application.state.registro_financeiro = previous
            elif hasattr(base.application.state, 'registro_financeiro'):
                del base.application.state.registro_financeiro
        self.addCleanup(restore)
        base.application.state.registro_financeiro = self.registry
        async with self.engine.connect() as conn:
            await conn.execute(text('PRAGMA foreign_keys=ON'))
            await conn.commit()
        async with self.engine.begin() as conn:
            await criar_estrutura_financeira(conn, autorizado=True)

    async def pay(self, *, api=False, services=(1,), products=None):
        import json
        products = {1: 2} if products is None else products
        if api:
            return await self.client.post('/api/agendamentos/1/pagar', params=[
                *(('servico_ids', str(i)) for i in services), ('produtos_qtd', json.dumps(products))])
        return await self.client.post('/confirmar-pagamento/1', data={
            'servico': [str(i) for i in services], 'produto_id': [str(i) for i in products],
            'quantidade': [str(i) for i in products.values()]})

    async def counts(self):
        from app.models.pagamento_registrado import PagamentoRegistrado, PagamentoItem
        async with self.sessions() as db:
            return (await db.scalar(select(func.count()).select_from(PagamentoRegistrado)),
                    await db.scalar(select(func.count()).select_from(PagamentoItem)))

    async def record(self):
        from app.models.pagamento_registrado import PagamentoRegistrado
        async with self.sessions() as db:
            return await db.scalar(select(PagamentoRegistrado).options(selectinload(PagamentoRegistrado.itens)))

    async def test_html_payment_commits_snapshot_flags_and_stock_together(self):
        response = await self.pay()
        self.assertEqual(response.status_code, 303)
        self.assertNotIn('erro=', response.headers['location'])
        state = await base.PaymentRollbackTests.snapshot(self)
        self.assertEqual((state['pago'], state['confirmado'], state['estoque'][0]), (True, True, (1, 3)))
        record = await self.record()
        self.assertEqual((record.total_servicos, record.total_produtos, record.total_geral),
                         (Decimal('20.00'), Decimal('30.00'), Decimal('50.00')))
        self.assertEqual((record.confirmado_em, record.data_atendimento, record.hora_atendimento),
                         (NOW, date(2030, 1, 2), time(9)))
        self.assertEqual(record.barbeiro_nome, 'Profissional fictício')
        self.assertEqual([(i.tipo, i.quantidade, i.preco_unitario) for i in sorted(record.itens, key=lambda i: i.posicao)],
                         [('servico', 1, Decimal('20.00')), ('produto', 2, Decimal('15.00'))])
        self.assertEqual(await self.counts(), (1, 2))

    async def test_api_keeps_existing_response_without_exposing_financial_fields(self):
        response = await self.pay(api=True)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(set(response.json()), {'id', 'cliente_id', 'barbeiro_id', 'data', 'hora',
            'pago', 'is_confirmed', 'duracao_minutos', 'servico_ids', 'produto_ids', 'cliente', 'barbeiro', 'servicos'})
        self.assertTrue(response.json()['pago'])
        self.assertEqual(await self.counts(), (1, 2))

    async def test_all_existing_payment_roles_can_use_optional_mode(self):
        # Papéis exercitados com GETs de contrato; cada escrita precisa de origem própria.
        from app.models import Agendamento
        for identifier, role in enumerate(('admin', 'recepcao', 'super_admin'), 10):
            async with self.sessions() as db:
                db.add(Agendamento(id=identifier, cliente_id=1, barbeiro_id=1, data=date(2030, 1, identifier),
                                   hora=time(9), duracao_minutos=20, pago=False, is_confirmed=False))
                await db.commit()
            self.client.cookies.set('session', base.session_cookie({'is_logged': True, 'user_role': role}))
            response = await self.client.post(f'/api/agendamentos/{identifier}/pagar', params={'servico_ids': 1})
            self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(await self.counts(), (3, 3))

    async def test_duplicate_payment_never_charges_stock_or_creates_second_record(self):
        self.assertEqual((await self.pay(api=True)).status_code, 200)
        before = await base.PaymentRollbackTests.snapshot(self)
        self.assertEqual((await self.pay(api=True)).status_code, 400)
        self.assertEqual(await base.PaymentRollbackTests.snapshot(self), before)
        self.assertEqual(await self.counts(), (1, 2))

    async def test_legacy_paid_booking_is_not_backfilled(self):
        from app.models import Agendamento
        async with self.sessions() as db:
            (await db.get(Agendamento, 1)).pago = True
            await db.commit()
        self.assertEqual((await self.pay(api=True)).status_code, 400)
        self.assertEqual(await self.counts(), (0, 0))

    async def test_insufficient_stock_rolls_back_associations_and_flags(self):
        before = await base.PaymentRollbackTests.snapshot(self)
        response = await self.pay(api=True, services=(2,), products={1: 2, 2: 1})
        self.assertEqual(response.status_code, 400, response.text)
        self.assertEqual(await base.PaymentRollbackTests.snapshot(self), before)
        self.assertEqual(await self.counts(), (0, 0))

    async def test_unknown_service_in_optional_mode_is_rejected_before_payment(self):
        before = await base.PaymentRollbackTests.snapshot(self)
        response = await self.pay(api=True, services=(1, 999))
        self.assertEqual(response.status_code, 400, response.text)
        self.assertEqual(await base.PaymentRollbackTests.snapshot(self), before)
        self.assertEqual(await self.counts(), (0, 0))

    async def test_duplicate_services_and_nonpositive_products_preserve_legacy_counting(self):
        self.assertEqual((await self.pay(services=(1, 1), products={1: 0})).status_code, 303)
        record = await self.record()
        self.assertEqual((record.total_geral, len(record.itens)), (Decimal('20.00'), 1))
        self.assertEqual((await base.PaymentRollbackTests.snapshot(self))['estoque'][0], (1, 5))

    async def test_zero_payment_retains_thirty_minute_duration_fallback(self):
        response = await self.pay(services=(), products={})
        self.assertEqual(response.status_code, 303)
        self.assertNotIn('erro=', response.headers['location'])
        record = await self.record()
        self.assertEqual((record.total_geral, record.itens), (Decimal('0.00'), []))
        self.assertEqual((await base.PaymentRollbackTests.snapshot(self))['duracao'], 30)

    async def test_missing_financial_schema_fails_closed_without_partial_payment(self):
        from migrar_historico_financeiro import reverter_estrutura_financeira
        async with self.engine.begin() as conn:
            await reverter_estrutura_financeira(conn, autorizado=True)
        before = await base.PaymentRollbackTests.snapshot(self)
        response = await self.pay(api=True)
        self.assertEqual(response.status_code, 500)
        self.assertNotIn('SELECT', response.text)
        self.assertNotIn('pagamentos_registrados', response.text)
        self.assertEqual(await base.PaymentRollbackTests.snapshot(self), before)

    async def test_disabled_mode_keeps_unmigrated_database_working(self):
        from migrar_historico_financeiro import reverter_estrutura_financeira
        async with self.engine.begin() as conn:
            await reverter_estrutura_financeira(conn, autorizado=True)
        del base.application.state.registro_financeiro
        response = await self.pay(api=True)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertTrue(response.json()['pago'])

    async def test_disabled_mode_does_not_create_snapshot_even_with_schema_installed(self):
        del base.application.state.registro_financeiro
        self.assertEqual((await self.pay(api=True)).status_code, 200)
        self.assertEqual(await self.counts(), (0, 0))

    async def test_snapshot_failure_after_flush_rolls_back_everything_and_hides_details(self):
        before = await base.PaymentRollbackTests.snapshot(self)
        original = self.registry.registrar
        async def fail(*args, **kwargs):
            await original(*args, **kwargs)
            raise RuntimeError('marcador_interno_ficticio')
        with patch.object(self.registry, 'registrar', side_effect=fail):
            response = await self.pay(api=True)
        self.assertEqual(response.status_code, 500)
        self.assertNotIn('marcador_interno', response.text)
        self.assertEqual(await base.PaymentRollbackTests.snapshot(self), before)
        self.assertEqual(await self.counts(), (0, 0))

    async def test_database_insert_failure_rolls_back_payment_and_stock(self):
        before = await base.PaymentRollbackTests.snapshot(self)
        def fail(conn, cursor, statement, parameters, context, executemany):
            if statement.lstrip().startswith('INSERT INTO pagamento_itens'):
                raise RuntimeError('falha SQL fictícia')
        event.listen(self.engine.sync_engine, 'before_cursor_execute', fail)
        try:
            response = await self.pay(api=True)
        finally:
            event.remove(self.engine.sync_engine, 'before_cursor_execute', fail)
        self.assertEqual(response.status_code, 500)
        self.assertEqual(await base.PaymentRollbackTests.snapshot(self), before)
        self.assertEqual(await self.counts(), (0, 0))

    async def test_commit_failure_rolls_back_snapshot_and_source(self):
        from sqlalchemy.orm import Session
        before = await base.PaymentRollbackTests.snapshot(self)
        def fail(session):
            if session.bind is self.engine.sync_engine:
                raise RuntimeError('falha fictícia de commit')
        event.listen(Session, 'before_commit', fail)
        try:
            response = await self.pay(api=True)
        finally:
            event.remove(Session, 'before_commit', fail)
        self.assertEqual(response.status_code, 500)
        self.assertEqual(await base.PaymentRollbackTests.snapshot(self), before)
        self.assertEqual(await self.counts(), (0, 0))

    async def test_refresh_failure_after_commit_does_not_allow_double_payment(self):
        from sqlalchemy.ext.asyncio import AsyncSession
        with patch.object(AsyncSession, 'refresh', side_effect=RuntimeError('falha fictícia após commit')):
            response = await self.pay(api=True)
        self.assertEqual(response.status_code, 500)
        self.assertTrue((await base.PaymentRollbackTests.snapshot(self))['pago'])
        self.assertEqual(await self.counts(), (1, 2))
        self.assertEqual((await self.pay(api=True)).status_code, 400)
        self.assertEqual((await base.PaymentRollbackTests.snapshot(self))['estoque'][0], (1, 3))

    async def test_cancellation_before_commit_releases_transaction_and_rolls_back(self):
        from app.services.agendamento_service import confirmar_pagamento_e_baixar_estoque
        before = await base.PaymentRollbackTests.snapshot(self)
        ready = asyncio.Event()
        original = self.registry.registrar
        async def hold(*args, **kwargs):
            await original(*args, **kwargs)
            ready.set()
            await asyncio.Event().wait()
        async with self.sessions() as db:
            with patch.object(self.registry, 'registrar', side_effect=hold):
                task = asyncio.create_task(confirmar_pagamento_e_baixar_estoque(
                    db, 1, [1], {1: 2}, registro_financeiro=self.registry))
                try:
                    await asyncio.wait_for(ready.wait(), 5)
                    task.cancel()
                    with self.assertRaises(asyncio.CancelledError):
                        await task
                finally:
                    if not task.done():
                        task.cancel()
                        await asyncio.gather(task, return_exceptions=True)
            self.assertFalse(db.in_transaction())
        self.assertEqual(await base.PaymentRollbackTests.snapshot(self), before)
        self.assertEqual(await self.counts(), (0, 0))

    async def test_cached_catalog_values_are_reloaded_before_calculation(self):
        from app.models import Produto, Servico, Barbeiro
        from app.services.agendamento_service import confirmar_pagamento_e_baixar_estoque
        async with self.sessions() as db:
            cached_product = await db.get(Produto, 1)
            cached_service = await db.get(Servico, 1)
            cached_barber = await db.get(Barbeiro, 1)
            async with self.sessions() as other:
                (await other.get(Produto, 1)).preco = Decimal('25')
                (await other.get(Servico, 1)).preco = Decimal('30')
                (await other.get(Barbeiro, 1)).nome = 'Nome Atualizado'
                await other.commit()
            result = await confirmar_pagamento_e_baixar_estoque(db, 1, [1], {1: 2}, registro_financeiro=self.registry)
            self.assertEqual((cached_product.preco, cached_service.preco, cached_barber.nome),
                             (Decimal('25'), Decimal('30'), 'Nome Atualizado'))
        self.assertEqual(result['total_geral'], 80.0)
        record = await self.record()
        self.assertEqual((record.total_geral, record.barbeiro_nome), (Decimal('80'), 'Nome Atualizado'))

    async def test_later_catalog_price_and_name_changes_do_not_rewrite_record(self):
        from app.models import Produto, Servico
        await self.pay(api=True)
        async with self.sessions() as db:
            (await db.get(Servico, 1)).preco = Decimal('100')
            (await db.get(Produto, 1)).nome = 'Produto Renomeado'
            await db.commit()
        record = await self.record()
        self.assertEqual(record.total_geral, Decimal('50'))
        self.assertIn('Produto disponível', [i.nome for i in record.itens])

    async def test_duration_conflict_has_no_financial_side_effects(self):
        from app.models import Agendamento
        async with self.sessions() as db:
            db.add(Agendamento(cliente_id=1, barbeiro_id=1, data=date(2030, 1, 2), hora=time(9, 30), duracao_minutos=20))
            await db.commit()
        before = await base.PaymentRollbackTests.snapshot(self)
        self.assertEqual((await self.pay(api=True, services=(2,))).status_code, 400)
        self.assertEqual(await base.PaymentRollbackTests.snapshot(self), before)
        self.assertEqual(await self.counts(), (0, 0))

    async def test_missing_product_has_no_financial_side_effects(self):
        before = await base.PaymentRollbackTests.snapshot(self)
        self.assertEqual((await self.pay(api=True, products={999: 1})).status_code, 400)
        self.assertEqual(await base.PaymentRollbackTests.snapshot(self), before)
        self.assertEqual(await self.counts(), (0, 0))

    async def test_invalid_sessions_are_rejected_before_database(self):
        calls = []
        async def forbidden():
            calls.append(True)
            raise AssertionError('Banco não autorizado')
        base.application.dependency_overrides[base.database.get_db] = forbidden
        self.addCleanup(base.application.dependency_overrides.clear)
        for session in (None, {'cliente_id': 1, 'cliente_autenticado': True}, {'is_logged': True, 'user_role': 'outro'}):
            self.client.cookies.clear()
            if session:
                self.client.cookies.set('session', base.session_cookie(session))
            self.assertEqual((await self.pay(api=True)).status_code, 401)
            self.assertEqual((await self.pay()).status_code, 303)
        self.assertEqual(calls, [])
