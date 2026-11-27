"""Auditoria paginada: dados fictícios e SQLite em memória, sem rede/lifespan."""
from datetime import datetime, timedelta
import unittest
from unittest.mock import AsyncMock, patch
from sqlalchemy import event, insert, select
import test_auth_access as base

setUpModule=base.setUpModule

class Relogio(datetime):
    @classmethod
    def now(cls,tz=None):return cls(2030,1,16,12,tzinfo=tz)

class AuditPaginationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await base.PaymentRollbackTests.asyncSetUp(self)
        from app.models.auditoria import AuditoriaAgendamento
        self.model=AuditoriaAgendamento
        async with self.sessions() as db:
            await db.execute(insert(self.model),[dict(id=i,acao='criado' if i%2==0 else 'editado',
                usuario_tipo='admin',cliente_nome='Cliente fictício',barbeiro_nome='Profissional fictício',
                agendamento_id=1 if i%3 else 2,criada_em=datetime(2030,1,15,12)) for i in range(1,1006)])
            await db.commit()

    async def context(self,**params):
        from app.routers import auditoria
        with patch.object(auditoria,'datetime',Relogio), patch.object(auditoria.templates,
                'TemplateResponse',wraps=auditoria.templates.TemplateResponse) as render:
            r=await self.client.get('/auditoria',params=params)
        self.assertEqual(r.status_code,200,r.text)
        return render.call_args.args[1]

    async def test_all_1005_records_reachable_with_deterministic_timestamp_ties(self):
        ids=[]
        for page,size in ((1,500),(2,500),(3,5)):
            c=await self.context(pagina=page)
            self.assertEqual(len(c['registros']),size)
            self.assertEqual(c['paginacao'],dict(pagina=page,limite=500,total=1005,total_paginas=3,tem_anterior=page>1,tem_proxima=page<3))
            ids.extend(r.id for r in c['registros'])
        self.assertEqual(ids,list(range(1005,0,-1)))
        self.assertEqual(len(set(ids)),1005)

    async def test_page_counts_and_full_filtered_counts_are_separate(self):
        c=await self.context(pagina=3)
        self.assertEqual(c['contadores'],{'editado':3,'criado':2})
        self.assertEqual(c['contadores_totais'],{'editado':503,'criado':502})
        self.assertEqual(c['dias'],7)
        self.assertIsNone(c['acao'])
        self.assertIn('tz_br',c)

    async def test_action_filter_is_applied_to_list_summary_and_page_count(self):
        c=await self.context(acao='criado',pagina=2,dias=30)
        self.assertEqual(c['paginacao']['total'],502)
        self.assertEqual(c['paginacao']['total_paginas'],2)
        self.assertEqual([r.id for r in c['registros']],[4,2])
        self.assertEqual(c['contadores'],{'criado':2})
        self.assertEqual(c['contadores_totais'],{'criado':502})
        self.assertEqual((c['dias'],c['acao']),(30,'criado'))

    async def test_extreme_page_is_adjusted_before_loading(self):
        c=await self.context(pagina=2147483647)
        self.assertEqual(c['paginacao']['pagina'],3)
        self.assertEqual([r.id for r in c['registros']],[5,4,3,2,1])

    async def test_empty_filtered_result_is_valid_not_an_error(self):
        c=await self.context(acao='nenhuma',pagina=2)
        self.assertEqual(c['registros'],[])
        self.assertEqual(c['contadores'],{})
        self.assertEqual(c['contadores_totais'],{})
        self.assertEqual(c['paginacao'],dict(pagina=1,limite=500,total=0,total_paginas=1,tem_anterior=False,tem_proxima=False))

    async def test_date_window_preserves_inclusive_bounds_and_excludes_future(self):
        begin=datetime(2030,1,9,12);end=datetime(2030,1,16,12)
        async with self.sessions() as db:
            await db.execute(insert(self.model),[dict(id=identifier,acao='limite',usuario_tipo='admin',criada_em=instant)
                for identifier,instant in ((2000,begin-timedelta(microseconds=1)),(2001,begin),(2002,end),(2003,end+timedelta(microseconds=1)))])
            await db.commit()
        c=await self.context(acao='limite',dias=7)
        self.assertEqual([r.id for r in c['registros']],[2002,2001])
        self.assertEqual(c['contadores_totais'],{'limite':2})
        c=await self.context(acao='limite',dias=1)
        self.assertEqual([r.id for r in c['registros']],[2002])

    async def test_service_source_filter_matches_summary_and_preserves_old_limit_signature(self):
        from app.services.auditoria_service import buscar_auditoria,resumir_auditoria
        expected=[i for i in range(1005,0,-1) if i%3==0 and i%2==0]
        async with self.sessions() as db:
            counts=await resumir_auditoria(db,data_inicio=datetime(2030,1,15),data_fim=datetime(2030,1,16),acao='criado',agendamento_id=2)
            rows=await buscar_auditoria(db,datetime(2030,1,15),datetime(2030,1,16),'criado',2,3,deslocamento=3)
        self.assertEqual(counts,{'criado':len(expected)})
        self.assertEqual([r.id for r in rows],expected[3:6])

    async def test_only_select_statements_and_no_audit_rewrites(self):
        statements=[]
        def capture(conn,cursor,statement,parameters,context,executemany):statements.append(statement)
        event.listen(self.engine.sync_engine,'before_cursor_execute',capture)
        try:await self.context(pagina=2)
        finally:event.remove(self.engine.sync_engine,'before_cursor_execute',capture)
        self.assertEqual(len(statements),2)
        self.assertTrue(all(s.lstrip().upper().startswith('SELECT') for s in statements))
        async with self.sessions() as db:
            self.assertEqual(len((await db.execute(select(self.model.id))).all()),1005)

    async def test_invalid_pagination_and_original_day_limits_remain_422(self):
        for value in ('0','-1','2147483648','texto','1.5',''):
            r=await self.client.get('/auditoria',params={'pagina':value})
            self.assertEqual(r.status_code,422,r.text)
        for value in ('0','91'):
            self.assertEqual((await self.client.get('/auditoria',params={'dias':value})).status_code,422)

    async def test_admin_and_super_admin_keep_access_and_reception_is_forbidden(self):
        for role in ('admin','super_admin'):
            self.client.cookies.clear()
            self.client.cookies.set('session',base.session_cookie({'is_logged':True,'user_role':role}))
            self.assertEqual((await self.context(pagina=2))['paginacao']['pagina'],2)
        self.client.cookies.clear()
        self.client.cookies.set('session',base.session_cookie({'is_logged':True,'user_role':'recepcao'}))
        with patch('app.routers.auditoria.resumir_auditoria',new=AsyncMock()) as summary:
            r=await self.client.get('/auditoria',params={'pagina':'invalida'})
        self.assertEqual(r.status_code,403)
        summary.assert_not_awaited()

    async def test_public_sessions_rejected_before_database_even_with_invalid_page(self):
        calls=[]
        async def forbidden():
            calls.append(True)
            raise AssertionError('Banco não autorizado')
        base.application.dependency_overrides[base.database.get_db]=forbidden
        self.addCleanup(base.application.dependency_overrides.clear)
        for session in (None,{'cliente_id':1,'cliente_autenticado':True}):
            self.client.cookies.clear()
            if session:self.client.cookies.set('session',base.session_cookie(session))
            r=await self.client.get('/auditoria',params={'pagina':'invalida'})
            self.assertEqual(r.status_code,303)
        self.assertEqual(calls,[])

    async def test_summary_or_list_failure_is_generic_500_not_fake_zero(self):
        for target in ('resumir_auditoria','buscar_auditoria'):
            with patch('app.routers.auditoria.datetime',Relogio), patch('app.routers.auditoria.'+target,new=AsyncMock(side_effect=RuntimeError('detalhe-interno-ficticio'))):
                r=await self.client.get('/auditoria')
            self.assertEqual(r.status_code,500)
            self.assertEqual(r.json(),{'detail':'Não foi possível carregar a auditoria.'})
            self.assertNotIn('detalhe-interno-ficticio',r.text)

    async def test_negative_or_noninteger_offset_fails_before_query(self):
        from app.services.auditoria_service import buscar_auditoria
        db=AsyncMock()
        for offset in (-1,True,'1'):
            with self.assertRaises(ValueError):await buscar_auditoria(db,deslocamento=offset)
        db.execute.assert_not_awaited()
