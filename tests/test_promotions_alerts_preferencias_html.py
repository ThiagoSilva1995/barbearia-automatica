"""Fluxo HTML/JSON de preferências de ofertas, OTP, CSP e flag opt-in na área do cliente."""
from datetime import date, timedelta
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch
from fastapi import FastAPI
from starlette.middleware.sessions import SessionMiddleware
import httpx
from sqlalchemy import event
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
import test_promotions_alerts_integration as initial
from app.services.resultado_whatsapp import ResultadoEnvioWhatsApp as R, EstadoEnvioWhatsApp as E

base = initial.base
setUpModule = base.setUpModule
HTML_HEADERS = {'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8'}


class PreferenciasHtmlTests(initial.AlertIntegrationFixtures, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from app.database import Base
        import app.models.notificacao
        import app.models.auditoria

        self._tmp = tempfile.TemporaryDirectory(prefix='pref-html-')
        self.addCleanup(self._tmp.cleanup)
        db_file = Path(self._tmp.name) / 'pref.db'
        self.engine = create_async_engine('sqlite+aiosqlite:///' + db_file.as_posix(), connect_args={'timeout': 10})

        def fk(conn, _):
            c = conn.cursor()
            c.execute('PRAGMA foreign_keys=ON')
            c.close()

        event.listen(self.engine.sync_engine, 'connect', fk)
        self.addAsyncCleanup(self.engine.dispose)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        await self.preparar_avisos()

    def _extrair_csrf(self, html_text):
        m = re.search(r'name="csrf_token" value="([^"]+)"', html_text)
        self.assertIsNotNone(m, html_text)
        return m.group(1)

    async def test_fluxo_html_completo_solicitar_erro_confirmar_e_revogar(self):
        from app.routers.ofertas_whatsapp import templates

        original = templates.TemplateResponse
        with patch.object(templates, 'TemplateResponse', wraps=original) as render:
            r_get = await self.http.get('/cliente/preferencias/ofertas', headers=HTML_HEADERS)
        self.assertEqual(r_get.status_code, 200, r_get.text)
        self.assertIn("style-src 'self'", r_get.headers['content-security-policy'])
        self.assertNotIn('script-src', r_get.headers['content-security-policy'])
        ctx = render.call_args.args[1]
        self.assertEqual(ctx['estado'], 'nao_autorizado')
        self.assertIsNone(ctx['desafio_id'])
        self.assertIsNone(ctx['msg_sucesso'])
        csrf = self._extrair_csrf(r_get.text)

        # Solicitar código via navegador HTML -> 303 ?msg=codigo_enviado
        r_pedir = await self.http.post(
            '/cliente/preferencias/ofertas/verificar-posse',
            data={'csrf_token': csrf, 'ofertas_aceite': '1', 'ofertas_texto_versao': '1'},
            headers=HTML_HEADERS,
        )
        self.assertEqual(r_pedir.status_code, 303, r_pedir.text)
        self.assertEqual(r_pedir.headers['location'], '/cliente/preferencias/ofertas?msg=codigo_enviado')
        mensagem_otp = self.codigo_mock.await_args.args[1]
        self.assertIn('Válido por 5 minutos.', mensagem_otp)
        codigo_real = re.search(r'\b([0-9]{6})\b', mensagem_otp).group(1)

        # GET após redirect traz desafio_id válido na sessão e nunca expõe o código OTP
        with patch.object(templates, 'TemplateResponse', wraps=original) as render:
            r_pend = await self.http.get('/cliente/preferencias/ofertas?msg=codigo_enviado', headers=HTML_HEADERS)
        self.assertEqual(r_pend.status_code, 200, r_pend.text)
        ctx_pend = render.call_args.args[1]
        self.assertEqual(ctx_pend['estado'], 'pendente_verificacao')
        self.assertIsNotNone(ctx_pend['desafio_id'])
        self.assertIsNotNone(ctx_pend['desafio_expira_em'])
        self.assertEqual(ctx_pend['msg_codigo'], 'codigo_enviado')
        self.assertIn('6 dígitos', ctx_pend['msg_sucesso'])
        self.assertNotIn(codigo_real, r_pend.text)
        self.assertNotIn(codigo_real, str(ctx_pend))
        desafio_id = ctx_pend['desafio_id']

        # Código incorreto em HTML retorna 400 e mantém desafio_id ativo na sessão
        errado = '000000' if codigo_real != '000000' else '111111'
        with patch.object(templates, 'TemplateResponse', wraps=original) as render:
            r_err = await self.http.post(
                '/cliente/preferencias/ofertas/confirmar-posse',
                data={'csrf_token': csrf, 'desafio_id': desafio_id, 'codigo': errado},
                headers=HTML_HEADERS,
            )
        self.assertEqual(r_err.status_code, 400, r_err.text)
        ctx_err = render.call_args.args[1]
        self.assertEqual(ctx_err['codigo_erro'], 'codigo_incorreto')
        self.assertIn('restam 4 tentativas', ctx_err['erro'])
        self.assertEqual(ctx_err['desafio_id'], desafio_id)

        # Confirmar código correto (com espaços ao redor) -> 303 ?msg=autorizado e limpa desafio_id
        r_ok = await self.http.post(
            '/cliente/preferencias/ofertas/confirmar-posse',
            data={'csrf_token': csrf, 'desafio_id': desafio_id, 'codigo': f' {codigo_real} '},
            headers=HTML_HEADERS,
        )
        self.assertEqual(r_ok.status_code, 303, r_ok.text)
        self.assertEqual(r_ok.headers['location'], '/cliente/preferencias/ofertas?msg=autorizado')

        with patch.object(templates, 'TemplateResponse', wraps=original) as render:
            r_ativo = await self.http.get('/cliente/preferencias/ofertas?msg=autorizado', headers=HTML_HEADERS)
        self.assertEqual(r_ativo.status_code, 200, r_ativo.text)
        ctx_ativo = render.call_args.args[1]
        self.assertEqual(ctx_ativo['estado'], 'ativo')
        self.assertIsNone(ctx_ativo['desafio_id'])
        self.assertEqual(ctx_ativo['msg_codigo'], 'autorizado')
        self.assertIsNotNone(ctx_ativo['msg_sucesso'])

        # Revogar via HTML -> 303 ?msg=revogado
        r_rev = await self.http.post(
            '/cliente/preferencias/ofertas',
            data={'csrf_token': csrf, 'acao': 'revogar'},
            headers=HTML_HEADERS,
        )
        self.assertEqual(r_rev.status_code, 303, r_rev.text)
        self.assertEqual(r_rev.headers['location'], '/cliente/preferencias/ofertas?msg=revogado')

        with patch.object(templates, 'TemplateResponse', wraps=original) as render:
            r_pos_rev = await self.http.get('/cliente/preferencias/ofertas?msg=revogado', headers=HTML_HEADERS)
        ctx_rev = render.call_args.args[1]
        self.assertEqual(ctx_rev['estado'], 'revogado')
        self.assertIsNone(ctx_rev['desafio_id'])
        self.assertEqual(ctx_rev['msg_codigo'], 'revogado')
        self.assertIsNotNone(ctx_rev['msg_sucesso'])

    async def test_html_erros_429_expirado_bloqueado_falha_envio_e_allowlist_msg(self):
        from app.routers.ofertas_whatsapp import templates

        original = templates.TemplateResponse
        # Query ?msg= arbitrária nunca é ecoada
        with patch.object(templates, 'TemplateResponse', wraps=original) as render:
            r_xss = await self.http.get('/cliente/preferencias/ofertas?msg=<script>alert(1)</script>', headers=HTML_HEADERS)
        self.assertEqual(r_xss.status_code, 200)
        ctx_xss = render.call_args.args[1]
        self.assertIsNone(ctx_xss['msg_codigo'])
        self.assertIsNone(ctx_xss['msg_sucesso'])
        self.assertNotIn('<script>', r_xss.text)
        csrf = self._extrair_csrf(r_xss.text)

        # Sem aceite -> 400 HTML
        with patch.object(templates, 'TemplateResponse', wraps=original) as render:
            r_sem = await self.http.post(
                '/cliente/preferencias/ofertas/verificar-posse',
                data={'csrf_token': csrf, 'ofertas_aceite': '0', 'ofertas_texto_versao': '1'},
                headers=HTML_HEADERS,
            )
        self.assertEqual(r_sem.status_code, 400)
        self.assertEqual(render.call_args.args[1]['codigo_erro'], 'aceite_ausente')

        # Pede código válido e em seguida tenta de novo dentro de 60s -> 429 HTML com Retry-After
        r1 = await self.http.post(
            '/cliente/preferencias/ofertas/verificar-posse',
            data={'csrf_token': csrf, 'ofertas_aceite': '1', 'ofertas_texto_versao': '1'},
            headers=HTML_HEADERS,
        )
        self.assertEqual(r1.status_code, 303)
        with patch.object(templates, 'TemplateResponse', wraps=original) as render:
            r_429 = await self.http.post(
                '/cliente/preferencias/ofertas/verificar-posse',
                data={'csrf_token': csrf, 'ofertas_aceite': '1', 'ofertas_texto_versao': '1'},
                headers=HTML_HEADERS,
            )
        self.assertEqual(r_429.status_code, 429)
        self.assertEqual(r_429.headers.get('retry-after'), '60')
        self.assertEqual(render.call_args.args[1]['codigo_erro'], 'limite_verificacao')

        # Expira desafio (+5 min): GET limpa sessão e POST confirmar retorna desafio_expirado
        with patch.object(templates, 'TemplateResponse', wraps=original) as render:
            await self.http.get('/cliente/preferencias/ofertas', headers=HTML_HEADERS)
        desafio_id = render.call_args.args[1]['desafio_id']
        self.assertIsNotNone(desafio_id)

        self.now += timedelta(minutes=5, seconds=1)
        with patch.object(templates, 'TemplateResponse', wraps=original) as render:
            r_exp = await self.http.post(
                '/cliente/preferencias/ofertas/confirmar-posse',
                data={'csrf_token': csrf, 'desafio_id': desafio_id, 'codigo': '123456'},
                headers=HTML_HEADERS,
            )
        self.assertEqual(r_exp.status_code, 400)
        self.assertEqual(render.call_args.args[1]['codigo_erro'], 'desafio_expirado')
        self.assertIsNone(render.call_args.args[1]['desafio_id'])

        # 5 erros esgotam tentativas e limpam desafio_id da sessão
        r2 = await self.http.post(
            '/cliente/preferencias/ofertas/verificar-posse',
            data={'csrf_token': csrf, 'ofertas_aceite': '1', 'ofertas_texto_versao': '1'},
            headers=HTML_HEADERS,
        )
        self.assertEqual(r2.status_code, 303)
        codigo2 = re.search(r'\b([0-9]{6})\b', self.codigo_mock.await_args.args[1]).group(1)
        errado2 = '000000' if codigo2 != '000000' else '111111'
        for tentativa in range(5):
            with patch.object(templates, 'TemplateResponse', wraps=original) as render:
                r_t = await self.http.post(
                    '/cliente/preferencias/ofertas/confirmar-posse',
                    data={'csrf_token': csrf, 'codigo': errado2},
                    headers=HTML_HEADERS,
                )
            self.assertEqual(r_t.status_code, 400)
            ctx_t = render.call_args.args[1]
            if tentativa < 4:
                self.assertEqual(ctx_t['codigo_erro'], 'codigo_incorreto')
                self.assertIsNotNone(ctx_t['desafio_id'])
            else:
                self.assertEqual(ctx_t['codigo_erro'], 'tentativas_esgotadas')
                self.assertIsNone(ctx_t['desafio_id'])

        # Falha no transporte -> 503 HTML e limpa desafio_id
        self.now += timedelta(seconds=61)
        self.codigo_mock.return_value = R(E.INCERTO, 'transporte_incerto')
        with patch.object(templates, 'TemplateResponse', wraps=original) as render:
            r_503 = await self.http.post(
                '/cliente/preferencias/ofertas/verificar-posse',
                data={'csrf_token': csrf, 'ofertas_aceite': '1', 'ofertas_texto_versao': '1'},
                headers=HTML_HEADERS,
            )
        self.assertEqual(r_503.status_code, 503)
        self.assertEqual(render.call_args.args[1]['codigo_erro'], 'verificacao_nao_confirmada')
        self.assertIsNone(render.call_args.args[1]['desafio_id'])

    async def test_retrocompatibilidade_json_e_csp_descadastro_preservada(self):
        # Accept priorizando JSON continua retornando JSON idêntico
        r_ctx = await self.http.get('/cliente/preferencias/ofertas', headers={'Accept': 'application/json, text/html;q=0.5'})
        self.assertEqual(r_ctx.status_code, 200)
        data = r_ctx.json()
        self.assertIn('csrf_token', data)
        self.assertIsNone(data['desafio_id'])

        r_ped = await self.http.post(
            '/cliente/preferencias/ofertas/verificar-posse',
            data={'csrf_token': data['csrf_token'], 'ofertas_aceite': '1', 'ofertas_texto_versao': '1'},
            headers={'Accept': 'application/json'},
        )
        self.assertEqual(r_ped.status_code, 202)
        self.assertIn('desafio_id', r_ped.json())
        codigo = re.search(r'\b([0-9]{6})\b', self.codigo_mock.await_args.args[1]).group(1)

        r_conf = await self.http.post(
            '/cliente/preferencias/ofertas/confirmar-posse',
            data={'csrf_token': data['csrf_token'], 'desafio_id': r_ped.json()['desafio_id'], 'codigo': codigo},
            headers={'Accept': 'application/json'},
        )
        self.assertEqual(r_conf.status_code, 200)
        self.assertEqual(r_conf.json(), {'estado': 'ativo'})

        # Descadastro preserva CSP estrita default-src 'none' (sem style-src)
        link = await self.link()
        r_desc = await self.http.get('/ofertas/descadastro/' + link, headers=HTML_HEADERS)
        self.assertEqual(r_desc.status_code, 200)
        self.assertEqual(
            r_desc.headers['content-security-policy'],
            "default-src 'none'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'",
        )

    async def test_cliente_publico_flag_opt_in_exibir_preferencias_ofertas(self):
        from app.database import get_db
        from app.routers import cliente_publico

        app_cli = FastAPI()
        app_cli.add_middleware(SessionMiddleware, secret_key=base.TEST_KEY)
        app_cli.include_router(cliente_publico.router)

        async def banco():
            async with self.sessions() as db:
                try:
                    yield db
                    await db.commit()
                except BaseException:
                    await db.rollback()
                    raise

        app_cli.dependency_overrides[get_db] = banco
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app_cli), base_url='http://testserver', follow_redirects=False
        ) as cli:
            cli.cookies.set(
                'session',
                base.session_cookie({'cliente_id': 1, 'cliente_autenticado': True, 'cliente_nome': 'Cliente fictício'}),
                domain='testserver.local',
                path='/',
            )
            original = cliente_publico.templates.TemplateResponse
            # Contrato ativo pós-migração para Alerta Diário: a área pública do cliente
            # não expõe exibir_preferencias_ofertas nem renderiza atalho de opt-in manual,
            # independentemente de promocoes_avisos estar montado no app.state.
            for estado_avisos in (None, self.adapter):
                if estado_avisos is None:
                    if hasattr(app_cli.state, 'promocoes_avisos'):
                        delattr(app_cli.state, 'promocoes_avisos')
                else:
                    app_cli.state.promocoes_avisos = estado_avisos
                for rota in ('/cliente/meus-agendamentos', '/cliente/agendar'):
                    with patch.object(cliente_publico.templates, 'TemplateResponse', wraps=original) as render:
                        r = await cli.get(rota, headers=HTML_HEADERS)
                    self.assertEqual(r.status_code, 200, f'{rota} -> {r.status_code}')
                    self.assertNotIn('exibir_preferencias_ofertas', render.call_args.args[1])
                    self.assertNotIn('/cliente/preferencias/ofertas', r.text)


if __name__ == '__main__':
    unittest.main()
