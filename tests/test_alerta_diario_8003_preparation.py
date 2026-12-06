"""Preparação 8003 do Alerta Diário Simples às 08h (SQLite/ASGI descartáveis; WhatsApp simulado)."""
import asyncio
from contextlib import asynccontextmanager
from datetime import date, datetime
import io
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import AsyncMock, patch
from urllib.parse import urlencode

import httpx
import pytz
from sqlalchemy import inspect, select, text

import test_auth_access as base

setUpModule = base.setUpModule
ROOT = Path(__file__).resolve().parents[1]
TZ_SP = pytz.timezone("America/Sao_Paulo")


def _env_base(**extra):
    env = {
        "PROMOCOES_8003_ATIVAR": "1",
        "PROMOCOES_8003_AUTOMACOES": "0",
        "PROMOCOES_8003_CONTINGENCIA": "0",
        "PROMOCOES_8003_AVISOS_V2": "0",
        "PROMOCOES_8003_ALERTA_DIARIO": "1",
        "PROMOCOES_8003_ALERTA_DIARIO_DISPARO_REAL": "0",
        "SECRET_KEY": base.TEST_KEY,
        "EVOLUTION_API_KEY": "chave-ficticia",
        "EVOLUTION_API_URL": "http://whatsapp.invalid",
        "EVOLUTION_INSTANCE_NAME": "instancia-ficticia",
    }
    env.update(extra)
    return env


def _checkboxes_form(html, form_id="promocoes-form"):
    from html.parser import HTMLParser

    class Checkboxes(HTMLParser):
        def __init__(self):
            super().__init__()
            self.ativo = False
            self.itens = {}

        def handle_starttag(self, tag, attrs):
            d = dict(attrs)
            if tag == "form":
                self.ativo = d.get("id") == form_id
            elif self.ativo and tag == "input" and d.get("type") == "checkbox":
                nome = d.get("name")
                if nome in ("ativa", "notificar_whatsapp"):
                    self.itens[nome] = "checked" in d

        def handle_endtag(self, tag):
            if tag == "form":
                self.ativo = False

    parser = Checkboxes()
    parser.feed(html)
    return parser.itens


class _EngineProxy:
    """Proxy leve para testar lifespan sem destruir SQLite :memory: no dispose()."""
    def __init__(self, inner, *, on_dispose=None):
        self._inner = inner
        self._on_dispose = on_dispose

    def connect(self):
        return self._inner.connect()

    async def dispose(self):
        if self._on_dispose is not None:
            self._on_dispose()


