"""Bloqueios: autorização, CSRF e integridade em SQLite descartável."""
import base64
import json
import unittest
from unittest.mock import AsyncMock, Mock, patch
from fastapi.responses import HTMLResponse
from itsdangerous import TimestampSigner
import test_auth_access as base

setUpModule = base.setUpModule


class BlocksBackendTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await base.PaymentRollbackTests.asyncSetUp(self)
        self.staff()
        messenger = patch('app.services.whatsapp_service.enviar_mensagem_automatica', new=AsyncMock(return_value=True))
        messenger.start()
        self.addCleanup(messenger.stop)

    def staff(self, role='admin'):
        self.client.cookies.clear()
        self.client.cookies.set('session', base.session_cookie({'is_logged': True, 'user_role': role}),
                                domain='testserver.local', path='/')

    async def token(self):
        response = await self.client.get('/admin/bloqueios')
        self.assertEqual(response.status_code, 200)
        payload = TimestampSigner(base.TEST_KEY).unsign(self.client.cookies.get('session'))
        return json.loads(base64.b64decode(payload))['bloqueios_csrf_token']

    async def blocks(self):
        from sqlalchemy import select
        from app.models.bloqueio import BloqueioHorario as B
        async with self.sessions() as db:
            return [tuple(row) for row in (await db.execute(select(
                B.id, B.data, B.tipo, B.horario_inicio_manha, B.horario_fim_manha,
                B.horario_inicio_tarde, B.horario_fim_tarde, B.motivo).order_by(B.id))).all()]

    async def add(self, day='2030-01-03', kind='FECHADO', **values):
        token = await self.token()
        return await self.client.post('/admin/bloqueios/adicionar', data={
            'data': day, 'tipo': kind, 'csrf_token': token, **values})

    async def test_administrator_and_super_administrator_manage_blocks(self):
        for role in ('admin', 'super_admin'):
            self.staff(role)
            response = await self.add()
            self.assertEqual(response.status_code, 303)
            self.assertIn('msg=sucesso', response.headers['location'])
            block = (await self.blocks())[0][0]
            token = await self.token()
            response = await self.client.post(f'/admin/bloqueios/remover/{block}', data={'csrf_token': token})
            self.assertEqual(response.status_code, 303)
            self.assertIn('msg=removido', response.headers['location'])
            self.assertEqual(await self.blocks(), [])

    async def test_unauthorized_roles_are_rejected_before_block_operations(self):
        cases = [(None, 303), ({'cliente_id': 1, 'cliente_autenticado': True}, 303),
                 ({'is_logged': True, 'user_role': 'recepcao'}, 403)]
        for data, expected in cases:
            self.client.cookies.clear()
            if data:
                self.client.cookies.set('session', base.session_cookie(data))
            for method, path in [('GET', '/admin/bloqueios'), ('POST', '/admin/bloqueios/adicionar'),
                                 ('GET', '/admin/bloqueios/remover/1'), ('POST', '/admin/bloqueios/remover/1')]:
                with self.subTest(session=data, path=path, method=method):
                    response = await self.client.request(method, path,
                        data={'data': '2030-01-03', 'tipo': 'FECHADO', 'csrf_token': 'invalido'})
                    self.assertEqual(response.status_code, expected)
        self.assertEqual(await self.blocks(), [])

    async def test_all_four_block_types_remain_supported(self):
        for index, kind in enumerate(('FECHADO', 'SO_MANHA', 'SO_TARDE', 'PERSONALIZADO'), 3):
            extra = {'inicio_m': '09:00', 'fim_m': '10:00'} if kind == 'PERSONALIZADO' else {}
            response = await self.add(day=f'2030-01-0{index}', kind=kind, **extra)
            self.assertIn('msg=sucesso', response.headers['location'])
        self.assertEqual(len(await self.blocks()), 4)

    async def test_invalid_date_type_and_time_return_error_without_writing(self):
        for values in ({'day': 'invalida'}, {'kind': 'DESCONHECIDO'},
                       {'kind': 'PERSONALIZADO', 'inicio_m': '25:00', 'fim_m': '10:00'}):
            response = await self.add(**values)
            self.assertEqual(response.status_code, 303)
            self.assertIn('erro=', response.headers['location'])
            self.assertEqual(await self.blocks(), [])

    async def test_incomplete_reversed_empty_and_overlapping_custom_periods_are_rejected(self):
        for values in ({}, {'inicio_m': '09:00'}, {'fim_t': '18:00'},
                       {'inicio_m': '10:00', 'fim_m': '09:00'},
                       {'inicio_m': '09:00', 'fim_m': '09:00'},
                       {'inicio_m': '09:00', 'fim_m': '15:00', 'inicio_t': '14:00', 'fim_t': '18:00'}):
            response = await self.add(kind='PERSONALIZADO', **values)
            self.assertIn('erro=', response.headers['location'])
            self.assertEqual(await self.blocks(), [])

    async def test_duplicate_date_is_not_reported_as_success_and_next_write_works(self):
        await self.add()
        before = await self.blocks()
        response = await self.add(kind='SO_MANHA')
        self.assertEqual(response.status_code, 303)
        self.assertIn('erro=', response.headers['location'])
        self.assertEqual(await self.blocks(), before)
        response = await self.add(day='2030-01-04')
        self.assertIn('msg=sucesso', response.headers['location'])
        self.assertEqual(len(await self.blocks()), 2)

    async def test_get_removal_only_renders_confirmation_without_deleting(self):
        from app.routers import admin_bloqueios
        await self.add()
        before = await self.blocks()
        renderer = Mock(return_value=HTMLResponse('Confirmação fictícia'))
        with patch.object(admin_bloqueios.templates, 'TemplateResponse', new=renderer):
            response = await self.client.get('/admin/bloqueios/remover/1')
        self.assertEqual(response.status_code, 200)
        context = renderer.call_args.args[1]
        self.assertEqual(context['bloqueio_confirmar'].id, 1)
        self.assertTrue(context['csrf_token'])
        self.assertEqual(await self.blocks(), before)

    async def test_missing_csrf_blocks_addition_and_deletion(self):
        await self.add()
        before = await self.blocks()
        for path, data in [('/admin/bloqueios/adicionar', {'data': '2030-01-04', 'tipo': 'FECHADO'}),
                           ('/admin/bloqueios/remover/1', {})]:
            response = await self.client.post(path, data=data)
            self.assertEqual(response.status_code, 403)
        self.assertEqual(await self.blocks(), before)

    async def test_invalid_csrf_blocks_addition_and_deletion(self):
        await self.add()
        before = await self.blocks()
        for path, data in [('/admin/bloqueios/adicionar', {'data': '2030-01-04', 'tipo': 'FECHADO'}),
                           ('/admin/bloqueios/remover/1', {})]:
            response = await self.client.post(path, data={**data, 'csrf_token': 'invalido'})
            self.assertEqual(response.status_code, 403)
        self.assertEqual(await self.blocks(), before)

    async def test_csrf_token_is_bound_to_its_session(self):
        old = await self.token()
        self.staff()
        current = await self.token()
        self.assertNotEqual(current, old)
        response = await self.client.post('/admin/bloqueios/adicionar', data={
            'data': '2030-01-03', 'tipo': 'FECHADO', 'csrf_token': old})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(await self.blocks(), [])

    async def test_confirmed_post_removes_only_the_requested_block(self):
        await self.add()
        await self.add(day='2030-01-04')
        response = await self.client.post('/admin/bloqueios/remover/1', data={'csrf_token': await self.token()})
        self.assertEqual(response.status_code, 303)
        self.assertEqual([row[0] for row in await self.blocks()], [2])

    async def test_missing_block_has_no_false_removal_success(self):
        token = await self.token()
        self.assertEqual((await self.client.get('/admin/bloqueios/remover/999')).status_code, 404)
        self.assertEqual((await self.client.post('/admin/bloqueios/remover/999', data={'csrf_token': token})).status_code, 404)
        self.assertEqual(await self.blocks(), [])

    async def test_commit_failure_restores_addition_and_deletion(self):
        from sqlalchemy.ext.asyncio import AsyncSession
        await self.add()
        token = await self.token()
        original = AsyncSession.commit
        for path, data in [('/admin/bloqueios/adicionar', {'data': '2030-01-04', 'tipo': 'FECHADO'}),
                           ('/admin/bloqueios/remover/1', {})]:
            before = await self.blocks()
            failed = False
            async def fail_once(db):
                nonlocal failed
                if not failed:
                    failed = True
                    raise RuntimeError('detalhe-interno-ficticio')
                return await original(db)
            with patch.object(AsyncSession, 'commit', new=fail_once):
                response = await self.client.post(path, data={**data, 'csrf_token': token})
            self.assertEqual(response.status_code, 303)
            self.assertIn('erro=', response.headers['location'])
            self.assertNotIn('detalhe-interno-ficticio', response.headers['location'])
            self.assertEqual(await self.blocks(), before)

    async def test_adding_and_removing_blocks_preserves_existing_bookings(self):
        before = await base.PaymentConcurrencyTests.snapshot(self)
        await self.add(day='2030-01-02')
        await self.client.post('/admin/bloqueios/remover/1', data={'csrf_token': await self.token()})
        self.assertEqual(await base.PaymentConcurrencyTests.snapshot(self), before)

    async def test_closed_day_affects_public_creation_but_preserves_admin_exception(self):
        await self.add()
        response = await self.client.post('/api/agendamentos/', json={
            'cliente_id': 1, 'barbeiro_id': 1, 'data': '2030-01-03', 'hora': '09:30', 'servico_ids': [1]})
        self.assertEqual(response.status_code, 409)
        response = await self.client.post('/marcar-horario', data={
            'cliente': '1', 'barbeiro': '1', 'data': '2030-01-03', 'hora': '22:00', 'servico': '1'})
        self.assertEqual(response.status_code, 303)
        self.assertNotIn('erro=', response.headers['location'])

    async def test_list_context_keeps_fields_and_provides_csrf_without_confirmation(self):
        from app.routers import admin_bloqueios
        renderer = Mock(return_value=HTMLResponse('Lista fictícia'))
        with patch.object(admin_bloqueios.templates, 'TemplateResponse', new=renderer):
            response = await self.client.get('/admin/bloqueios')
        self.assertEqual(response.status_code, 200)
        context = renderer.call_args.args[1]
        self.assertEqual(context['bloqueios'], [])
        self.assertIsNone(context['bloqueio_confirmar'])
        self.assertTrue(context['csrf_token'])

    async def test_custom_afternoon_only_is_allowed(self):
        response = await self.add(kind='PERSONALIZADO', inicio_t='13:00', fim_t='14:00')
        self.assertIn('msg=sucesso', response.headers['location'])
        row = (await self.blocks())[0]
        self.assertIsNone(row[3])
        self.assertIsNone(row[4])
        self.assertEqual(row[5].strftime('%H:%M'), '13:00')

    async def test_non_ascii_csrf_is_rejected_without_internal_error(self):
        await self.add()
        before = await self.blocks()
        response = await self.client.post('/admin/bloqueios/remover/1', data={'csrf_token': 'á' * 43})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(await self.blocks(), before)

    async def test_database_read_failure_returns_safe_error(self):
        from sqlalchemy import event
        def fail(conn, cursor, statement, parameters, context, executemany):
            if 'bloqueios_horarios' in statement.lower():
                raise RuntimeError('detalhe-interno-ficticio')
        event.listen(self.engine.sync_engine, 'before_cursor_execute', fail)
        try:
            for path in ('/admin/bloqueios', '/admin/bloqueios/remover/1'):
                response = await self.client.get(path)
                self.assertEqual(response.status_code, 500)
                self.assertNotIn('detalhe-interno-ficticio', response.text)
        finally:
            event.remove(self.engine.sync_engine, 'before_cursor_execute', fail)
