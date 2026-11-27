"""Estrutura financeira opcional: somente bancos descartáveis, sem automações."""
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
import unittest
from sqlalchemy import delete, event, func, inspect, insert, select, text
from sqlalchemy.exc import IntegrityError, StatementError
from sqlalchemy.schema import CreateTable, DropTable
import test_auth_access as base

setUpModule = base.setUpModule
NOW = datetime(2030, 1, 2, 12, tzinfo=timezone.utc)


def pagamento_ficticio(agendamento_id=1):
    from app.models.pagamento_registrado import PagamentoRegistrado, PagamentoItem
    return PagamentoRegistrado(agendamento_id=agendamento_id, confirmado_em=NOW,
        data_atendimento=date(2030, 1, 2), hora_atendimento=time(9),
        barbeiro_id=1, barbeiro_nome='Profissional fictício', total_servicos=Decimal('20.00'),
        total_produtos=Decimal('30.00'), total_geral=Decimal('50.00'), itens=[
            PagamentoItem(posicao=1, tipo='servico', referencia_id=1, nome='Serviço original',
                          quantidade=1, preco_unitario=Decimal('20.00'), subtotal=Decimal('20.00')),
            PagamentoItem(posicao=2, tipo='produto', referencia_id=1, nome='Produto original',
                          quantidade=2, preco_unitario=Decimal('15.00'), subtotal=Decimal('30.00'))])


class FinancialStructureTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await base.PaymentRollbackTests.asyncSetUp(self)
        # Somente a conexão da fixture em memória; configuração da aplicação intacta.
        async with self.engine.connect() as conn:
            await conn.execute(text('PRAGMA foreign_keys=ON'))
            await conn.commit()
        self.created = False

    async def tables(self):
        async with self.engine.connect() as conn:
            return set(await conn.run_sync(lambda c: inspect(c).get_table_names()))

    async def create(self):
        from migrar_historico_financeiro import criar_estrutura_financeira
        async with self.engine.begin() as conn:
            await criar_estrutura_financeira(conn, autorizado=True)
        self.created = True

    async def save(self, payment=None):
        if not self.created:
            await self.create()
        payment = payment or pagamento_ficticio()
        async with self.sessions() as db:
            db.add(payment)
            await db.commit()
        return payment.id

    async def test_metadata_is_separate_and_current_create_all_does_not_create_financial_tables(self):
        from app.models.pagamento_registrado import BaseFinanceira
        import app.models as models
        self.assertEqual(set(BaseFinanceira.metadata.tables), {'pagamentos_registrados', 'pagamento_itens'})
        self.assertNotIn('pagamentos_registrados', base.database.Base.metadata.tables)
        self.assertNotIn('PagamentoRegistrado', models.__all__)
        async with self.engine.begin() as conn:
            await conn.run_sync(base.database.Base.metadata.create_all)
        self.assertNotIn('pagamentos_registrados', await self.tables())

    async def test_migration_and_empty_reversal_preserve_existing_tables_and_records(self):
        from migrar_historico_financeiro import reverter_estrutura_financeira
        before_tables = await self.tables()
        before_data = await base.PaymentRollbackTests.snapshot(self)
        await self.create()
        self.assertEqual(await self.tables(), before_tables | {'pagamentos_registrados', 'pagamento_itens'})
        async with self.engine.begin() as conn:
            await reverter_estrutura_financeira(conn, autorizado=True)
        self.assertEqual(await self.tables(), before_tables)
        self.assertEqual(await base.PaymentRollbackTests.snapshot(self), before_data)

    async def test_explicit_authorization_is_required_before_sql(self):
        from migrar_historico_financeiro import criar_estrutura_financeira, reverter_estrutura_financeira
        statements = []
        def capture(*args):
            statements.append(True)
        event.listen(self.engine.sync_engine, 'before_cursor_execute', capture)
        try:
            async with self.engine.begin() as conn:
                for action in (criar_estrutura_financeira, reverter_estrutura_financeira):
                    for allowed in (False, None, 1, 'true'):
                        with self.assertRaises(PermissionError):
                            await action(conn, autorizado=allowed)
            self.assertEqual(statements, [])
        finally:
            event.remove(self.engine.sync_engine, 'before_cursor_execute', capture)

    async def test_sqlite_without_foreign_keys_is_refused_without_enabling_them(self):
        from migrar_historico_financeiro import criar_estrutura_financeira
        async with self.engine.connect() as conn:
            await conn.execute(text('PRAGMA foreign_keys=OFF'))
            await conn.commit()
            with self.assertRaises(RuntimeError):
                await criar_estrutura_financeira(conn, autorizado=True)
            self.assertEqual(await conn.scalar(text('PRAGMA foreign_keys')), 0)
        self.assertNotIn('pagamentos_registrados', await self.tables())

    async def test_existing_or_incomplete_structure_is_refused(self):
        from migrar_historico_financeiro import criar_estrutura_financeira, reverter_estrutura_financeira
        await self.create()
        async with self.engine.begin() as conn:
            with self.assertRaises(RuntimeError):
                await criar_estrutura_financeira(conn, autorizado=True)
            await conn.execute(text('DROP TABLE pagamento_itens'))
            with self.assertRaises(RuntimeError):
                await reverter_estrutura_financeira(conn, autorizado=True)
            with self.assertRaises(RuntimeError):
                await criar_estrutura_financeira(conn, autorizado=True)
        self.assertIn('pagamentos_registrados', await self.tables())
        self.assertNotIn('pagamento_itens', await self.tables())

    async def test_unknown_structure_is_not_removed(self):
        from migrar_historico_financeiro import reverter_estrutura_financeira
        await self.create()
        async with self.engine.begin() as conn:
            await conn.execute(text('ALTER TABLE pagamento_itens ADD COLUMN campo_externo TEXT'))
            with self.assertRaises(RuntimeError):
                await reverter_estrutura_financeira(conn, autorizado=True)
        self.assertIn('pagamentos_registrados', await self.tables())
        self.assertIn('pagamento_itens', await self.tables())

    async def test_creation_failure_rolls_back_its_first_table_even_if_caller_catches(self):
        from migrar_historico_financeiro import criar_estrutura_financeira
        before = await self.tables()
        def fail(conn, clause, multiparams, params, execution_options):
            if isinstance(clause, CreateTable) and clause.element.name == 'pagamento_itens':
                raise RuntimeError('Falha DDL fictícia')
        event.listen(self.engine.sync_engine, 'before_execute', fail)
        try:
            async with self.engine.begin() as conn:
                with self.assertRaises(RuntimeError):
                    await criar_estrutura_financeira(conn, autorizado=True)
        finally:
            event.remove(self.engine.sync_engine, 'before_execute', fail)
        self.assertEqual(await self.tables(), before)

    async def test_creation_respects_outer_rollback(self):
        from migrar_historico_financeiro import criar_estrutura_financeira
        before = await self.tables()
        async with self.engine.connect() as conn:
            transaction = await conn.begin()
            await criar_estrutura_financeira(conn, autorizado=True)
            await transaction.rollback()
        self.assertEqual(await self.tables(), before)

    async def test_reversal_failure_restores_the_first_dropped_table(self):
        from migrar_historico_financeiro import reverter_estrutura_financeira
        await self.create()
        before = await self.tables()
        def fail(conn, clause, multiparams, params, execution_options):
            if isinstance(clause, DropTable) and clause.element.name == 'pagamentos_registrados':
                raise RuntimeError('Falha de reversão fictícia')
        event.listen(self.engine.sync_engine, 'before_execute', fail)
        try:
            async with self.engine.begin() as conn:
                with self.assertRaises(RuntimeError):
                    await reverter_estrutura_financeira(conn, autorizado=True)
        finally:
            event.remove(self.engine.sync_engine, 'before_execute', fail)
        self.assertEqual(await self.tables(), before)

    async def test_history_prevents_automatic_reversal(self):
        from migrar_historico_financeiro import reverter_estrutura_financeira
        from app.models.pagamento_registrado import PagamentoRegistrado, PagamentoItem
        await self.save()
        async with self.engine.begin() as conn:
            with self.assertRaises(RuntimeError):
                await reverter_estrutura_financeira(conn, autorizado=True)
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(PagamentoRegistrado)), 1)
            self.assertEqual(await db.scalar(select(func.count()).select_from(PagamentoItem)), 2)

    async def test_large_money_and_cents_survive_sqlite_without_float_conversion(self):
        from app.models.pagamento_registrado import PagamentoRegistrado, PagamentoItem
        payment = pagamento_ficticio()
        payment.itens = [PagamentoItem(posicao=1, tipo='produto', referencia_id=1, nome='Valor fictício',
            quantidade=3, preco_unitario=Decimal('123456789012345678.91'), subtotal=Decimal('370370367037037036.73'))]
        payment.total_servicos, payment.total_produtos, payment.total_geral = Decimal('0.00'), payment.itens[0].subtotal, payment.itens[0].subtotal
        identifier = await self.save(payment)
        async with self.sessions() as db:
            record = await db.get(PagamentoRegistrado, identifier)
            item = await db.scalar(select(PagamentoItem))
            self.assertEqual(record.total_geral, Decimal('370370367037037036.73'))
            self.assertEqual(item.preco_unitario, Decimal('123456789012345678.91'))
            self.assertIsInstance(record.total_geral, Decimal)

    async def test_money_rejects_float_nonfinite_excess_scale_and_overflow(self):
        from app.models.pagamento_registrado import valor_monetario
        for value in (0.1, True, None, 'NaN', 'Infinity', 'texto', '1.001', '1e20'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                valor_monetario(value)
        self.assertEqual(valor_monetario('0.100'), Decimal('0.10'))
        self.assertEqual(valor_monetario('-1.20'), Decimal('-1.20'))
        self.assertEqual(valor_monetario('-0.00'), Decimal('0.00'))

    async def test_confirmation_requires_timezone_and_returns_normalized_utc(self):
        from app.models.pagamento_registrado import PagamentoRegistrado
        await self.create()
        bad = pagamento_ficticio()
        bad.confirmado_em = NOW.replace(tzinfo=None)
        async with self.sessions() as db:
            db.add(bad)
            with self.assertRaises((ValueError, StatementError)):
                await db.commit()
            await db.rollback()
        payment = pagamento_ficticio()
        payment.confirmado_em = datetime(2030, 1, 2, 9, tzinfo=timezone(-timedelta(hours=3)))
        identifier = await self.save(payment)
        async with self.sessions() as db:
            self.assertEqual((await db.get(PagamentoRegistrado, identifier)).confirmado_em, NOW)

    async def test_inconsistent_items_totals_and_quantities_roll_back(self):
        from app.models.pagamento_registrado import PagamentoRegistrado
        await self.create()
        for field, value in (('total_geral', Decimal('49.00')), ('subtotal', Decimal('29.00')),
                             ('quantidade', 0), ('quantidade', True), ('tipo', 'outro')):
            payment = pagamento_ficticio()
            if field == 'total_geral':
                setattr(payment, field, value)
            else:
                setattr(payment.itens[1], field, value)
            async with self.sessions() as db:
                db.add(payment)
                with self.assertRaises(ValueError):
                    await db.commit()
                await db.rollback()
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(PagamentoRegistrado)), 0)

    async def test_duplicate_origin_and_missing_origin_are_rejected(self):
        await self.save()
        for payment in (pagamento_ficticio(), pagamento_ficticio(999)):
            async with self.sessions() as db:
                db.add(payment)
                with self.assertRaises(IntegrityError):
                    await db.commit()
                await db.rollback()

    async def test_item_constraints_are_enforced_even_by_core_insert(self):
        from app.models.pagamento_registrado import PagamentoItem
        identifier = await self.save()
        valid = dict(id='ficticio', pagamento_id=identifier, posicao=3, tipo='produto', referencia_id=1,
                     nome='Item fictício', quantidade=1, preco_unitario=Decimal('1'), subtotal=Decimal('1'))
        for changes in ({'quantidade': 0}, {'tipo': 'outro'}, {'tipo': 'servico', 'quantidade': 2}, {'posicao': 1}):
            async with self.sessions() as db:
                with self.assertRaises(IntegrityError):
                    await db.execute(insert(PagamentoItem).values(**{**valid, **changes}))
                    await db.commit()
                await db.rollback()

    async def test_orm_update_delete_and_later_append_are_rejected(self):
        from app.models.pagamento_registrado import PagamentoRegistrado, PagamentoItem
        from sqlalchemy.orm import selectinload
        identifier = await self.save()
        for action in ('parent_update', 'item_update', 'parent_delete', 'item_delete', 'append'):
            async with self.sessions() as db:
                payment = await db.scalar(select(PagamentoRegistrado).options(selectinload(PagamentoRegistrado.itens)))
                item = payment.itens[0]
                if action == 'parent_update':
                    payment.total_geral = Decimal('90')
                elif action == 'item_update':
                    item.nome = 'Nome alterado'
                elif action == 'parent_delete':
                    await db.delete(payment)
                elif action == 'item_delete':
                    await db.delete(item)
                else:
                    payment.itens.append(PagamentoItem(posicao=3, tipo='produto', referencia_id=2,
                        nome='Outro', quantidade=1, preco_unitario=Decimal('1'), subtotal=Decimal('1')))
                with self.subTest(action=action), self.assertRaises(ValueError):
                    await db.commit()
                await db.rollback()
        async with self.sessions() as db:
            self.assertEqual((await db.get(PagamentoRegistrado, identifier)).total_geral, Decimal('50'))
            self.assertEqual(await db.scalar(select(func.count()).select_from(PagamentoItem)), 2)

    async def test_source_fk_prevents_deletion_and_reuse_of_booking(self):
        from app.models import Agendamento
        from app.models.servico import agendamento_servico
        from app.models.produto import agendamento_produto
        await self.save()
        async with self.sessions() as db:
            await db.execute(delete(agendamento_servico).where(agendamento_servico.c.agendamento_id == 1))
            await db.execute(delete(agendamento_produto).where(agendamento_produto.c.agendamento_id == 1))
            with self.assertRaises(IntegrityError):
                await db.execute(delete(Agendamento).where(Agendamento.id == 1))
            await db.rollback()
            self.assertIsNotNone(await db.get(Agendamento, 1))

    async def test_catalog_changes_and_deletions_do_not_change_snapshot(self):
        from app.models import Servico, Produto, Barbeiro
        from app.models.pagamento_registrado import PagamentoRegistrado, PagamentoItem
        identifier = await self.save()
        async with self.sessions() as db:
            (await db.get(Servico, 1)).preco = Decimal('80')
            (await db.get(Produto, 1)).preco = Decimal('25')
            (await db.get(Barbeiro, 1)).nome = 'Outro nome'
            await db.commit()
            await db.delete(await db.get(Servico, 1))
            await db.delete(await db.get(Produto, 1))
            await db.commit()
        async with self.sessions() as db:
            payment = await db.get(PagamentoRegistrado, identifier)
            items = (await db.execute(select(PagamentoItem).order_by(PagamentoItem.posicao))).scalars().all()
            self.assertEqual(payment.total_geral, Decimal('50'))
            self.assertEqual(payment.barbeiro_nome, 'Profissional fictício')
            self.assertEqual([i.preco_unitario for i in items], [Decimal('20'), Decimal('15')])
            self.assertEqual([i.nome for i in items], ['Serviço original', 'Produto original'])

    async def test_legacy_payment_still_works_without_financial_tables(self):
        response = await self.client.post('/confirmar-pagamento/1', data={
            'servico': '1', 'produto_id': '1', 'quantidade': '2'})
        self.assertEqual(response.status_code, 303)
        self.assertNotIn('erro=', response.headers['location'])
        self.assertNotIn('pagamentos_registrados', await self.tables())