class AlertaDiario8003Cases:
    async def _instalar_22(self):
        from migrar_promocoes_8003 import aplicar
        async with self.engine.begin() as conn:
            await aplicar(conn, autorizado=True)

    async def _instalar_24(self):
        from migrar_alerta_diario_promocoes import aplicar
        await self._instalar_22()
        async with self.engine.begin() as conn:
            await aplicar(conn, autorizado=True)

    def _app_descartavel(self, *, incluir_cliente=False):
        from fastapi import FastAPI
        from fastapi.staticfiles import StaticFiles
        from starlette.middleware.sessions import SessionMiddleware
        from app.database import get_db

        app = FastAPI()
        app.add_middleware(SessionMiddleware, secret_key=base.TEST_KEY)
        app.mount("/static", StaticFiles(directory="app/static"), name="static")
        if incluir_cliente:
            from app.routers import cliente_publico
            app.include_router(cliente_publico.router)

        @asynccontextmanager
        async def original(_instance):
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
        return app

    async def test_01_travas_de_flags_em_criar_app_montar_e_proteger_inicio(self):
        from fastapi import FastAPI
        from promocoes_8003_app import criar_app, montar, proteger_inicio

        for bad in ("2", "true", "sim", ""):
            with patch.dict(os.environ, _env_base(PROMOCOES_8003_ALERTA_DIARIO=bad)):
                with self.assertRaises(RuntimeError):
                    criar_app()
            with patch.dict(os.environ, _env_base(PROMOCOES_8003_ALERTA_DIARIO_DISPARO_REAL=bad)):
                with self.assertRaises(RuntimeError):
                    criar_app()

        # Conflito ALERTA_DIARIO=1 + AVISOS_V2=1
        with patch.dict(os.environ, _env_base(PROMOCOES_8003_ALERTA_DIARIO="1", PROMOCOES_8003_AVISOS_V2="1")):
            with self.assertRaises(RuntimeError):
                criar_app()

        # DISPARO_REAL=1 sem ALERTA_DIARIO=1
        with patch.dict(
            os.environ,
            _env_base(PROMOCOES_8003_ALERTA_DIARIO="0", PROMOCOES_8003_ALERTA_DIARIO_DISPARO_REAL="1"),
        ):
            with self.assertRaises(RuntimeError):
                criar_app()

        # Travas diretas em montar() e proteger_inicio()
        with self.assertRaises(RuntimeError):
            montar(FastAPI(), chave=base.TEST_KEY, avisos_v2=True, alerta_diario=True)

        @asynccontextmanager
        async def noop(_instance):
            yield

        with self.assertRaises(RuntimeError):
            proteger_inicio(FastAPI(), self.engine, lifespan_original=noop, avisos_v2=True, alerta_diario=True)
        with self.assertRaises(RuntimeError):
            proteger_inicio(
                FastAPI(),
                self.engine,
                lifespan_original=noop,
                alerta_diario=False,
                alerta_diario_disparo_real=True,
                session_factory=self.sessions,
            )
        with self.assertRaises(RuntimeError):
            proteger_inicio(
                FastAPI(),
                self.engine,
                lifespan_original=noop,
                alerta_diario=True,
                alerta_diario_disparo_real=True,
                session_factory=None,
            )

    async def test_02_startup_recusa_22_tabelas_e_aceita_24_tabelas_sem_ddl(self):
        from fastapi import FastAPI
        from promocoes_8003_app import proteger_inicio
        from migrar_alerta_diario_promocoes import aplicar, validar_instalacao_alerta_diario

        await self._instalar_22()

        @asynccontextmanager
        async def noop(_instance):
            yield

        # Com 22 tabelas: recusa startup de alerta_diario=True e não faz DDL.
        proxy = _EngineProxy(self.engine)
        app_recusado = FastAPI()
        proteger_inicio(app_recusado, proxy, lifespan_original=noop, alerta_diario=True)
        with self.assertRaises(RuntimeError):
            async with app_recusado.router.lifespan_context(app_recusado):
                pass

        async with self.engine.connect() as conn:
            tabelas_antes = set(await conn.run_sync(lambda c: inspect(c).get_table_names()))
        self.assertEqual(len(tabelas_antes), 22)
        self.assertNotIn("promocao_alerta_config", tabelas_antes)
        self.assertNotIn("promocao_alertas_diarios", tabelas_antes)

        # Aplica migração aditiva (22 -> 24 tabelas)
        async with self.engine.begin() as conn:
            await aplicar(conn, autorizado=True)
        async with self.engine.connect() as conn:
            await validar_instalacao_alerta_diario(conn)
            tabelas_depois = set(await conn.run_sync(lambda c: inspect(c).get_table_names()))
        self.assertEqual(len(tabelas_depois), 24)

        # Agora o startup com alerta_diario=True sobe normalmente
        app_ok = FastAPI()
        proteger_inicio(app_ok, proxy, lifespan_original=noop, alerta_diario=True)
        async with app_ok.router.lifespan_context(app_ok):
            self.assertFalse(app_ok.state.alerta_diario_disparo_real)
            self.assertIsNone(app_ok.state.alerta_diario_task)

    async def test_03_opcao_a_painel_previa_area_cliente_limpa_e_zero_disparo(self):
        from app.models import Cliente, Configuracao
        from app.models.alerta_diario_promocao import PromocaoAlertaConfig
        from app.models.promocao import Promocao
        from app.services import alerta_diario_promocoes_service, whatsapp_service
        from promocoes_8003_app import criar_app

        await self._instalar_24()
        async with self.sessions() as db:
            cfg = await db.scalar(select(Configuracao).limit(1))
            if cfg is None:
                db.add(Configuracao(nome_fantasia="Barbearia Opção A"))
            else:
                cfg.nome_fantasia = "Barbearia Opção A"
            cliente_valido = Cliente(
                nome="Cliente Sigiloso",
                telefone="73991112233",
                data_nascimento=date(1995, 5, 10),
            )
            db.add(cliente_valido)
            await db.commit()
            cliente_id = cliente_valido.id

        app = self._app_descartavel(incluir_cliente=True)
        env = _env_base(
            PROMOCOES_8003_ALERTA_DIARIO="1",
            PROMOCOES_8003_ALERTA_DIARIO_DISPARO_REAL="0",
        )
        loop_mock = AsyncMock(side_effect=AssertionError("Opção A não pode iniciar loop automático!"))
        wa_mock = AsyncMock(side_effect=AssertionError("Opção A não pode chamar WhatsApp!"))

        with (
            patch.dict(os.environ, env),
            patch("app.main.app", app),
            patch("app.database.engine", _EngineProxy(self.engine)),
            patch("app.database.AsyncSessionLocal", self.sessions),
            patch.object(alerta_diario_promocoes_service, "iniciar_loop_alerta_diario", new=loop_mock),
            patch.object(whatsapp_service, "enviar_mensagem_detalhada", new=wa_mock),
        ):
            candidate = criar_app()
            async with candidate.router.lifespan_context(candidate):
                self.assertTrue(candidate.state.alerta_diario_promocoes)
                self.assertFalse(candidate.state.alerta_diario_disparo_real)
                self.assertIsNone(candidate.state.alerta_diario_task)
                self.assertFalse(
                    any("alerta-diario" in t.get_name() for t in asyncio.all_tasks())
                )
                loop_mock.assert_not_called()
                wa_mock.assert_not_called()

                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=candidate),
                    base_url="http://testserver",
                    follow_redirects=False,
                ) as client:
                    # Admin: GET /admin/promocoes renderiza card + checkboxes marcados
                    client.cookies.set(
                        "session",
                        base.session_cookie({"is_logged": True, "user_role": "admin", "user_name": "Admin 8003"}),
                        domain="testserver.local",
                        path="/",
                    )
                    r_get = await client.get("/admin/promocoes")
                    self.assertEqual(r_get.status_code, 200, r_get.text)
                    self.assertEqual(_checkboxes_form(r_get.text), {"ativa": True, "notificar_whatsapp": True})

                    # Extrai csrf_token e salva promoção ativa válida todos os dias com notificar_whatsapp marcado
                    from html.parser import HTMLParser

                    class Csrf(HTMLParser):
                        token = None
                        def handle_starttag(self, tag, attrs):
                            d = dict(attrs)
                            if tag == "input" and d.get("name") == "csrf_token":
                                self.token = d["value"]

                    p = Csrf()
                    p.feed(r_get.text)
                    pares = [
                        ("csrf_token", p.token),
                        ("titulo", "Oferta Validação Opção A"),
                        ("tipo_alvo", "SERVICO"),
                        ("tipo_desconto", "PRECO_FIXO"),
                        ("valor_beneficio", "30.00"),
                        ("servico_ids", "1"),
                        ("escopo_barbeiros", "TODOS"),
                        ("ativa", "0"),
                        ("ativa", "1"),
                        ("notificar_whatsapp", "0"),
                        ("notificar_whatsapp", "1"),
                    ]
                    r_post = await client.post(
                        "/admin/promocoes/salvar",
                        content=urlencode(pares),
                        headers={"Content-Type": "application/x-www-form-urlencoded"},
                    )
                    self.assertEqual(r_post.status_code, 303, r_post.text)

                    # Novo GET mostra "Ver banner e legenda de hoje", <img> do banner e ZERO PII!
                    r_after = await client.get("/admin/promocoes")
                    self.assertEqual(r_after.status_code, 200, r_after.text)
                    self.assertIn("Ver banner e legenda de hoje", r_after.text)
                    self.assertIn('src="/admin/promocoes/banner-hoje.png"', r_after.text)
                    self.assertIn("Oferta Validação Opção A", r_after.text)
                    self.assertNotIn("Cliente Sigiloso", r_after.text)
                    self.assertNotIn("73991112233", r_after.text)

                    r_banner = await client.get("/admin/promocoes/banner-hoje.png")
                    self.assertEqual(r_banner.status_code, 200)
                    self.assertEqual(r_banner.headers.get("content-type"), "image/png")
                    self.assertEqual(r_banner.headers.get("cache-control"), "no-store")
                    self.assertTrue(r_banner.content.startswith(b"\x89PNG\r\n\x1a\n"))

                    # Área do cliente limpa: /cliente/preferencias/ofertas -> 404 e sem link na página do cliente
                    r_pref = await client.get("/cliente/preferencias/ofertas")
                    self.assertEqual(r_pref.status_code, 404)

                    client.cookies.clear()
                    r_login_cli = await client.post(
                        "/cliente/acessar",
                        data={"telefone": "73991112233", "data_nascimento": "1995"},
                    )
                    self.assertEqual(r_login_cli.status_code, 303)
                    r_cli = await client.get("/cliente/meus-agendamentos")
                    self.assertEqual(r_cli.status_code, 200, r_cli.text)
                    self.assertNotIn("/cliente/preferencias/ofertas", r_cli.text)

        async with self.sessions() as db:
            promo = await db.scalar(select(Promocao).where(Promocao.titulo == "Oferta Validação Opção A"))
            self.assertIsNotNone(promo)
            cfg_alerta = await db.get(PromocaoAlertaConfig, promo.id)
            self.assertIsNotNone(cfg_alerta)
            self.assertTrue(cfg_alerta.notificar_whatsapp)

        loop_mock.assert_not_called()
        wa_mock.assert_not_called()

    async def test_04_opcao_b_lifespan_inicia_e_encerra_loop_sem_vazar_task_e_adaptador_padrao(self):
        from fastapi import FastAPI
        from app.services import alerta_diario_promocoes_service, whatsapp_service
        from app.services.resultado_whatsapp import EstadoEnvioWhatsApp, ResultadoEnvioWhatsApp
        from promocoes_8003_app import (
            _enviar_imagem_padrao,
            _enviar_whatsapp_padrao,
            proteger_inicio,
        )

        await self._instalar_24()

        eventos = []
        loop_iniciado = asyncio.Event()
        enviar_mock = AsyncMock(return_value=True)
        enviar_img_mock = AsyncMock(return_value=True)

        async def loop_fake(session_factory, *, enviar_fn, enviar_imagem_fn=None, stop_event, **_kwargs):
            eventos.append(
                (
                    "iniciado",
                    session_factory is self.sessions,
                    enviar_fn is enviar_mock,
                    enviar_imagem_fn is enviar_img_mock,
                )
            )
            loop_iniciado.set()
            await stop_event.wait()
            eventos.append(("encerrado_limpo",))

        proxy = _EngineProxy(self.engine, on_dispose=lambda: eventos.append(("dispose",)))

        @asynccontextmanager
        async def noop(_instance):
            yield

        app = FastAPI()
        proteger_inicio(
            app,
            proxy,
            lifespan_original=noop,
            alerta_diario=True,
            alerta_diario_disparo_real=True,
            session_factory=self.sessions,
            enviar_whatsapp_fn=enviar_mock,
            enviar_imagem_fn=enviar_img_mock,
        )

        with patch.object(alerta_diario_promocoes_service, "iniciar_loop_alerta_diario", side_effect=loop_fake):
            async with app.router.lifespan_context(app):
                self.assertTrue(app.state.alerta_diario_disparo_real)
                task = app.state.alerta_diario_task
                self.assertIsNotNone(task)
                self.assertFalse(task.done())
                await asyncio.wait_for(loop_iniciado.wait(), timeout=2.0)

            # Ao sair do lifespan: task encerrada ANTES do dispose, sem vazar!
            self.assertTrue(task.done())
            self.assertIsNone(app.state.alerta_diario_task)
            self.assertEqual(eventos, [("iniciado", True, True, True), ("encerrado_limpo",), ("dispose",)])

        # Valida também os adaptadores padrão com mocks isolados (sem rede real)
        esperado = ResultadoEnvioWhatsApp(EstadoEnvioWhatsApp.ACEITO, status_http=201)
        detalhada_mock = AsyncMock(return_value=esperado)
        with patch.object(whatsapp_service, "enviar_mensagem_detalhada", new=detalhada_mock):
            res = await _enviar_whatsapp_padrao("5573991112233", "Mensagem teste")
        self.assertEqual(res, esperado)
        detalhada_mock.assert_awaited_once_with("5573991112233", "Mensagem teste")

        img_detalhada_mock = AsyncMock(return_value=esperado)
        with patch.object(whatsapp_service, "enviar_imagem_detalhada", new=img_detalhada_mock):
            res_img = await _enviar_imagem_padrao("5573991112233", b"\x89PNGteste", "Legenda teste")
        self.assertEqual(res_img, esperado)
        img_detalhada_mock.assert_awaited_once_with("5573991112233", b"\x89PNGteste", "Legenda teste")

    async def test_05_contexto_empacota_alerta_diario_sem_env_e_limpa_diretorio(self):
        import preparar_promocoes_8003

        with tempfile.TemporaryDirectory(prefix="barbearia-ctx-teste-") as tmp_root:
            buf = io.StringIO()
            with patch.dict(os.environ, {"LOCALAPPDATA": tmp_root}), patch("sys.stdout", buf):
                preparar_promocoes_8003.contexto()
            info = json.loads(buf.getvalue().strip())
            destino = Path(info["contexto"])
            try:
                self.assertTrue(destino.is_dir())
                manifest = json.loads((destino / "fontes.sha256.json").read_text(encoding="utf-8"))
                for esperado in (
                    "migrar_alerta_diario_promocoes.py",
                    "app/models/alerta_diario_promocao.py",
                    "app/services/alerta_diario_promocoes_service.py",
                    "app/services/banner_promocoes_service.py",
                    "app/static/img/logo_barbearia.png",
                    "app/static/img/banner_fundo_barbearia.jpg",
                    "app/static/fonts/PlayfairDisplay-Bold.ttf",
                    "app/static/fonts/Montserrat-Regular.ttf",
                    "app/static/fonts/Montserrat-SemiBold.ttf",
                    "app/static/fonts/Montserrat-Bold.ttf",
                    "app/static/fonts/Montserrat-ExtraBold.ttf",
                    "promocoes_8003_app.py",
                ):
                    self.assertIn(esperado, manifest)
                    self.assertTrue((destino / esperado).is_file(), f"Ausente no contexto: {esperado}")

                dockerfile = (destino / "Dockerfile").read_text(encoding="utf-8")
                self.assertIn("migrar_alerta_diario_promocoes.py", dockerfile)
                self.assertIn("promocoes_8003_app.py", dockerfile)

                # Nenhum arquivo .env no contexto nem no manifesto
                arquivos = [p.name.lower() for p in destino.rglob("*") if p.is_file()]
                self.assertFalse(any(nome == ".env" or nome.endswith(".env") for nome in arquivos))
                self.assertFalse(any(".env" in k.lower() for k in manifest))
            finally:
                if destino.exists():
                    shutil.rmtree(destino)

    async def test_06_compose_candidato_opcao_a_valido_e_disparo_real_desligado(self):
        compose_novo = (ROOT / "compose.alerta-diario-8003.preparacao.yaml").read_text(encoding="utf-8")
        self.assertIn("image: barbearia-alerta-diario-8003:candidata", compose_novo)
        self.assertIn('PROMOCOES_8003_ATIVAR: "1"', compose_novo)
        self.assertIn('PROMOCOES_8003_AUTOMACOES: "0"', compose_novo)
        self.assertIn('PROMOCOES_8003_CONTINGENCIA: "0"', compose_novo)
        self.assertIn('PROMOCOES_8003_ALERTA_DIARIO: "1"', compose_novo)
        self.assertIn('PROMOCOES_8003_ALERTA_DIARIO_DISPARO_REAL: "0"', compose_novo)

        # Rollback das 22 tabelas permanece intocado
        compose_anterior = (ROOT / "compose.promocoes-8003.preparacao.yaml").read_text(encoding="utf-8")
        self.assertNotIn("PROMOCOES_8003_ALERTA_DIARIO", compose_anterior)

    async def test_07_reverter_restaura_exatamente_22_tabelas_integras(self):
        from migrar_promocoes_8003 import validar_instalacao
        from migrar_alerta_diario_promocoes import (
            estado_estrutura_alerta_diario,
            reverter,
            validar_instalacao_alerta_diario,
        )

        await self._instalar_24()
        async with self.engine.connect() as conn:
            await validar_instalacao_alerta_diario(conn)
            self.assertEqual(len(await conn.run_sync(lambda c: inspect(c).get_table_names())), 24)

        async with self.engine.begin() as conn:
            await reverter(conn, autorizado=True)

        async with self.engine.connect() as conn:
            await validar_instalacao(conn)
            self.assertEqual(await estado_estrutura_alerta_diario(conn), "ausente")
            self.assertEqual(len(await conn.run_sync(lambda c: inspect(c).get_table_names())), 22)


class AlertaDiario8003SQLiteTests(AlertaDiario8003Cases, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await base.PaymentRollbackTests.asyncSetUp(self)
        async with self.engine.connect() as conn:
            await conn.execute(text("PRAGMA foreign_keys=ON"))
            await conn.commit()


if __name__ == "__main__":
    unittest.main()
