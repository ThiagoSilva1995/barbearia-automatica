"""Contrato e transações da Fase2 em SQLite descartável."""
from datetime import date,time,datetime
from decimal import Decimal
import unittest
from unittest.mock import patch
from sqlalchemy import select,update,event,func
from promotion_phase2_support import Phase2Fixtures
import test_auth_access as base
setUpModule=base.setUpModule

class PromotionsPhase2Tests(Phase2Fixtures,unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await base.PaymentRollbackTests.asyncSetUp(self)
        await self.preparar_fase2()

    async def test_quote_money_and_estimate(self):
        q=await self.quote()
        self.assertEqual((q['bruto'],q['desconto'],q['liquido']),('20.00','10.00','10.00'))
        self.assertIsInstance(q['cotacao_token'],str);self.assertFalse(q['estimativa'])
        q=await self.quote(hora=None)
        self.assertTrue(q['estimativa']);self.assertIsNone(q['cotacao_token'])
        self.assertEqual(await self.snapshots(),[])

    async def test_query_requires_auth_and_customer_ownership(self):
        self.set_role(None)
        self.assertEqual((await self.phase_client.get('/cliente/promocoes-aplicaveis')).status_code,401)
        self.assertEqual((await self.phase_client.get('/api/agendamentos/promocoes/cotacao',params={'cliente':1})).status_code,401)
        self.set_role('cliente')
        r=await self.phase_client.get('/cliente/promocoes-aplicaveis',params={'data':'2030-01-02','barbeiro':1,'servico':1,'hora':'10:00','agendamento_id':999})
        self.assertEqual(r.status_code,404)
        self.assertEqual(await self.snapshots(),[])

    async def test_api_creation_snapshot_is_atomic_and_exact(self):
        q=await self.quote();r=await self.create(q)
        self.assertEqual(r.status_code,201,r.text)
        roots=await self.snapshots(r.json()['id'])
        self.assertEqual(len(roots),1)
        self.assertEqual((roots[0].id,roots[0].valor_liquido),(q['cotacao_id'],Decimal('10')))

    async def test_public_creation_requires_acceptance_then_saves_snapshot(self):
        self.set_role('cliente')
        r=await self.create(via='cliente');self.assertEqual(r.status_code,409,r.text)
        q=r.json()['cotacao'];self.assertEqual(await self.snapshots(),[])
        r=await self.create(q,via='cliente');self.assertEqual(r.status_code,303,r.text)
        self.assertEqual((await self.snapshots())[0].id,q['cotacao_id'])

    async def test_admin_creation_preserves_out_of_hours_exception(self):
        q=await self.quote(hora='23:00');r=await self.create(q,via='admin',hora='23:00')
        self.assertEqual(r.status_code,303,r.text)
        self.assertEqual((await self.snapshots())[0].hora_atendimento,time(23))

    async def test_stale_catalog_requires_new_acceptance(self):
        from app.models import Servico
        q=await self.quote()
        async with self.sessions() as db:
            await db.execute(update(Servico).where(Servico.id==1).values(preco=Decimal('80')));await db.commit()
        r=await self.create(q);self.assertEqual(r.status_code,409,r.text)
        self.assertEqual(await self.snapshots(),[])
        new=r.json()['cotacao'];self.assertNotEqual(new['cotacao_token'],q['cotacao_token'])
        r=await self.create(new);self.assertEqual(r.status_code,201,r.text)
        self.assertEqual((await self.snapshots())[0].valor_bruto,Decimal('80'))

    async def test_stale_rules_even_same_total_require_new_acceptance(self):
        from app.services.promocao_admin_service import definir_estado
        q=await self.quote()
        async with self.sessions() as db:
            await definir_estado(db,self.promo.id,chave=self.promo.chave,versao=1,ativa=False);await db.commit()
        r=await self.create(q);self.assertEqual(r.status_code,409,r.text)
        self.assertEqual(r.json()['cotacao']['liquido'],'20.00')
        self.assertEqual(await self.snapshots(),[])

    async def test_tampering_session_expiry_and_explicit_acceptance(self):
        q=await self.quote()
        for token,flag in ((q['cotacao_token']+'x','1'),(q['cotacao_token'],'0')):
            r=await self.phase_client.post('/api/agendamentos/',json={'cliente_id':1,'barbeiro_id':1,'data':'2030-01-02','hora':'10:00','servico_ids':[1]},
                headers={'X-Promocoes-Cotacao':token,'X-Promocoes-Aceite':flag})
            self.assertEqual(r.status_code,409,r.text)
        signer=self.phase_app.state.promocoes.signer
        payload=signer.loads(q['cotacao_token'])
        with patch('itsdangerous.timed.TimestampSigner.get_timestamp',return_value=0):expired=signer.dumps(payload)
        self.assertEqual((await self.create({**q,'cotacao_token':expired})).status_code,409)
        self.set_role('admin') # Same role, another session nonce.
        self.assertEqual((await self.create(q)).status_code,409)
        self.assertEqual(await self.snapshots(),[])

    async def test_changed_selection_rejects_quote(self):
        q=await self.quote()
        r=await self.create(q,hora='11:00');self.assertEqual(r.status_code,409,r.text)
        self.assertEqual(r.json()['cotacao']['selecao']['hora'],'11:00:00')
        self.assertEqual(await self.snapshots(),[])

    async def test_snapshot_write_failure_rolls_back_new_booking(self):
        from app.models import Agendamento
        q=await self.quote()
        def fail(conn,cursor,statement,parameters,context,executemany):
            if statement.lstrip().upper().startswith('INSERT INTO AGENDAMENTO_PROMOCOES_SNAPSHOT'):
                raise RuntimeError('Falha simulada de snapshot')
        event.listen(self.engine.sync_engine,'before_cursor_execute',fail)
        try:r=await self.create(q)
        finally:event.remove(self.engine.sync_engine,'before_cursor_execute',fail)
        self.assertGreaterEqual(r.status_code,400,r.text)
        async with self.sessions() as db:
            self.assertIsNone(await db.scalar(select(Agendamento.id).where(Agendamento.hora==time(10))))
        self.assertEqual(await self.snapshots(),[])

    async def test_api_reschedule_replaces_snapshot_and_preserves_revision(self):
        q=await self.quote();r=await self.create(q);self.assertEqual(r.status_code,201,r.text);identifier=r.json()['id']
        new=await self.quote(hora='11:00',agendamento_id=identifier)
        r=await self.phase_client.put(f'/api/agendamentos/{identifier}',json={'hora':'11:00'},headers=self.accepted_headers(new))
        self.assertEqual(r.status_code,200,r.text)
        roots=await self.snapshots(identifier)
        self.assertEqual([(s.revisao,s.vigente) for s in roots],[(1,False),(2,True)])
        self.assertEqual(roots[1].id,new['cotacao_id'])

    async def test_public_and_admin_reschedule_require_and_accept_new_quote(self):
        for role,path,hour in [('cliente','/cliente/editar/1','10:00'),('admin','/editar-agendamento/1','11:00')]:
            self.set_role(role)
            data={'cliente':1,'barbeiro':1,'data':'2030-01-02','hora':hour,'servico':['1']}
            r=await self.phase_client.post(path,data=data)
            self.assertEqual(r.status_code,409,r.text)
            self.assertNotEqual((await self.booking()).hora,time.fromisoformat(hour))
            data.update(self.accepted(r.json()['cotacao']))
            r=await self.phase_client.post(path,data=data);self.assertEqual(r.status_code,303,r.text)
            self.assertEqual((await self.booking()).hora,time.fromisoformat(hour))
        self.assertEqual(len(await self.snapshots(1)),2)

    async def test_nonmaterial_edit_keeps_guarantee_after_catalog_and_rule_changes(self):
        from app.models import Cliente,Servico
        from app.services.promocao_admin_service import remover_promocao
        q=await self.quote();r=await self.create(q);self.assertEqual(r.status_code,201,r.text);identifier=r.json()['id']
        async with self.sessions() as db:
            await remover_promocao(db,self.promo.id,chave=self.promo.chave,versao=1)
            await db.execute(update(Servico).where(Servico.id==1).values(preco=Decimal('80')))
            await db.execute(update(Cliente).where(Cliente.id==1).values(nome='Nome alterado',telefone='5500000000099'))
            await db.commit()
        q2=await self.quote(agendamento_id=identifier)
        self.assertTrue(q2['garantia_preservada']);self.assertEqual(q2['liquido'],'10.00')
        r=await self.phase_client.put(f'/api/agendamentos/{identifier}',json={'cliente_id':1})
        self.assertEqual(r.status_code,200,r.text)
        roots=await self.snapshots(identifier);self.assertEqual(len(roots),1);self.assertEqual(roots[0].id,q['cotacao_id'])

    async def test_reschedule_snapshot_failure_rolls_back_reservation_and_old_revision(self):
        q=await self.quote();r=await self.create(q);identifier=r.json()['id']
        new=await self.quote(hora='11:00',agendamento_id=identifier)
        def fail(conn,cursor,statement,parameters,context,executemany):
            if statement.lstrip().upper().startswith('INSERT INTO AGENDAMENTO_PROMOCOES_SNAPSHOT'):raise RuntimeError('Falha simulada')
        event.listen(self.engine.sync_engine,'before_cursor_execute',fail)
        try:r=await self.phase_client.put(f'/api/agendamentos/{identifier}',json={'hora':'11:00'},headers=self.accepted_headers(new))
        finally:event.remove(self.engine.sync_engine,'before_cursor_execute',fail)
        self.assertGreaterEqual(r.status_code,400,r.text)
        self.assertEqual((await self.booking(identifier)).hora,time(10))
        roots=await self.snapshots(identifier);self.assertEqual([(s.id,s.vigente) for s in roots],[(q['cotacao_id'],True)])

    async def test_queue_reprices_before_saving_and_no_cascade_on_refusal(self):
        self.set_role('cliente');fid=await self.preparar_fila()
        r=await self.phase_client.post(f'/fila-espera/confirmar/{fid}/aceitar')
        self.assertEqual(r.status_code,409,r.text);self.cascata.assert_not_awaited()
        self.assertEqual((await self.booking()).hora,time(9))
        q=await self.quote(fila_id=fid)
        r=await self.phase_client.post(f'/fila-espera/confirmar/{fid}/aceitar',data=self.accepted(q))
        self.assertEqual(r.status_code,303,r.text)
        self.assertEqual((await self.booking()).hora,time(10));self.assertEqual((await self.snapshots(1))[0].id,q['cotacao_id'])
        self.cascata.assert_awaited_once()

    async def test_invalid_input_and_missing_structure_fail_closed(self):
        r=await self.phase_client.get('/api/agendamentos/promocoes/cotacao',params={'cliente':1,'data':'2030-01-02','barbeiro':1,'servico':999,'hora':'10:00'})
        self.assertEqual(r.status_code,422,r.text)
        from migrar_promocoes import reverter_estrutura_promocoes
        from app.services.promocao_admin_service import remover_promocao
        async with self.sessions() as db:
            await remover_promocao(db,self.promo.id,chave=self.promo.chave,versao=1);await db.commit()
        async with self.engine.begin() as conn:await reverter_estrutura_promocoes(conn,autorizado=True)
        r=await self.phase_client.get('/api/agendamentos/promocoes/cotacao',params={'cliente':1,'data':'2030-01-02','barbeiro':1,'servico':1,'hora':'10:00'})
        self.assertEqual(r.status_code,503,r.text)
        self.assertNotIn('SELECT',r.text)

    async def test_queue_fallback_preserves_existing_snapshot(self):
        from app.services.promocao_service import calcular_promocoes,ItemPreco,RegraPromocao
        from app.services.promocao_admin_service import snapshot_do_resultado
        from datetime import timezone
        result=calcular_promocoes([ItemPreco('SERVICO',1,'Original',Decimal('20'))],
            [RegraPromocao(self.promo.id,'Oferta teste','SERVICO','PRECO_FIXO',Decimal('10'),chave=self.promo.chave,servico_ids=(1,))],
            data=date(2030,1,2),hora=time(9),barbeiro_id=1)
        async with self.sessions() as db:
            root=snapshot_do_resultado(result,agendamento_id=1,revisao=1,data=date(2030,1,2),hora=time(9),
                barbeiro_id=1,barbeiro_nome='Fictício',garantida_em=datetime.now(timezone.utc))
            db.add(root);await db.commit();sid=root.id
        self.set_role('cliente');fid=await self.preparar_fila(hora=9)
        q=await self.quote(fila_id=fid);self.assertTrue(q['garantia_preservada'])
        r=await self.phase_client.post(f'/fila-espera/confirmar/{fid}/aceitar',data=self.accepted(q))
        self.assertEqual(r.status_code,303,r.text)
        roots=await self.snapshots(1);self.assertEqual([(x.id,x.vigente) for x in roots],[(sid,True)])

    async def test_queue_snapshot_failure_keeps_original_and_does_not_cascade(self):
        self.set_role('cliente');fid=await self.preparar_fila();q=await self.quote(fila_id=fid)
        def fail(conn,cursor,statement,parameters,context,executemany):
            if statement.lstrip().upper().startswith('INSERT INTO AGENDAMENTO_PROMOCOES_SNAPSHOT'):raise RuntimeError('Falha simulada')
        event.listen(self.engine.sync_engine,'before_cursor_execute',fail)
        try:r=await self.phase_client.post(f'/fila-espera/confirmar/{fid}/aceitar',data=self.accepted(q))
        finally:event.remove(self.engine.sync_engine,'before_cursor_execute',fail)
        self.assertGreaterEqual(r.status_code,400,r.text)
        self.assertEqual((await self.booking()).hora,time(9));self.assertEqual(await self.snapshots(),[])
        self.cascata.assert_not_awaited()

    async def test_confirmed_40_survives_pause_and_catalog_change(self):
        from app.models import Servico
        from app.services.promocao_admin_service import salvar_promocao,definir_estado
        from app.services.promocao_service import RegraPromocao
        async with self.sessions() as db:
            await db.execute(update(Servico).where(Servico.id==1).values(preco=Decimal('80')))
            await salvar_promocao(db,RegraPromocao(self.promo.id,'Quarenta','SERVICO','PRECO_FIXO',Decimal('40'),servico_ids=(1,)),
                identifier=self.promo.id,chave=self.promo.chave,versao=1)
            await db.commit()
        q=await self.quote();self.assertEqual(q['liquido'],'40.00')
        r=await self.create(q);self.assertEqual(r.status_code,201,r.text);identifier=r.json()['id']
        async with self.sessions() as db:
            await definir_estado(db,self.promo.id,chave=self.promo.chave,versao=2,ativa=False)
            await db.execute(update(Servico).where(Servico.id==1).values(preco=Decimal('200')));await db.commit()
        current=await self.quote(agendamento_id=identifier)
        self.assertEqual((current['liquido'],current['garantia_preservada']),('40.00',True))
        self.assertEqual((await self.snapshots(identifier))[0].valor_liquido,Decimal('40'))

    async def inserir_regras_teste(self,*,quantidade=130,irrelevantes=True):
        from app.models import Barbeiro
        from app.models.promocao import Promocao,promocao_servicos,promocao_barbeiros,promocao_dias_semana
        from sqlalchemy import insert
        async with self.sessions() as db:
            if await db.get(Barbeiro,2) is None:
                db.add(Barbeiro(id=2,nome='Outro fictício',telefone='5500000000002'));await db.flush()
            rows=[];specs=[]
            for i in range(quantidade):
                tipo=i%6 if irrelevantes else -1
                extra={}
                if tipo==1:extra['data_inicio']=date(2031,1,1)
                if tipo==2:extra['escopo_barbeiros']='SELECIONADOS'
                if tipo==3:extra.update(hora_inicio=time(11),hora_fim=time(12))
                row=Promocao(titulo='Regra fictícia '+str(i),tipo_alvo='COMBO' if tipo==4 else 'SERVICO',
                    tipo_desconto='PRECO_FIXO',valor_beneficio=Decimal('5'),ativa=True,
                    escopo_barbeiros=extra.pop('escopo_barbeiros','TODOS'),**extra)
                db.add(row);rows.append(row);specs.append(tipo)
            await db.flush()
            links=[];pros=[];dias=[]
            for row,tipo in zip(rows,specs):
                ids=[1,2] if tipo==4 else [2] if tipo==0 else [1]
                links.extend({'promocao_id':row.id,'servico_id':i} for i in ids)
                if tipo==2:pros.append({'promocao_id':row.id,'barbeiro_id':2})
                if tipo==5:dias.append({'promocao_id':row.id,'dia':3})
            await db.execute(insert(promocao_servicos),links)
            if pros:await db.execute(insert(promocao_barbeiros),pros)
            if dias:await db.execute(insert(promocao_dias_semana),dias)
            await db.commit()
            return rows

    async def test_candidates_irrelevant_catalog_exceeds_limit_without_blocking(self):
        await self.inserir_regras_teste()
        from app.services.promocao_admin_service import salvar_promocao
        from app.services.promocao_service import RegraPromocao
        async with self.sessions() as db:
            late=await salvar_promocao(db,RegraPromocao(1,'Candidata após catálogo alheio','SERVICO','PRECO_FIXO',Decimal('4'),servico_ids=(1,)))
            await db.commit();late_id=late.id
        q=await self.quote()
        self.assertEqual(q['liquido'],'4.00')
        self.assertEqual([a['id'] for a in q['aplicacoes']],[late_id])
        r=await self.create(q);self.assertEqual(r.status_code,201,r.text)

    async def test_candidates_large_irrelevant_catalog_with_no_candidate(self):
        await self.inserir_regras_teste()
        from app.services.promocao_admin_service import definir_estado
        async with self.sessions() as db:
            await definir_estado(db,self.promo.id,chave=self.promo.chave,versao=1,ativa=False);await db.commit()
        q=await self.quote()
        self.assertEqual((q['liquido'],q['desconto'],q['aplicacoes']),('20.00','0.00',[]))
        self.assertEqual((await self.create(q)).status_code,201)

    async def test_candidates_unrelated_rule_edit_preserves_quote(self):
        rows=await self.inserir_regras_teste(quantidade=1)
        from app.services.promocao_admin_service import salvar_promocao
        from app.services.promocao_service import RegraPromocao
        q=await self.quote()
        async with self.sessions() as db:
            await salvar_promocao(db,RegraPromocao(rows[0].id,'Alheia editada','SERVICO','PRECO_FIXO',Decimal('3'),servico_ids=(2,)),
                identifier=rows[0].id,chave=rows[0].chave,versao=1);await db.commit()
        r=await self.create(q);self.assertEqual(r.status_code,201,r.text)
        self.assertEqual((await self.snapshots())[0].id,q['cotacao_id'])

    async def test_candidates_rule_becoming_applicable_requires_acceptance(self):
        rows=await self.inserir_regras_teste(quantidade=1)
        from app.services.promocao_admin_service import salvar_promocao
        from app.services.promocao_service import RegraPromocao
        q=await self.quote()
        async with self.sessions() as db:
            await salvar_promocao(db,RegraPromocao(rows[0].id,'Agora aplicável','SERVICO','PRECO_FIXO',Decimal('3'),servico_ids=(1,)),
                identifier=rows[0].id,chave=rows[0].chave,versao=1);await db.commit()
        r=await self.create(q);self.assertEqual(r.status_code,409,r.text)
        self.assertEqual(r.json()['cotacao']['liquido'],'3.00');self.assertEqual(await self.snapshots(),[])
        self.assertEqual((await self.create(r.json()['cotacao'])).status_code,201)

    async def test_candidates_applicable_rule_edit_same_price_requires_acceptance(self):
        from app.services.promocao_admin_service import salvar_promocao
        from app.services.promocao_service import RegraPromocao
        q=await self.quote()
        async with self.sessions() as db:
            await salvar_promocao(db,RegraPromocao(self.promo.id,'Condições identificadas de novo','SERVICO','PRECO_FIXO',Decimal('10'),servico_ids=(1,)),
                identifier=self.promo.id,chave=self.promo.chave,versao=1);await db.commit()
        r=await self.create(q);self.assertEqual(r.status_code,409,r.text)
        self.assertEqual(r.json()['cotacao']['liquido'],q['liquido']);self.assertEqual(await self.snapshots(),[])

    async def test_candidates_real_excess_is_rejected_without_truncation(self):
        await self.inserir_regras_teste(quantidade=129,irrelevantes=False)
        r=await self.phase_client.get('/api/agendamentos/promocoes/cotacao',params={
            'cliente':1,'barbeiro':1,'data':'2030-01-02','hora':'10:00','servico':1})
        self.assertEqual(r.status_code,422,r.text)
        self.assertIn('Limite',r.text);self.assertEqual(await self.snapshots(),[])

class PromotionsDisabledTests(Phase2Fixtures,unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await base.PaymentRollbackTests.asyncSetUp(self)
        await self.preparar_fase2(enabled=False,estrutura=False)

    async def test_disabled_module_does_not_query_optional_tables_and_preserves_success(self):
        seen=[]
        def watch(conn,cursor,statement,parameters,context,executemany):seen.append(statement)
        event.listen(self.engine.sync_engine,'before_cursor_execute',watch)
        try:
            r=await self.create();self.assertEqual(r.status_code,201,r.text)
            r=await self.phase_client.put('/api/agendamentos/1',json={'hora':'11:00'})
            self.assertEqual(r.status_code,200,r.text)
        finally:event.remove(self.engine.sync_engine,'before_cursor_execute',watch)
        self.assertFalse(any('promoco' in sql.lower() for sql in seen))
        r=await self.phase_client.get('/api/agendamentos/promocoes/cotacao',params={'cliente':1})
        self.assertEqual(r.status_code,404)
