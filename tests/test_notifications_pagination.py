"""Paginação de notificações com SQLite descartável, sem servidor/rede."""
from datetime import datetime, timezone
import unittest
from unittest.mock import AsyncMock, Mock, patch
from sqlalchemy import delete, event, insert, select
import test_auth_access as base

setUpModule = base.setUpModule
API='/notificacoes/api/notificacoes'

class NotificationsPaginationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await base.PaymentRollbackTests.asyncSetUp(self)
        from app.models.notificacao import Notificacao
        self.model=Notificacao
        async with self.sessions() as db:
            await db.execute(insert(Notificacao), [dict(id=i,tipo='agendamento' if i%2==0 else 'sistema',
                titulo='Aviso fictício',lida=i%3==0,criada_em=datetime(2030,1,1,tzinfo=timezone.utc)) for i in range(1,206)])
            await db.commit()

    async def api(self,**params):
        r=await self.client.get(API,params=params)
        self.assertEqual(r.status_code,200,r.text)
        self.assertTrue(r.json()['sucesso'],r.text)
        return r.json()

    async def test_legacy_api_has_exact_root_contract_and_no_extra_count(self):
        statements=[]
        def capture(conn,cursor,statement,parameters,context,executemany):statements.append(statement)
        event.listen(self.engine.sync_engine,'before_cursor_execute',capture)
        try:r=await self.api(limite=5,apenas_nao_lidas='true')
        finally:event.remove(self.engine.sync_engine,'before_cursor_execute',capture)
        self.assertEqual(set(r),{'sucesso','notificacoes'})
        self.assertEqual(len(r['notificacoes']),5)
        self.assertEqual(len(statements),1)
        self.assertNotIn('count(',statements[0].lower())
        self.assertEqual(len(r['notificacoes'][0]),12)

    async def test_all_205_records_are_reachable_with_stable_tie_order(self):
        ids=[]
        for page,size in ((1,100),(2,100),(3,5)):
            r=await self.api(pagina=page,limite=100)
            self.assertEqual(len(r['notificacoes']),size)
            self.assertEqual(r['paginacao'],dict(pagina=page,limite=100,total=205,total_paginas=3,tem_anterior=page>1,tem_proxima=page<3))
            ids.extend(n['id'] for n in r['notificacoes'])
        self.assertEqual(ids,list(range(205,0,-1)))
        self.assertEqual(len(set(ids)),205)

    async def test_filtered_total_and_pages_use_same_unread_type_conditions(self):
        expected=[i for i in range(205,0,-1) if i%2==0 and i%3!=0]
        r=await self.api(pagina=3,limite=7,tipo='agendamento',apenas_nao_lidas='true')
        self.assertEqual(r['paginacao']['total'],len(expected))
        self.assertEqual([n['id'] for n in r['notificacoes']],expected[14:21])
        self.assertEqual(r['paginacao']['total_paginas'],(len(expected)+6)//7)

    async def test_html_context_exposes_second_page_without_changing_user_contract(self):
        from app.routers import notificacoes
        for role in ('admin','super_admin','recepcao'):
            self.client.cookies.clear()
            self.client.cookies.set('session',base.session_cookie({'is_logged':True,'user_role':role,'user_name':'Equipe fictícia'}))
            with patch.object(notificacoes.templates,'TemplateResponse',wraps=notificacoes.templates.TemplateResponse) as render:
                r=await self.client.get('/notificacoes/',params={'pagina':2})
            self.assertEqual(r.status_code,200,r.text)
            c=render.call_args.args[1]
            self.assertEqual(c['paginacao']['pagina'],2)
            self.assertEqual(c['paginacao']['total'],205)
            self.assertEqual([n.id for n in c['notificacoes']],list(range(105,5,-1)))
            self.assertEqual(c['user'],{'name':'Equipe fictícia','role':role})

    async def test_page_above_last_is_clamped_before_offset(self):
        r=await self.api(pagina=2147483647,limite=100)
        self.assertEqual(r['paginacao']['pagina'],3)
        self.assertEqual([n['id'] for n in r['notificacoes']],[5,4,3,2,1])

    async def test_empty_filtered_result_is_legitimate_first_page(self):
        r=await self.api(pagina=9,tipo='tipo-inexistente')
        self.assertEqual(r['notificacoes'],[])
        self.assertEqual(r['paginacao'],dict(pagina=1,limite=10,total=0,total_paginas=1,tem_anterior=False,tem_proxima=False))

    async def test_last_page_deleted_adjusts_to_new_last_page(self):
        for identifier in range(1,6):
            r=await self.client.delete(f'{API}/{identifier}')
            self.assertEqual(r.status_code,200,r.text)
        r=await self.api(pagina=3,limite=100)
        self.assertEqual((r['paginacao']['pagina'],r['paginacao']['total']),(2,200))
        self.assertEqual(len(r['notificacoes']),100)
        self.assertEqual(r['notificacoes'][-1]['id'],6)

    async def test_invalid_page_parameters_are_422_on_html_and_api(self):
        for value in ('0','-1','2147483648','abc','1.5',''):
            for path in (API,'/notificacoes/'):
                r=await self.client.get(path,params={'pagina':value})
                self.assertEqual(r.status_code,422,r.text)

    async def test_pagination_remains_read_only(self):
        async with self.sessions() as db:
            before=(await db.execute(select(self.model.id,self.model.lida).order_by(self.model.id))).all()
        statements=[]
        def capture(conn,cursor,statement,parameters,context,executemany):statements.append(statement)
        event.listen(self.engine.sync_engine,'before_cursor_execute',capture)
        try:await self.api(pagina=2)
        finally:event.remove(self.engine.sync_engine,'before_cursor_execute',capture)
        self.assertEqual(len(statements),2)
        self.assertTrue(all(s.lstrip().upper().startswith('SELECT') for s in statements))
        async with self.sessions() as db:
            after=(await db.execute(select(self.model.id,self.model.lida).order_by(self.model.id))).all()
        self.assertEqual(after,before)

    async def test_count_failure_keeps_generic_error_contract_not_false_empty_success(self):
        def fail(conn,cursor,statement,parameters,context,executemany):
            if 'count(' in statement.lower() and 'notificacoes' in statement.lower():raise RuntimeError('segredo-ficticio-interno')
        event.listen(self.engine.sync_engine,'before_cursor_execute',fail)
        try:
            api=await self.client.get(API,params={'pagina':1})
            html=await self.client.get('/notificacoes/')
        finally:event.remove(self.engine.sync_engine,'before_cursor_execute',fail)
        self.assertEqual(api.status_code,200)
        self.assertFalse(api.json()['sucesso'])
        self.assertNotIn('paginacao',api.json())
        self.assertEqual(html.status_code,500)
        self.assertNotIn('segredo-ficticio-interno',api.text+html.text)

    async def test_sessions_are_validated_before_queries_and_invalid_pagination(self):
        calls=[]
        async def forbidden():
            calls.append(True)
            raise AssertionError('Banco não autorizado')
        base.application.dependency_overrides[base.database.get_db]=forbidden
        self.addCleanup(base.application.dependency_overrides.clear)
        for session in (None,{'cliente_id':1,'cliente_autenticado':True}):
            self.client.cookies.clear()
            if session:self.client.cookies.set('session',base.session_cookie(session))
            for page in ('2','invalida'):
                self.assertEqual((await self.client.get(API,params={'pagina':page})).status_code,401)
                self.assertEqual((await self.client.get('/notificacoes/',params={'pagina':page})).status_code,303)
        self.assertEqual(calls,[])

    async def test_service_rejects_invalid_inputs_before_execute(self):
        from app.services.notificacao_service import NotificacaoService as N
        db=Mock();db.execute=AsyncMock()
        for page in (0,-1,True,'1',2147483648):
            with self.assertRaises(ValueError):await N.paginar_notificacoes(db,pagina=page)
        for limit in (0,201,True):
            with self.assertRaises(ValueError):await N.paginar_notificacoes(db,limite=limit)
        for offset in (-1,True,'1'):
            with self.assertRaises(ValueError):await N.listar_notificacoes(db,deslocamento=offset)
        db.execute.assert_not_called()

    async def test_global_unread_counter_and_actions_do_not_become_page_scoped(self):
        before=(await self.client.get(API+'/nao-lidas')).json()['count']
        await self.api(pagina=2,limite=100)
        r=await self.client.post(API+'/100/ler')
        self.assertEqual(r.status_code,200)
        after=(await self.client.get(API+'/nao-lidas')).json()['count']
        self.assertEqual(after,before-1)
        await self.client.post(API+'/ler-todas')
        self.assertEqual((await self.client.get(API+'/nao-lidas')).json()['count'],0)
        self.assertEqual((await self.api(pagina=3,limite=100))['paginacao']['total'],205)
