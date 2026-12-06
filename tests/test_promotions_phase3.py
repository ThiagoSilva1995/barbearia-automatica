"""Fase3: garantia/caixa, preço efetivamente pago e integridade transacional."""
from exclusoes_test_support import excluir_com_csrf
from datetime import date,time
from decimal import Decimal
from unittest.mock import patch
import unittest
from sqlalchemy import select,update,event
from promotion_phase3_support import Phase3Fixtures
import test_auth_access as base
setUpModule=base.setUpModule

class Phase3Cases:
    async def test_guarantee40_survives_deleted_offer_and_price200(self):
        from app.models import Servico
        from app.services.promocao_admin_service import remover_promocao
        sid=await self.garantir()
        async with self.sessions() as db:
            await remover_promocao(db,self.promo.id,chave=self.promo.chave,versao=2)
            await db.execute(update(Servico).where(Servico.id==1).values(preco=Decimal('200')));await db.commit()
        q=await self.cotar();self.assertEqual(q['liquido'],'40.00')
        r=await self.pagar(q);self.assertEqual(r.status_code,303,r.text);self.assertNotIn('erro=',r.headers.get('location',''))
        p=await self.registro();self.assertEqual((p.valor_bruto,p.desconto_total,p.total_geral),(Decimal('200'),Decimal('160'),Decimal('40')))
        self.assertEqual(p.promocoes_detalhes['garantia']['snapshot_id'],sid)
        self.assertEqual((p.itens[0].subtotal,p.itens[0].desconto,p.itens[0].valor_liquido),(Decimal('200'),Decimal('160'),Decimal('40')))

    async def test_better_current_offer_is_applied_without_losing_guarantee_history(self):
        from app.services.promocao_service import RegraPromocao
        await self.garantir()
        await self.regra(RegraPromocao(1,'Melhor30','SERVICO','PRECO_FIXO',Decimal('30'),servico_ids=(1,)))
        q=await self.cotar();self.assertEqual(q['liquido'],'30.00')
        r=await self.pagar(q,api=True);self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(set(r.json()),{'id','cliente_id','barbeiro_id','data','hora','pago','is_confirmed','duracao_minutos','servico_ids','produto_ids','cliente','barbeiro','servicos'})
        p=await self.registro();self.assertEqual(p.total_geral,Decimal('30'))
        self.assertEqual(p.promocoes_detalhes['garantia']['liquido_reservado'],'40.00')

    async def test_products_use_appointment_context_and_line_rounding(self):
        from app.models import Produto
        from app.services.promocao_service import RegraPromocao
        await self.garantir()
        async with self.sessions() as db:
            await db.execute(update(Produto).where(Produto.id==1).values(preco=Decimal('0.05')));await db.commit()
        await self.regra(RegraPromocao(1,'Metade no atendimento','PRODUTO','PERCENTUAL',Decimal('50'),escopo_produtos='TODOS',
            data_inicio=date(2030,1,2),data_fim=date(2030,1,2),dias_semana=(2,),hora_inicio=time(9),hora_fim=time(10),escopo_barbeiros='SELECIONADOS',barbeiro_ids=(1,)))
        q=await self.cotar(products={1:3});self.assertEqual((q['total_produtos'],q['liquido']),('0.07','40.07'))
        r=await self.pagar(q,products={1:3},api=True);self.assertEqual(r.status_code,200,r.text)
        p=await self.registro();item=next(i for i in p.itens if i.tipo=='produto')
        self.assertEqual((item.preco_unitario,item.quantidade,item.subtotal,item.desconto,item.valor_liquido),
                         (Decimal('.05'),3,Decimal('.15'),Decimal('.08'),Decimal('.07')))
        self.assertEqual((await self.estado())[2][0],(1,2))

    async def test_reception_cannot_remove_guarantee_but_can_pay(self):
        await self.garantir();self.set_role('recepcao')
        r=await self.pagar(api=True,retirar=True,motivo='Não autorizado')
        self.assertEqual(r.status_code,403,r.text);self.assertIsNone(await self.registro())
        q=await self.cotar();r=await self.pagar(q,api=True);self.assertEqual(r.status_code,200,r.text)
        self.assertEqual((await self.registro()).total_geral,Decimal('40'))

    async def verificar_retirada(self,perfil):
        from app.models import Servico
        from app.services.promocao_admin_service import definir_estado
        await self.garantir();self.set_role(perfil)
        async with self.sessions() as db:
            await definir_estado(db,self.promo.id,chave=self.promo.chave,versao=2,ativa=False)
            await db.execute(update(Servico).where(Servico.id==1).values(preco=Decimal('200')));await db.commit()
        r=await self.pagar(api=True,retirar=True);self.assertEqual(r.status_code,400,r.text)
        q=await self.cotar(retirar=True,motivo='Troca autorizada pelo cliente')
        self.assertEqual(q['liquido'],'200.00')
        r=await self.pagar(q,retirar=True,motivo='Troca autorizada pelo cliente',extra={'operador':'Forjado','perfil':'recepcao'})
        self.assertEqual(r.status_code,303,r.text);self.assertNotIn('erro=',r.headers.get('location',''))
        p=await self.registro()
        self.assertEqual(p.promocoes_detalhes['retirada'],{'operador':'Equipe','perfil':perfil,'motivo':'Troca autorizada pelo cliente'})
        self.assertEqual(p.total_geral,Decimal('200'))

    async def test_admin_removal_requires_reason_and_records_session_operator(self):
        await self.verificar_retirada('admin')

    async def test_super_admin_can_remove_guarantee_with_reason(self):
        await self.verificar_retirada('super_admin')

    async def test_removing_reserved_services_requires_authorized_override(self):
        await self.garantir();self.set_role('recepcao')
        r=await self.pagar(api=True,services=(2,));self.assertEqual(r.status_code,400,r.text)
        self.assertFalse((await self.booking()).pago);self.assertIsNone(await self.registro())

    async def test_stale_checkout_quote_requires_new_explicit_acceptance(self):
        from app.services.promocao_admin_service import definir_estado
        await self.garantir();q=await self.cotar(products={1:2});before=await self.estado()
        async with self.sessions() as db:
            await definir_estado(db,self.promo.id,chave=self.promo.chave,versao=2,ativa=False);await db.commit()
        r=await self.pagar(q,api=True,products={1:2})
        self.assertEqual(r.status_code,409,r.text);self.assertEqual(r.json()['codigo'],'cotacao_caixa_desatualizada')
        self.assertEqual(await self.estado(),before)
        fresh=r.json()['cotacao'];self.assertEqual(fresh['total_servicos'],'40.00')
        r=await self.pagar(fresh,api=True,products={1:2});self.assertEqual(r.status_code,200,r.text)

    async def test_financial_header_or_item_failure_rolls_back_stock_and_flags(self):
        await self.garantir();q=await self.cotar(products={1:2});before=await self.estado()
        for table in ('PAGAMENTOS_REGISTRADOS','PAGAMENTO_ITENS'):
            def fail(conn,cursor,statement,parameters,context,executemany):
                if statement.upper().lstrip().startswith('INSERT INTO '+table):raise RuntimeError('Falha financeira simulada')
            event.listen(self.engine.sync_engine,'before_cursor_execute',fail)
            try:r=await self.pagar(q,api=True,products={1:2})
            finally:event.remove(self.engine.sync_engine,'before_cursor_execute',fail)
            self.assertEqual(r.status_code,500,r.text);self.assertEqual(await self.estado(),before)
            self.assertIsNone(await self.registro())

    async def test_repeated_payment_never_decrements_stock_again(self):
        await self.garantir();q=await self.cotar(products={1:2})
        r=await self.pagar(q,api=True,products={1:2});self.assertEqual(r.status_code,200,r.text)
        after=await self.estado()
        r=await self.pagar(q,api=True,products={1:2});self.assertEqual(r.status_code,400,r.text)
        self.assertEqual(await self.estado(),after);self.assertEqual(after[3],1)

    async def test_financial_report_keeps_net_exact_and_legacy_estimates_separate(self):
        from app.models import Servico,Agendamento
        from app.services.relatorio_financeiro_service import consultar_relatorio_financeiro
        await self.garantir();q=await self.cotar();self.assertEqual((await self.pagar(q,api=True)).status_code,200)
        async with self.sessions() as db:
            svc=await db.get(Servico,1);svc.preco=Decimal('300')
            db.add(Agendamento(id=10,cliente_id=1,barbeiro_id=1,data=date(2030,1,2),hora=time(12),pago=True,is_confirmed=True,servicos=[svc]))
            await db.commit()
        async with self.sessions() as db:
            result=await consultar_relatorio_financeiro(db,periodos={'periodo':(date(2030,1,1),date(2030,1,3))},historico_habilitado=True,promocoes_habilitadas=True)
        self.assertEqual(result['periodo']['registrado']['total'],Decimal('40'))
        self.assertEqual(result['periodo']['estimado']['total'],Decimal('300'))
        self.assertEqual(result['promocoes']['periodo']['registrado'],{'bruto':Decimal('80'),'desconto':Decimal('40'),'liquido':Decimal('40')})
        self.assertFalse(result['promocoes']['periodo']['estimado']['desconto_conhecido'])

    async def test_catalog_future_guard_blocks_all_three_targets(self):
        from app.models import Servico,Produto,Barbeiro
        await self.garantir()
        for url,model in [('/excluir-servico/1',Servico),('/excluir-produto/1',Produto),('/remover-barbeiro/1',Barbeiro)]:
            r=await excluir_com_csrf(self.phase_client,url)
            self.assertEqual(r.status_code,303,r.text);self.assertIn('erro=',r.headers.get('location',''))
            async with self.sessions() as db:self.assertIsNotNone(await db.get(model,1))
        self.assertFalse((await self.booking()).pago)

    async def test_catalog_past_service_deletion_does_not_change_paid_amount(self):
        from app.models import Agendamento,Servico
        async with self.sessions() as db:
            # PG fixture has another future booking with this service: make both past.
            await db.execute(update(Agendamento).values(data=date(2020,1,2)));await db.commit()
        await self.garantir();q=await self.cotar();self.assertEqual((await self.pagar(q,api=True)).status_code,200)
        r=await excluir_com_csrf(self.phase_client,'/excluir-servico/1');self.assertEqual(r.status_code,303,r.text)
        self.assertNotIn('erro=',r.headers.get('location',''))
        async with self.sessions() as db:self.assertIsNone(await db.get(Servico,1))
        self.assertEqual((await self.registro()).total_geral,Decimal('40'))

    async def test_disabled_mode_keeps_legacy_payment_without_financial_queries(self):
        del self.phase_app.state.promocoes_caixa
        seen=[]
        def watch(conn,cursor,statement,parameters,context,executemany):seen.append(statement.lower())
        event.listen(self.engine.sync_engine,'before_cursor_execute',watch)
        try:r=await self.pagar(api=True)
        finally:event.remove(self.engine.sync_engine,'before_cursor_execute',watch)
        self.assertEqual(r.status_code,200,r.text)
        self.assertFalse(any('pagamento_' in s or 'pagamentos_' in s or 'promoco' in s for s in seen))
        self.assertIsNone(await self.registro())

    async def test_quote_tamper_or_no_acceptance_never_records_payment(self):
        await self.garantir();q=await self.cotar();before=await self.estado()
        r=await self.pagar(api=True);self.assertEqual(r.status_code,409,r.text)
        r=await self.pagar({**q,'caixa_cotacao':q['caixa_cotacao']+'x'},api=True)
        self.assertEqual(r.status_code,409,r.text);self.assertEqual(await self.estado(),before)

    async def test_checkout_fetch_returns_single_internal_destination_with_filters(self):
        from urllib.parse import urlsplit,parse_qs
        await self.garantir();seen=[]
        @self.phase_app.middleware('http')
        async def requests(request,call_next):
            seen.append((request.method,request.url.path));return await call_next(request)
        q=await self.cotar();seen.clear()
        self.phase_client.headers['X-Promocoes-Resposta']='destino-v1'
        extra={'retorno_data':'2030-01-02','retorno_barbeiro':'1'}
        r=await self.pagar(q,extra=extra)
        self.assertEqual(r.status_code,200,r.text);self.assertEqual(r.json()['codigo'],'navegar')
        self.assertNotIn('location',r.headers);self.assertEqual(seen,[('POST','/confirmar-pagamento/1')])
        target=urlsplit(r.json()['destino']);self.assertEqual(target.path,'/agendamentos')
        self.assertEqual(parse_qs(target.query)['data'],['2030-01-02'])
        self.assertEqual(parse_qs(target.query)['barbeiro'],['1'])
        r=await self.pagar(q,extra=extra)
        self.assertEqual(r.status_code,200,r.text);target=urlsplit(r.json()['destino'])
        self.assertEqual(target.path,'/confirmar-pagamento/1');self.assertIn('erro',parse_qs(target.query))
        self.assertEqual(parse_qs(target.query)['retorno_data'],['2030-01-02'])
        self.assertEqual(parse_qs(target.query)['retorno_barbeiro'],['1'])
        self.assertTrue(all(method=='POST' for method,_ in seen))
        self.set_role(None);r=await self.pagar(q)
        self.assertEqual(r.status_code,401,r.text);self.assertNotIn('location',r.headers)

    async def test_checkout_html_409_preserves_reservation_snapshot_and_stock(self):
        from app.models import Servico
        await self.garantir();q=await self.cotar(products={1:1});before=await self.estado()
        root=(await self.snapshots(1))[0];old=(root.id,root.revisao,root.valor_liquido,root.vigente)
        async with self.sessions() as db:
            await db.execute(update(Servico).where(Servico.id==1).values(preco=Decimal('200')));await db.commit()
        self.phase_client.headers['X-Promocoes-Resposta']='destino-v1'
        r=await self.pagar(q,products={1:1});self.assertEqual(r.status_code,409,r.text)
        self.assertNotIn('location',r.headers);self.assertNotIn('destino',r.json())
        self.assertEqual(await self.estado(),before)
        root=(await self.snapshots(1))[0];self.assertEqual((root.id,root.revisao,root.valor_liquido,root.vigente),old)
        fresh=r.json()['cotacao'];self.assertEqual(fresh['total_servicos'],'40.00')
        r=await self.pagar(fresh,products={1:1});self.assertEqual(r.status_code,200,r.text)
        self.assertEqual((await self.registro()).total_geral,Decimal('55'))
        root=(await self.snapshots(1))[0];self.assertEqual((root.id,root.revisao,root.valor_liquido,root.vigente),old)

    async def test_quote_requires_staff_and_returns_no_store(self):
        for role in (None,'cliente'):
            self.set_role(role);r=await self.phase_client.get('/api/agendamentos/1/promocoes-caixa')
            self.assertIn(r.status_code,(401,403),r.text)
        self.set_role('recepcao');r=await self.phase_client.get('/api/agendamentos/1/promocoes-caixa',params={'produtos_qtd':'{}'})
        self.assertEqual(r.status_code,200,r.text);self.assertEqual(r.headers['cache-control'],'no-store')
        self.assertFalse(r.json()['pode_retirar_garantia'])
        r=await self.phase_client.get('/api/agendamentos/999/promocoes-caixa');self.assertEqual(r.status_code,404,r.text)
        del self.phase_app.state.promocoes_caixa
        r=await self.phase_client.get('/api/agendamentos/1/promocoes-caixa');self.assertEqual(r.status_code,404,r.text)

    async def test_expired_or_other_session_quote_requires_new_acceptance(self):
        import time as clock
        await self.garantir();q=await self.cotar();before=await self.estado()
        with patch('itsdangerous.timed.time.time',return_value=clock.time()+601):
            r=await self.pagar(q,api=True)
        self.assertEqual(r.status_code,409,r.text);self.assertEqual(await self.estado(),before)
        self.set_role('admin');r=await self.pagar(q,api=True)
        self.assertEqual(r.status_code,409,r.text);self.assertEqual(await self.estado(),before)

    async def test_invalid_quantities_and_duplicate_products_never_write(self):
        await self.garantir();before=await self.estado()
        for raw in ('{"1":true}','{"1":1.5}','{"1":-1}','{"1":1,"1":2}','{"1":1,"01":2}'):
            r=await self.phase_client.post('/api/agendamentos/1/pagar',params={'servico_ids':1,'produtos_qtd':raw})
            self.assertEqual(r.status_code,400,r.text);self.assertEqual(await self.estado(),before)
        r=await self.phase_client.post('/confirmar-pagamento/1',data={'servico':'1','produto_id':['1','01'],'quantidade':['1','1']})
        self.assertEqual(r.status_code,303,r.text);self.assertIn('erro=',r.headers['location']);self.assertEqual(await self.estado(),before)

    async def test_no_reservation_snapshot_uses_only_eligible_current_offers(self):
        q=await self.cotar();self.assertIsNone(q['garantia']);self.assertEqual(q['liquido'],'40.00')
        r=await self.pagar(q,api=True);self.assertEqual(r.status_code,200,r.text)
        p=await self.registro();self.assertIsNone(p.promocoes_detalhes['garantia']);self.assertEqual(p.total_geral,Decimal('40'))

    async def test_api_reason_accepts_500_unicode_characters_and_rejects_501(self):
        await self.garantir();motivo='🧾'*500
        q=await self.cotar(retirar=True,motivo=motivo)
        r=await self.pagar(q,api=True,retirar=True,motivo=motivo+'x')
        self.assertEqual(r.status_code,400,r.text);self.assertIsNone(await self.registro())
        r=await self.pagar(q,api=True,retirar=True,motivo=motivo)
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual((await self.registro()).promocoes_detalhes['retirada']['motivo'],motivo)

    async def test_explicit_empty_services_differs_from_omitted_selection(self):
        before=await self.estado()
        omitted=await self.cotar(services=None,products={1:2})
        empty=await self.cotar(services=(),products={1:2})
        self.assertEqual((omitted['total_servicos'],omitted['total_produtos'],omitted['liquido']),('40.00','30.00','70.00'))
        self.assertEqual((empty['total_servicos'],empty['total_produtos'],empty['liquido']),('0.00','30.00','30.00'))
        self.assertEqual([i['id'] for i in omitted['itens'] if i['tipo']=='SERVICO'],[1])
        self.assertFalse(any(i['tipo']=='SERVICO' for i in empty['itens']))
        r=await self.phase_client.get('/api/agendamentos/1/promocoes-caixa',params={'servicos_explicitos':'0','produtos_qtd':'{"1":2}'})
        self.assertEqual(r.status_code,200,r.text);self.assertEqual(r.json()['total_servicos'],'40.00')
        explicit_nonempty=await self.cotar(services=(2,),products={1:2})
        self.assertEqual([i['id'] for i in explicit_nonempty['itens'] if i['tipo']=='SERVICO'],[2])
        for params in ({'servicos_explicitos':'invalido'},{'servicos_explicitos':'1','servico_ids':''}):
            r=await self.phase_client.get('/api/agendamentos/1/promocoes-caixa',params=params)
            self.assertEqual(r.status_code,422,r.text)
        self.assertEqual(await self.estado(),before)
        from app.models import Agendamento
        from sqlalchemy.orm import selectinload
        async with self.sessions() as db:
            agd=await db.scalar(select(Agendamento).where(Agendamento.id==1).options(selectinload(Agendamento.servicos)))
            self.assertEqual([i.id for i in agd.servicos],[1])

    async def test_products_only_without_guarantee_can_be_quoted_and_paid(self):
        from app.services.promocao_service import RegraPromocao
        from app.models import Agendamento
        from sqlalchemy.orm import selectinload
        self.set_role('recepcao')
        await self.regra(RegraPromocao(1,'Metade dos produtos','PRODUTO','PERCENTUAL',Decimal('50'),escopo_produtos='TODOS'))
        q=await self.cotar(services=(),products={1:2})
        self.assertIsNone(q['garantia']);self.assertEqual((q['total_servicos'],q['liquido']),('0.00','15.00'))
        r=await self.pagar(q,services=(),products={1:2})
        self.assertEqual(r.status_code,303,r.text);self.assertNotIn('erro=',r.headers.get('location',''))
        p=await self.registro();self.assertEqual((p.total_servicos,p.total_produtos,p.valor_bruto,p.desconto_total,p.total_geral),
            (Decimal('0'),Decimal('15'),Decimal('30'),Decimal('15'),Decimal('15')))
        self.assertTrue(all(i.tipo=='produto' for i in p.itens));self.assertEqual(p.itens[0].quantidade,2)
        self.assertEqual((await self.estado())[2][0],(1,3));self.assertEqual(await self.snapshots(1),[])
        self.assertTrue((await self.booking()).pago)
        async with self.sessions() as db:
            agd=await db.scalar(select(Agendamento).where(Agendamento.id==1).options(selectinload(Agendamento.servicos)))
            self.assertEqual(agd.servicos,[])

    async def verificar_somente_produtos_com_retirada(self,perfil):
        sid=await self.garantir();self.set_role(perfil);motivo='Cliente optou por comprar somente produtos'
        q=await self.cotar(services=(),products={1:2},retirar=True,motivo=motivo)
        self.assertEqual(q['garantia']['snapshot_id'],sid);self.assertTrue(q['retirada_garantia'])
        self.assertEqual((q['total_servicos'],q['liquido']),('0.00','30.00'))
        r=await self.pagar(q,services=(),products={1:2},retirar=True,motivo=motivo)
        self.assertEqual(r.status_code,303,r.text);self.assertNotIn('erro=',r.headers.get('location',''))
        p=await self.registro();self.assertEqual((p.total_servicos,p.total_produtos,p.total_geral),(Decimal('0'),Decimal('30'),Decimal('30')))
        self.assertTrue(all(i.tipo=='produto' for i in p.itens));self.assertEqual((await self.estado())[2][0],(1,3))
        self.assertEqual(p.promocoes_detalhes['retirada'],{'operador':'Equipe','perfil':perfil,'motivo':motivo})
        self.assertEqual(p.promocoes_detalhes['garantia']['snapshot_id'],sid)
        root=(await self.snapshots(1))[0];self.assertEqual((root.id,root.valor_liquido,root.vigente),(sid,Decimal('40'),True))

    async def test_products_only_with_authorized_admin_removal_and_reason(self):
        await self.verificar_somente_produtos_com_retirada('admin')

    async def test_products_only_with_authorized_super_admin_removal_and_reason(self):
        await self.verificar_somente_produtos_com_retirada('super_admin')

    async def test_products_only_cannot_discard_a_preserved_guarantee(self):
        sid=await self.garantir();before=await self.estado()
        for role in ('admin','super_admin','recepcao'):
            with self.subTest(role=role):
                self.set_role(role)
                r=await self.phase_client.get('/api/agendamentos/1/promocoes-caixa',params={
                    'servicos_explicitos':'1','produtos_qtd':'{"1":2}','motivo_retirada':'Motivo sem autorização explícita'})
                self.assertEqual(r.status_code,422,r.text)
                self.assertIn('retirada autorizada',r.json()['detail'])
                q=await self.cotar(services=None,products={1:2})
                r=await self.pagar(q,services=(),products={1:2})
                self.assertEqual(r.status_code,303,r.text);self.assertIn('erro=',r.headers.get('location',''))
                self.assertEqual(await self.estado(),before)
        root=(await self.snapshots(1))[0];self.assertEqual((root.id,root.valor_liquido,root.vigente),(sid,Decimal('40'),True))

    async def test_products_only_removal_still_requires_permission_and_reason(self):
        await self.garantir();before=await self.estado()
        for role,motivo,expected in [('recepcao','Compra apenas de produtos',403),('admin','   ',422),('super_admin','',422)]:
            with self.subTest(role=role):
                self.set_role(role)
                r=await self.phase_client.get('/api/agendamentos/1/promocoes-caixa',params={
                    'servicos_explicitos':'1','produtos_qtd':'{"1":2}','retirada_garantia':'1','motivo_retirada':motivo})
                self.assertEqual(r.status_code,expected,r.text)
                r=await self.pagar(services=(),products={1:2},retirar=True,motivo=motivo)
                self.assertEqual(r.status_code,403 if role=='recepcao' else 303,r.text)
                self.assertEqual(await self.estado(),before)

    async def test_products_only_changed_selection_requires_new_explicit_acceptance(self):
        q=await self.cotar(services=None,products={1:2});before=await self.estado()
        r=await self.pagar(q,services=(),products={1:2})
        self.assertEqual(r.status_code,409,r.text);self.assertEqual(r.json()['codigo'],'cotacao_caixa_desatualizada')
        self.assertEqual(await self.estado(),before)
        fresh=r.json()['cotacao'];self.assertEqual((fresh['total_servicos'],fresh['liquido']),('0.00','30.00'))
        self.assertFalse(any(i['tipo']=='SERVICO' for i in fresh['itens']))
        r=await self.pagar(fresh,services=(),products={1:2})
        self.assertEqual(r.status_code,303,r.text);self.assertNotIn('erro=',r.headers.get('location',''))
        self.assertEqual((await self.registro()).total_geral,Decimal('30'))
        self.assertEqual((await self.estado())[2][0],(1,3))

class PromotionsPhase3Tests(Phase3Cases,Phase3Fixtures,unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await base.PaymentRollbackTests.asyncSetUp(self)
        await self.preparar_caixa()
