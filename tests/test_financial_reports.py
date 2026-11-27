"""Relatórios isolados: snapshots, estimativas e permissões, sem rede/lifespan."""
from datetime import date, datetime, time, timezone
from decimal import Decimal
import unittest
from unittest.mock import patch
from sqlalchemy import delete, event, select, text, update
import test_auth_access as base
import test_financial_payment as payment

setUpModule = base.setUpModule
DIA = date(2030, 1, 2)
PERIODOS = {p: (date(2030, 1, 1), date(2030, 1, 31)) for p in ('periodo', 'semana', 'mes')}

class Relogio(datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2030, 1, 2, 12, tzinfo=tz)


class FinancialReportTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await payment.FinancialPaymentTests.asyncSetUp(self)

    async def pay(self):
        response = await payment.FinancialPaymentTests.pay(self)
        self.assertEqual(response.status_code, 303, response.text)
        self.assertNotIn('erro=', response.headers['location'])

    async def report(self, *, periodos=None, ativo=True):
        from app.services.relatorio_financeiro_service import consultar_relatorio_financeiro
        async with self.sessions() as db:
            return await consultar_relatorio_financeiro(db, periodos=periodos or PERIODOS, historico_habilitado=ativo)

    async def context(self, params=None):
        from app.routers import relatorios
        with patch.object(relatorios, 'datetime', Relogio), patch.object(relatorios.templates,
                'TemplateResponse', wraps=relatorios.templates.TemplateResponse) as render:
            response = await self.client.get('/estatisticas', params=params or {})
        self.assertEqual(response.status_code, 200, response.text)
        return render.call_args.args[1]

    async def legacy(self, identifier=2, *, barber=1, dia=DIA, pago=True):
        from app.models import Agendamento
        from app.models.servico import agendamento_servico
        from app.models.produto import agendamento_produto
        async with self.sessions() as db:
            db.add(Agendamento(id=identifier, cliente_id=1, barbeiro_id=barber, data=dia,
                hora=time(12), duracao_minutos=20, pago=pago, is_confirmed=pago))
            await db.flush()
            await db.execute(agendamento_servico.insert().values(agendamento_id=identifier, servico_id=1))
            await db.execute(agendamento_produto.insert().values(agendamento_id=identifier, produto_id=1, quantidade=3))
            await db.commit()

    async def test_empty_report_keeps_zero_barber_and_decimal_totals(self):
        result = await self.report()
        self.assertEqual(result['periodo']['total'], Decimal('0.00'))
        self.assertIsInstance(result['periodo']['total'], Decimal)
        self.assertEqual(result['periodo']['atendimentos'], 0)
        self.assertEqual(len(result['barbeiros']), 1)
        self.assertEqual(result['barbeiros'][0]['semana']['total'], Decimal('0.00'))

    async def test_recorded_and_estimated_payments_have_separate_totals_without_double_count(self):
        await self.pay()
        await self.legacy()
        p = (await self.report())['periodo']
        self.assertEqual(p['registrado'], dict(servicos=Decimal('20.00'), produtos=Decimal('30.00'), total=Decimal('50.00'), atendimentos=1))
        self.assertEqual(p['estimado'], dict(servicos=Decimal('20.00'), produtos=Decimal('45.00'), total=Decimal('65.00'), atendimentos=1))
        self.assertEqual((p['total'], p['atendimentos']), (Decimal('115.00'), 2))

    async def test_catalog_price_changes_affect_only_estimates(self):
        from app.models import Servico, Produto
        await self.pay()
        await self.legacy()
        async with self.sessions() as db:
            (await db.get(Servico, 1)).preco = Decimal('99.99')
            (await db.get(Produto, 1)).preco = Decimal('10.00')
            await db.commit()
        p = (await self.report())['periodo']
        self.assertEqual(p['registrado']['total'], Decimal('50.00'))
        self.assertEqual(p['estimado']['total'], Decimal('129.99'))

    async def test_catalog_deletion_preserves_registered_amounts(self):
        from app.models import Servico, Produto
        from app.models.servico import agendamento_servico
        from app.models.produto import agendamento_produto
        await self.pay()
        async with self.sessions() as db:
            await db.execute(delete(agendamento_servico))
            await db.execute(delete(agendamento_produto))
            await db.execute(delete(Servico))
            await db.execute(delete(Produto))
            await db.commit()
        p = (await self.report())['periodo']
        self.assertEqual(p['registrado']['total'], Decimal('50.00'))
        self.assertEqual(p['estimado']['atendimentos'], 0)

    async def test_multiple_services_and_products_do_not_multiply_each_other(self):
        from app.models.servico import agendamento_servico
        await self.legacy()
        async with self.sessions() as db:
            await db.execute(agendamento_servico.insert().values(agendamento_id=2, servico_id=2))
            await db.commit()
        p = (await self.report())['periodo']['estimado']
        self.assertEqual((p['servicos'], p['produtos'], p['total']), (Decimal('60.00'), Decimal('45.00'), Decimal('105.00')))

    async def test_unpaid_bookings_are_excluded(self):
        await self.legacy(pago=False)
        self.assertEqual((await self.report())['periodo']['atendimentos'], 0)

    async def test_report_uses_attendance_date_not_confirmation_date(self):
        await self.pay()
        from app.models.pagamento_registrado import PagamentoRegistrado
        async with self.sessions() as db:
            # Simular confirmação em outra data apenas na fixture descartável.
            await db.execute(update(PagamentoRegistrado).values(confirmado_em=datetime(2031, 5, 1, tzinfo=timezone.utc)))
            await db.commit()
        self.assertEqual((await self.report())['periodo']['registrado']['total'], Decimal('50.00'))
        dates = {p: (date(2031, 5, 1), date(2031, 5, 31)) for p in PERIODOS}
        self.assertEqual((await self.report(periodos=dates))['periodo']['atendimentos'], 0)

    async def test_frozen_attendance_date_is_used_even_if_source_changes_in_fixture(self):
        from app.models import Agendamento
        await self.pay()
        async with self.sessions() as db:
            await db.execute(update(Agendamento).where(Agendamento.id == 1).values(data=date(2031, 1, 1)))
            await db.commit()
        self.assertEqual((await self.report())['periodo']['total'], Decimal('50.00'))

    async def test_boundaries_and_selected_period_do_not_change_fixed_week_month(self):
        await self.pay()
        c = await self.context({'inicio':'2030-02-01', 'fim':'2030-02-28'})
        self.assertEqual((c['total_periodo'], c['total_semana'], c['total_mes']), (0.0, 50.0, 50.0))
        dates = {p: (DIA, DIA) for p in PERIODOS}
        self.assertEqual((await self.report(periodos=dates))['periodo']['atendimentos'], 1)
        dates = {p: (date(2030,1,3), date(2030,1,31)) for p in PERIODOS}
        self.assertEqual((await self.report(periodos=dates))['periodo']['atendimentos'], 0)

    async def test_filter_types_and_custom_display_preserve_contract(self):
        await self.pay()
        for tipo in ('hoje','semana','mes','ano'):
            c = await self.context({'tipo':tipo})
            self.assertEqual(c['periodo_atual'], tipo)
            self.assertEqual((c['total_periodo'], c['qtd_atendimentos']), (50.0, 1))
        c = await self.context({'inicio':'2030-01-02','fim':'2030-01-02'})
        self.assertEqual((c['periodo_atual'],c['data_ini_display'],c['data_fim_display']), ('personalizado','02/01/2030','02/01/2030'))

    async def test_duplicate_barber_names_are_distinct_in_new_context_and_added_in_old(self):
        from app.models import Barbeiro
        async with self.sessions() as db:
            db.add(Barbeiro(id=2, nome='Profissional fictício', telefone='5500000000002'))
            await db.commit()
        await self.pay()
        await self.legacy(barber=2)
        c = await self.context()
        rows = c['financeiro']['barbeiros']
        self.assertEqual({r['barbeiro_id'] for r in rows}, {1,2})
        self.assertEqual({r['semana']['total'] for r in rows}, {Decimal('20.00')})
        self.assertEqual(c['desempenho_barbeiros']['Profissional fictício'], {'semana':40.0,'mes':40.0})

    async def test_renamed_barber_retains_recorded_name_and_id(self):
        from app.models import Barbeiro
        await self.pay()
        async with self.sessions() as db:
            (await db.get(Barbeiro,1)).nome = 'Nome atual'
            await db.commit()
        rows = (await self.report())['barbeiros']
        historic = next(r for r in rows if r['barbeiro_nome']=='Profissional fictício')
        self.assertEqual((historic['barbeiro_id'],historic['semana']['registrado']), (1, Decimal('20.00')))
        self.assertEqual(next(r for r in rows if r['barbeiro_nome']=='Nome atual')['semana']['total'], Decimal('0.00'))

    async def test_exact_decimal_aggregation_does_not_use_sql_sum_on_snapshots(self):
        from app.models import Agendamento
        from app.models.pagamento_registrado import PagamentoRegistrado, PagamentoItem
        prices = (Decimal('99999999999999999999.99'),Decimal('0.01'))
        async with self.sessions() as db:
            for identifier, price in enumerate(prices, 10):
                db.add(Agendamento(id=identifier,cliente_id=1,barbeiro_id=1,data=DIA,hora=time(identifier),duracao_minutos=20,pago=True,is_confirmed=True))
                await db.flush()
                db.add(PagamentoRegistrado(agendamento_id=identifier,confirmado_em=payment.NOW,data_atendimento=DIA,hora_atendimento=time(identifier),barbeiro_id=1,barbeiro_nome='Profissional fictício',total_servicos=price,total_produtos=Decimal('0.00'),total_geral=price,itens=[PagamentoItem(posicao=1,tipo='servico',referencia_id=1,nome='Serviço fictício',quantidade=1,preco_unitario=price,subtotal=price)]))
            await db.commit()
        statements=[]
        def capture(conn,cursor,statement,parameters,context,executemany): statements.append(statement)
        event.listen(self.engine.sync_engine,'before_cursor_execute',capture)
        try:
            result=await self.report()
        finally:
            event.remove(self.engine.sync_engine,'before_cursor_execute',capture)
        self.assertEqual(result['periodo']['registrado']['total'],Decimal('100000000000000000000.00'))
        self.assertFalse(any('sum(' in s.lower() or 'cast(' in s.lower() for s in statements))

    async def test_query_executes_only_select_and_does_not_modify_payment_or_stock(self):
        await self.pay()
        before=await base.PaymentRollbackTests.snapshot(self)
        statements=[]
        def capture(conn,cursor,statement,parameters,context,executemany): statements.append(statement)
        event.listen(self.engine.sync_engine,'before_cursor_execute',capture)
        try:
            await self.context()
        finally:
            event.remove(self.engine.sync_engine,'before_cursor_execute',capture)
        self.assertTrue(statements)
        self.assertTrue(all(s.lstrip().upper().startswith('SELECT') for s in statements),statements)
        self.assertEqual(await base.PaymentRollbackTests.snapshot(self),before)

    async def test_inconsistent_source_returns_503_without_sql_or_false_zero(self):
        from app.models import Agendamento
        await self.pay()
        async with self.sessions() as db:
            await db.execute(update(Agendamento).where(Agendamento.id==1).values(pago=False))
            await db.commit()
        response=await self.client.get('/estatisticas',params={'inicio':'2030-01-01','fim':'2030-01-31'})
        self.assertEqual(response.status_code,503)
        self.assertEqual(response.json(),{'detail':'Não foi possível consultar o relatório financeiro. Tente novamente.'})

    async def test_missing_structure_in_enabled_mode_is_503_not_estimate_fallback(self):
        async with self.engine.begin() as conn:
            await conn.execute(text('DROP TABLE pagamento_itens'))
            await conn.execute(text('DROP TABLE pagamentos_registrados'))
        response=await self.client.get('/estatisticas')
        self.assertEqual(response.status_code,503)
        self.assertNotIn('SELECT',response.text)
        self.assertNotIn('pagamentos_registrados',response.text)

    async def test_real_read_error_is_generic_503(self):
        with patch('app.routers.relatorios.consultar_relatorio_financeiro',side_effect=RuntimeError('SQL e detalhes fictícios')):
            response=await self.client.get('/estatisticas')
        self.assertEqual(response.status_code,503)
        self.assertNotIn('SQL',response.text)


class LegacyFinancialReportTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await base.PaymentRollbackTests.asyncSetUp(self)

    async def test_without_optional_schema_existing_report_works_and_labels_estimates(self):
        from app.models import Agendamento
        from app.routers import relatorios
        async with self.sessions() as db:
            (await db.get(Agendamento,1)).pago=True
            await db.commit()
            tables=await db.scalar(text("SELECT count(*) FROM sqlite_master WHERE name='pagamentos_registrados'"))
            self.assertEqual(tables,0)
        with patch.object(relatorios.templates,'TemplateResponse',wraps=relatorios.templates.TemplateResponse) as render:
            response=await self.client.get('/estatisticas',params={'inicio':'2030-01-01','fim':'2030-01-31'})
        self.assertEqual(response.status_code,200,response.text)
        c=render.call_args.args[1]
        self.assertEqual((c['cortes_periodo'],c['prods_periodo'],c['total_periodo'],c['qtd_atendimentos']),(20.0,15.0,35.0,1))
        self.assertFalse(c['financeiro']['historico_habilitado'])
        self.assertEqual(c['financeiro']['periodo']['estimado']['total'],Decimal('35.00'))
        self.assertEqual(c['financeiro']['periodo']['registrado']['atendimentos'],0)

    async def test_receiving_staff_or_public_session_cannot_read_report(self):
        from app.routers import relatorios
        with patch.object(relatorios,'consultar_relatorio_financeiro') as query:
            for role in ('recepcao','desconhecido',None):
                self.client.cookies.clear()
                if role:
                    self.client.cookies.set('session',base.session_cookie({'is_logged':True,'user_role':role}))
                response=await self.client.get('/estatisticas')
                self.assertEqual(response.status_code,303)
            query.assert_not_called()
