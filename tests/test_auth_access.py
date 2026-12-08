"""Testes isolados: sem lifespan, banco real, logs reais ou rede externa."""
from exclusoes_test_support import excluir_com_csrf

import ast
import base64
import importlib
import inspect
import json
import os
from pathlib import Path
import socket
import unittest
from unittest.mock import AsyncMock, Mock, patch

from fastapi import HTTPException
from fastapi.routing import APIRoute
import httpx
from itsdangerous import TimestampSigner

ORIGINAL_CONNECT = socket.socket.connect


def isolated_connect(sock, address):
    caller = inspect.currentframe().f_back.f_code
    # No Windows, asyncio usa socketpair local para seu canal interno.
    if (
        caller.co_filename == socket.__file__
        and caller.co_name in ("socketpair", "_fallback_socketpair")
        and isinstance(address, tuple)
        and address
        and address[0] in ("127.0.0.1", "::1")
    ):
        return ORIGINAL_CONNECT(sock, address)
    raise AssertionError("Conexão externa proibida nos testes")


TEST_KEY = "chave-ficticia-exclusiva-dos-testes"
application = None
database = None
audit = None
module_patches = []


def setUpModule():
    global application, database, audit
    # Variáveis alteradas somente no processo de teste; nenhum .env é carregado.
    replacements = {
        "DATABASE_URL": "sqlite+aiosqlite:///:memory:",
        "SECRET_KEY": TEST_KEY,
        "ADMIN_PASSWORD": "admin-ficticio",
        "RECEPCAO_PASSWORD": "recepcao-ficticia",
        "SUPER_ADMIN_PASSWORD": "super-ficticio",
        "EVOLUTION_API_KEY": "sem-credencial-real",
        "EVOLUTION_API_URL": "http://whatsapp.invalid",
        "EVOLUTION_INSTANCE_NAME": "teste",
        "INSTANCE_NAME": "teste",
        "BASE_URL": "http://testserver",
    }
    for protection in (
        patch.dict(os.environ, replacements),
        patch.object(socket.socket, "connect", isolated_connect),
        patch("socket.create_connection", side_effect=AssertionError("Rede proibida")),
        patch("app.core.logging_config.setup_logging"),
    ):
        protection.start()
        module_patches.append(protection)
        unittest.addModuleCleanup(protection.stop)
    # Não inicia servidor nem executa o lifespan que cria tabelas e robôs.
    application = importlib.import_module("app.main").app
    database = importlib.import_module("app.database")
    audit = importlib.import_module("app.routers.auditoria")


def session_cookie(session):
    payload = base64.b64encode(json.dumps(session).encode())
    return TimestampSigner(TEST_KEY).sign(payload).decode()


def protected_routes():
    for route in application.routes:
        if not isinstance(route, APIRoute):
            continue
        calls = {item.call.__name__ for item in route.dependant.dependencies}
        if calls & {
            "require_staff_page", "require_staff_api",
            "require_notifications_access", "require_audit_access", "require_blocks_access",
        }:
            yield route


def concrete_path(route):
    path = route.path
    for name in route.param_convertors:
        path = path.replace("{" + name + "}", "1")
    return path


class AccessTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.db_calls = 0

        async def forbid_database():
            self.db_calls += 1
            raise AssertionError("Banco não deve ser acessado")

        application.dependency_overrides[database.get_db] = forbid_database
        self.audit_query = AsyncMock(return_value=[])
        self.query_patch = patch.object(audit, "buscar_auditoria", self.audit_query)
        self.query_patch.start()
        self.audit_summary = AsyncMock(return_value={})
        self.summary_patch = patch.object(audit, "resumir_auditoria", self.audit_summary)
        self.summary_patch.start()
        self.path_probe = Mock(return_value=False)
        self.path_patch = patch.object(audit.Path, "exists", self.path_probe)
        self.path_patch.start()
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=application),
            base_url="http://testserver",
            follow_redirects=False,
        )

    async def asyncTearDown(self):
        await self.client.aclose()
        application.dependency_overrides.clear()
        self.query_patch.stop()
        self.summary_patch.stop()
        self.path_patch.stop()

    def set_session(self, data):
        self.client.cookies.clear()
        if data is not None:
            self.client.cookies.set("session", session_cookie(data))

    async def test_all_protected_methods_reject_invalid_sessions_before_effects(self):
        routes = list(protected_routes())
        self.assertGreaterEqual(len(routes), 40)
        invalid_sessions = (
            None,
            {"cliente_id": 1, "cliente_nome": "Cliente fictício"},
            {"is_logged": False, "user_role": "admin"},
            {"is_logged": True, "user_role": "desconhecido"},
            {"user_role": "admin"},
            {"is_logged": "true", "user_role": "admin"},
        )
        for session in invalid_sessions:
            self.set_session(session)
            for route in routes:
                path = concrete_path(route)
                for method in route.methods:
                    with self.subTest(session=session, method=method, path=path):
                        response = await self.client.request(method, path)
                        is_api = path.startswith(("/api/", "/notificacoes/api/"))
                        self.assertEqual(response.status_code, 401 if is_api else 303)
                        if not is_api:
                            self.assertEqual(response.headers["location"], "/login")
        self.assertEqual(self.db_calls, 0)
        self.audit_query.assert_not_awaited()
        self.audit_summary.assert_not_awaited()
        self.path_probe.assert_not_called()

    async def test_staff_can_reach_protected_business_layer(self):
        # O marcador prova a passagem pela autorização sem executar negócio.
        async def database_marker():
            self.db_calls += 1
            raise HTTPException(status_code=418, detail="Banco simulado")

        application.dependency_overrides[database.get_db] = database_marker
        paths = (
            "/agendamentos", "/cadastrar-cliente",
            "/api/clientes/", "/api/agendamentos/",
            "/notificacoes/api/notificacoes",
        )
        for role in ("recepcao", "admin", "super_admin"):
            self.set_session({"is_logged": True, "user_role": role})
            for path in paths:
                with self.subTest(role=role, path=path):
                    response = await self.client.get(path)
                    self.assertEqual(response.status_code, 418)
        self.assertEqual(self.db_calls, len(paths) * 3)

    async def test_reception_cannot_read_audit_or_download_logs(self):
        self.set_session({"is_logged": True, "user_role": "recepcao"})
        for path in ("/auditoria", "/auditoria/download/app"):
            response = await self.client.get(path)
            self.assertEqual(response.status_code, 403)
        self.assertEqual(self.db_calls, 0)
        self.audit_query.assert_not_awaited()
        self.audit_summary.assert_not_awaited()
        self.path_probe.assert_not_called()

    async def test_admin_and_super_admin_keep_audit_access(self):
        async def fake_database():
            yield object()

        application.dependency_overrides[database.get_db] = fake_database
        for role in ("admin", "super_admin"):
            self.set_session({"is_logged": True, "user_role": role})
            response = await self.client.get("/auditoria")
            self.assertEqual(response.status_code, 200)
            self.assertIn("Auditoria de Agendamentos", response.text)
            response = await self.client.get("/auditoria/download/app")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json(), {"erro": "Arquivo não encontrado"})
        self.assertEqual(self.audit_query.await_count, 2)
        self.assertEqual(self.path_probe.call_count, 2)

    async def test_login_client_and_health_remain_public(self):
        self.set_session(None)
        for path in ("/login", "/cliente", "/health"):
            response = await self.client.get(path)
            self.assertEqual(response.status_code, 200)
        response = await self.client.get("/home")
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers["location"], "/login")
        self.assertEqual(self.db_calls, 0)

    async def test_invalid_cookie_is_rejected(self):
        self.client.cookies.set("session", "cookie-invalido")
        response = await self.client.get("/api/clientes/")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(self.db_calls, 0)

    async def test_only_administrative_routers_receive_guards(self):
        tree = ast.parse(Path("app/main.py").read_text(encoding="utf-8-sig"))
        guarded = set()
        public = set()
        for node in ast.walk(tree):
            if (isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "include_router"):
                router = node.args[0].value.id
                if any(kw.arg == "dependencies" for kw in node.keywords):
                    guarded.add(router)
                else:
                    public.add(router)
        self.assertEqual(guarded, {
            "agenda", "cadastros", "relatorios", "admin_config", "admin_bloqueios",
            "notificacoes", "auditoria", "api_clientes", "api_agendamentos",
        })
        self.assertEqual(public, {"auth", "cliente_publico", "fila_espera"})




class PaymentRollbackTests(unittest.IsolatedAsyncioTestCase):
    """Exercita rota, serviço e get_db reais com SQLite descartável em memória."""

    async def asyncSetUp(self):
        from datetime import date, time
        from decimal import Decimal
        from sqlalchemy import insert
        from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
        from app.models import Agendamento, Barbeiro, Cliente, Produto, Servico
        from app.models.produto import agendamento_produto

        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        self.addAsyncCleanup(self.engine.dispose)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.engine.begin() as conn:
            await conn.run_sync(database.Base.metadata.create_all)
        async with self.sessions() as db:
            cliente = Cliente(id=1, nome="Cliente fictício", telefone="5500000000000",
                              data_nascimento=date(2000, 1, 1))
            barbeiro = Barbeiro(id=1, nome="Profissional fictício", telefone="5500000000001")
            original = Servico(id=1, nome="Serviço original", preco=Decimal("20"),
                               duracao_minutos=20)
            novo = Servico(id=2, nome="Serviço novo", preco=Decimal("40"),
                           duracao_minutos=45)
            db.add_all([cliente, barbeiro, original, novo,
                        Produto(id=1, nome="Produto disponível", preco=Decimal("15"), estoque=5),
                        Produto(id=2, nome="Produto esgotado", preco=Decimal("10"), estoque=0)])
            db.add(Agendamento(id=1, cliente=cliente, barbeiro=barbeiro,
                               data=date(2030, 1, 2), hora=time(9), duracao_minutos=20,
                               pago=False, is_confirmed=False, servicos=[original]))
            await db.flush()
            await db.execute(insert(agendamento_produto).values(
                agendamento_id=1, produto_id=1, quantidade=1))
            await db.commit()
        # Mantém o get_db verdadeiro, incluindo seu commit após o endpoint.
        self.session_patch = patch.object(database, "AsyncSessionLocal", self.sessions)
        self.session_patch.start()
        self.addCleanup(self.session_patch.stop)
        application.dependency_overrides.clear()
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=application),
            base_url="http://testserver", follow_redirects=False)
        self.addAsyncCleanup(self.client.aclose)
        self.client.cookies.set("session", session_cookie(
            {"is_logged": True, "user_role": "admin"}))

    async def snapshot(self):
        from sqlalchemy import select
        from app.models import Agendamento, Produto
        from app.models.produto import agendamento_produto
        from app.models.servico import agendamento_servico

        async with self.sessions() as db:
            agd = await db.get(Agendamento, 1)
            stock = (await db.execute(select(Produto.id, Produto.estoque)
                                     .order_by(Produto.id))).all()
            services = (await db.execute(select(agendamento_servico)
                                        .order_by(agendamento_servico.c.servico_id))).all()
            products = (await db.execute(select(agendamento_produto)
                                        .order_by(agendamento_produto.c.produto_id))).all()
            return {
                "pago": agd.pago, "confirmado": agd.is_confirmed,
                "duracao": agd.duracao_minutos, "estoque": [tuple(row) for row in stock],
                "servicos": [tuple(row) for row in services],
                "produtos": [tuple(row) for row in products],
            }

    async def pay(self, product_ids="1", quantities="2"):
        return await self.client.post("/confirmar-pagamento/1", data={
            "servico": "2", "produto_id": product_ids, "quantidade": quantities,
        })

    async def test_insufficient_stock_rolls_back_all_changes(self):
        before = await self.snapshot()
        response = await self.pay(["1", "2"], ["2", "1"])
        self.assertEqual(response.status_code, 303)
        self.assertIn("erro=", response.headers["location"])
        self.assertEqual(await self.snapshot(), before)

    async def test_missing_product_rolls_back_all_changes(self):
        before = await self.snapshot()
        response = await self.pay(["1", "999"], ["2", "1"])
        self.assertEqual(response.status_code, 303)
        self.assertIn("erro=", response.headers["location"])
        self.assertEqual(await self.snapshot(), before)

    async def test_unexpected_failure_rolls_back_all_changes(self):
        from sqlalchemy import event

        def fail_product_insert(conn, cursor, statement, parameters, context, executemany):
            if statement.lstrip().startswith("INSERT INTO agendamento_produto"):
                raise RuntimeError("Falha simulada no pagamento")

        before = await self.snapshot()
        event.listen(self.engine.sync_engine, "before_cursor_execute", fail_product_insert)
        try:
            response = await self.pay()
        finally:
            event.remove(self.engine.sync_engine, "before_cursor_execute", fail_product_insert)
        self.assertEqual(response.status_code, 303)
        self.assertIn("erro=", response.headers["location"])
        self.assertEqual(await self.snapshot(), before)

    async def test_success_preserves_charge_and_stock_behavior(self):
        response = await self.pay()
        self.assertEqual(response.status_code, 303)
        from urllib.parse import unquote
        self.assertIn("Total: R$ 70.00", unquote(response.headers["location"]))
        self.assertEqual(await self.snapshot(), {
            "pago": True, "confirmado": True, "duracao": 45,
            "estoque": [(1, 3), (2, 0)],
            "servicos": [(1, 2)], "produtos": [(1, 1, 2)],
        })

    async def test_repeated_payment_does_not_reduce_stock_again(self):
        await self.pay()
        before = await self.snapshot()
        response = await self.pay()
        self.assertEqual(response.status_code, 303)
        self.assertIn("erro=", response.headers["location"])
        self.assertEqual(await self.snapshot(), before)




