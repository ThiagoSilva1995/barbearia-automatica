"""Permissões aprovadas nos quatro módulos, com ASGI e banco descartável."""
from exclusoes_test_support import excluir_com_csrf
from decimal import Decimal
from urllib.parse import urlsplit
import unittest
from unittest.mock import patch
import test_auth_access as base

setUpModule = base.setUpModule
ROUTES = (
    ('GET', '/servicos'), ('POST', '/servicos'), ('GET', '/excluir-servico/1'),
    ('GET', '/produtos'), ('POST', '/produtos'), ('GET', '/excluir-produto/1'),
    ('GET', '/cadastrar-barbeiro'), ('POST', '/cadastrar-barbeiro/salvar'),
    ('GET', '/remover-barbeiro/1'), ('GET', '/estatisticas'),
)


class ManagementAccessTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await base.PaymentRollbackTests.asyncSetUp(self)

    def role(self, role):
        self.client.cookies.clear()
        self.client.cookies.set('session', base.session_cookie({'is_logged': True, 'user_role': role}))

    async def test_admin_and_super_admin_can_render_all_four_pages(self):
        for role in ('admin', 'super_admin'):
            self.role(role)
            for path in ('/servicos', '/produtos', '/cadastrar-barbeiro', '/estatisticas'):
                with self.subTest(role=role, path=path):
                    response = await self.client.get(path)
                    self.assertEqual(response.status_code, 200, response.text)

    async def test_services_create_edit_and_delete_work_for_both_roles(self):
        from sqlalchemy import select
        from app.models import Servico
        for i, role in enumerate(('admin', 'super_admin')):
            self.role(role)
            name = f'Serviço Fictício {i}'
            response = await self.client.post('/servicos', data={'nome': name, 'preco': '25,50', 'duracao_minutos': '35'})
            self.assertEqual(response.status_code, 303)
            self.assertNotIn('erro=', response.headers['location'])
            async with self.sessions() as db:
                record = await db.scalar(select(Servico).where(Servico.nome == name))
                self.assertIsNotNone(record)
                identifier = record.id
                self.assertEqual((record.preco, record.duracao_minutos), (Decimal('25.50'), 35))
            response = await self.client.get('/servicos', params={'editar': identifier})
            self.assertEqual(response.status_code, 200, response.text)
            response = await self.client.post('/servicos', data={'servico_id': str(identifier),
                'nome': name, 'preco': '30', 'duracao_minutos': '45'})
            self.assertEqual(response.status_code, 303)
            async with self.sessions() as db:
                record = await db.get(Servico, identifier)
                self.assertEqual((record.preco, record.duracao_minutos), (Decimal('30'), 45))
            response = await excluir_com_csrf(self.client,f'/excluir-servico/{identifier}')
            self.assertEqual(response.status_code, 303)
            self.assertEqual(response.headers['location'], '/servicos?msg=excluido')
            async with self.sessions() as db:
                self.assertIsNone(await db.get(Servico, identifier))
                self.assertEqual((await db.get(Servico, 1)).preco, Decimal('20'))

    async def test_products_create_and_delete_work_for_both_roles(self):
        from sqlalchemy import select
        from app.models import Produto
        for i, role in enumerate(('admin', 'super_admin')):
            self.role(role)
            name = f'Produto Fictício Novo {i}'
            response = await self.client.post('/produtos', data={'nome': name, 'preco': '18,75', 'estoque': '7'})
            self.assertEqual(response.status_code, 303)
            self.assertEqual(response.headers['location'], '/produtos?msg=sucesso')
            async with self.sessions() as db:
                record = await db.scalar(select(Produto).where(Produto.nome == name))
                self.assertIsNotNone(record)
                identifier = record.id
                self.assertEqual((record.preco, record.estoque), (Decimal('18.75'), 7))
            response = await excluir_com_csrf(self.client,f'/excluir-produto/{identifier}')
            self.assertEqual(response.status_code, 303)
            self.assertEqual(response.headers['location'], '/produtos?msg=excluido')
            async with self.sessions() as db:
                self.assertIsNone(await db.get(Produto, identifier))
                self.assertEqual((await db.get(Produto, 1)).estoque, 5)

    async def test_barbers_create_edit_and_delete_work_for_both_roles(self):
        from sqlalchemy import select
        from app.models import Barbeiro
        for i, role in enumerate(('admin', 'super_admin')):
            self.role(role)
            name, phone = f'Profissional Fictício Novo {i}', f'550000000001{i}'
            response = await self.client.post('/cadastrar-barbeiro/salvar', data={'nome': name, 'telefone': phone})
            self.assertEqual(response.status_code, 303)
            self.assertNotIn('erro=', response.headers['location'])
            async with self.sessions() as db:
                record = await db.scalar(select(Barbeiro).where(Barbeiro.telefone == phone))
                self.assertIsNotNone(record)
                identifier = record.id
            response = await self.client.post('/cadastrar-barbeiro/salvar', data={
                'id_barbeiro': str(identifier), 'nome': f'Nome Editado {i}', 'telefone': phone})
            self.assertEqual(response.status_code, 303)
            async with self.sessions() as db:
                self.assertEqual((await db.get(Barbeiro, identifier)).nome, f'Nome Editado {i}')
            response = await excluir_com_csrf(self.client,f'/remover-barbeiro/{identifier}')
            self.assertEqual(response.status_code, 303)
            self.assertEqual(response.headers['location'], '/cadastrar-barbeiro?msg=Barbeiro+removido')
            async with self.sessions() as db:
                self.assertIsNone(await db.get(Barbeiro, identifier))
                self.assertIsNotNone(await db.get(Barbeiro, 1))

    async def test_reception_is_denied_all_ten_endpoints_before_sql_or_form(self):
        from sqlalchemy import event
        from starlette.requests import Request
        self.role('recepcao')
        statements = []
        def capture(conn, cursor, statement, parameters, context, executemany):
            statements.append(statement)
        event.listen(self.engine.sync_engine, 'before_cursor_execute', capture)
        try:
            with patch.object(Request, 'form', side_effect=AssertionError('Formulário não autorizado')):
                for method, path in ROUTES:
                    with self.subTest(method=method, path=path):
                        response = await self.client.request(method, path, data={'nome': 'Não persistir'})
                        self.assertEqual(response.status_code, 303)
                        self.assertEqual(urlsplit(response.headers['location']).path, '/login')
            self.assertEqual(statements, [])
        finally:
            event.remove(self.engine.sync_engine, 'before_cursor_execute', capture)

    async def test_invalid_sessions_are_denied_before_database_dependency(self):
        calls = []
        async def forbidden():
            calls.append(True)
            raise AssertionError('Banco não autorizado')
        base.application.dependency_overrides[base.database.get_db] = forbidden
        self.addCleanup(base.application.dependency_overrides.clear)
        for session in (None, {'cliente_id': 1, 'cliente_autenticado': True},
                        {'user_role': 'super_admin'}, {'is_logged': False, 'user_role': 'admin'},
                        {'is_logged': 'true', 'user_role': 'super_admin'}, {'is_logged': True, 'user_role': 'outro'}):
            self.client.cookies.clear()
            if session is not None:
                self.client.cookies.set('session', base.session_cookie(session))
            for method, path in ROUTES:
                response = await self.client.request(method, path)
                self.assertEqual(response.status_code, 303)
                self.assertEqual(response.headers['location'], '/login')
        self.assertEqual(calls, [])

    async def test_central_check_requires_valid_session_and_only_approved_roles(self):
        from starlette.requests import Request
        from app.core.auth import has_management_access
        for role in ('admin', 'super_admin', 'recepcao', 'cliente', 'outro', None):
            for logged in (True, False, 'true', 1, None):
                request = Request({'type': 'http', 'session': {'is_logged': logged, 'user_role': role}})
                self.assertEqual(has_management_access(request), logged is True and role in ('admin', 'super_admin'))

    async def test_super_admin_does_not_gain_configuration_or_password_permissions(self):
        from sqlalchemy import event
        statements = []
        def capture(conn, cursor, statement, parameters, context, executemany):
            statements.append(statement)
        event.listen(self.engine.sync_engine, 'before_cursor_execute', capture)
        try:
            for role in ('super_admin', 'recepcao'):
                self.role(role)
                for method, path in (('GET', '/admin/configuracoes'), ('POST', '/admin/configuracoes/salvar'),
                        ('GET', '/admin/perfil'), ('POST', '/admin/perfil/salvar'),
                        ('POST', '/admin/perfil/trocar_senha'), ('GET', '/admin/gestao-completa')):
                    response = await self.client.request(method, path)
                    self.assertEqual(response.status_code, 303)
                    self.assertEqual(urlsplit(response.headers['location']).path, '/login')
            self.assertEqual(statements, [])
        finally:
            event.remove(self.engine.sync_engine, 'before_cursor_execute', capture)

    async def test_reports_preserve_filters_and_totals_for_both_roles(self):
        from app.models import Agendamento
        from app.routers import relatorios
        async with self.sessions() as db:
            (await db.get(Agendamento, 1)).pago = True
            await db.commit()
        before = await base.PaymentRollbackTests.snapshot(self)
        for role in ('admin', 'super_admin'):
            self.role(role)
            with patch.object(relatorios.templates, 'TemplateResponse', wraps=relatorios.templates.TemplateResponse) as render:
                response = await self.client.get('/estatisticas', params={'inicio': '2030-01-01', 'fim': '2030-01-31'})
                self.assertEqual(response.status_code, 200, response.text)
                context = render.call_args.args[1]
                self.assertEqual((context['periodo_atual'], context['data_ini_display'], context['data_fim_display']),
                                 ('personalizado', '01/01/2030', '31/01/2030'))
                self.assertEqual((context['cortes_periodo'], context['prods_periodo'], context['total_periodo'], context['qtd_atendimentos']),
                                 (20.0, 15.0, 35.0, 1))
                for period in ('hoje', 'semana', 'mes', 'ano'):
                    response = await self.client.get('/estatisticas', params={'tipo': period})
                    self.assertEqual(response.status_code, 200, response.text)
                    self.assertEqual(render.call_args.args[1]['periodo_atual'], period)
        self.assertEqual(await base.PaymentRollbackTests.snapshot(self), before)

    async def test_super_admin_page_queries_are_read_only_and_do_not_send_messages(self):
        from sqlalchemy import event
        from unittest.mock import AsyncMock
        self.role('super_admin')
        statements = []
        def capture(conn, cursor, statement, parameters, context, executemany):
            statements.append(statement.strip().split()[0].upper())
        before = await base.PaymentRollbackTests.snapshot(self)
        event.listen(self.engine.sync_engine, 'before_cursor_execute', capture)
        try:
            with patch('app.services.whatsapp_service.enviar_mensagem_automatica', new=AsyncMock()) as send:
                for path in ('/servicos', '/produtos', '/cadastrar-barbeiro', '/estatisticas'):
                    self.assertEqual((await self.client.get(path)).status_code, 200)
                send.assert_not_awaited()
            self.assertTrue(statements)
            self.assertEqual(set(statements), {'SELECT'})
        finally:
            event.remove(self.engine.sync_engine, 'before_cursor_execute', capture)
        self.assertEqual(await base.PaymentRollbackTests.snapshot(self), before)
