"""Lista/retorno de clientes: templates reais, ASGI e banco fictício isolado."""
from datetime import date, time, timedelta
from urllib.parse import parse_qs, urlsplit
import unittest
from unittest.mock import AsyncMock, patch
import test_auth_access as base

setUpModule = base.setUpModule
TODAY = date(2030, 1, 2)


class FixedDate(date):
    @classmethod
    def today(cls):
        return TODAY


class CustomerListTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await base.PaymentRollbackTests.asyncSetUp(self)
        from app.routers import cadastros
        from app.services import admin_service
        self.router, self.service = cadastros, admin_service
        clock = patch.object(admin_service, 'date', FixedDate)
        clock.start()
        self.addCleanup(clock.stop)

    async def page(self, **params):
        with patch.object(self.router.templates, 'TemplateResponse',
                          wraps=self.router.templates.TemplateResponse) as render:
            response = await self.client.get('/lista-clientes', params=params)
            context = render.call_args.args[1] if render.called else None
        return response, context

    async def clients(self, count=30):
        from app.models import Cliente
        async with self.sessions() as db:
            db.add_all([Cliente(id=100+i, nome=f'Pessoa {i:02}', telefone=f'55000000{i:05}',
                                data_nascimento=date(2000, 1, 1)) for i in range(count)])
            await db.commit()

    async def edit(self, **extras):
        return await self.client.post('/editar-cliente/1', data={
            'nome': 'Nome Atualizado', 'telefone': '00000000001',
            'data_nascimento': '2000-01-01', **extras})

    async def test_default_page_preserves_context_and_existing_item_fields(self):
        response, context = await self.page(msg='aviso', erro='erro fictício')
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(context['msg'], 'aviso')
        self.assertEqual(context['erro'], 'erro fictício')
        self.assertEqual((context['q'], context['pagina'], context['por_pagina']), ('', 1, 25))
        self.assertEqual((context['total_clientes'], context['total_paginas'], context['inicio'], context['fim']), (1, 1, 1, 1))
        self.assertEqual(
            set(context['clientes'][0]),
            {'cliente', 'visitas_ultima_semana', 'visitas_total', 'ultima_visita', 'proximo_agendamento'},
        )
        self.assertEqual(context['clientes'][0]['visitas_total'], 1)
        self.assertIn('Cliente fictício', response.text)

    async def test_filter_precedes_pagination_and_pages_have_no_duplicates(self):
        await self.clients()
        _, first = await self.page(q='Pessoa', pagina=1)
        _, second = await self.page(q='Pessoa', pagina=2)
        ids1 = [item['cliente'].id for item in first['clientes']]
        ids2 = [item['cliente'].id for item in second['clientes']]
        self.assertEqual(ids1, list(range(100, 125)))
        self.assertEqual(ids2, list(range(125, 130)))
        self.assertEqual((first['total_clientes'], first['total_paginas'], first['inicio'], first['fim']), (30, 2, 1, 25))
        self.assertEqual((second['inicio'], second['fim']), (26, 30))
        self.assertFalse(first['tem_anterior'])
        self.assertTrue(first['tem_proxima'])
        self.assertTrue(second['tem_anterior'])
        self.assertFalse(second['tem_proxima'])

    async def test_equal_names_are_ordered_by_id(self):
        from app.models import Cliente
        await self.clients(3)
        async with self.sessions() as db:
            for identifier in (102, 100, 101):
                (await db.get(Cliente, identifier)).nome = 'Mesmo Nome'
            await db.commit()
        _, context = await self.page(q='Mesmo Nome')
        self.assertEqual([c['cliente'].id for c in context['clientes']], [100, 101, 102])

    async def test_name_search_is_case_insensitive_partial_and_trims_edges(self):
        _, context = await self.page(q='  FICT  ')
        self.assertEqual(context['q'], 'FICT')
        self.assertEqual(context['total_clientes'], 1)
        self.assertEqual(context['clientes'][0]['cliente'].id, 1)

    async def test_phone_search_accepts_national_international_and_formatted_input(self):
        for q in ('00000000000', '5500000000000', '+55 (00) 00000-0000', '00000-0000'):
            with self.subTest(q=q):
                response, context = await self.page(q=q)
                self.assertEqual(response.status_code, 200, response.text)
                self.assertEqual(context['total_clientes'], 1)

    async def test_phone_search_also_normalizes_legacy_stored_punctuation(self):
        from app.models import Cliente
        async with self.sessions() as db:
            db.add(Cliente(id=2, nome='Telefone antigo fictício', telefone='(00) 0000-0002',
                           data_nascimento=date(2000, 1, 1)))
            await db.commit()
        _, context = await self.page(q='0000000002')
        self.assertEqual([c['cliente'].id for c in context['clientes']], [2])

    async def test_search_wildcards_are_literal_and_injection_text_does_not_match_all(self):
        from app.models import Cliente
        async with self.sessions() as db:
            db.add_all([Cliente(id=2, nome='Nome_100%', telefone='5500000000002', data_nascimento=date(2000, 1, 1)),
                        Cliente(id=3, nome='Nome comum', telefone='5500000000003', data_nascimento=date(2000, 1, 1))])
            await db.commit()
        for q in ('%', '_'):
            _, context = await self.page(q=q)
            self.assertEqual([c['cliente'].id for c in context['clientes']], [2])
        _, context = await self.page(q="%' OR 1=1 --")
        self.assertEqual(context['total_clientes'], 0)

    async def test_out_of_range_pages_clamp_and_empty_results_use_zero_interval(self):
        await self.clients()
        _, context = await self.page(q='Pessoa', pagina=10**30)
        self.assertEqual((context['pagina'], context['inicio'], context['fim']), (2, 26, 30))
        _, context = await self.page(q='sem correspondência', pagina=900)
        self.assertEqual((context['pagina'], context['total_paginas'], context['inicio'], context['fim']), (1, 1, 0, 0))
        self.assertEqual(context['clientes'], [])

    async def test_total_and_weekly_counts_include_boundaries_and_ignore_future(self):
        from app.models import Agendamento, Servico
        async with self.sessions() as db:
            services = [await db.get(Servico, i) for i in (1, 2)]
            for i, delta in enumerate((-365, -8, -7, -1, 0, 1)):
                db.add(Agendamento(cliente_id=1, barbeiro_id=1, data=TODAY+timedelta(days=delta),
                    hora=time(12, i), duracao_minutos=20, pago=bool(i % 2), is_confirmed=bool((i+1) % 2),
                    servicos=services))
            await db.commit()
        _, context = await self.page()
        item = context['clientes'][0]
        self.assertEqual((item['visitas_total'], item['visitas_ultima_semana']), (6, 4))
        async with self.sessions() as db:
            self.assertEqual(await self.service.contar_visitas_ultima_semana(db, 1), 4)

    async def test_customer_without_appointments_has_zero_counts(self):
        await self.clients(1)
        _, context = await self.page(q='Pessoa')
        self.assertEqual((context['clientes'][0]['visitas_total'], context['clientes'][0]['visitas_ultima_semana']), (0, 0))

    async def test_pagination_has_three_selects_independent_of_page_size_and_no_messages(self):
        from sqlalchemy import event
        await self.clients()
        statements = []
        def capture(conn, cursor, statement, parameters, context, executemany):
            statements.append(statement.strip().split()[0].upper())
        before = await base.PaymentRollbackTests.snapshot(self)
        event.listen(self.engine.sync_engine, 'before_cursor_execute', capture)
        try:
            with patch('app.services.whatsapp_service.enviar_mensagem_automatica', new=AsyncMock()) as send:
                for pagina in (1, 2):
                    statements.clear()
                    response, _ = await self.page(q='Pessoa', pagina=pagina)
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(statements, ['SELECT']*3)
                send.assert_not_awaited()
        finally:
            event.remove(self.engine.sync_engine, 'before_cursor_execute', capture)
        self.assertEqual(await base.PaymentRollbackTests.snapshot(self), before)

    async def test_legacy_service_remains_unpaginated_and_keeps_its_contract(self):
        await self.clients()
        async with self.sessions() as db:
            items = await self.service.get_clientes_com_visitas(db)
        self.assertEqual(len(items), 31)
        self.assertEqual(set(items[0]), {'cliente', 'visitas_ultima_semana'})

    async def test_invalid_search_and_pages_are_rejected(self):
        for params in ({'q': 'a'*201}, {'pagina': 0}, {'pagina': -1}, {'pagina': 'abc'}):
            self.assertEqual((await self.client.get('/lista-clientes', params=params)).status_code, 422)

    async def test_all_existing_staff_roles_can_list(self):
        for role in ('admin', 'recepcao', 'super_admin'):
            self.client.cookies.set('session', base.session_cookie({'is_logged': True, 'user_role': role}))
            self.assertEqual((await self.client.get('/lista-clientes')).status_code, 200)

    async def test_unauthenticated_list_and_edit_never_access_database(self):
        calls = []
        async def forbidden():
            calls.append(True)
            raise AssertionError('Banco não autorizado')
        base.application.dependency_overrides[base.database.get_db] = forbidden
        self.addCleanup(base.application.dependency_overrides.clear)
        for session in (None, {'cliente_id': 1, 'cliente_autenticado': True}, {'is_logged': True, 'user_role': 'invalido'}):
            self.client.cookies.clear()
            if session:
                self.client.cookies.set('session', base.session_cookie(session))
            for path, method in (('/lista-clientes', 'GET'), ('/editar-cliente/1', 'GET'), ('/editar-cliente/1', 'POST')):
                response = await self.client.request(method, path)
                self.assertEqual(response.status_code, 303)
                self.assertEqual(response.headers['location'], '/login')
        self.assertEqual(calls, [])

    async def test_edit_context_exposes_only_internal_return_and_preserves_default(self):
        for params, expected in (({}, '/cadastrar-cliente'),
                ({'origem': 'lista', 'q': ' A&B ', 'pagina': 2}, '/lista-clientes?q=A%26B&pagina=2')):
            with patch.object(self.router.templates, 'TemplateResponse', wraps=self.router.templates.TemplateResponse) as render:
                response = await self.client.get('/editar-cliente/1', params=params)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(render.call_args.args[1]['url_retorno'], expected)
        response = await self.edit()
        self.assertEqual(response.headers['location'], '/cadastrar-cliente?msg=Cliente+atualizado+com+sucesso')

    async def test_success_returns_to_same_search_and_page_without_external_redirect(self):
        q = '//externo.invalid/caminho?x=1&y=2'
        response = await self.edit(origem='lista', q=q, pagina='2', redirect='https://externo.invalid')
        self.assertEqual(response.status_code, 303)
        url = urlsplit(response.headers['location'])
        self.assertEqual((url.scheme, url.netloc, url.path, url.fragment), ('', '', '/lista-clientes', ''))
        args = parse_qs(url.query)
        self.assertEqual((args['q'], args['pagina']), ([q], ['2']))
        from app.models import Cliente
        async with self.sessions() as db:
            self.assertEqual((await db.get(Cliente, 1)).nome, 'Nome Atualizado')

    async def test_error_keeps_return_context_and_rolls_back_pending_changes(self):
        from app.models import Cliente
        async def fail(db, identifier, *args):
            (await db.get(Cliente, identifier)).nome = 'Não deve persistir'
            await db.flush()
            raise RuntimeError('conteúdo interno fictício que não deve aparecer')
        with patch.object(self.service, 'atualizar_cliente', side_effect=fail):
            response = await self.edit(origem='lista', q='Pessoa & Nome', pagina='2')
        self.assertEqual(response.status_code, 303)
        url = urlsplit(response.headers['location'])
        self.assertEqual(url.path, '/editar-cliente/1')
        args = parse_qs(url.query)
        self.assertEqual((args['origem'], args['q'], args['pagina']), (['lista'], ['Pessoa & Nome'], ['2']))
        self.assertNotIn('interno', args['erro'][0])
        async with self.sessions() as db:
            self.assertEqual((await db.get(Cliente, 1)).nome, 'Cliente fictício')
        self.assertEqual((await self.client.get(response.headers['location'])).status_code, 200)

    async def test_missing_customer_returns_to_filtered_list(self):
        response = await self.client.get('/editar-cliente/999', params={'origem': 'lista', 'q': 'Pessoa', 'pagina': 2})
        self.assertEqual(response.status_code, 303)
        args = parse_qs(urlsplit(response.headers['location']).query)
        self.assertEqual((args['q'], args['pagina']), (['Pessoa'], ['2']))
        self.assertIn('erro', args)

    async def test_invalid_return_fields_are_rejected_before_update(self):
        from app.models import Cliente
        for extras in ({'origem': 'https://externo.invalid'}, {'origem': 'lista', 'pagina': '0'},
                       {'origem': 'lista', 'q': 'a'*201}):
            self.assertEqual((await self.edit(**extras)).status_code, 422)
        async with self.sessions() as db:
            self.assertEqual((await db.get(Cliente, 1)).nome, 'Cliente fictício')
