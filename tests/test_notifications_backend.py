"""Contratos e integridade de notificações em banco descartável, sem WhatsApp."""
from datetime import datetime, timedelta, timezone
import unittest
from unittest.mock import Mock, patch
from fastapi.responses import HTMLResponse
import test_auth_access as base

setUpModule = base.setUpModule


class NotificationsBackendTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await base.PaymentRollbackTests.asyncSetUp(self)
        from app.models.notificacao import Notificacao
        now = datetime.now(timezone.utc)
        async with self.sessions() as db:
            db.add_all([
                Notificacao(id=1, tipo='agendamento', titulo='Aviso fictício recente',
                            mensagem='Mensagem fictícia', link='/agendamentos', lida=False,
                            criada_em=now - timedelta(hours=1)),
                Notificacao(id=2, tipo='aniversario', titulo='Aviso fictício antigo',
                            lida=False, criada_em=now - timedelta(days=45)),
                Notificacao(id=3, tipo='agendamento', titulo='Aviso fictício lido',
                            lida=True, criada_em=now),
            ])
            await db.commit()

    def staff(self, role='admin'):
        self.client.cookies.clear()
        self.client.cookies.set('session', base.session_cookie({
            'is_logged': True, 'user_role': role, 'user_name': 'Equipe fictícia'}))

    async def state(self):
        from sqlalchemy import select
        from app.models.notificacao import Notificacao
        async with self.sessions() as db:
            return [tuple(row) for row in (await db.execute(select(
                Notificacao.id, Notificacao.lida, Notificacao.lida_em, Notificacao.criada_em
            ).order_by(Notificacao.id))).all()]

    async def test_missing_id_is_not_reported_as_success(self):
        before = await self.state()
        for method, path in (('POST', '/notificacoes/api/notificacoes/999/ler'),
                             ('DELETE', '/notificacoes/api/notificacoes/999')):
            with self.subTest(method=method):
                response = await self.client.request(method, path)
                self.assertEqual(response.status_code, 400, response.text)
        self.assertEqual(await self.state(), before)

    async def test_all_three_staff_roles_can_read_mark_delete_and_clean(self):
        from app.models.notificacao import Notificacao
        for index, role in enumerate(('admin', 'super_admin', 'recepcao'), 10):
            with self.subTest(role=role):
                async with self.sessions() as db:
                    db.add(Notificacao(id=index, tipo='sistema', titulo='Aviso fictício', lida=False))
                    await db.commit()
                self.staff(role)
                self.assertTrue((await self.client.get('/notificacoes/api/notificacoes')).json()['sucesso'])
                self.assertTrue((await self.client.post(f'/notificacoes/api/notificacoes/{index}/ler')).json()['sucesso'])
                self.assertTrue((await self.client.delete(f'/notificacoes/api/notificacoes/{index}')).json()['sucesso'])
                self.assertTrue((await self.client.post('/notificacoes/api/notificacoes/limpar-antigas')).json()['sucesso'])

    async def test_visitors_and_customer_sessions_cannot_use_staff_notification_actions(self):
        before = await self.state()
        paths = [('GET', '/notificacoes/api/notificacoes'),
                 ('GET', '/notificacoes/api/notificacoes/nao-lidas'),
                 ('POST', '/notificacoes/api/notificacoes/1/ler'),
                 ('POST', '/notificacoes/api/notificacoes/ler-todas'),
                 ('DELETE', '/notificacoes/api/notificacoes/1'),
                 ('POST', '/notificacoes/api/notificacoes/limpar-antigas')]
        for data in (None, {'cliente_id': 1, 'cliente_autenticado': True}):
            self.client.cookies.clear()
            if data:
                self.client.cookies.set('session', base.session_cookie(data))
            for method, path in paths:
                with self.subTest(session=data, path=path):
                    self.assertEqual((await self.client.request(method, path)).status_code, 401)
            response = await self.client.get('/notificacoes/')
            self.assertEqual(response.status_code, 303)
        self.assertEqual(await self.state(), before)

    async def test_list_keeps_twelve_fields_and_filters(self):
        response = await self.client.get('/notificacoes/api/notificacoes')
        self.assertEqual(response.status_code, 200)
        items = response.json()['notificacoes']
        self.assertEqual(len(items), 3)
        expected = {'id', 'tipo', 'titulo', 'mensagem', 'icone', 'cor', 'link',
                    'agendamento_id', 'data_agendamento', 'lida', 'criada_em', 'lida_em'}
        self.assertEqual(set(items[0]), expected)
        response = await self.client.get('/notificacoes/api/notificacoes', params={
            'apenas_nao_lidas': 'true', 'tipo': 'agendamento', 'limite': 1})
        self.assertEqual([item['id'] for item in response.json()['notificacoes']], [1])

    async def test_read_and_counter_are_shared_and_idempotent(self):
        count_url = '/notificacoes/api/notificacoes/nao-lidas'
        self.assertEqual((await self.client.get(count_url)).json()['count'], 2)
        for _ in range(2):
            self.assertTrue((await self.client.post('/notificacoes/api/notificacoes/1/ler')).json()['sucesso'])
        self.staff('recepcao')
        self.assertEqual((await self.client.get(count_url)).json()['count'], 1)

    async def test_mark_all_remains_successful_when_nothing_is_unread(self):
        for _ in range(2):
            response = await self.client.post('/notificacoes/api/notificacoes/ler-todas')
            self.assertEqual(response.status_code, 200)
            self.assertIs(response.json()['sucesso'], True)
        self.assertEqual((await self.client.get('/notificacoes/api/notificacoes/nao-lidas')).json()['count'], 0)

    async def test_cleanup_only_removes_records_older_than_cutoff(self):
        response = await self.client.post('/notificacoes/api/notificacoes/limpar-antigas', params={'dias': 30})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['quantidade'], 1)
        self.assertEqual([row[0] for row in await self.state()], [1, 3])
        self.assertEqual((await self.client.post('/notificacoes/api/notificacoes/limpar-antigas')).json()['quantidade'], 0)

    async def test_invalid_retention_days_cannot_delete_anything(self):
        before = await self.state()
        for days in (-1, 0, 3651):
            response = await self.client.post('/notificacoes/api/notificacoes/limpar-antigas', params={'dias': days})
            self.assertEqual(response.status_code, 422)
        self.assertEqual(await self.state(), before)

    async def test_invalid_list_limits_are_rejected(self):
        for limit in (-1, 0, 201):
            response = await self.client.get('/notificacoes/api/notificacoes', params={'limite': limit})
            self.assertEqual(response.status_code, 422)

    async def test_direct_service_calls_also_reject_invalid_limits(self):
        from app.services.notificacao_service import NotificacaoService
        before = await self.state()
        async with self.sessions() as db:
            for limit in (0, 201, True):
                with self.assertRaises(ValueError):
                    await NotificacaoService.listar_notificacoes(db, limite=limit)
            for days in (-1, 0, 3651, True):
                with self.assertRaises(ValueError):
                    await NotificacaoService.limpar_notificacoes_antigas(db, dias=days)
        self.assertEqual(await self.state(), before)

    async def test_database_read_failures_do_not_look_like_empty_success(self):
        from sqlalchemy import event
        def fail(conn, cursor, statement, parameters, context, executemany):
            if 'notificacoes' in statement.lower():
                raise RuntimeError('detalhe-interno-ficticio')
        event.listen(self.engine.sync_engine, 'before_cursor_execute', fail)
        try:
            listed = await self.client.get('/notificacoes/api/notificacoes')
            counted = await self.client.get('/notificacoes/api/notificacoes/nao-lidas')
        finally:
            event.remove(self.engine.sync_engine, 'before_cursor_execute', fail)
        self.assertFalse(listed.json()['sucesso'])
        self.assertFalse(counted.json()['sucesso'])
        self.assertEqual(counted.json()['count'], 0)
        self.assertNotIn('detalhe-interno-ficticio', listed.text + counted.text)

    async def test_commit_failure_rolls_back_changes_and_returns_safe_error(self):
        from sqlalchemy.ext.asyncio import AsyncSession
        operations = [('POST', '/notificacoes/api/notificacoes/1/ler'),
                      ('POST', '/notificacoes/api/notificacoes/ler-todas'),
                      ('DELETE', '/notificacoes/api/notificacoes/1'),
                      ('POST', '/notificacoes/api/notificacoes/limpar-antigas')]
        for method, path in operations:
            with self.subTest(path=path):
                before = await self.state()
                async def fail_commit(db):
                    raise RuntimeError('detalhe-interno-ficticio')
                with patch.object(AsyncSession, 'commit', new=fail_commit):
                    response = await self.client.request(method, path)
                self.assertEqual(response.status_code, 500, response.text)
                self.assertNotIn('detalhe-interno-ficticio', response.text)
                self.assertEqual(await self.state(), before)

    async def test_page_uses_actual_login_keys_and_declared_frontend_context(self):
        from app.routers import notificacoes
        for role in ('admin', 'super_admin', 'recepcao'):
            self.staff(role)
            renderer = Mock(return_value=HTMLResponse('Página fictícia do contrato'))
            with patch.object(notificacoes.templates, 'TemplateResponse', new=renderer):
                response = await self.client.get('/notificacoes/')
            self.assertEqual(response.status_code, 200)
            args = renderer.call_args.args
            self.assertEqual(args[0], 'notificacoes.html')
            self.assertEqual(args[1]['user'], {'name': 'Equipe fictícia', 'role': role})
            self.assertEqual(len(args[1]['notificacoes']), 3)

    async def test_page_database_failure_has_safe_error_instead_of_fake_empty_page(self):
        from sqlalchemy import event
        def fail(conn, cursor, statement, parameters, context, executemany):
            if 'notificacoes' in statement.lower():
                raise RuntimeError('detalhe-interno-ficticio')
        event.listen(self.engine.sync_engine, 'before_cursor_execute', fail)
        try:
            response = await self.client.get('/notificacoes/')
        finally:
            event.remove(self.engine.sync_engine, 'before_cursor_execute', fail)
        self.assertEqual(response.status_code, 500)
        self.assertNotIn('detalhe-interno-ficticio', response.text)
