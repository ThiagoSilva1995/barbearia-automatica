"""Templates reais e APIs em ASGI, banco fictício e lifespan desativado."""
from datetime import date, datetime, timezone
from html.parser import HTMLParser
import unittest
import test_auth_access as base

setUpModule = base.setUpModule


class PageForms(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.forms = []
        self.inputs = []
        self.links = []
        self.current = None
        self.feed(html)

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if tag == 'form':
            self.current = {**attrs, 'inputs': []}
            self.forms.append(self.current)
        if tag == 'input':
            self.inputs.append(attrs)
            if self.current is not None:
                self.current['inputs'].append(attrs)
        if tag == 'a':
            self.links.append(attrs)

    def handle_endtag(self, tag):
        if tag == 'form':
            self.current = None

    def form(self, action):
        return next(form for form in self.forms if form.get('action') == action)

    @staticmethod
    def values(form):
        return {item['name']: item.get('value', '') for item in form['inputs'] if item.get('name')}


class FrontendIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await base.PaymentRollbackTests.asyncSetUp(self)

    def staff(self, role='admin'):
        self.client.cookies.clear()
        self.client.cookies.set('session', base.session_cookie({
            'is_logged': True, 'user_role': role, 'user_name': 'Equipe fictícia'}),
            domain='testserver.local', path='/')

    async def test_access_form_sends_birth_date_and_logs_in(self):
        self.client.cookies.clear()
        response = await self.client.get('/cliente', params={'redirect': '/fila-espera/confirmar/1'})
        self.assertEqual(response.status_code, 200)
        form = PageForms(response.text).form('/cliente/acessar')
        self.assertEqual(form['method'].upper(), 'POST')
        birth = next(item for item in form['inputs'] if item.get('name') == 'data_nascimento')
        self.assertEqual(birth['type'], 'text')
        self.assertEqual(birth['id'], 'cliente-data-nascimento')
        self.assertEqual(birth['inputmode'], 'numeric')
        self.assertEqual(birth['pattern'], '[0-9]{4}')
        self.assertEqual((birth['minlength'], birth['maxlength']), ('4', '4'))
        self.assertIn('required', birth)
        self.assertEqual(birth['autocomplete'], 'bday-year')
        values = PageForms.values(form)
        self.assertEqual(values['redirect'], '/fila-espera/confirmar/1')
        values.update(telefone='00000000000', data_nascimento='2000')
        phone = next(item for item in form['inputs'] if item.get('name') == 'telefone')
        self.assertLessEqual(len(values['telefone']), int(phone['maxlength']))
        response = await self.client.post(form['action'], data=values)
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers['location'], '/cliente/meus-agendamentos')
        self.assertEqual((await self.client.get('/cliente/meus-agendamentos')).status_code, 200)

    async def test_new_customer_keeps_phone_and_supplies_complete_birth_date(self):
        self.client.cookies.clear()
        response = await self.client.post('/cliente/acessar', data={
            'telefone': '5500000000002', 'data_nascimento': '2000'})
        self.assertEqual(response.status_code, 200)
        form = PageForms(response.text).form('/cliente/cadastrar')
        values = PageForms.values(form)
        self.assertEqual(values['telefone'], '5500000000002')
        self.assertEqual(values['data_nascimento'], '')
        birth = next(item for item in form['inputs'] if item.get('name') == 'data_nascimento')
        self.assertEqual(birth['type'], 'date')
        self.assertIn('required', birth)
        self.assertIn('Ano informado: 2000', response.text)
        values['nome'] = 'Novo Cliente Fictício'
        values['data_nascimento'] = '2000-02-03'
        response = await self.client.post(form['action'], data=values)
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers['location'], '/cliente/agendar')
        self.assertEqual((await self.client.get('/cliente/agendar')).status_code, 200)
        from app.models import Cliente
        async with self.sessions() as db:
            self.assertEqual((await db.get(Cliente, 2)).data_nascimento, date(2000, 2, 3))

    async def test_block_forms_supply_csrf_and_get_only_confirms(self):
        from sqlalchemy import select
        from app.models.bloqueio import BloqueioHorario
        self.staff()
        response = await self.client.get('/admin/bloqueios')
        form = PageForms(response.text).form('/admin/bloqueios/adicionar')
        values = PageForms.values(form)
        self.assertTrue(values['csrf_token'])
        values.update(data='2030-01-03', tipo='FECHADO', motivo='Bloqueio fictício')
        response = await self.client.post(form['action'], data=values)
        self.assertIn('msg=sucesso', response.headers['location'])
        response = await self.client.get('/admin/bloqueios/remover/1')
        self.assertEqual(response.status_code, 200)
        confirmation = PageForms(response.text).form('/admin/bloqueios/remover/1')
        self.assertEqual(confirmation['method'].upper(), 'POST')
        self.assertTrue(PageForms.values(confirmation)['csrf_token'])
        async with self.sessions() as db:
            self.assertIsNotNone(await db.get(BloqueioHorario, 1))
        response = await self.client.post(confirmation['action'], data=PageForms.values(confirmation))
        self.assertIn('msg=removido', response.headers['location'])
        async with self.sessions() as db:
            self.assertEqual(list((await db.execute(select(BloqueioHorario))).scalars()), [])

    async def test_custom_afternoon_uses_existing_fields_with_empty_morning(self):
        self.staff('super_admin')
        response = await self.client.get('/admin/bloqueios')
        form = PageForms(response.text).form('/admin/bloqueios/adicionar')
        values = PageForms.values(form)
        values.update(data='2030-01-03', tipo='PERSONALIZADO', inicio_m='', fim_m='', inicio_t='13:00', fim_t='14:00')
        response = await self.client.post(form['action'], data=values)
        self.assertEqual(response.status_code, 303)
        self.assertIn('msg=sucesso', response.headers['location'])

    async def test_block_error_and_reason_are_html_escaped(self):
        self.staff()
        attack = '<img src=x onerror="alert(1)">'
        response = await self.client.get('/admin/bloqueios', params={'erro': attack})
        self.assertNotIn(attack, response.text)
        self.assertIn('&lt;img', response.text)
        form = PageForms(response.text).form('/admin/bloqueios/adicionar')
        values = PageForms.values(form)
        values.update(data='2030-01-03', tipo='FECHADO', motivo=attack)
        await self.client.post(form['action'], data=values)
        response = await self.client.get('/admin/bloqueios/remover/1')
        self.assertNotIn(attack, response.text)
        self.assertIn('&lt;img', response.text)

    async def test_notifications_page_renders_for_all_staff_without_template_mock(self):
        for role in ('admin', 'super_admin', 'recepcao'):
            self.staff(role)
            response = await self.client.get('/notificacoes/')
            self.assertEqual(response.status_code, 200)
            self.assertIn('Nenhuma notificação para mostrar.', response.text)
            self.assertIn('id="notificacoes-ler-todas"', response.text)
            days = next(item for item in PageForms(response.text).inputs if item.get('id') == 'notificacoes-dias')
            self.assertEqual((days['min'], days['max'], days['value']), ('1', '3650', '30'))
            self.assertIn('/static/js/notificacoes_pagina.js', response.text)
            self.assertIn('/static/js/notificacoes.js', response.text)

    async def test_notification_content_is_escaped_and_link_is_not_directly_executable(self):
        from app.models.notificacao import Notificacao
        attack = '<img src=x onerror="alert(1)">'
        async with self.sessions() as db:
            db.add(Notificacao(tipo='sistema', titulo=attack, mensagem=attack,
                               link='javascript:alert(1)', criada_em=datetime.now(timezone.utc)))
            await db.commit()
        self.staff()
        response = await self.client.get('/notificacoes/')
        self.assertEqual(response.status_code, 200)
        self.assertNotIn(attack, response.text)
        self.assertIn('&lt;img', response.text)
        self.assertFalse(any((link.get('href') or '').startswith('javascript:') for link in PageForms(response.text).links))

    async def test_notification_actions_are_reflected_in_real_page(self):
        from app.models.notificacao import Notificacao
        async with self.sessions() as db:
            db.add(Notificacao(id=1, tipo='sistema', titulo='Aviso fictício', lida=False))
            await db.commit()
        self.staff('recepcao')
        response = await self.client.get('/notificacoes/')
        self.assertIn('data-notificacao-id="1" data-lida="false"', response.text)
        self.assertTrue((await self.client.post('/notificacoes/api/notificacoes/1/ler')).json()['sucesso'])
        response = await self.client.get('/notificacoes/')
        self.assertIn('data-notificacao-id="1" data-lida="true"', response.text)
        self.assertTrue((await self.client.delete('/notificacoes/api/notificacoes/1')).json()['sucesso'])
        response = await self.client.get('/notificacoes/')
        self.assertNotIn('data-notificacao-id="1"', response.text)
        self.assertIn('Nenhuma notificação para mostrar.', response.text)