class AdminEditTests(unittest.IsolatedAsyncioTestCase):
    """Valida edição pela rota real, sem tocar no SQLite usado pelo navegador."""

    async def asyncSetUp(self):
        await PaymentRollbackTests.asyncSetUp(self)
        from datetime import date, time
        from app.models import Agendamento, Barbeiro
        async with self.sessions() as db:
            db.add(Barbeiro(id=2, nome="Outro profissional fictício", telefone="5500000000002"))
            db.add(Agendamento(id=2, cliente_id=1, barbeiro_id=1,
                               data=date(2030, 1, 2), hora=time(9, 40),
                               duracao_minutos=20, pago=False, is_confirmed=False))
            await db.commit()

    async def state(self):
        from sqlalchemy import select
        from app.models import Agendamento
        from app.models.servico import agendamento_servico
        async with self.sessions() as db:
            agd = await db.get(Agendamento, 1)
            ids = (await db.execute(select(agendamento_servico.c.servico_id).where(
                agendamento_servico.c.agendamento_id == 1).order_by(
                    agendamento_servico.c.servico_id))).scalars().all()
            return (agd.cliente_id, agd.barbeiro_id, agd.data.isoformat(),
                    agd.hora.strftime("%H:%M"), agd.duracao_minutos, list(ids))

    async def edit(self, **changes):
        data = {"cliente": "1", "barbeiro": "1", "data": "2030-01-02",
                "hora": "09:00", "servico": "1"}
        data.update(changes)
        return await self.client.post("/editar-agendamento/1", data=data)

    async def test_longer_service_is_rejected_when_it_overlaps_next_booking(self):
        before = await self.state()
        response = await self.edit(servico="2")
        self.assertEqual(response.status_code, 303)
        self.assertIn("erro=", response.headers["location"])
        self.assertEqual(await self.state(), before)

    async def test_time_overlap_is_rejected_without_changing_booking(self):
        before = await self.state()
        response = await self.edit(hora="09:30")
        self.assertEqual(response.status_code, 303)
        self.assertIn("erro=", response.headers["location"])
        self.assertEqual(await self.state(), before)

    async def test_multiple_services_recalculate_duration_and_notify(self):
        from sqlalchemy import select
        from app.models.notificacao import Notificacao
        from app.models.auditoria import AuditoriaAgendamento
        response = await self.edit(hora="08:00", servico=["1", "2"])
        self.assertEqual(response.status_code, 303)
        self.assertNotIn("erro=", response.headers["location"])
        self.assertEqual(await self.state(), (1, 1, "2030-01-02", "08:00", 65, [1, 2]))
        async with self.sessions() as db:
            notification = (await db.execute(select(Notificacao))).scalars().one()
            self.assertIn("Serviço original", notification.mensagem)
            self.assertIn("Serviço novo", notification.mensagem)
            audit_entry = (await db.execute(select(AuditoriaAgendamento))).scalars().one()
            self.assertEqual(audit_entry.acao, "editado")

    async def test_own_booking_does_not_conflict_with_itself(self):
        response = await self.edit()
        self.assertEqual(response.status_code, 303)
        self.assertNotIn("erro=", response.headers["location"])
        self.assertEqual(await self.state(), (1, 1, "2030-01-02", "09:00", 20, [1]))

    async def test_other_barber_can_use_same_interval(self):
        response = await self.edit(barbeiro="2", hora="09:40", servico="2")
        self.assertEqual(response.status_code, 303)
        self.assertNotIn("erro=", response.headers["location"])
        self.assertEqual(await self.state(), (1, 2, "2030-01-02", "09:40", 45, [2]))

    async def test_sunday_and_out_of_hours_remain_allowed_for_staff(self):
        # 06/01/2030 é domingo. A edição administrativa mantém sua exceção.
        response = await self.edit(data="2030-01-06", hora="22:00", servico="2")
        self.assertEqual(response.status_code, 303)
        self.assertNotIn("erro=", response.headers["location"])
        self.assertEqual(await self.state(), (1, 1, "2030-01-06", "22:00", 45, [2]))

    async def test_adjacent_intervals_remain_allowed(self):
        response = await self.edit(hora="09:20")
        self.assertEqual(response.status_code, 303)
        self.assertNotIn("erro=", response.headers["location"])

    async def test_write_failure_preserves_original_fields_and_services(self):
        from sqlalchemy import event
        before = await self.state()

        def fail_service_insert(conn, cursor, statement, parameters, context, executemany):
            if statement.lstrip().startswith("INSERT INTO agendamento_servico"):
                raise RuntimeError("Falha fictícia na edição")

        event.listen(self.engine.sync_engine, "before_cursor_execute", fail_service_insert)
        try:
            response = await self.edit(hora="08:00", servico="2")
        finally:
            event.remove(self.engine.sync_engine, "before_cursor_execute", fail_service_insert)
        self.assertEqual(response.status_code, 303)
        self.assertIn("erro=", response.headers["location"])
        self.assertEqual(await self.state(), before)




class ApiStaticRoutesTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await AccessTests.asyncSetUp(self)
        result = Mock()
        result.scalars.return_value.all.return_value = []
        result.scalars.return_value.first.return_value = None
        self.fake_db = Mock()
        self.fake_db.execute = AsyncMock(return_value=result)

        async def fake_database():
            yield self.fake_db

        application.dependency_overrides[database.get_db] = fake_database
        self.client.cookies.set("session", session_cookie(
            {"is_logged": True, "user_role": "admin"}))

    async def asyncTearDown(self):
        await AccessTests.asyncTearDown(self)

    async def test_today_and_week_reach_their_list_handlers(self):
        for path in ("/api/agendamentos/hoje", "/api/agendamentos/semana"):
            with self.subTest(path=path):
                response = await self.client.get(path)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json(), [])
        self.assertEqual(self.fake_db.execute.await_count, 2)

    async def test_numeric_id_keeps_detail_behavior(self):
        response = await self.client.get("/api/agendamentos/123")
        self.assertEqual(response.status_code, 404)
        self.assertIn("123", response.json()["detail"])

    async def test_today_and_week_still_require_admin_session(self):
        self.client.cookies.clear()
        for path in ("/api/agendamentos/hoje", "/api/agendamentos/semana"):
            response = await self.client.get(path)
            self.assertEqual(response.status_code, 401)
        self.fake_db.execute.assert_not_awaited()




class ApiSerializationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await PaymentRollbackTests.asyncSetUp(self)
        from datetime import date
        from sqlalchemy import update
        from app.models import Agendamento, Barbeiro, Cliente
        async with self.sessions() as db:
            await db.execute(update(Agendamento).values(data=date.today()))
            db.add_all([
                Cliente(id=2, nome="Outro cliente fictício", telefone="5500000000002",
                        data_nascimento=date(1995, 2, 1)),
                Barbeiro(id=2, nome="Outro barbeiro fictício", telefone="5500000000003"),
            ])
            await db.commit()

    def assert_payload(self, payload, *, cliente=1, barbeiro=1, servicos=None, produtos=None):
        self.assertEqual(set(payload), {
            "id", "cliente_id", "barbeiro_id", "data", "hora", "servico_ids",
            "produto_ids", "pago", "is_confirmed", "duracao_minutos",
            "cliente", "barbeiro", "servicos",
        })
        self.assertEqual(payload["cliente_id"], cliente)
        self.assertEqual(payload["cliente"]["id"], cliente)
        self.assertEqual(payload["barbeiro_id"], barbeiro)
        self.assertEqual(payload["barbeiro"]["id"], barbeiro)
        self.assertEqual(payload["servico_ids"], [1] if servicos is None else servicos)
        self.assertEqual([s["id"] for s in payload["servicos"]], payload["servico_ids"])
        self.assertEqual(payload["produto_ids"], [1] if produtos is None else produtos)
        self.assertNotIn("_sa_instance_state", json.dumps(payload))
        self.assertNotIn("agendamentos", payload["cliente"])
        self.assertNotIn("admin_senha", json.dumps(payload))

    async def test_detail_serializes_real_relationships(self):
        response = await self.client.get("/api/agendamentos/1")
        self.assertEqual(response.status_code, 200)
        self.assert_payload(response.json())
        self.assertEqual(response.json()["cliente"]["nome"], "Cliente fictício")
        self.assertEqual(response.json()["servicos"][0]["nome"], "Serviço original")

    async def test_all_list_routes_return_populated_json(self):
        from datetime import date
        for path in (
            "/api/agendamentos/", "/api/agendamentos/cliente/1",
            "/api/agendamentos/barbeiro/1?data=" + date.today().isoformat(),
            "/api/agendamentos/hoje", "/api/agendamentos/semana",
        ):
            with self.subTest(path=path):
                response = await self.client.get(path)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(len(response.json()), 1)
                self.assert_payload(response.json()[0])

    async def test_created_booking_returns_complete_json(self):
        response = await self.client.post("/api/agendamentos/", json={
            "cliente_id": 1, "barbeiro_id": 1, "data": "2035-01-03",
            "hora": "08:30", "servico_ids": [2],
        })
        self.assertEqual(response.status_code, 201)
        self.assert_payload(response.json(), servicos=[2], produtos=[])
        self.assertEqual(response.json()["duracao_minutos"], 45)

    async def test_updated_foreign_keys_refresh_nested_data(self):
        response = await self.client.put("/api/agendamentos/1", json={
            "cliente_id": 2, "barbeiro_id": 2,
        })
        self.assertEqual(response.status_code, 200)
        self.assert_payload(response.json(), cliente=2, barbeiro=2)
        self.assertEqual(response.json()["cliente"]["nome"], "Outro cliente fictício")
        self.assertEqual(response.json()["barbeiro"]["nome"], "Outro barbeiro fictício")

    async def test_paid_booking_returns_updated_services_and_products(self):
        response = await self.client.post("/api/agendamentos/1/pagar", params={
            "servico_ids": 2, "produtos_qtd": json.dumps({"1": 2}),
        })
        self.assertEqual(response.status_code, 200)
        self.assert_payload(response.json(), servicos=[2])
        self.assertTrue(response.json()["pago"])
        self.assertEqual((await PaymentRollbackTests.snapshot(self))["estoque"], [(1, 3), (2, 0)])

    async def test_empty_associations_remain_empty_arrays(self):
        from sqlalchemy import delete
        from app.models.produto import agendamento_produto
        from app.models.servico import agendamento_servico
        async with self.sessions() as db:
            await db.execute(delete(agendamento_produto))
            await db.execute(delete(agendamento_servico))
            await db.commit()
        response = await self.client.get("/api/agendamentos/1")
        self.assertEqual(response.status_code, 200)
        self.assert_payload(response.json(), servicos=[], produtos=[])




class ApiUpdateTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await AdminEditTests.asyncSetUp(self)

    async def state(self):
        return await AdminEditTests.state(self)

    async def test_time_conflict_returns_409_and_preserves_data(self):
        before = await self.state()
        response = await self.client.put("/api/agendamentos/1", json={"hora": "09:30"})
        self.assertEqual(response.status_code, 409)
        self.assertEqual(await self.state(), before)

    async def test_services_alone_can_cause_conflict(self):
        before = await self.state()
        response = await self.client.put("/api/agendamentos/1", json={"servico_ids": [2]})
        self.assertEqual(response.status_code, 409)
        self.assertEqual(await self.state(), before)

    async def test_services_and_time_use_final_combined_state(self):
        response = await self.client.put("/api/agendamentos/1", json={
            "hora": "08:00", "servico_ids": [1, 2, 2],
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["duracao_minutos"], 65)
        self.assertEqual(response.json()["servico_ids"], [1, 2])
        self.assertEqual(await self.state(), (1, 1, "2030-01-02", "08:00", 65, [1, 2]))

    async def test_own_booking_does_not_conflict_with_itself(self):
        before = await self.state()
        response = await self.client.put("/api/agendamentos/1", json={})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(await self.state(), before)

    async def test_other_barber_can_use_same_interval(self):
        response = await self.client.put("/api/agendamentos/1", json={
            "hora": "09:40", "barbeiro_id": 2, "servico_ids": [2],
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["barbeiro"]["id"], 2)
        self.assertEqual(response.json()["duracao_minutos"], 45)

    async def test_duration_only_is_checked_for_conflict(self):
        before = await self.state()
        response = await self.client.put("/api/agendamentos/1", json={"duracao_minutos": 45})
        self.assertEqual(response.status_code, 409)
        self.assertEqual(await self.state(), before)

    async def test_manual_longer_duration_is_preserved_when_it_fits(self):
        response = await self.client.put("/api/agendamentos/1", json={
            "hora": "08:00", "duracao_minutos": 80,
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["duracao_minutos"], 80)
        self.assertEqual(response.json()["servico_ids"], [1])

    async def test_invalid_or_too_short_duration_is_rejected(self):
        before = await self.state()
        for duration in (0, -5, 10):
            with self.subTest(duration=duration):
                response = await self.client.put("/api/agendamentos/1", json={
                    "hora": "08:00", "duracao_minutos": duration,
                })
                self.assertEqual(response.status_code, 422)
                self.assertEqual(await self.state(), before)

    async def test_unknown_services_are_rejected_before_writing(self):
        before = await self.state()
        response = await self.client.put("/api/agendamentos/1", json={
            "hora": "08:00", "servico_ids": [1, 999],
        })
        self.assertEqual(response.status_code, 422)
        self.assertEqual(await self.state(), before)

    async def test_unknown_customer_or_barber_is_rejected(self):
        before = await self.state()
        for field in ("cliente_id", "barbeiro_id"):
            with self.subTest(field=field):
                response = await self.client.put("/api/agendamentos/1", json={field: 999})
                self.assertEqual(response.status_code, 404)
                self.assertEqual(await self.state(), before)

    async def test_write_failure_rolls_back_fields_and_services(self):
        from sqlalchemy import event
        before = await self.state()

        def fail_insert(conn, cursor, statement, parameters, context, executemany):
            if statement.lstrip().startswith("INSERT INTO agendamento_servico"):
                raise RuntimeError("Falha fictícia na atualização da API")

        event.listen(self.engine.sync_engine, "before_cursor_execute", fail_insert)
        try:
            with self.assertRaises(RuntimeError):
                await self.client.put("/api/agendamentos/1", json={
                    "hora": "08:00", "servico_ids": [2],
                })
        finally:
            event.remove(self.engine.sync_engine, "before_cursor_execute", fail_insert)
        self.assertEqual(await self.state(), before)




class ApiPaymentGuardTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await PaymentRollbackTests.asyncSetUp(self)

    async def snapshot(self):
        return await PaymentRollbackTests.snapshot(self)

    async def pay_api(self):
        return await self.client.post("/api/agendamentos/1/pagar", params={
            "servico_ids": 1, "produtos_qtd": json.dumps({"1": 2}),
        })

    async def test_put_cannot_confirm_payment_or_apply_other_changes(self):
        before = await self.snapshot()
        response = await self.client.put("/api/agendamentos/1", json={
            "pago": True, "hora": "08:00", "servico_ids": [2],
        })
        self.assertEqual(response.status_code, 409)
        self.assertIn("/pagar", response.json()["detail"])
        self.assertEqual(await self.snapshot(), before)
        from app.models import Agendamento
        async with self.sessions() as db:
            self.assertEqual((await db.get(Agendamento, 1)).hora.strftime("%H:%M"), "09:00")

    async def test_put_cannot_reopen_paid_booking_and_allow_second_charge(self):
        response = await self.pay_api()
        self.assertEqual(response.status_code, 200)
        before = await self.snapshot()
        response = await self.client.put("/api/agendamentos/1", json={"pago": False})
        self.assertEqual(response.status_code, 409)
        self.assertEqual(await self.snapshot(), before)
        response = await self.pay_api()
        self.assertEqual(response.status_code, 400)
        self.assertEqual(await self.snapshot(), before)

    async def test_same_unpaid_status_allows_regular_edit(self):
        response = await self.client.put("/api/agendamentos/1", json={
            "pago": False, "hora": "08:00",
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["pago"])
        self.assertEqual(response.json()["hora"], "08:00:00")
        self.assertEqual((await self.snapshot())["estoque"], [(1, 5), (2, 0)])

    async def test_same_paid_status_cannot_edit_closed_booking(self):
        self.assertEqual((await self.pay_api()).status_code, 200)
        before = await self.snapshot()
        response = await self.client.put("/api/agendamentos/1", json={
            "pago": True, "hora": "08:00",
        })
        self.assertEqual(response.status_code, 409)
        self.assertEqual(await self.snapshot(), before)

    async def test_product_changes_cannot_bypass_quantity_and_stock_flow(self):
        before = await self.snapshot()
        for product_ids in ([], [2], [1, 2]):
            with self.subTest(product_ids=product_ids):
                response = await self.client.put("/api/agendamentos/1", json={
                    "produto_ids": product_ids, "hora": "08:00",
                })
                self.assertEqual(response.status_code, 409)
                self.assertIn("/pagar", response.json()["detail"])
                self.assertEqual(await self.snapshot(), before)

    async def test_unchanged_products_remain_accepted(self):
        before = await self.snapshot()
        response = await self.client.put("/api/agendamentos/1", json={"produto_ids": [1]})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(await self.snapshot(), before)

    async def test_paid_services_cannot_be_replaced_outside_payment(self):
        self.assertEqual((await self.pay_api()).status_code, 200)
        before = await self.snapshot()
        response = await self.client.put("/api/agendamentos/1", json={"servico_ids": [2]})
        self.assertEqual(response.status_code, 409)
        self.assertEqual(await self.snapshot(), before)

    async def test_payment_endpoint_still_confirms_and_reduces_stock(self):
        # A tentativa via PUT é recusada, mas a confirmação oficial continua válida.
        self.assertEqual((await self.client.put("/api/agendamentos/1", json={"pago": True})).status_code, 409)
        response = await self.pay_api()
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["pago"])
        self.assertTrue(response.json()["is_confirmed"])
        self.assertEqual(response.json()["produto_ids"], [1])
        self.assertEqual((await self.snapshot())["estoque"], [(1, 3), (2, 0)])




class PaidBookingLockTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await PaymentRollbackTests.asyncSetUp(self)
        response = await self.client.post("/api/agendamentos/1/pagar", params={
            "servico_ids": 1, "produtos_qtd": json.dumps({"1": 2}),
        })
        self.assertEqual(response.status_code, 200)

    async def state(self):
        from sqlalchemy import select, func
        from app.models import Agendamento
        from app.models.notificacao import Notificacao
        from app.models.auditoria import AuditoriaAgendamento
        state = await PaymentRollbackTests.snapshot(self)
        async with self.sessions() as db:
            agd = await db.get(Agendamento, 1)
            state["identificacao"] = (agd.cliente_id, agd.barbeiro_id, str(agd.data), str(agd.hora))
            state["notificacoes"] = (await db.execute(select(func.count(Notificacao.id)))).scalar_one()
            state["auditorias"] = (await db.execute(select(func.count(AuditoriaAgendamento.id)))).scalar_one()
        return state

    async def test_admin_edit_form_and_post_are_blocked(self):
        before = await self.state()
        for role in ("admin", "super_admin", "recepcao"):
            self.client.cookies.set("session", session_cookie({"is_logged": True, "user_role": role}))
            response = await self.client.get("/editar-agendamento/1")
            self.assertEqual(response.status_code, 303)
            self.assertIn("erro=", response.headers["location"])
            response = await self.client.post("/editar-agendamento/1", data={
                "cliente": "1", "barbeiro": "1", "data": "2030-01-02",
                "hora": "08:00", "servico": "2",
            })
            self.assertEqual(response.status_code, 303)
            self.assertIn("erro=", response.headers["location"])
            self.assertEqual(await self.state(), before)

    async def test_admin_and_api_deletion_are_blocked(self):
        before = await self.state()
        response = await excluir_com_csrf(self.client,"/remover-agendamento/1")
        self.assertEqual(response.status_code, 303)
        self.assertIn("erro=", response.headers["location"])
        response = await self.client.delete("/api/agendamentos/1")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(await self.state(), before)

    async def test_api_rejects_every_update_including_noop(self):
        before = await self.state()
        for payload in ({}, {"pago": True}, {"hora": "08:00"}, {"servico_ids": [2]},
                        {"duracao_minutos": 80}, {"cliente_id": 1}, {"produto_ids": [1]}):
            with self.subTest(payload=payload):
                response = await self.client.put("/api/agendamentos/1", json=payload)
                self.assertEqual(response.status_code, 409)
                self.assertEqual(await self.state(), before)

    async def test_paid_cards_do_not_render_edit_or_delete_actions(self):
        response = await self.client.get("/agendamentos?data=2030-01-02")
        self.assertEqual(response.status_code, 200)
        self.assertNotRegex(response.text, r'href="/editar-agendamento/1(?:\?[^"\n]*)?"')
        self.assertNotRegex(response.text, r'href="/remover-agendamento/1(?:\?[^"\n]*)?"')
        self.assertNotRegex(response.text, r'href="/confirmar-pagamento/1(?:\?[^"\n]*)?"')

    async def test_customer_edit_and_cancel_are_blocked(self):
        before = await self.state()
        self.client.cookies.clear()
        self.client.cookies.set("session", session_cookie({"cliente_autenticado": True, "cliente_id": 1, "cliente_nome": "Fictício"}))
        for path in ("/cliente/editar/1", "/cliente/cancelar/1"):
            response = await self.client.get(path)
            self.assertEqual(response.status_code, 303)
        response = await self.client.post("/cliente/editar/1", data={
            "barbeiro": "1", "data": "2030-01-02", "hora": "08:00", "servico": "2",
        })
        self.assertEqual(response.status_code, 303)
        self.assertIn("erro=", response.headers["location"])
        self.assertEqual(await self.state(), before)

    async def test_customer_deletion_cannot_cascade_into_paid_booking(self):
        before = await self.state()
        response = await excluir_com_csrf(self.client,"/excluir-cliente/1")
        self.assertEqual(response.status_code, 303)
        self.assertIn("erro=", response.headers["location"])
        response = await self.client.delete("/api/clientes/1")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(await self.state(), before)

    async def test_service_layer_rejects_edit_and_removal(self):
        from datetime import date, time
        from app.services.agendamento_service import remover_agendamento, atualizar_agendamento
        before = await self.state()
        async with self.sessions() as db:
            with self.assertRaises(ValueError):
                await remover_agendamento(db, 1)
            with self.assertRaises(ValueError):
                await atualizar_agendamento(db, 1, date(2030, 1, 2), time(8), 1, [2])
        self.assertEqual(await self.state(), before)

    async def test_waiting_list_cannot_reschedule_paid_booking(self):
        from datetime import datetime, timedelta
        from app.models import FilaEspera
        self.client.cookies.clear()
        self.client.cookies.set("session", session_cookie({"cliente_autenticado": True, "cliente_id": 1}))
        for index, hour in ((1, 8), (2, 9)):
            async with self.sessions() as db:
                db.add(FilaEspera(id=index, horario_vago=datetime(2030, 1, 2, hour),
                                 cliente_atual_id=1, proximo_cliente_id=1,
                                 status="aguardando", expira_em=datetime.now() + timedelta(minutes=10)))
                await db.commit()
            before = await self.state()
            response = await self.client.post(f"/fila-espera/confirmar/{index}/aceitar")
            self.assertEqual(response.status_code, 303)
            self.assertIn("erro=", response.headers["location"])
            self.assertEqual(await self.state(), before)
            async with self.sessions() as db:
                self.assertEqual((await db.get(FilaEspera, index)).status, "aguardando")

    async def test_unpaid_booking_still_has_actions_and_can_be_deleted(self):
        from datetime import date, time
        from app.models import Agendamento
        async with self.sessions() as db:
            db.add(Agendamento(id=2, cliente_id=1, barbeiro_id=1, data=date(2030, 1, 2),
                               hora=time(12), duracao_minutos=30, pago=False))
            await db.commit()
        response = await self.client.get("/agendamentos?data=2030-01-02")
        self.assertRegex(response.text, r'href="/editar-agendamento/2(?:\?[^"\n]*)?"')
        self.assertRegex(response.text, r'href="/remover-agendamento/2(?:\?[^"\n]*)?"')
        response = await self.client.put("/api/agendamentos/2", json={"hora": "13:00"})
        self.assertEqual(response.status_code, 200)
        response = await self.client.delete("/api/agendamentos/2")
        self.assertEqual(response.status_code, 204)
        self.assertEqual((await self.client.get("/api/agendamentos/1")).status_code, 200)




class CancellationNoticeTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await PaymentRollbackTests.asyncSetUp(self)
        from app.models.notificacao import Notificacao
        async with self.sessions() as db:
            db.add(Notificacao(tipo="agendamento", titulo="Aviso original fictício",
                               agendamento_id=1, lida=False))
            await db.commit()
        self.whatsapp = AsyncMock()
        self.whatsapp_patch = patch(
            "app.routers.cliente_publico.enviar_notificacoes_cancelamento", self.whatsapp)
        self.whatsapp_patch.start()
        self.addCleanup(self.whatsapp_patch.stop)

    def customer_session(self):
        self.client.cookies.clear()
        self.client.cookies.set("session", session_cookie(
            {"cliente_autenticado": True, "cliente_id": 1, "cliente_nome": "Cliente fictício"}))

    async def assert_cancellation_snapshot(self):
        from sqlalchemy import select
        from app.models import Agendamento
        from app.models.notificacao import Notificacao
        async with self.sessions() as db:
            self.assertIsNone(await db.get(Agendamento, 1))
            notices = (await db.execute(select(Notificacao))).scalars().all()
            self.assertEqual(len(notices), 1)
            notice = notices[0]
            self.assertIn("Cancelado", notice.titulo)
            self.assertIn("Cliente fictício", notice.mensagem)
            self.assertIn("Serviço original", notice.mensagem)
            self.assertIsNone(notice.agendamento_id)
            self.assertEqual(notice.data_agendamento, "2030-01-02")
            self.assertEqual(notice.link, "/agendamentos?data=2030-01-02")
            self.assertEqual(json.loads(notice.dados_extra)["agendamento_id"], 1)
            self.assertFalse(notice.lida)
        return notices[0].id

    async def test_admin_cancellation_keeps_notice_and_read_action(self):
        response = await excluir_com_csrf(self.client,"/remover-agendamento/1")
        self.assertEqual(response.status_code, 303)
        notice_id = await self.assert_cancellation_snapshot()
        response = await self.client.get("/notificacoes/api/notificacoes/nao-lidas")
        self.assertEqual(response.json()["count"], 1)
        response = await self.client.post(f"/notificacoes/api/notificacoes/{notice_id}/ler")
        self.assertTrue(response.json()["sucesso"])
        response = await self.client.get("/notificacoes/api/notificacoes/nao-lidas")
        self.assertEqual(response.json()["count"], 0)

    async def test_customer_cancellation_keeps_notice_and_whatsapp_attempt(self):
        self.customer_session()
        response = await excluir_com_csrf(self.client,"/cliente/cancelar/1")
        self.assertEqual(response.status_code, 303)
        await self.assert_cancellation_snapshot()
        self.whatsapp.assert_awaited_once()

    async def test_unsuccessful_admin_delete_does_not_create_cancellation(self):
        from sqlalchemy import select
        from app.models import Agendamento
        from app.models.notificacao import Notificacao
        with patch("app.routers.agenda.remover_agendamento", new=AsyncMock(return_value=False)):
            response = await excluir_com_csrf(self.client,"/remover-agendamento/1")
        self.assertEqual(response.status_code, 303)
        async with self.sessions() as db:
            self.assertIsNotNone(await db.get(Agendamento, 1))
            notices = (await db.execute(select(Notificacao))).scalars().all()
            self.assertEqual([n.titulo for n in notices], ["Aviso original fictício"])

    async def test_failed_customer_delete_does_not_create_cancellation(self):
        from sqlalchemy import event, select
        from app.models import Agendamento
        from app.models.notificacao import Notificacao
        self.customer_session()

        def fail_delete(conn, cursor, statement, parameters, context, executemany):
            if statement.lstrip().startswith("DELETE FROM agendamentos"):
                raise RuntimeError("Exclusão fictícia recusada")

        event.listen(self.engine.sync_engine, "before_cursor_execute", fail_delete)
        try:
            with self.assertRaises(RuntimeError):
                await excluir_com_csrf(self.client,"/cliente/cancelar/1")
        finally:
            event.remove(self.engine.sync_engine, "before_cursor_execute", fail_delete)
        async with self.sessions() as db:
            self.assertIsNotNone(await db.get(Agendamento, 1))
            notices = (await db.execute(select(Notificacao))).scalars().all()
            self.assertEqual([n.titulo for n in notices], ["Aviso original fictício"])
        self.whatsapp.assert_not_awaited()




class ReminderRescheduleTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await PaymentRollbackTests.asyncSetUp(self)
        from sqlalchemy import update
        from app.models import Agendamento
        async with self.sessions() as db:
            await db.execute(update(Agendamento).where(Agendamento.id == 1).values(
                lembrete_24h_enviado=True, lembrete_1h_enviado=True,
                lembrete_30min_enviado=True))
            await db.commit()

    async def flags(self):
        from app.models import Agendamento
        async with self.sessions() as db:
            agd = await db.get(Agendamento, 1)
            return (agd.lembrete_24h_enviado, agd.lembrete_1h_enviado, agd.lembrete_30min_enviado)

    async def admin_edit(self, hora):
        return await self.client.post("/editar-agendamento/1", data={
            "cliente": "1", "barbeiro": "1", "data": "2030-01-02",
            "hora": hora, "servico": "1",
        })

    async def test_admin_hour_change_resets_reminders(self):
        response = await self.admin_edit("08:00")
        self.assertEqual(response.status_code, 303)
        self.assertNotIn("erro=", response.headers["location"])
        self.assertEqual(await self.flags(), (False, False, False))

    async def test_api_date_change_resets_reminders(self):
        response = await self.client.put("/api/agendamentos/1", json={"data": "2030-01-03"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(await self.flags(), (False, False, False))

    async def test_service_reschedule_resets_reminders(self):
        from datetime import date, time
        from app.services.agendamento_service import atualizar_agendamento
        async with self.sessions() as db:
            await atualizar_agendamento(db, 1, date(2030, 1, 2), time(8), 1, [1])
        self.assertEqual(await self.flags(), (False, False, False))

    async def test_customer_reschedule_resets_reminders(self):
        self.client.cookies.clear()
        self.client.cookies.set("session", session_cookie({"cliente_autenticado": True, "cliente_id": 1}))
        with patch("app.routers.cliente_publico.enviar_notificacoes_alteracao", new=AsyncMock()):
            response = await self.client.post("/cliente/editar/1", data={
                "barbeiro": "1", "data": "2030-01-02", "hora": "08:30", "servico": "1",
            })
        self.assertEqual(response.status_code, 303)
        self.assertNotIn("erro=", response.headers["location"])
        self.assertEqual(await self.flags(), (False, False, False))

    async def accept_offer(self, hour):
        from datetime import datetime, timedelta
        from app.models import FilaEspera
        async with self.sessions() as db:
            db.add(FilaEspera(id=1, horario_vago=datetime(2030, 1, 2, hour),
                             cliente_atual_id=1, proximo_cliente_id=1, status="aguardando",
                             expira_em=datetime.now() + timedelta(minutes=10)))
            await db.commit()
        self.client.cookies.clear()
        self.client.cookies.set("session", session_cookie({"cliente_autenticado": True, "cliente_id": 1}))
        with patch("app.services.fila_inteligente_service.FilaInteligenteService.processar_resposta",
                   new=AsyncMock(return_value=True)):
            response = await self.client.post("/fila-espera/confirmar/1/aceitar")
        self.assertEqual(response.status_code, 303)

    async def test_waiting_list_reschedule_resets_reminders(self):
        await self.accept_offer(8)
        self.assertEqual(await self.flags(), (False, False, False))

    async def test_unchanged_waiting_list_keeps_reminders(self):
        await self.accept_offer(9)
        self.assertEqual(await self.flags(), (True, True, True))

    async def test_unchanged_admin_edit_keeps_reminders(self):
        response = await self.admin_edit("09:00")
        self.assertEqual(response.status_code, 303)
        self.assertEqual(await self.flags(), (True, True, True))

    async def test_service_or_duration_change_without_reschedule_keeps_flags(self):
        response = await self.client.put("/api/agendamentos/1", json={"servico_ids": [2]})
        self.assertEqual(response.status_code, 200)
        response = await self.client.put("/api/agendamentos/1", json={"duracao_minutos": 60})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(await self.flags(), (True, True, True))

    async def test_paid_booking_remains_unchanged(self):
        response = await self.client.post("/api/agendamentos/1/pagar", params={"servico_ids": 1})
        self.assertEqual(response.status_code, 200)
        response = await self.client.put("/api/agendamentos/1", json={"hora": "08:00"})
        self.assertEqual(response.status_code, 409)
        self.assertEqual(await self.flags(), (True, True, True))

    async def test_failed_reschedule_rolls_back_reminder_reset(self):
        from sqlalchemy import event
        def fail_insert(conn, cursor, statement, parameters, context, executemany):
            if statement.lstrip().startswith("INSERT INTO agendamento_servico"):
                raise RuntimeError("Falha fictícia na remarcação")
        event.listen(self.engine.sync_engine, "before_cursor_execute", fail_insert)
        try:
            with self.assertRaises(RuntimeError):
                await self.client.put("/api/agendamentos/1", json={"hora": "08:00", "servico_ids": [2]})
        finally:
            event.remove(self.engine.sync_engine, "before_cursor_execute", fail_insert)
        self.assertEqual(await self.flags(), (True, True, True))

    async def test_new_time_can_receive_one_simulated_reminder(self):
        from datetime import datetime
        from app.services import reminder_service
        response = await self.client.put("/api/agendamentos/1", json={"hora": "08:00"})
        self.assertEqual(response.status_code, 200)
        fake_now = reminder_service.tz_br.localize(datetime(2030, 1, 2, 7))
        sender = AsyncMock(return_value=True)
        with patch.object(reminder_service, "datetime", wraps=datetime) as clock, patch.object(
                reminder_service, "enviar_mensagem_automatica", sender):
            clock.now.return_value = fake_now
            async with self.sessions() as db:
                await reminder_service.verificar_e_enviar_lembretes_agendamento(db)
                await reminder_service.verificar_e_enviar_lembretes_agendamento(db)
        sender.assert_awaited_once()
        self.assertIn("08:00", sender.call_args.args[1])
        self.assertEqual(await self.flags(), (False, True, False))


if __name__ == "__main__":
    unittest.main()


class PublicAvailabilityTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await PaymentRollbackTests.asyncSetUp(self)
        from datetime import datetime
        from app.models import Configuracao
        from app.utils import horarios
        async with self.sessions() as db:
            db.add(Configuracao(horario_inicio_manha="08:30", horario_fim_manha="12:00",
                               horario_inicio_tarde="14:00", horario_fim_tarde="18:30"))
            await db.commit()
        clock = patch.object(horarios, "datetime", wraps=datetime)
        self.clock = clock.start()
        self.clock.now.return_value = horarios.tz_br.localize(datetime(2030, 1, 1, 10))
        self.addCleanup(clock.stop)

    async def block(self, day, kind="FECHADO", **values):
        from datetime import date
        from app.models.bloqueio import BloqueioHorario
        async with self.sessions() as db:
            db.add(BloqueioHorario(data=date.fromisoformat(day), tipo=kind, **values))
            await db.commit()

    async def create(self, hour, day="2030-01-03", service=1, barber=1):
        self.client.cookies.clear()
        self.client.cookies.set("session", session_cookie({"is_logged": True, "user_role": "admin"}))
        return await self.client.post("/api/agendamentos/", json={
            "cliente_id": 1, "barbeiro_id": barber, "data": day,
            "hora": hour, "servico_ids": [service],
        })

    async def slots(self, day="2030-01-03", service=1):
        import re
        self.client.cookies.clear()
        self.client.cookies.set("session", session_cookie({"cliente_autenticado": True, "cliente_id": 1}))
        response = await self.client.get("/cliente/agendar", params={
            "data": day, "barbeiro": "1", "servico": str(service),
        })
        self.assertEqual(response.status_code, 200)
        return re.findall(r'type="radio" name="hora" value="([0-9:]+)"', response.text)

    async def test_closed_day_rejects_creation_and_has_no_slots(self):
        await self.block("2030-01-03")
        self.assertEqual(await self.slots(), [])
        self.assertEqual((await self.create("09:30")).status_code, 409)

    async def test_past_date_and_past_time_rejected(self):
        self.assertEqual(await self.slots("2029-12-31"), [])
        self.assertEqual((await self.create("09:30", "2029-12-31")).status_code, 409)
        self.assertEqual((await self.create("09:30", "2030-01-01")).status_code, 409)

    async def test_opening_lunch_and_duration_limits(self):
        for hour in ("08:00", "12:10", "11:50", "18:20"):
            with self.subTest(hour=hour):
                self.assertEqual((await self.create(hour)).status_code, 409)

    async def test_custom_day_uses_actual_closing_without_tolerance(self):
        from datetime import time
        await self.block("2030-01-03", "PERSONALIZADO",
                         horario_inicio_manha=time(9), horario_fim_manha=time(10))
        self.assertEqual(await self.slots(service=2), ["09:00", "09:10"])
        self.assertEqual((await self.create("09:20", service=2)).status_code, 409)
        self.assertEqual((await self.create("09:10", service=2)).status_code, 201)

    async def test_custom_period_can_open_during_regular_lunch(self):
        from datetime import time
        await self.block("2030-01-03", "PERSONALIZADO",
                         horario_inicio_manha=time(12, 30), horario_fim_manha=time(13, 30))
        self.assertIn("12:30", await self.slots())
        self.assertEqual((await self.create("12:30")).status_code, 201)

    async def test_explicit_sunday_opening_preserved(self):
        await self.block("2030-01-06", "SO_MANHA")
        self.assertIn("09:30", await self.slots("2030-01-06"))
        self.assertEqual((await self.create("09:30", "2030-01-06")).status_code, 201)

    async def test_saturday_respects_configured_morning_end(self):
        from sqlalchemy import update
        from app.models import Configuracao
        async with self.sessions() as db:
            await db.execute(update(Configuracao).values(horario_fim_manha="10:00"))
            await db.commit()
        self.assertNotIn("10:00", await self.slots("2030-01-05"))
        self.assertEqual((await self.create("10:00", "2030-01-05")).status_code, 409)

    async def test_buffer_after_existing_booking(self):
        slots = await self.slots("2030-01-02")
        self.assertNotIn("09:20", slots)
        self.assertIn("09:30", slots)
        self.assertEqual((await self.create("09:20", "2030-01-02")).status_code, 409)
        self.assertEqual((await self.create("09:30", "2030-01-02")).status_code, 201)

    async def test_buffer_before_existing_booking(self):
        self.assertNotIn("08:40", await self.slots("2030-01-02"))
        self.assertEqual((await self.create("08:40", "2030-01-02")).status_code, 409)
        self.assertEqual((await self.create("08:30", "2030-01-02")).status_code, 201)

    async def test_other_barber_remains_available(self):
        from app.models import Barbeiro
        async with self.sessions() as db:
            db.add(Barbeiro(id=2, nome="Outro profissional fictício", telefone="5500000000002"))
            await db.commit()
        self.assertEqual((await self.create("09:00", "2030-01-02", barber=2)).status_code, 201)

    async def test_customer_edit_to_closed_day_preserves_original(self):
        from app.models import Agendamento
        await self.block("2030-01-03")
        self.client.cookies.clear()
        self.client.cookies.set("session", session_cookie({"cliente_autenticado": True, "cliente_id": 1}))
        messenger = AsyncMock()
        with patch("app.routers.cliente_publico.enviar_notificacoes_alteracao", new=messenger):
            response = await self.client.post("/cliente/editar/1", data={
                "barbeiro": "1", "data": "2030-01-03", "hora": "09:30", "servico": "1",
            })
        self.assertEqual(response.status_code, 303)
        self.assertIn("erro=", response.headers["location"])
        messenger.assert_not_awaited()
        async with self.sessions() as db:
            agd = await db.get(Agendamento, 1)
            self.assertEqual(agd.data.isoformat(), "2030-01-02")
            self.assertEqual(agd.hora.strftime("%H:%M"), "09:00")

    async def test_missing_configuration_uses_defaults(self):
        from sqlalchemy import delete
        from app.models import Configuracao
        async with self.sessions() as db:
            await db.execute(delete(Configuracao))
            await db.commit()
        self.assertIn("08:30", await self.slots())
        self.assertEqual((await self.create("08:30")).status_code, 201)

    async def test_finishing_exactly_at_period_end_allowed(self):
        slots = await self.slots()
        self.assertIn("11:40", slots)
        self.assertIn("18:10", slots)
        self.assertEqual((await self.create("11:40")).status_code, 201)
        self.assertEqual((await self.create("18:10")).status_code, 201)

    async def test_administrative_exception_still_allows_closed_sunday(self):
        from datetime import date, time
        from app.schemas.agendamento import AgendamentoCreate
        from app.services.agendamento_service import criar_agendamento
        await self.block("2030-01-06")
        async with self.sessions() as db:
            agd = await criar_agendamento(db, AgendamentoCreate(
                cliente_id=1, barbeiro_id=1, data=date(2030, 1, 6), hora=time(22),
                servico_ids=[1]), ignorar_regras_horario=True)
            self.assertEqual(agd.hora, time(22))


class BookingCreationConcurrencyTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        import tempfile
        from sqlalchemy.ext.asyncio import create_async_engine
        # Arquivo temporário permite duas conexões SQLite realmente independentes.
        folder = tempfile.TemporaryDirectory(prefix="agenda-concorrencia-")
        self.addCleanup(folder.cleanup)
        url = "sqlite+aiosqlite:///" + (Path(folder.name) / "teste.db").as_posix()
        with patch("sqlalchemy.ext.asyncio.create_async_engine",
                   side_effect=lambda *args, **kwargs: create_async_engine(url)):
            await PaymentRollbackTests.asyncSetUp(self)
        self.client.cookies.clear()
        self.client.cookies.set("session", session_cookie({"cliente_autenticado": True, 
            "is_logged": True, "user_role": "admin", "cliente_id": 1,
        }))
        messenger = patch("app.services.whatsapp_service.enviar_mensagem_automatica", new=AsyncMock())
        messenger.start()
        self.addCleanup(messenger.stop)
        customer_messenger = patch("app.routers.cliente_publico.enviar_notificacoes_agendamento", new=AsyncMock())
        customer_messenger.start()
        self.addCleanup(customer_messenger.stop)

    async def submit(self, kind, hour, barber=1):
        if kind == "api":
            return await self.client.post("/api/agendamentos/", json={
                "cliente_id": 1, "barbeiro_id": barber, "data": "2030-01-03",
                "hora": hour, "servico_ids": [1],
            })
        return await self.client.post(
            "/marcar-horario" if kind == "admin" else "/cliente/agendar/confirmar",
            data={"cliente": "1", "barbeiro": str(barber), "data": "2030-01-03",
                  "hora": hour, "servico": "1"})

    async def compete(self, first_kind, first_hour, second_kind, second_hour, second_barber=1):
        import asyncio
        from sqlalchemy import event
        from sqlalchemy.ext.asyncio import AsyncSession
        from app.models import Agendamento
        ready = asyncio.Event()
        competing = asyncio.Event()
        release = asyncio.Event()
        commits = 0
        locks = 0
        original_commit = AsyncSession.commit

        async def hold_first_commit(db):
            nonlocal commits
            if any(isinstance(item, Agendamento) for item in db.new):
                commits += 1
                if commits == 1:
                    ready.set()
                    await release.wait()
                else:
                    competing.set()
            return await original_commit(db)

        def observe_lock(conn, cursor, statement, parameters, context, executemany):
            nonlocal locks
            if statement.lstrip().upper().startswith("UPDATE BARBEIROS"):
                locks += 1
                if locks >= 2:
                    competing.set()

        event.listen(self.engine.sync_engine, "before_cursor_execute", observe_lock)
        first = second = None
        try:
            with patch.object(AsyncSession, "commit", new=hold_first_commit):
                first = asyncio.create_task(self.submit(first_kind, first_hour))
                await asyncio.wait_for(ready.wait(), timeout=5)
                second = asyncio.create_task(self.submit(second_kind, second_hour, second_barber))
                await asyncio.wait_for(competing.wait(), timeout=5)
                release.set()
                responses = await asyncio.wait_for(asyncio.gather(first, second), timeout=10)
        finally:
            release.set()
            for task in (first, second):
                if task is not None and not task.done():
                    task.cancel()
                    await asyncio.gather(task, return_exceptions=True)
            event.remove(self.engine.sync_engine, "before_cursor_execute", observe_lock)
        return responses

    async def count_created(self):
        from datetime import date
        from sqlalchemy import select, func
        from app.models import Agendamento
        async with self.sessions() as db:
            return await db.scalar(select(func.count()).select_from(Agendamento).where(
                Agendamento.data == date(2030, 1, 3)))

    async def test_overlapping_api_creations_persist_only_one_booking(self):
        responses = await self.compete("api", "09:30", "api", "09:40")
        self.assertEqual(sorted(item.status_code for item in responses), [201, 409])
        self.assertEqual(await self.count_created(), 1)

    async def test_identical_api_times_return_conflict_instead_of_server_error(self):
        responses = await self.compete("api", "09:30", "api", "09:30")
        self.assertEqual(sorted(item.status_code for item in responses), [201, 409])
        self.assertEqual(await self.count_created(), 1)

    async def test_simultaneous_api_creations_respect_cleaning_interval(self):
        responses = await self.compete("api", "09:30", "api", "09:50")
        self.assertEqual(sorted(item.status_code for item in responses), [201, 409])
        self.assertEqual(await self.count_created(), 1)

    async def test_customer_and_admin_creations_share_protection(self):
        responses = await self.compete("customer", "09:30", "admin", "09:40")
        self.assertEqual([item.status_code for item in responses], [303, 303])
        self.assertNotIn("erro=", responses[0].headers["location"])
        self.assertIn("erro=", responses[1].headers["location"])
        self.assertEqual(await self.count_created(), 1)

    async def test_admin_adjacent_intervals_remain_allowed(self):
        responses = await self.compete("admin", "09:30", "admin", "09:50")
        for item in responses:
            self.assertEqual(item.status_code, 303)
            self.assertNotIn("erro=", item.headers["location"])
        self.assertEqual(await self.count_created(), 2)

    async def test_other_barber_remains_available(self):
        from app.models import Barbeiro
        async with self.sessions() as db:
            db.add(Barbeiro(id=2, nome="Profissional fictício 2", telefone="5500000000002"))
            await db.commit()
        responses = await self.compete("api", "09:30", "api", "09:30", second_barber=2)
        self.assertEqual([item.status_code for item in responses], [201, 201])
        self.assertEqual(await self.count_created(), 2)

    async def test_failed_creation_releases_transaction(self):
        from datetime import date, time
        from app.schemas.agendamento import AgendamentoCreate
        from app.services.agendamento_service import criar_agendamento
        async with self.sessions() as db:
            with self.assertRaises(ValueError):
                await criar_agendamento(db, AgendamentoCreate(
                    cliente_id=1, barbeiro_id=1, data=date(2030, 1, 2), hora=time(9),
                    servico_ids=[1]))
            self.assertFalse(db.in_transaction())
        self.assertEqual((await self.submit("api", "09:30")).status_code, 201)


class BookingCreationLockTests(unittest.IsolatedAsyncioTestCase):
    async def test_postgresql_uses_transactional_row_lock_for_selected_barber(self):
        from sqlalchemy.dialects import postgresql
        from app.services.agendamento_service import _bloquear_criacao_agendamento
        db = Mock()
        db.get_bind.return_value.dialect.name = "postgresql"
        db.execute = AsyncMock()
        await _bloquear_criacao_agendamento(db, 7)
        statement = db.execute.await_args.args[0].compile(dialect=postgresql.dialect())
        self.assertIn("FOR UPDATE", str(statement))
        self.assertIn("barbeiros.id =", str(statement))
        self.assertEqual(list(statement.params.values()), [7])
        db.commit.assert_not_called()
        db.rollback.assert_not_called()

    async def test_unknown_database_fails_without_unprotected_creation(self):
        from app.services.agendamento_service import _bloquear_criacao_agendamento
        db = Mock()
        db.get_bind.return_value.dialect.name = "desconhecido"
        db.execute = AsyncMock()
        with self.assertRaises(RuntimeError):
            await _bloquear_criacao_agendamento(db, 1)
        db.execute.assert_not_awaited()


class BookingRescheduleConcurrencyTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await BookingCreationConcurrencyTests.asyncSetUp(self)
        from datetime import date, time
        from app.models import Agendamento, Barbeiro, Cliente, Servico
        async with self.sessions() as db:
            db.add(Barbeiro(id=2, nome="Profissional fictício 2", telefone="5500000000002"))
            db.add(Cliente(id=2, nome="Cliente fictício 2", telefone="5500000000003",
                           data_nascimento=date(2000, 1, 1)))
            service = await db.get(Servico, 1)
            db.add(Agendamento(id=2, cliente_id=2, barbeiro_id=1, data=date(2030, 1, 2),
                               hora=time(10), duracao_minutos=20, servicos=[service]))
            await db.commit()
        messenger = patch("app.routers.cliente_publico.enviar_notificacoes_alteracao", new=AsyncMock())
        messenger.start()
        self.addCleanup(messenger.stop)
        cascade = patch("app.services.fila_inteligente_service.FilaInteligenteService.processar_resposta",
                        new=AsyncMock(return_value=True))
        self.cascade = cascade.start()
        self.addCleanup(cascade.stop)

    async def edit(self, kind, booking=1, hour="09:30", barber=1, day="2030-01-03"):
        if kind == "api":
            data = {"hora": hour, "data": day}
            if barber is not None:
                data["barbeiro_id"] = barber
            return await self.client.put(f"/api/agendamentos/{booking}", json=data)
        if kind == "service":
            from datetime import date, time
            from app.services.agendamento_service import atualizar_agendamento
            async with self.sessions() as db:
                try:
                    await atualizar_agendamento(db, booking, date.fromisoformat(day),
                                                time.fromisoformat(hour), barber, [1])
                    return httpx.Response(200)
                except ValueError:
                    return httpx.Response(409)
        path = f"/editar-agendamento/{booking}" if kind == "admin" else f"/cliente/editar/{booking}"
        return await self.client.post(path, data={
            "cliente": "1", "barbeiro": str(barber), "data": day,
            "hora": hour, "servico": "1",
        })

    async def race(self, first_action, second_action):
        import asyncio
        from contextlib import ExitStack
        from sqlalchemy import event
        from app.services import agendamento_service as service
        from app.routers import cliente_publico as customer
        from app.utils import horarios
        ready, competing, release = asyncio.Event(), asyncio.Event(), asyncio.Event()
        first_connection = None
        last_connection = None

        async def after_validation(original, *args, **kwargs):
            nonlocal first_connection
            result = await original(*args, **kwargs)
            if not result:
                if not ready.is_set():
                    first_connection = last_connection
                    ready.set()
                    await release.wait()
                else:
                    competing.set()
            return result

        conflict = service._checar_conflito
        validate = horarios.validar_horario_cliente
        async def conflict_probe(*args, **kwargs):
            return await after_validation(conflict, *args, **kwargs)
        async def public_probe(*args, **kwargs):
            return await after_validation(validate, *args, **kwargs)

        def observe(conn, cursor, statement, parameters, context, executemany):
            nonlocal last_connection
            last_connection = conn
            is_lock = statement.lstrip().upper().startswith(("UPDATE BARBEIROS", "UPDATE AGENDAMENTOS"))
            if ready.is_set() and is_lock and conn is not first_connection:
                competing.set()

        event.listen(self.engine.sync_engine, "before_cursor_execute", observe)
        tasks = []
        try:
            with ExitStack() as stack:
                stack.enter_context(patch.object(service, "_checar_conflito", new=conflict_probe))
                stack.enter_context(patch.object(horarios, "validar_horario_cliente", new=public_probe))
                stack.enter_context(patch.object(customer, "validar_horario_cliente", new=public_probe))
                tasks.append(asyncio.create_task(first_action()))
                await asyncio.wait_for(ready.wait(), 5)
                tasks.append(asyncio.create_task(second_action()))
                await asyncio.wait_for(competing.wait(), 5)
                release.set()
                return await asyncio.wait_for(asyncio.gather(*tasks), 10)
        finally:
            release.set()
            for task in tasks:
                if not task.done():
                    task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            event.remove(self.engine.sync_engine, "before_cursor_execute", observe)

    def success(self, response):
        return response.status_code in (200, 201) or (
            response.status_code == 303 and "erro=" not in response.headers["location"])

    async def state(self, booking=1):
        from app.models import Agendamento
        async with self.sessions() as db:
            agd = await db.get(Agendamento, booking)
            return (agd.data.isoformat(), agd.hora.strftime("%H:%M"), agd.barbeiro_id, agd.pago)

    async def test_two_api_reschedules_cannot_take_overlapping_intervals(self):
        before = await self.state(2)
        responses = await self.race(lambda: self.edit("api"),
                                    lambda: self.edit("api", booking=2, hour="09:40"))
        self.assertEqual([r.status_code for r in responses], [200, 409])
        self.assertEqual(await self.state(2), before)

    async def test_admin_reschedule_and_creation_share_lock(self):
        responses = await self.race(lambda: self.edit("admin"),
                                    lambda: BookingCreationConcurrencyTests.submit(self, "api", "09:40"))
        self.assertTrue(self.success(responses[0]))
        self.assertEqual(responses[1].status_code, 409)

    async def test_creation_and_customer_reschedule_share_lock(self):
        before = await self.state()
        responses = await self.race(lambda: BookingCreationConcurrencyTests.submit(self, "api", "09:30"),
                                    lambda: self.edit("customer", hour="09:40"))
        self.assertEqual(responses[0].status_code, 201)
        self.assertFalse(self.success(responses[1]))
        self.assertEqual(await self.state(), before)

    async def test_customer_reschedule_and_admin_reschedule_share_lock(self):
        before = await self.state(2)
        responses = await self.race(lambda: self.edit("customer"),
                                    lambda: self.edit("admin", booking=2, hour="09:40"))
        self.assertTrue(self.success(responses[0]))
        self.assertFalse(self.success(responses[1]))
        self.assertEqual(await self.state(2), before)

    async def test_service_reschedule_and_creation_share_lock(self):
        responses = await self.race(lambda: self.edit("service"),
                                    lambda: BookingCreationConcurrencyTests.submit(self, "api", "09:40"))
        self.assertEqual([r.status_code for r in responses], [200, 409])

    async def test_changing_barber_locks_the_destination_agenda(self):
        responses = await self.race(lambda: self.edit("api", barber=2),
                                    lambda: BookingCreationConcurrencyTests.submit(self, "api", "09:40", barber=2))
        self.assertEqual([r.status_code for r in responses], [200, 409])
        self.assertEqual((await self.state())[2], 2)

    async def test_other_barber_does_not_conflict(self):
        responses = await self.race(lambda: self.edit("api"),
                                    lambda: self.edit("api", booking=2, hour="09:30", barber=2))
        self.assertEqual([r.status_code for r in responses], [200, 200])

    async def test_same_booking_partial_update_keeps_the_latest_barber(self):
        responses = await self.race(lambda: self.edit("api", barber=2),
                                    lambda: self.edit("api", hour="08:30", barber=None))
        self.assertEqual([r.status_code for r in responses], [200, 200])
        self.assertEqual(await self.state(), ("2030-01-03", "08:30", 2, False))

    async def test_cached_unpaid_booking_is_reloaded_before_service_edit(self):
        from datetime import date, time
        from sqlalchemy import update
        from app.models import Agendamento
        from app.services.agendamento_service import atualizar_agendamento
        async with self.sessions() as stale:
            cached = await stale.get(Agendamento, 1)
            self.assertFalse(cached.pago)
            async with self.sessions() as current:
                await current.execute(update(Agendamento).where(Agendamento.id == 1).values(pago=True))
                await current.commit()
            with self.assertRaises(ValueError):
                await atualizar_agendamento(stale, 1, date(2030, 1, 3), time(9, 30), 1, [1])
            self.assertFalse(stale.in_transaction())
        self.assertEqual(await self.state(), ("2030-01-02", "09:00", 1, True))


    async def offer(self, hour):
        from datetime import datetime, timedelta
        from app.models import FilaEspera
        async with self.sessions() as db:
            db.add(FilaEspera(id=1, horario_vago=datetime(2030, 1, 2, hour // 60, hour % 60),
                             cliente_atual_id=1, proximo_cliente_id=1, status="aguardando",
                             expira_em=datetime.now() + timedelta(minutes=10)))
            await db.commit()

    async def create_on_original_day(self):
        return await self.client.post("/api/agendamentos/", json={
            "cliente_id": 2, "barbeiro_id": 1, "data": "2030-01-02",
            "hora": "10:30", "servico_ids": [1],
        })

    async def accept_offer(self):
        return await self.client.post("/fila-espera/confirmar/1/aceitar")

    async def test_queue_reschedule_and_creation_share_lock(self):
        await self.offer(10 * 60 + 40)
        responses = await self.race(self.accept_offer, self.create_on_original_day)
        self.assertTrue(self.success(responses[0]))
        self.assertEqual(responses[1].status_code, 409)
        self.assertEqual((await self.state())[1], "10:40")

    async def test_creation_prevents_conflicting_queue_acceptance_and_cascade(self):
        before = await self.state()
        await self.offer(10 * 60 + 40)
        responses = await self.race(self.create_on_original_day, self.accept_offer)
        self.assertEqual(responses[0].status_code, 201)
        self.assertFalse(self.success(responses[1]))
        self.assertEqual(await self.state(), before)
        self.cascade.assert_not_awaited()

    async def test_queue_fallback_also_checks_existing_conflicts(self):
        from datetime import time
        from sqlalchemy import update
        from app.models import Agendamento
        async with self.sessions() as db:
            # Reproduz dados antigos sobrepostos sem alterar banco real.
            await db.execute(update(Agendamento).where(Agendamento.id == 2).values(hora=time(9, 10)))
            await db.commit()
        await self.offer(9 * 60)
        before = await self.state()
        response = await self.accept_offer()
        self.assertFalse(self.success(response))
        self.assertEqual(await self.state(), before)
        self.cascade.assert_not_awaited()

    async def test_customer_cannot_edit_another_customers_booking(self):
        before = await self.state()
        self.client.cookies.clear()
        self.client.cookies.set("session", session_cookie({"cliente_autenticado": True, "cliente_id": 2}))
        response = await self.edit("customer")
        self.assertFalse(self.success(response))
        self.assertEqual(await self.state(), before)


class BookingRescheduleLockTests(unittest.IsolatedAsyncioTestCase):
    async def test_postgresql_locks_booking_before_destination_and_reloads_state(self):
        from sqlalchemy.dialects import postgresql
        from app.models import Agendamento
        from app.services.agendamento_service import bloquear_remarcacao_agendamento
        db = Mock()
        db.get_bind.return_value.dialect.name = "postgresql"
        result = Mock()
        booking = Agendamento(id=1, barbeiro_id=2, cliente_id=4)
        result.scalars.return_value.first.return_value = booking
        db.execute = AsyncMock(side_effect=[Mock(), result, Mock(), Mock()])
        self.assertIs(await bloquear_remarcacao_agendamento(db, 1, 7, cliente_id=4), booking)
        queries = [call.args[0] for call in db.execute.await_args_list]
        first = queries[1].compile(dialect=postgresql.dialect())
        second = queries[3].compile(dialect=postgresql.dialect())
        self.assertIn("pg_advisory_xact_lock_shared", str(queries[0]))
        self.assertIn("pg_advisory_xact_lock_shared", str(queries[2]))
        self.assertIn("FOR UPDATE", str(first))
        self.assertIn("agendamentos.cliente_id =", str(first))
        self.assertTrue(queries[1].get_execution_options()["populate_existing"])
        self.assertIn("FOR UPDATE", str(second))
        self.assertEqual(list(second.params.values()), [7])
        db.commit.assert_not_called()

    async def test_missing_or_foreign_booking_does_not_lock_destination(self):
        from app.services.agendamento_service import bloquear_remarcacao_agendamento
        db = Mock()
        db.get_bind.return_value.dialect.name = "postgresql"
        result = Mock()
        result.scalars.return_value.first.return_value = None
        db.execute = AsyncMock(return_value=result)
        self.assertIsNone(await bloquear_remarcacao_agendamento(db, 1, 7, cliente_id=4))
        self.assertEqual(db.execute.await_count, 2)


class BookingRescheduleRedirectTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await PaymentRollbackTests.asyncSetUp(self)

    async def test_paid_booking_keeps_priority_over_invalid_barber_field(self):
        from urllib.parse import unquote_plus
        from sqlalchemy import update
        from app.models import Agendamento
        async with self.sessions() as db:
            await db.execute(update(Agendamento).where(Agendamento.id == 1).values(pago=True))
            await db.commit()
        self.client.cookies.clear()
        self.client.cookies.set("session", session_cookie({"cliente_autenticado": True, "is_logged": True, "user_role": "admin", "cliente_id": 1}))
        for path in ("/editar-agendamento/1", "/cliente/editar/1"):
            response = await self.client.post(path, data={"barbeiro": "inválido"})
            self.assertEqual(response.status_code, 303)
            self.assertIn("Agendamento pago", unquote_plus(response.headers["location"]))
            if path.startswith("/cliente/"):
                self.assertTrue(response.headers["location"].startswith("/cliente/meus-agendamentos?erro="))

    async def test_missing_or_foreign_booking_keeps_customer_redirect(self):
        for customer, booking in ((1, 999), (2, 1)):
            self.client.cookies.clear()
            self.client.cookies.set("session", session_cookie({"cliente_autenticado": True, "cliente_id": customer}))
            response = await self.client.post(f"/cliente/editar/{booking}", data={"barbeiro": "inválido"})
            self.assertEqual(response.status_code, 303)
            self.assertTrue(response.headers["location"].startswith("/cliente/meus-agendamentos?erro="))


class QueueAcceptancePersistenceTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await PaymentRollbackTests.asyncSetUp(self)
        from datetime import datetime, timedelta
        from app.models import FilaEspera
        from app.services import fila_inteligente_service
        self.queue_module = fila_inteligente_service
        sessions = patch.object(self.queue_module, "AsyncSessionLocal", self.sessions)
        sessions.start()
        self.addCleanup(sessions.stop)
        sender = patch.object(self.queue_module, "enviar_mensagem_automatica", new=AsyncMock())
        self.sender = sender.start()
        self.addCleanup(sender.stop)
        self.service = self.queue_module.FilaInteligenteService()
        offers = patch.object(self.queue_module.FilaInteligenteService,
                              "enviar_oferta_horario", new=AsyncMock())
        self.offers = offers.start()
        self.addCleanup(offers.stop)
        async with self.sessions() as db:
            db.add(FilaEspera(id=1, horario_vago=datetime(2030, 1, 2, 8, 30),
                             cliente_atual_id=1, proximo_cliente_id=1, status="aguardando",
                             expira_em=datetime.now() + timedelta(minutes=10), tentativa=1))
            await db.commit()

    async def queue_state(self):
        from sqlalchemy import select
        from app.models import FilaEspera
        async with self.sessions() as db:
            rows = (await db.execute(select(FilaEspera).order_by(FilaEspera.id))).scalars().all()
            return [(item.id, item.status, item.cliente_atual_id,
                     item.proximo_cliente_id, item.tentativa) for item in rows]

    async def add_next_customer(self):
        from datetime import date, time
        from app.models import Agendamento, Cliente, Servico
        async with self.sessions() as db:
            db.add(Cliente(id=2, nome="Próximo cliente fictício", telefone="5500000000002",
                           data_nascimento=date(2000, 1, 1)))
            service = await db.get(Servico, 1)
            db.add(Agendamento(id=2, cliente_id=2, barbeiro_id=1, data=date(2030, 1, 2),
                               hora=time(10), duracao_minutos=20, servicos=[service]))
            await db.commit()

    async def test_acceptance_without_next_customer_is_persisted_after_session_closes(self):
        self.assertIs(await self.service.processar_resposta(1, True), True)
        self.assertEqual(await self.queue_state(), [(1, "aceita", 1, 1, 1)])
        self.offers.assert_not_awaited()
        self.sender.assert_not_awaited()

    async def test_acceptance_with_next_customer_keeps_offer_creation(self):
        await self.add_next_customer()
        self.assertIs(await self.service.processar_resposta(1, True), True)
        self.assertEqual(await self.queue_state(), [
            (1, "aceita", 1, 1, 1), (2, "aguardando", 1, 2, 2),
        ])
        self.offers.assert_awaited_once()
        self.assertEqual(self.offers.await_args.args[1], 2)
        self.sender.assert_not_awaited()

    async def test_failed_terminal_commit_rolls_back_acceptance(self):
        from sqlalchemy.ext.asyncio import AsyncSession
        with patch.object(AsyncSession, "commit", new=AsyncMock(
                side_effect=RuntimeError("Falha simulada ao salvar aceite"))):
            self.assertIs(await self.service.processar_resposta(1, True), False)
        self.assertEqual(await self.queue_state(), [(1, "aguardando", 1, 1, 1)])
        self.offers.assert_not_awaited()
        self.sender.assert_not_awaited()

    async def test_missing_offer_does_not_create_entries_or_send_messages(self):
        before = await self.queue_state()
        self.assertIs(await self.service.processar_resposta(999, True), False)
        self.assertEqual(await self.queue_state(), before)
        self.offers.assert_not_awaited()
        self.sender.assert_not_awaited()

    async def test_customer_route_persists_acceptance_at_end_of_queue(self):
        from app.models import Agendamento
        self.client.cookies.clear()
        self.client.cookies.set("session", session_cookie({"cliente_autenticado": True, "cliente_id": 1}))
        response = await self.client.post("/fila-espera/confirmar/1/aceitar")
        self.assertEqual(response.status_code, 303)
        self.assertNotIn("erro=", response.headers["location"])
        self.assertEqual(await self.queue_state(), [(1, "aceita", 1, 1, 1)])
        async with self.sessions() as db:
            booking = await db.get(Agendamento, 1)
            self.assertEqual(booking.hora.strftime("%H:%M"), "08:30")
        self.offers.assert_not_awaited()
        self.sender.assert_not_awaited()


class QueueResponseFeedbackTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await QueueAcceptancePersistenceTests.asyncSetUp(self)
        self.client.cookies.clear()
        self.client.cookies.set("session", session_cookie({"cliente_autenticado": True, "cliente_id": 1}))

    def failing_queue_sessions(self):
        session = self.sessions()
        session.commit = AsyncMock(side_effect=RuntimeError("detalhe-interno-do-banco-ficticio"))
        return session

    async def submit_with_commit_failure(self, action="aceitar"):
        with patch.object(self.queue_module, "AsyncSessionLocal", side_effect=self.failing_queue_sessions):
            return await self.client.post(f"/fila-espera/confirmar/1/{action}")

    async def assert_error_page(self, response, saved):
        from urllib.parse import parse_qs, urlsplit
        self.assertEqual(response.status_code, 303)
        location = response.headers["location"]
        self.assertTrue(location.startswith("/cliente/meus-agendamentos?"))
        query = parse_qs(urlsplit(location).query)
        self.assertIn("erro", query)
        self.assertNotIn("msg", query)
        message = query["erro"][0]
        self.assertEqual("Seu horário está salvo" in message, saved)
        self.assertNotIn("detalhe-interno", message)
        page = await self.client.get(location)
        self.assertEqual(page.status_code, 200)
        self.assertIn(message, page.text)
        self.assertIn('role="alert"', page.text)
        self.assertNotIn("bg-green-100 text-green-700 px-4 py-3", page.text)
        return message

    async def booking_time(self):
        from app.models import Agendamento
        async with self.sessions() as db:
            booking = await db.get(Agendamento, 1)
            return booking.hora.strftime("%H:%M")

    async def test_failed_acceptance_shows_error_after_booking_was_saved(self):
        response = await self.submit_with_commit_failure()
        await self.assert_error_page(response, saved=True)
        self.assertEqual(await self.booking_time(), "08:30")
        self.assertEqual(await QueueAcceptancePersistenceTests.queue_state(self), [(1, "aguardando", 1, 1, 1)])
        self.offers.assert_not_awaited()
        self.sender.assert_not_awaited()

    async def test_failed_acceptance_in_fallback_also_shows_saved_booking(self):
        from datetime import time
        from sqlalchemy import update
        from app.models import Agendamento
        async with self.sessions() as db:
            await db.execute(update(Agendamento).where(Agendamento.id == 1).values(hora=time(8, 30)))
            await db.commit()
        response = await self.submit_with_commit_failure()
        await self.assert_error_page(response, saved=True)
        self.assertEqual(await self.booking_time(), "08:30")
        self.assertEqual(await QueueAcceptancePersistenceTests.queue_state(self), [(1, "aguardando", 1, 1, 1)])

    async def test_failed_refusal_shows_error_without_claiming_booking_changed(self):
        response = await self.submit_with_commit_failure("recusar")
        await self.assert_error_page(response, saved=False)
        self.assertEqual(await self.booking_time(), "09:00")
        self.assertEqual(await QueueAcceptancePersistenceTests.queue_state(self), [(1, "aguardando", 1, 1, 1)])
        self.offers.assert_not_awaited()
        self.sender.assert_not_awaited()

    async def test_unexpected_service_exception_is_not_exposed_to_customer(self):
        with patch.object(self.queue_module.FilaInteligenteService, "processar_resposta",
                          new=AsyncMock(side_effect=RuntimeError("detalhe-interno-do-banco-ficticio"))):
            response = await self.client.post("/fila-espera/confirmar/1/recusar")
        await self.assert_error_page(response, saved=False)
        self.assertEqual(await self.booking_time(), "09:00")

    async def test_successful_refusal_keeps_success_redirect_and_message(self):
        response = await self.client.post("/fila-espera/confirmar/1/recusar")
        self.assertEqual(response.status_code, 303)
        self.assertNotIn("erro=", response.headers["location"])
        self.assertIn("msg=", response.headers["location"])
        self.assertEqual(await QueueAcceptancePersistenceTests.queue_state(self), [(1, "expirado", 1, 1, 1)])
        self.assertEqual(await self.booking_time(), "09:00")
        page = await self.client.get(response.headers["location"])
        self.assertIn("Agradecemos o retorno", page.text)
        self.assertIn("bg-green-100 text-green-700 px-4 py-3", page.text)

    async def test_failed_acceptance_without_booking_does_not_claim_saved_time(self):
        from datetime import date
        from sqlalchemy import update
        from app.models import Agendamento
        async with self.sessions() as db:
            await db.execute(update(Agendamento).where(Agendamento.id == 1).values(data=date(2030, 1, 3)))
            await db.commit()
        response = await self.submit_with_commit_failure()
        await self.assert_error_page(response, saved=False)
        self.assertEqual(await self.booking_time(), "09:00")

    async def test_error_has_priority_over_success_and_html_is_escaped(self):
        payload = '<script>alert("teste")</script>'
        response = await self.client.get("/cliente/meus-agendamentos", params={
            "erro": payload, "msg": "Sucesso que deve ser ocultado",
        })
        self.assertEqual(response.status_code, 200)
        self.assertIn('role="alert"', response.text)
        self.assertNotIn(payload, response.text)
        self.assertIn("&lt;script&gt;", response.text)
        self.assertNotIn("Sucesso que deve ser ocultado", response.text)


class PaymentConcurrencyTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await BookingCreationConcurrencyTests.asyncSetUp(self)
        from datetime import date, time
        from sqlalchemy import insert
        from app.models import Agendamento, Barbeiro, Produto, Servico
        from app.models.produto import agendamento_produto
        async with self.sessions() as db:
            db.add(Barbeiro(id=2, nome="Segundo profissional fictício", telefone="5500000000002"))
            service = await db.get(Servico, 1)
            db.add(Agendamento(id=2, cliente_id=1, barbeiro_id=2, data=date(2030, 1, 2),
                               hora=time(9), duracao_minutos=20, servicos=[service]))
            await db.flush()
            await db.execute(insert(agendamento_produto).values(
                agendamento_id=2, produto_id=1, quantidade=1))
            await db.commit()

    async def pay(self, booking=1, kind="api", products=None):
        products = {1: 1} if products is None else products
        if kind == "api":
            return await self.client.post(f"/api/agendamentos/{booking}/pagar", params={
                "servico_ids": "1", "produtos_qtd": json.dumps(products),
            })
        return await self.client.post(f"/confirmar-pagamento/{booking}", data={
            "servico": "1", "produto_id": [str(item) for item in products],
            "quantidade": [str(qtd) for qtd in products.values()],
        })

    async def edit(self):
        return await self.client.post("/editar-agendamento/1", data={
            "cliente": "1", "barbeiro": "2", "data": "2030-01-03",
            "hora": "08:30", "servico": "1",
        })

    async def payment_race(self, first_action, second_action):
        import asyncio
        from sqlalchemy import event
        from app.services import agendamento_service as service
        ready, competing, release = asyncio.Event(), asyncio.Event(), asyncio.Event()
        first_connection = None
        last_connection = None
        original_duration = service._get_duracao_total

        async def duration_probe(*args, **kwargs):
            nonlocal first_connection
            if not ready.is_set():
                first_connection = last_connection
                ready.set()
                await release.wait()
            else:
                competing.set()
            return await original_duration(*args, **kwargs)

        def observe(conn, cursor, statement, parameters, context, executemany):
            nonlocal last_connection
            last_connection = conn
            is_lock = statement.lstrip().upper().startswith(("UPDATE AGENDAMENTOS", "UPDATE BARBEIROS"))
            if ready.is_set() and is_lock and conn is not first_connection:
                competing.set()

        event.listen(self.engine.sync_engine, "before_cursor_execute", observe)
        tasks = []
        try:
            with patch.object(service, "_get_duracao_total", new=duration_probe):
                tasks.append(asyncio.create_task(first_action()))
                await asyncio.wait_for(ready.wait(), 5)
                tasks.append(asyncio.create_task(second_action()))
                await asyncio.wait_for(competing.wait(), 5)
                release.set()
                return await asyncio.wait_for(asyncio.gather(*tasks), 10)
        finally:
            release.set()
            for task in tasks:
                if not task.done():
                    task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            event.remove(self.engine.sync_engine, "before_cursor_execute", observe)

    async def stock(self, **values):
        from sqlalchemy import update
        from app.models import Produto
        async with self.sessions() as db:
            for product, quantity in values.items():
                await db.execute(update(Produto).where(Produto.id == int(product)).values(estoque=quantity))
            await db.commit()

    async def snapshot(self):
        from sqlalchemy import select
        from app.models import Agendamento, Produto
        from app.models.produto import agendamento_produto
        from app.models.servico import agendamento_servico
        async with self.sessions() as db:
            bookings = (await db.execute(select(Agendamento).order_by(Agendamento.id))).scalars().all()
            stock = (await db.execute(select(Produto.id, Produto.estoque).order_by(Produto.id))).all()
            services = (await db.execute(select(agendamento_servico).order_by(
                agendamento_servico.c.agendamento_id, agendamento_servico.c.servico_id))).all()
            products = (await db.execute(select(agendamento_produto).order_by(
                agendamento_produto.c.agendamento_id, agendamento_produto.c.produto_id))).all()
            return {"bookings": {item.id: (item.data.isoformat(), item.hora.strftime("%H:%M"),
                                         item.barbeiro_id, item.pago, item.duracao_minutos)
                                 for item in bookings},
                    "stock": dict(stock), "services": [tuple(row) for row in services],
                    "products": [tuple(row) for row in products]}

    async def test_duplicate_simultaneous_api_payment_is_rejected(self):
        responses = await self.payment_race(self.pay, self.pay)
        self.assertEqual([r.status_code for r in responses], [200, 400])
        state = await self.snapshot()
        self.assertTrue(state["bookings"][1][3])
        self.assertEqual(state["stock"][1], 4)
        self.assertEqual(state["products"], [(1, 1, 1), (2, 1, 1)])

    async def test_panel_and_api_payment_share_protection(self):
        responses = await self.payment_race(lambda: self.pay(kind="panel"), self.pay)
        self.assertEqual([r.status_code for r in responses], [303, 400])
        self.assertNotIn("erro=", responses[0].headers["location"])
        self.assertEqual((await self.snapshot())["stock"][1], 4)

    async def test_two_professionals_cannot_sell_the_same_last_unit(self):
        await self.stock(**{"1": 1})
        before = await self.snapshot()
        responses = await self.payment_race(self.pay, lambda: self.pay(booking=2))
        self.assertEqual([r.status_code for r in responses], [200, 400])
        state = await self.snapshot()
        self.assertEqual(state["stock"][1], 0)
        self.assertTrue(state["bookings"][1][3])
        self.assertEqual(state["bookings"][2], before["bookings"][2])

    async def test_distinct_payments_with_enough_stock_both_succeed(self):
        responses = await self.payment_race(lambda: self.pay(products={1: 2}),
                                            lambda: self.pay(booking=2, products={1: 2}))
        self.assertEqual([r.status_code for r in responses], [200, 200])
        state = await self.snapshot()
        self.assertEqual(state["stock"][1], 1)
        self.assertEqual(state["products"], [(1, 1, 2), (2, 1, 2)])

    async def test_payment_prevents_concurrent_edit_of_closed_booking(self):
        responses = await self.payment_race(self.pay, self.edit)
        self.assertEqual([r.status_code for r in responses], [200, 303])
        self.assertIn("erro=", responses[1].headers["location"])
        self.assertEqual((await self.snapshot())["bookings"][1], ("2030-01-02", "09:00", 1, True, 20))

    async def test_payment_reads_latest_state_after_waiting_for_edit(self):
        responses = await BookingRescheduleConcurrencyTests.race(self, self.edit, self.pay)
        self.assertEqual([r.status_code for r in responses], [303, 200])
        self.assertNotIn("erro=", responses[0].headers["location"])
        self.assertEqual((await self.snapshot())["bookings"][1], ("2030-01-03", "08:30", 2, True, 20))

    async def test_cached_unpaid_booking_cannot_be_paid_again(self):
        from sqlalchemy import select
        from sqlalchemy.orm import selectinload
        from app.models import Agendamento
        from app.services.agendamento_service import confirmar_pagamento_e_baixar_estoque
        async with self.sessions() as stale:
            cached = (await stale.execute(select(Agendamento).where(Agendamento.id == 1).options(
                selectinload(Agendamento.servicos), selectinload(Agendamento.produtos)))).scalars().first()
            self.assertFalse(cached.pago)
            self.assertEqual((await self.pay()).status_code, 200)
            before = await self.snapshot()
            with self.assertRaises(ValueError):
                await confirmar_pagamento_e_baixar_estoque(stale, 1, [1], {1: 1})
            self.assertFalse(stale.in_transaction())
        self.assertEqual(await self.snapshot(), before)

    async def test_cached_product_stock_is_reloaded(self):
        from app.models import Produto
        from app.services.agendamento_service import confirmar_pagamento_e_baixar_estoque
        await self.stock(**{"1": 1})
        async with self.sessions() as stale:
            product = await stale.get(Produto, 1)
            self.assertEqual(product.estoque, 1)
            self.assertEqual((await self.pay(booking=2)).status_code, 200)
            before = await self.snapshot()
            with self.assertRaises(ValueError):
                await confirmar_pagamento_e_baixar_estoque(stale, 1, [1], {1: 1})
            self.assertFalse(stale.in_transaction())
        self.assertEqual(await self.snapshot(), before)

    async def test_service_failure_rolls_back_all_payment_changes(self):
        from app.services.agendamento_service import confirmar_pagamento_e_baixar_estoque
        before = await self.snapshot()
        async with self.sessions() as db:
            with self.assertRaises(ValueError):
                await confirmar_pagamento_e_baixar_estoque(db, 1, [2], {1: 2, 2: 1})
            self.assertFalse(db.in_transaction())
        self.assertEqual(await self.snapshot(), before)

    async def test_product_lock_order_and_totals_are_preserved(self):
        from app.services import agendamento_service as service
        await self.stock(**{"2": 3})
        ids = []
        original = service._buscar_produto_para_pagamento
        async def record_product(db, product_id):
            ids.append(product_id)
            return await original(db, product_id)
        with patch.object(service, "_buscar_produto_para_pagamento", new=record_product):
            async with self.sessions() as db:
                result = await service.confirmar_pagamento_e_baixar_estoque(db, 1, [1], {2: 1, 1: 2})
        self.assertEqual(ids, [1, 2])
        self.assertEqual(result["total_geral"], 60.0)
        state = await self.snapshot()
        self.assertEqual(state["stock"], {1: 3, 2: 2})
        self.assertEqual(state["products"], [(1, 1, 2), (1, 2, 1), (2, 1, 1)])

    async def test_reversed_product_orders_do_not_lose_stock_updates(self):
        await self.stock(**{"2": 5})
        responses = await self.payment_race(lambda: self.pay(products={2: 1, 1: 1}),
                                            lambda: self.pay(booking=2, products={1: 1, 2: 1}))
        self.assertEqual([r.status_code for r in responses], [200, 200])
        self.assertEqual((await self.snapshot())["stock"], {1: 3, 2: 3})


class PaymentProductLockTests(unittest.IsolatedAsyncioTestCase):
    async def test_postgresql_locks_product_and_refreshes_cached_values(self):
        from sqlalchemy.dialects import postgresql
        from app.services.agendamento_service import _buscar_produto_para_pagamento
        db = Mock()
        db.get_bind.return_value.dialect.name = "postgresql"
        result = Mock()
        db.execute = AsyncMock(return_value=result)
        await _buscar_produto_para_pagamento(db, 7)
        query = db.execute.await_args.args[0]
        statement = query.compile(dialect=postgresql.dialect())
        self.assertIn("FOR UPDATE", str(statement))
        self.assertEqual(list(statement.params.values()), [7])
        self.assertTrue(query.get_execution_options()["populate_existing"])
        db.commit.assert_not_called()

    async def test_sqlite_product_query_uses_existing_write_transaction(self):
        from sqlalchemy.dialects import sqlite
        from app.services.agendamento_service import _buscar_produto_para_pagamento
        db = Mock()
        db.get_bind.return_value.dialect.name = "sqlite"
        db.execute = AsyncMock(return_value=Mock())
        await _buscar_produto_para_pagamento(db, 1)
        query = db.execute.await_args.args[0]
        self.assertNotIn("FOR UPDATE", str(query.compile(dialect=sqlite.dialect())))
        self.assertTrue(query.get_execution_options()["populate_existing"])
        db.commit.assert_not_called()


class CancellationPaymentConcurrencyTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await PaymentConcurrencyTests.asyncSetUp(self)
        self.client.cookies.clear()
        self.client.cookies.set("session", session_cookie({"cliente_autenticado": True, 
            "is_logged": True, "user_role": "admin", "cliente_id": 1,
        }))
        sender = patch("app.routers.cliente_publico.enviar_notificacoes_cancelamento", new=AsyncMock())
        self.cancel_sender = sender.start()
        self.addCleanup(sender.stop)

    async def pay(self):
        return await PaymentConcurrencyTests.pay(self)

    async def cancel(self, kind="customer"):
        if kind == "api":
            return await self.client.delete("/api/agendamentos/1")
        path = "/remover-agendamento/1" if kind == "admin" else "/cliente/cancelar/1"
        return await excluir_com_csrf(self.client,path)

    async def snapshot(self):
        return await PaymentConcurrencyTests.snapshot(self)

    async def cancellation_count(self):
        from sqlalchemy import select, func
        from app.models.notificacao import Notificacao
        async with self.sessions() as db:
            return await db.scalar(select(func.count()).select_from(Notificacao).where(
                Notificacao.titulo.like("%Cancelado%")))

    async def compete(self, first_stage, first_action, second_action):
        import asyncio
        from contextlib import ExitStack
        from sqlalchemy import event
        from sqlalchemy.ext.asyncio import AsyncSession
        from app.models import Agendamento
        from app.services import agendamento_service as service
        ready, competing, release = asyncio.Event(), asyncio.Event(), asyncio.Event()
        last_connection = None
        first_connection = None
        duration = service._get_duracao_total
        delete = AsyncSession.delete

        async def pause_first():
            nonlocal first_connection
            if not ready.is_set():
                first_connection = last_connection
                ready.set()
                await release.wait()
            else:
                competing.set()

        async def duration_probe(*args, **kwargs):
            await pause_first()
            return await duration(*args, **kwargs)

        async def delete_probe(db, obj):
            if isinstance(obj, Agendamento) and obj.id == 1:
                await pause_first()
            return await delete(db, obj)

        def observe(conn, cursor, statement, parameters, context, executemany):
            nonlocal last_connection
            last_connection = conn
            mutation = statement.lstrip().upper().startswith((
                "UPDATE AGENDAMENTOS", "UPDATE BARBEIROS", "DELETE FROM AGENDAMENTO",
            ))
            if ready.is_set() and mutation and conn is not first_connection:
                competing.set()

        event.listen(self.engine.sync_engine, "before_cursor_execute", observe)
        tasks = []
        try:
            with ExitStack() as stack:
                if first_stage == "payment":
                    stack.enter_context(patch.object(service, "_get_duracao_total", new=duration_probe))
                else:
                    stack.enter_context(patch.object(AsyncSession, "delete", new=delete_probe))
                tasks.append(asyncio.create_task(first_action()))
                await asyncio.wait_for(ready.wait(), 5)
                tasks.append(asyncio.create_task(second_action()))
                await asyncio.wait_for(competing.wait(), 5)
                release.set()
                return await asyncio.wait_for(asyncio.gather(*tasks), 10)
        finally:
            release.set()
            for task in tasks:
                if not task.done():
                    task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            event.remove(self.engine.sync_engine, "before_cursor_execute", observe)

    async def assert_payment_wins(self, kind):
        responses = await self.compete("payment", self.pay, lambda: self.cancel(kind))
        self.assertEqual(responses[0].status_code, 200)
        if kind == "api":
            self.assertEqual(responses[1].status_code, 409)
        else:
            self.assertEqual(responses[1].status_code, 303)
            self.assertIn("erro=", responses[1].headers["location"])
        state = await self.snapshot()
        self.assertTrue(state["bookings"][1][3])
        self.assertEqual(state["stock"][1], 4)
        self.assertEqual(state["products"], [(1, 1, 1), (2, 1, 1)])
        self.assertEqual(await self.cancellation_count(), 0)
        self.cancel_sender.assert_not_awaited()

    async def assert_cancellation_wins(self, kind):
        responses = await self.compete("delete", lambda: self.cancel(kind), self.pay)
        self.assertEqual(responses[1].status_code, 400)
        if kind == "api":
            self.assertEqual(responses[0].status_code, 204)
        else:
            self.assertEqual(responses[0].status_code, 303)
            self.assertNotIn("erro=", responses[0].headers["location"])
        state = await self.snapshot()
        self.assertNotIn(1, state["bookings"])
        self.assertEqual(state["stock"][1], 5)
        self.assertEqual(state["products"], [(2, 1, 1)])
        self.assertEqual(await self.cancellation_count(), 0 if kind == "api" else 1)

    async def test_customer_cancellation_waits_for_payment(self):
        await self.assert_payment_wins("customer")

    async def test_admin_cancellation_waits_for_payment(self):
        await self.assert_payment_wins("admin")

    async def test_api_cancellation_waits_for_payment(self):
        await self.assert_payment_wins("api")

    async def test_customer_cancellation_prevents_late_payment(self):
        await self.assert_cancellation_wins("customer")

    async def test_admin_cancellation_prevents_late_payment(self):
        await self.assert_cancellation_wins("admin")

    async def test_api_cancellation_prevents_late_payment(self):
        await self.assert_cancellation_wins("api")

    async def test_two_customer_cancellations_generate_only_one_notice(self):
        responses = await self.compete("delete", self.cancel, self.cancel)
        self.assertEqual([r.status_code for r in responses], [303, 303])
        self.assertNotIn("erro=", responses[0].headers["location"])
        self.assertIn("erro=", responses[1].headers["location"])
        self.assertEqual(await self.cancellation_count(), 1)
        self.cancel_sender.assert_awaited_once()

    async def test_cached_unpaid_booking_cannot_be_deleted_after_payment(self):
        from app.models import Agendamento
        from app.services.agendamento_service import remover_agendamento
        async with self.sessions() as stale:
            cached = await stale.get(Agendamento, 1)
            self.assertFalse(cached.pago)
            self.assertEqual((await self.pay()).status_code, 200)
            before = await self.snapshot()
            with self.assertRaises(ValueError):
                await remover_agendamento(stale, 1)
            self.assertFalse(stale.in_transaction())
        self.assertEqual(await self.snapshot(), before)
        self.assertEqual(await self.cancellation_count(), 0)

    async def test_service_delete_failure_releases_transaction_and_keeps_booking(self):
        from sqlalchemy.ext.asyncio import AsyncSession
        from app.services.agendamento_service import remover_agendamento
        before = await self.snapshot()
        async with self.sessions() as db:
            with patch.object(AsyncSession, "delete", new=AsyncMock(side_effect=RuntimeError("Falha simulada"))):
                with self.assertRaises(RuntimeError):
                    await remover_agendamento(db, 1)
            self.assertFalse(db.in_transaction())
        self.assertEqual(await self.snapshot(), before)

    async def test_customer_cannot_cancel_another_customers_booking(self):
        before = await self.snapshot()
        self.client.cookies.clear()
        self.client.cookies.set("session", session_cookie({"cliente_autenticado": True, "cliente_id": 2}))
        response = await self.cancel()
        self.assertEqual(response.status_code, 303)
        self.assertIn("erro=", response.headers["location"])
        self.assertEqual(await self.snapshot(), before)
        self.cancel_sender.assert_not_awaited()

    async def test_admin_unpaid_cancellation_preserves_audit_and_notice(self):
        from sqlalchemy import select
        from app.models.auditoria import AuditoriaAgendamento
        response = await self.cancel("admin")
        self.assertEqual(response.status_code, 303)
        self.assertNotIn("erro=", response.headers["location"])
        self.assertEqual(await self.cancellation_count(), 1)
        async with self.sessions() as db:
            audit = (await db.execute(select(AuditoriaAgendamento).where(
                AuditoriaAgendamento.agendamento_id == 1,
                AuditoriaAgendamento.acao == "removido"))).scalars().one()
            self.assertEqual([item["id"] for item in audit.servicos], [1])


class ClientDeletionConcurrencyTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await PaymentConcurrencyTests.asyncSetUp(self)
        from datetime import date, time
        from app.models import Agendamento, Cliente, Servico
        from app.models.notificacao import Notificacao
        async with self.sessions() as db:
            db.add(Cliente(id=2, nome="Outro cliente fictício", telefone="5500000000003",
                           data_nascimento=date(2000, 1, 1)))
            service = await db.get(Servico, 1)
            db.add(Agendamento(id=3, cliente_id=2, barbeiro_id=2, data=date(2030, 1, 3),
                               hora=time(11), duracao_minutos=20, servicos=[service]))
            db.add_all([Notificacao(tipo="agendamento", titulo="Aviso fictício 1", agendamento_id=1),
                        Notificacao(tipo="agendamento", titulo="Aviso fictício 2", agendamento_id=3)])
            await db.commit()

    async def pay(self):
        return await PaymentConcurrencyTests.pay(self, booking=2)

    async def delete_customer(self, kind="api", customer=1):
        if kind == "api":
            return await self.client.delete(f"/api/clientes/{customer}")
        return await excluir_com_csrf(self.client,f"/excluir-cliente/{customer}")

    async def create_booking(self):
        return await self.client.post("/api/agendamentos/", json={
            "cliente_id": 1, "barbeiro_id": 1, "data": "2030-01-03",
            "hora": "09:00", "servico_ids": [1],
        })

    async def assign_booking(self, booking=3, customer=1, kind="admin"):
        if kind == "api":
            return await self.client.put(f"/api/agendamentos/{booking}", json={"cliente_id": customer})
        return await self.client.post(f"/editar-agendamento/{booking}", data={
            "cliente": str(customer), "barbeiro": "1", "data": "2030-01-03",
            "hora": "11:00", "servico": "1",
        })

    async def state(self):
        from sqlalchemy import select
        from app.models import Agendamento, Cliente
        from app.models.notificacao import Notificacao
        result = await PaymentConcurrencyTests.snapshot(self)
        async with self.sessions() as db:
            result["clients"] = list((await db.execute(select(Cliente.id).order_by(Cliente.id))).scalars())
            result["owners"] = dict((await db.execute(select(Agendamento.id, Agendamento.cliente_id))).all())
            result["notices"] = [tuple(row) for row in (await db.execute(
                select(Notificacao.id, Notificacao.agendamento_id).order_by(Notificacao.id))).all()]
        return result

    async def race(self, first_stage, first_action, second_action):
        import asyncio
        from contextlib import ExitStack
        from sqlalchemy import event
        from sqlalchemy.ext.asyncio import AsyncSession
        from app.models import Cliente
        from app.services import agendamento_service as service
        ready, competing, release = asyncio.Event(), asyncio.Event(), asyncio.Event()
        last_connection = None
        first_connection = None
        duration, delete, conflict = service._get_duracao_total, AsyncSession.delete, service._checar_conflito

        async def pause_first():
            nonlocal first_connection
            if not ready.is_set():
                first_connection = last_connection
                ready.set()
                await release.wait()
            else:
                competing.set()

        async def duration_probe(*args, **kwargs):
            await pause_first()
            return await duration(*args, **kwargs)

        async def delete_probe(db, obj):
            if isinstance(obj, Cliente) and obj.id == 1:
                await pause_first()
            return await delete(db, obj)

        async def conflict_probe(*args, **kwargs):
            result = await conflict(*args, **kwargs)
            if not result:
                await pause_first()
            return result

        def observe(conn, cursor, statement, parameters, context, executemany):
            nonlocal last_connection
            last_connection = conn
            mutation = statement.lstrip().upper().startswith(("UPDATE ", "DELETE "))
            if ready.is_set() and mutation and conn is not first_connection:
                competing.set()

        event.listen(self.engine.sync_engine, "before_cursor_execute", observe)
        tasks = []
        try:
            with ExitStack() as stack:
                if first_stage == "payment":
                    stack.enter_context(patch.object(service, "_get_duracao_total", new=duration_probe))
                elif first_stage == "edit":
                    stack.enter_context(patch.object(service, "_checar_conflito", new=conflict_probe))
                else:
                    stack.enter_context(patch.object(AsyncSession, "delete", new=delete_probe))
                tasks.append(asyncio.create_task(first_action()))
                await asyncio.wait_for(ready.wait(), 5)
                tasks.append(asyncio.create_task(second_action()))
                await asyncio.wait_for(competing.wait(), 5)
                release.set()
                return await asyncio.wait_for(asyncio.gather(*tasks), 10)
        finally:
            release.set()
            for task in tasks:
                if not task.done():
                    task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            event.remove(self.engine.sync_engine, "before_cursor_execute", observe)

    async def assert_payment_wins(self, kind):
        before = await self.state()
        responses = await self.race("payment", self.pay, lambda: self.delete_customer(kind))
        self.assertEqual(responses[0].status_code, 200)
        if kind == "api":
            self.assertEqual(responses[1].status_code, 409)
        else:
            self.assertEqual(responses[1].status_code, 303)
            self.assertIn("erro=", responses[1].headers["location"])
        current = await self.state()
        self.assertEqual(current["clients"], before["clients"])
        self.assertEqual(current["owners"], before["owners"])
        self.assertEqual(current["notices"], before["notices"])
        self.assertTrue(current["bookings"][2][3])
        self.assertEqual(current["stock"][1], 4)

    async def test_api_cannot_delete_client_when_second_booking_is_being_paid(self):
        await self.assert_payment_wins("api")

    async def test_panel_cannot_delete_client_during_payment(self):
        await self.assert_payment_wins("panel")

    async def test_client_deletion_prevents_late_payment_and_preserves_other_clients(self):
        responses = await self.race("delete", self.delete_customer, self.pay)
        self.assertEqual([r.status_code for r in responses], [204, 400])
        current = await self.state()
        self.assertEqual(current["clients"], [2])
        self.assertEqual(current["owners"], {3: 2})
        self.assertEqual(current["notices"], [(2, 3)])
        self.assertEqual(current["stock"][1], 5)

    async def test_creation_and_reassignment_after_delete_cannot_leave_orphans(self):
        responses = await self.race("delete", self.delete_customer, self.create_booking)
        self.assertEqual([r.status_code for r in responses], [204, 409])
        before = await self.state()
        response = await self.assign_booking()
        self.assertEqual(response.status_code, 303)
        self.assertIn("erro=", response.headers["location"])
        self.assertEqual((await self.assign_booking(kind="api")).status_code, 404)
        self.assertEqual(await self.state(), before)
        self.assertEqual(before["owners"], {3: 2})

    async def test_booking_reassigned_out_of_client_survives_cascade(self):
        responses = await self.race("edit", lambda: self.assign_booking(booking=1, customer=2),
                                    self.delete_customer)
        self.assertEqual([r.status_code for r in responses], [303, 204])
        self.assertNotIn("erro=", responses[0].headers["location"])
        current = await self.state()
        self.assertEqual(current["clients"], [2])
        self.assertEqual(current["owners"], {1: 2, 3: 2})

    async def test_cached_collection_does_not_leave_new_unpaid_booking_orphaned(self):
        from sqlalchemy import select
        from sqlalchemy.orm import selectinload
        from app.models import Cliente
        from app.services.admin_service import excluir_cliente
        async with self.sessions() as stale:
            cached = (await stale.execute(select(Cliente).where(Cliente.id == 1).options(
                selectinload(Cliente.agendamentos)))).scalars().one()
            self.assertEqual(len(cached.agendamentos), 2)
            self.assertEqual((await self.create_booking()).status_code, 201)
            self.assertTrue(await excluir_cliente(stale, 1))
        current = await self.state()
        self.assertEqual(current["clients"], [2])
        self.assertEqual(current["owners"], {3: 2})

    async def test_cascade_failure_restores_client_bookings_links_and_notices(self):
        from sqlalchemy import event
        from app.services.admin_service import excluir_cliente
        before = await self.state()
        def fail_parent_delete(conn, cursor, statement, parameters, context, executemany):
            if statement.lstrip().upper().startswith("DELETE FROM CLIENTES"):
                raise RuntimeError("Falha fictícia ao excluir cliente")
        event.listen(self.engine.sync_engine, "before_cursor_execute", fail_parent_delete)
        try:
            async with self.sessions() as db:
                with self.assertRaises(RuntimeError):
                    await excluir_cliente(db, 1)
                self.assertFalse(db.in_transaction())
        finally:
            event.remove(self.engine.sync_engine, "before_cursor_execute", fail_parent_delete)
        self.assertEqual(await self.state(), before)

    async def test_missing_client_keeps_404_and_releases_service_transaction(self):
        from app.services.admin_service import excluir_cliente
        before = await self.state()
        self.assertEqual((await self.delete_customer(customer=999)).status_code, 404)
        async with self.sessions() as db:
            self.assertFalse(await excluir_cliente(db, 999))
            self.assertFalse(db.in_transaction())
        self.assertEqual(await self.state(), before)

    async def test_empty_client_can_still_be_deleted(self):
        from datetime import date
        from app.models import Cliente
        before = await self.state()
        async with self.sessions() as db:
            db.add(Cliente(id=3, nome="Cliente fictício sem reservas", telefone="5500000000004",
                           data_nascimento=date(2000, 1, 1)))
            await db.commit()
        self.assertEqual((await self.delete_customer(customer=3)).status_code, 204)
        self.assertEqual(await self.state(), before)


class ClientDeletionLockTests(unittest.IsolatedAsyncioTestCase):
    async def test_postgresql_shared_and_exclusive_guard_use_same_transaction_key(self):
        from sqlalchemy.dialects import postgresql
        from app.models import Cliente
        from app.services.coordenacao_agenda import proteger_gravacao_agenda, bloquear_exclusao_cliente
        db = Mock()
        db.get_bind.return_value.dialect.name = "postgresql"
        result = Mock()
        client = Cliente(id=1, nome="Fictício")
        result.scalars.return_value.first.return_value = client
        db.execute = AsyncMock(side_effect=[Mock(), Mock(), result])
        await proteger_gravacao_agenda(db)
        self.assertIs(await bloquear_exclusao_cliente(db, 1), client)
        queries = [call.args[0] for call in db.execute.await_args_list]
        statements = [query.compile(dialect=postgresql.dialect()) for query in queries]
        self.assertIn("pg_advisory_xact_lock_shared", str(statements[0]))
        self.assertIn("pg_advisory_xact_lock(", str(statements[1]))
        self.assertEqual(list(statements[0].params.values()), list(statements[1].params.values()))
        self.assertIn("FOR UPDATE", str(statements[2]))
        self.assertTrue(queries[2].get_execution_options()["populate_existing"])
        db.commit.assert_not_called()

    async def test_sqlite_exclusive_guard_obtains_write_lock_before_reading_client(self):
        from sqlalchemy.dialects import sqlite
        from app.services.coordenacao_agenda import proteger_gravacao_agenda, bloquear_exclusao_cliente
        db = Mock()
        db.get_bind.return_value.dialect.name = "sqlite"
        result = Mock()
        result.scalars.return_value.first.return_value = None
        db.execute = AsyncMock(side_effect=[Mock(), result])
        await proteger_gravacao_agenda(db)
        db.execute.assert_not_awaited()
        self.assertIsNone(await bloquear_exclusao_cliente(db, 1))
        queries = [call.args[0] for call in db.execute.await_args_list]
        self.assertTrue(str(queries[0].compile(dialect=sqlite.dialect())).startswith("UPDATE clientes"))
        self.assertTrue(queries[1].get_execution_options()["populate_existing"])
        db.commit.assert_not_called()

    async def test_unknown_database_fails_before_unprotected_operations(self):
        from app.services.coordenacao_agenda import proteger_gravacao_agenda, bloquear_exclusao_cliente
        db = Mock()
        db.get_bind.return_value.dialect.name = "desconhecido"
        db.execute = AsyncMock()
        for operation in (lambda: proteger_gravacao_agenda(db), lambda: bloquear_exclusao_cliente(db, 1)):
            with self.assertRaises(RuntimeError):
                await operation()
        db.execute.assert_not_awaited()


class PaymentDurationConflictTests(unittest.IsolatedAsyncioTestCase):
    """Aumento no pagamento não pode ocupar outra reserva nem deixar escrita parcial."""

    async def asyncSetUp(self):
        await PaymentRollbackTests.asyncSetUp(self)

    async def snapshot(self):
        return await PaymentRollbackTests.snapshot(self)

    async def other(self, day="2030-01-02", hour="09:30", barber=1, duration=20):
        from datetime import date, time
        from app.models import Agendamento, Barbeiro, Servico
        async with self.sessions() as db:
            if barber != 1:
                db.add(Barbeiro(id=barber, nome="Outro profissional fictício",
                               telefone="5500000000002"))
            service = await db.get(Servico, 1)
            db.add(Agendamento(id=2, cliente_id=1, barbeiro_id=barber,
                               data=date.fromisoformat(day), hora=time.fromisoformat(hour),
                               duracao_minutos=duration, servicos=[service]))
            await db.commit()

    async def original(self, **values):
        from sqlalchemy import update
        from app.models import Agendamento
        async with self.sessions() as db:
            await db.execute(update(Agendamento).where(Agendamento.id == 1).values(**values))
            await db.commit()

    async def pay(self, api=True, service=2):
        if api:
            return await self.client.post('/api/agendamentos/1/pagar', params={
                'servico_ids': str(service), 'produtos_qtd': json.dumps({1: 2})})
        return await self.client.post('/confirmar-pagamento/1', data={
            'servico': str(service), 'produto_id': '1', 'quantidade': '2'})

    async def test_panel_rejects_extension_without_changing_payment_services_or_stock(self):
        from urllib.parse import unquote
        await self.other()
        before = await self.snapshot()
        response = await self.pay(api=False)
        self.assertEqual(response.status_code, 303)
        self.assertIn('/confirmar-pagamento/1?erro=', response.headers['location'])
        self.assertIn('conflita', unquote(response.headers['location']))
        self.assertEqual(await self.snapshot(), before)

    async def test_api_rejects_extension_without_changing_payment_services_or_stock(self):
        await self.other()
        before = await self.snapshot()
        response = await self.pay()
        self.assertEqual(response.status_code, 400)
        self.assertIn('conflita', response.json()['detail'])
        self.assertEqual(await self.snapshot(), before)

    async def test_adjacent_booking_allows_extension_without_cleanup_buffer(self):
        await self.other(hour='09:45')
        response = await self.pay()
        self.assertEqual(response.status_code, 200)
        state = await self.snapshot()
        self.assertTrue(state['pago'])
        self.assertEqual(state['duracao'], 45)
        self.assertEqual(state['estoque'], [(1, 3), (2, 0)])
        self.assertIn((1, 2), state['servicos'])
        self.assertEqual(state['produtos'], [(1, 1, 2)])

    async def test_other_professional_does_not_block_extension(self):
        await self.other(hour='09:00', barber=2)
        self.assertEqual((await self.pay()).status_code, 200)

    async def test_previous_booking_ending_at_start_does_not_block_extension(self):
        await self.other(hour='08:40')
        self.assertEqual((await self.pay()).status_code, 200)

    async def test_unchanged_duration_keeps_existing_payment_behavior(self):
        await self.other(hour='09:10')
        self.assertEqual((await self.pay(service=1)).status_code, 200)
        self.assertEqual((await self.snapshot())['duracao'], 20)

    async def test_reduced_duration_keeps_existing_payment_behavior(self):
        await self.original(duracao_minutos=60)
        await self.other(hour='09:10')
        self.assertEqual((await self.pay(service=1)).status_code, 200)
        self.assertEqual((await self.snapshot())['duracao'], 20)

    async def test_sunday_outside_working_hours_remains_allowed(self):
        from datetime import date, time
        await self.original(data=date(2030, 1, 6), hora=time(23))
        self.assertEqual((await self.pay()).status_code, 200)

    async def test_extension_crossing_midnight_checks_next_date(self):
        from datetime import time
        await self.original(hora=time(23, 30))
        await self.other(day='2030-01-03', hour='00:10')
        before = await self.snapshot()
        self.assertEqual((await self.pay()).status_code, 400)
        self.assertEqual(await self.snapshot(), before)

    async def test_earlier_date_long_booking_is_checked(self):
        from datetime import date, time
        await self.original(data=date(2030, 1, 4), hora=time(0, 10))
        await self.other(hour='23:50', duration=1500)
        before = await self.snapshot()
        self.assertEqual((await self.pay()).status_code, 400)
        self.assertEqual(await self.snapshot(), before)

    async def test_overlap_with_seconds_is_not_truncated(self):
        from datetime import time
        await self.original(hora=time(9, 0, 30))
        await self.other(hour='09:45:15')
        before = await self.snapshot()
        self.assertEqual((await self.pay()).status_code, 400)
        self.assertEqual(await self.snapshot(), before)

    async def test_direct_service_releases_transaction_on_extension_conflict(self):
        from app.services.agendamento_service import confirmar_pagamento_e_baixar_estoque
        await self.other()
        before = await self.snapshot()
        async with self.sessions() as db:
            with self.assertRaisesRegex(ValueError, 'conflita'):
                await confirmar_pagamento_e_baixar_estoque(db, 1, [2], {1: 2})
            self.assertFalse(db.in_transaction())
        self.assertEqual(await self.snapshot(), before)


class PaymentDurationConcurrencyTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await BookingCreationConcurrencyTests.asyncSetUp(self)

    async def pay(self):
        return await self.client.post('/api/agendamentos/1/pagar', params={
            'servico_ids': '2', 'produtos_qtd': json.dumps({1: 2})})

    async def create(self):
        return await self.client.post('/marcar-horario', data={
            'cliente': '1', 'barbeiro': '1', 'data': '2030-01-02',
            'hora': '09:30', 'servico': '1'})

    async def test_payment_extension_wins_and_waiting_creation_is_rejected(self):
        paid, created = await PaymentConcurrencyTests.payment_race(self, self.pay, self.create)
        self.assertEqual(paid.status_code, 200)
        self.assertEqual(created.status_code, 303)
        self.assertIn('erro=', created.headers['location'])
        state = await PaymentConcurrencyTests.snapshot(self)
        self.assertEqual(set(state['bookings']), {1})
        self.assertTrue(state['bookings'][1][3])
        self.assertEqual(state['bookings'][1][4], 45)
        self.assertEqual(state['stock'][1], 3)

    async def test_creation_wins_and_waiting_payment_extension_is_rejected(self):
        created, paid = await BookingRescheduleConcurrencyTests.race(self, self.create, self.pay)
        self.assertEqual(created.status_code, 303)
        self.assertNotIn('erro=', created.headers['location'])
        self.assertEqual(paid.status_code, 400)
        state = await PaymentConcurrencyTests.snapshot(self)
        self.assertEqual(set(state['bookings']), {1, 2})
        self.assertFalse(state['bookings'][1][3])
        self.assertEqual(state['bookings'][1][4], 20)
        self.assertEqual(state['stock'][1], 5)
        self.assertEqual(state['products'], [(1, 1, 1)])
        self.assertEqual(state['services'], [(1, 1), (2, 1)])
