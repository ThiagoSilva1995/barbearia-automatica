"""Preparação Avisos V2 para porta 8003: somente fixtures descartáveis, zero envio real."""
from contextlib import asynccontextmanager
from datetime import date, datetime, timezone
from decimal import Decimal
import os
import re
import unittest
from unittest.mock import patch
from cryptography.fernet import Fernet
from sqlalchemy import inspect, text, update
import test_auth_access as base

setUpModule = base.setUpModule


class AvisosV2PreparationCases:
    async def instalar_base_22(self):
        from migrar_promocoes_8003 import aplicar
        async with self.engine.begin() as conn:
            await aplicar(conn, autorizado=True)

    async def instalar_avisos_v2(self):
        from migrar_avisos_8003 import aplicar_avisos
        async with self.engine.begin() as conn:
            await aplicar_avisos(conn, autorizado=True)

    async def test_autorizacao_explicita_obrigatoria_antes_de_sql(self):
        from migrar_avisos_8003 import aplicar_avisos

        class Forbidden:
            def __getattr__(self, name):
                raise AssertionError('SQL sem autorização')

        for flag in (False, None, 1):
            with self.assertRaises(PermissionError):
                await aplicar_avisos(Forbidden(), autorizado=flag)

    async def test_recusa_sem_22_tabelas_e_recusa_estrutura_parcial(self):
        from migrar_avisos_8003 import estado_estrutura_avisos, aplicar_avisos
        from app.models.ofertas_whatsapp import ControleOferta

        # Sem as 22 tabelas prévias (faltam promoções/financeiro) recusa
        async with self.engine.begin() as conn:
            with self.assertRaises(RuntimeError):
                await estado_estrutura_avisos(conn)
            with self.assertRaises(RuntimeError):
                await aplicar_avisos(conn, autorizado=True)

        await self.instalar_base_22()
        async with self.engine.connect() as conn:
            self.assertEqual(await estado_estrutura_avisos(conn), 'ausente')

        # Cria apenas uma tabela parcial de BaseOfertas -> deve recusar sem DDL adicional
        async with self.engine.begin() as conn:
            await conn.run_sync(lambda c: ControleOferta.__table__.create(c))
        async with self.engine.begin() as conn:
            with self.assertRaises(RuntimeError):
                await estado_estrutura_avisos(conn)
            with self.assertRaises(RuntimeError):
                await aplicar_avisos(conn, autorizado=True)
            names = set(await conn.run_sync(lambda c: inspect(c).get_table_names()))
        self.assertIn('ofertas_controle', names)
        self.assertNotIn('ofertas_planos_aviso', names)

    async def test_rollback_externo_e_segunda_aplicacao_recusada(self):
        from migrar_avisos_8003 import aplicar_avisos, estado_estrutura_avisos, validar_instalacao_avisos

        await self.instalar_base_22()
        async with self.engine.connect() as conn:
            tx = await conn.begin()
            await aplicar_avisos(conn, autorizado=True)
            await tx.rollback()
            self.assertEqual(await estado_estrutura_avisos(conn), 'ausente')

        await self.instalar_avisos_v2()
        async with self.engine.connect() as conn:
            await validar_instalacao_avisos(conn)
            self.assertEqual(await estado_estrutura_avisos(conn), 'completo')
        async with self.engine.begin() as conn:
            with self.assertRaises(RuntimeError):
                await aplicar_avisos(conn, autorizado=True)

    async def test_chaves_hkdf_deterministicas_e_parciais_recusadas(self):
        from promocoes_8003_app import _derivar_chaves_ofertas

        k1 = _derivar_chaves_ofertas(base.TEST_KEY, env={})
        k2 = _derivar_chaves_ofertas(base.TEST_KEY, env={})
        self.assertEqual(k1, k2)
        self.assertEqual(k1['origem_chaves'], 'hkdf_secret_key')
        self.assertEqual(k1['versao_indice'], 'hkdf_v1')
        Fernet(k1['chave_cifra'])
        brutas = [k1['chaves_indices']['hkdf_v1'], k1['chave_cifra'], k1['chave_otp'], k1['chave_assinatura']]
        self.assertEqual(len(set(brutas)), 4)

        # Configuração parcial de variáveis dedicadas deve ser recusada
        with self.assertRaises(RuntimeError):
            _derivar_chaves_ofertas(base.TEST_KEY, env={'OFERTAS_CHAVE_INDICE': 'a' * 32})

        # Todas as 4 chaves dedicadas válidas
        ded = _derivar_chaves_ofertas(base.TEST_KEY, env={
            'OFERTAS_CHAVE_INDICE': 'i' * 32,
            'OFERTAS_CHAVE_CIFRA': Fernet.generate_key().decode('ascii'),
            'OFERTAS_CHAVE_OTP': 'o' * 32,
            'OFERTAS_CHAVE_ASSINATURA': 's' * 32,
            'OFERTAS_VERSAO_INDICE': 'ded_v1',
        })
        self.assertEqual(ded['origem_chaves'], 'dedicadas')
        self.assertEqual(ded['versao_indice'], 'ded_v1')

    async def test_startup_v2_recusa_sem_tabelas_avisos_antes_dos_robos(self):
        from fastapi import FastAPI
        from promocoes_8003_app import proteger_inicio

        await self.instalar_base_22()
        app = FastAPI()
        jobs = []

        @asynccontextmanager
        async def original(instance):
            jobs.append(True)
            yield

        proteger_inicio(app, self.engine, lifespan_original=original, automacoes=True, avisos_v2=True)
        with self.assertRaises(RuntimeError):
            async with app.router.lifespan_context(app):
                pass
        self.assertEqual(jobs, [])

    async def test_entrada_candidata_v2_painel_422_preferencias_descadastro_sem_envio_real(self):
        from fastapi import FastAPI
        from fastapi.staticfiles import StaticFiles
        from starlette.middleware.sessions import SessionMiddleware
        import httpx
        from app.database import get_db
        from app.models import Cliente, Servico
        from promocoes_8003_app import criar_app

        await self.instalar_base_22()
        await self.instalar_avisos_v2()
        async with self.sessions.begin() as db:
            await db.execute(update(Servico).where(Servico.id == 1).values(preco=Decimal('80.00')))
            await db.execute(update(Cliente).where(Cliente.id == 1).values(telefone='5511900000001'))

        app = FastAPI()
        app.add_middleware(SessionMiddleware, secret_key=base.TEST_KEY)
        app.mount('/static', StaticFiles(directory='app/static'), name='static')

        @app.get('/health')
        async def health():
            return {'status': 'ok'}

        jobs = []

        @asynccontextmanager
        async def original(instance):
            jobs.append('iniciado')
            yield

        app.router.lifespan_context = original

        async def banco():
            async with self.sessions() as db:
                try:
                    yield db
                    await db.commit()
                except BaseException:
                    await db.rollback()
                    raise

        app.dependency_overrides[get_db] = banco
        env = {
            'PROMOCOES_8003_ATIVAR': '1',
            'PROMOCOES_8003_AUTOMACOES': '0',
            'PROMOCOES_8003_CONTINGENCIA': '0',
            'PROMOCOES_8003_AVISOS_V2': '1',
            'OFERTAS_BASE_URL': 'http://192.168.18.154:8003',
            'SECRET_KEY': base.TEST_KEY,
            'EVOLUTION_API_KEY': 'ficticia',
            'EVOLUTION_API_URL': 'http://whatsapp.invalid',
            'EVOLUTION_INSTANCE_NAME': 'ficticia',
        }
        with patch.dict(os.environ, env), patch('app.main.app', app), patch('app.database.engine', self.engine):
            candidate = criar_app()
            async with candidate.router.lifespan_context(candidate):
                central = candidate.state.promocoes_avisos
                self.assertEqual(central.politica_versao, 2)
                self.assertFalse(central.expedicao_real_habilitada)
                self.assertFalse(central.expedicao_habilitada)
                self.assertFalse(central.codigo_habilitado)

                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=candidate),
                    base_url='http://testserver',
                    follow_redirects=False,
                ) as client:
                    # 1) Health + CSS estático de preferências
                    self.assertEqual((await client.get('/health')).status_code, 200)
                    self.assertEqual((await client.get('/static/css/ofertas_cliente.css')).status_code, 200)

                    # 2) Painel administrativo V2 + HTTP 422 horario_aviso_inviavel + prévia com expedição desligada
                    client.cookies.set(
                        'session',
                        base.session_cookie({'is_logged': True, 'user_role': 'admin', 'user_name': 'Fictício'}),
                        domain='testserver.local',
                        path='/',
                    )
                    r_painel = await client.get('/admin/promocoes')
                    self.assertEqual(r_painel.status_code, 200, r_painel.text)
                    self.assertIn('avisos_agenda.modalidade', r_painel.text)
                    csrf = re.search(r'name="csrf_token" value="([^"]+)"', r_painel.text).group(1)

                    amanha = date(2035, 6, 15).isoformat()
                    r_422 = await client.post(
                        '/admin/promocoes/salvar',
                        data={
                            'csrf_token': csrf,
                            'titulo': 'Relâmpago inviável',
                            'tipo_alvo': 'SERVICO',
                            'tipo_desconto': 'PRECO_FIXO',
                            'valor_beneficio': '40.00',
                            'ativa': '1',
                            'servico_ids': '1',
                            'escopo_barbeiros': 'TODOS',
                            'data_inicio': amanha,
                            'data_fim': amanha,
                            'hora_inicio': '14:00',
                            'hora_fim': '16:00',
                            'avisos_agenda.modalidade': 'pontual',
                            'avisos_agenda.pontual_em': f'{amanha}T16:00',
                        },
                        headers={'Accept': 'application/json'},
                    )
                    self.assertEqual(r_422.status_code, 422, r_422.text)
                    self.assertEqual(r_422.json()['detail']['codigo'], 'horario_aviso_inviavel')

                    r_prev = await client.post(
                        '/admin/promocoes/salvar',
                        data={
                            'csrf_token': csrf,
                            'titulo': 'Semanal segura 8003',
                            'tipo_alvo': 'SERVICO',
                            'tipo_desconto': 'PRECO_FIXO',
                            'valor_beneficio': '40.00',
                            'ativa': '1',
                            'servico_ids': '1',
                            'escopo_barbeiros': 'TODOS',
                            'avisos_agenda.modalidade': 'semanal',
                        },
                    )
                    self.assertEqual(r_prev.status_code, 200, r_prev.text)
                    self.assertIn('A expedição está desligada.', r_prev.text)
                    self.assertIn('Ativar sem aviso', r_prev.text)

                    # 3) Área do cliente: preferências HTML com CSS local e revogação persistida
                    client.cookies.clear()
                    client.cookies.set(
                        'session',
                        base.session_cookie({'cliente_id': 1, 'cliente_autenticado': True, 'cliente_nome': 'Cliente fictício'}),
                        domain='testserver.local',
                        path='/',
                    )
                    html_hdr = {'Accept': 'text/html,application/xhtml+xml,*/*;q=0.8'}
                    r_pref = await client.get('/cliente/preferencias/ofertas', headers=html_hdr)
                    self.assertEqual(r_pref.status_code, 200, r_pref.text)
                    self.assertIn('/static/css/ofertas_cliente.css', r_pref.text)
                    self.assertIn("style-src 'self'", r_pref.headers['content-security-policy'])
                    csrf_cli = re.search(r'name="csrf_token" value="([^"]+)"', r_pref.text).group(1)

                    r_rev = await client.post(
                        '/cliente/preferencias/ofertas',
                        data={'csrf_token': csrf_cli, 'acao': 'revogar'},
                        headers=html_hdr,
                    )
                    self.assertEqual(r_rev.status_code, 303, r_rev.text)
                    self.assertEqual(r_rev.headers['location'], '/cliente/preferencias/ofertas?msg=revogado')

                    r_pref_pos = await client.get('/cliente/preferencias/ofertas?msg=revogado', headers={'Accept': 'application/json'})
                    self.assertEqual(r_pref_pos.status_code, 200)
                    self.assertEqual(r_pref_pos.json()['estado'], 'revogado')

                    # 4) Descadastro público GET somente leitura com CSP estrita
                    r_desc = await client.get('/ofertas/descadastro/token-ficticio', headers=html_hdr)
                    self.assertEqual(r_desc.status_code, 200)
                    self.assertEqual(
                        r_desc.headers['content-security-policy'],
                        "default-src 'none'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'",
                    )
        self.assertEqual(jobs, [])

    async def test_modo_padrao_avisos_v2_desligado_preserva_comportamento_anterior(self):
        from fastapi import FastAPI
        from starlette.middleware.sessions import SessionMiddleware
        import httpx
        from promocoes_8003_app import criar_app

        await self.instalar_base_22()
        app = FastAPI()
        app.add_middleware(SessionMiddleware, secret_key=base.TEST_KEY)

        @asynccontextmanager
        async def original(instance):
            yield

        app.router.lifespan_context = original
        env = {
            'PROMOCOES_8003_ATIVAR': '1',
            'PROMOCOES_8003_AUTOMACOES': '0',
            'PROMOCOES_8003_CONTINGENCIA': '0',
            'PROMOCOES_8003_AVISOS_V2': '0',
            'SECRET_KEY': base.TEST_KEY,
            'EVOLUTION_API_KEY': 'ficticia',
            'EVOLUTION_API_URL': 'http://whatsapp.invalid',
            'EVOLUTION_INSTANCE_NAME': 'ficticia',
        }
        with patch.dict(os.environ, env), patch('app.main.app', app), patch('app.database.engine', self.engine):
            candidate = criar_app()
            async with candidate.router.lifespan_context(candidate):
                self.assertIsNone(getattr(candidate.state, 'promocoes_avisos', None))
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=candidate),
                    base_url='http://testserver',
                ) as client:
                    self.assertEqual((await client.get('/cliente/preferencias/ofertas')).status_code, 404)


class AvisosV2PreparationSQLiteTests(AvisosV2PreparationCases, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await base.PaymentRollbackTests.asyncSetUp(self)
        async with self.engine.connect() as conn:
            await conn.execute(text('PRAGMA foreign_keys=ON'))
            await conn.commit()


if __name__ == '__main__':
    unittest.main()
