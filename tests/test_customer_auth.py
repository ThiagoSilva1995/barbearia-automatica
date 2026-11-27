"""Acesso do cliente com dados fictícios e SQLite descartável, sem lifespan/rede."""
import base64
import json
from datetime import date
import unittest
from itsdangerous import TimestampSigner
import test_auth_access as base

setUpModule = base.setUpModule


class CustomerBirthDateAuthTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await base.PaymentRollbackTests.asyncSetUp(self)
        self.client.cookies.clear()

    async def login(self, phone="5500000000000", birth="2000"):
        data = {"telefone": phone}
        if birth is not None:
            data["data_nascimento"] = birth
        return await self.client.post("/cliente/acessar", data=data)

    def cookie(self):
        value = self.client.cookies.get("session")
        if not value:
            return {}
        payload = TimestampSigner(base.TEST_KEY).unsign(value)
        return json.loads(base64.b64decode(payload))

    def set_session(self, data):
        self.client.cookies.clear()
        self.client.cookies.set("session", base.session_cookie(data), domain="testserver.local", path="/")

    async def assert_logged_out(self):
        response = await self.client.get("/cliente/meus-agendamentos")
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers["location"], "/cliente")

    async def test_phone_without_birth_date_no_longer_authenticates(self):
        response = await self.login(birth=None)
        self.assertEqual(response.status_code, 303)
        self.assertIn("/cliente?erro=", response.headers["location"])
        await self.assert_logged_out()

    async def test_wrong_birth_date_is_rejected_without_disclosing_input(self):
        response = await self.login(birth="2001")
        self.assertEqual(response.status_code, 303)
        self.assertIn("/cliente?erro=", response.headers["location"])
        self.assertNotIn("2001", response.headers["location"])
        await self.assert_logged_out()

    async def test_invalid_or_missing_dates_use_generic_error(self):
        for birth in ("", "invalida", "999", "20000", "20a0", "0000", "9999",
                      "2000-01-01", "31/12/2000", "２０００", "٢٠٠٠", " 2000", "2000 "):
            with self.subTest(birth=birth):
                self.client.cookies.clear()
                response = await self.login(birth=birth)
                self.assertEqual(response.status_code, 303)
                self.assertIn("/cliente?erro=", response.headers["location"])
                await self.assert_logged_out()

    async def test_matching_birth_date_opens_verified_customer_session(self):
        response = await self.login()
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers["location"], "/cliente/meus-agendamentos")
        data = self.cookie()
        self.assertEqual(data["cliente_id"], 1)
        self.assertIs(data["cliente_autenticado"], True)
        self.assertNotIn("data_nascimento", data)
        self.assertNotIn("2000-01-01", json.dumps(data))
        self.assertEqual((await self.client.get("/cliente/meus-agendamentos")).status_code, 200)

    async def test_year_matches_any_day_without_changing_complete_birth_date(self):
        from app.models import Cliente
        async with self.sessions() as db:
            customer = await db.get(Cliente, 1)
            customer.data_nascimento = date(2000, 5, 16)
            await db.commit()
        response = await self.login(birth="2000")
        self.assertEqual(response.headers["location"], "/cliente/meus-agendamentos")
        self.assertEqual(self.cookie()["cliente_id"], 1)
        async with self.sessions() as db:
            self.assertEqual((await db.get(Cliente, 1)).data_nascimento, date(2000, 5, 16))

    async def test_same_phone_and_year_with_different_birthdays_is_ambiguous(self):
        from app.models import Cliente
        async with self.sessions() as db:
            db.add(Cliente(nome="Outro cliente fictício", telefone="5500000000000",
                           data_nascimento=date(2000, 12, 31)))
            await db.commit()
        response = await self.login()
        self.assertEqual(response.status_code, 303)
        self.assertIn("/cliente?erro=", response.headers["location"])
        self.assertNotIn("cliente_autenticado", self.cookie())
        await self.assert_logged_out()

    async def test_phone_with_ddd_and_optional_country_format_is_accepted(self):
        for phone in ("00000000000", "(00) 00000-0000", "+55 (00) 00000-0000"):
            with self.subTest(phone=phone):
                self.client.cookies.clear()
                response = await self.login(phone=phone)
                self.assertEqual(response.status_code, 303)
                self.assertEqual(response.headers["location"], "/cliente/meus-agendamentos")
                self.assertEqual(self.cookie()["cliente_id"], 1)

    async def test_short_phone_cannot_authenticate_by_suffix(self):
        for phone in ("", "0", "000000000"):
            with self.subTest(phone=phone):
                self.client.cookies.clear()
                response = await self.login(phone=phone)
                self.assertEqual(response.status_code, 303)
                self.assertIn("/cliente?erro=", response.headers["location"])
                await self.assert_logged_out()

    async def test_wrong_ddd_does_not_authenticate_same_local_number(self):
        response = await self.login(phone="11000000000")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("cliente_autenticado", self.cookie())
        await self.assert_logged_out()

    async def test_unregistered_phone_keeps_registration_flow(self):
        response = await self.login(phone="5500000000002")
        self.assertEqual(response.status_code, 200)
        self.assertIn('action="/cliente/cadastrar"', response.text)
        self.assertNotIn("cliente_autenticado", self.cookie())
        await self.assert_logged_out()

    async def test_ambiguous_phone_is_rejected_instead_of_selecting_first_client(self):
        from app.models import Cliente
        async with self.sessions() as db:
            db.add(Cliente(nome="Outro cliente fictício", telefone="5500000000000",
                           data_nascimento=date(2000, 1, 1)))
            await db.commit()
        response = await self.login()
        self.assertEqual(response.status_code, 303)
        self.assertIn("/cliente?erro=", response.headers["location"])
        await self.assert_logged_out()

    async def test_failed_login_clears_previous_client_but_preserves_staff(self):
        self.set_session({"cliente_id": 1, "cliente_nome": "Fictício", "cliente_autenticado": True,
                          "is_logged": True, "user_role": "admin", "user_name": "Admin fictício"})
        await self.login(birth="2001")
        data = self.cookie()
        self.assertNotIn("cliente_id", data)
        self.assertNotIn("cliente_nome", data)
        self.assertNotIn("cliente_autenticado", data)
        self.assertIs(data["is_logged"], True)
        self.assertEqual(data["user_role"], "admin")
        await self.assert_logged_out()
        self.assertEqual((await self.client.get("/agendamentos")).status_code, 200)

    async def test_old_phone_only_sessions_cannot_reach_customer_or_queue_actions(self):
        before = await base.PaymentRollbackTests.snapshot(self)
        paths = [("GET", "/cliente/agendar"), ("POST", "/cliente/agendar/confirmar"),
                 ("GET", "/cliente/meus-agendamentos"), ("GET", "/cliente/editar/1"),
                 ("POST", "/cliente/editar/1"), ("GET", "/cliente/cancelar/1"),
                 ("GET", "/fila-espera/confirmar/1"), ("POST", "/fila-espera/confirmar/1/aceitar")]
        for method, path in paths:
            with self.subTest(method=method, path=path):
                self.set_session({"cliente_id": 1, "cliente_nome": "Sessão anterior"})
                response = await self.client.request(method, path)
                self.assertEqual(response.status_code, 303)
                self.assertTrue(response.headers["location"].startswith("/cliente"))
        self.assertEqual(await base.PaymentRollbackTests.snapshot(self), before)

    async def test_marker_requires_true_boolean_and_positive_integer_client_id(self):
        invalid = [{"cliente_id": 1, "cliente_autenticado": marker}
                   for marker in (False, "true", 1)]
        invalid += [{"cliente_id": customer, "cliente_autenticado": True}
                    for customer in (True, "1", 0, -1)]
        for data in invalid:
            with self.subTest(data=data):
                self.set_session(data)
                await self.assert_logged_out()

    async def test_registration_still_opens_verified_session_for_new_customer(self):
        response = await self.client.post("/cliente/cadastrar", data={
            "nome": "Novo Cliente Fictício", "telefone": "5500000000002",
            "data_nascimento": "2000-02-03"})
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers["location"], "/cliente/agendar")
        data = self.cookie()
        self.assertEqual(data["cliente_id"], 2)
        self.assertIs(data["cliente_autenticado"], True)
        self.assertNotIn("data_nascimento", data)

    async def test_logout_removes_verified_customer_session_and_preserves_staff(self):
        self.set_session({"cliente_id": 1, "cliente_nome": "Fictício", "cliente_autenticado": True,
                          "is_logged": True, "user_role": "admin"})
        response = await self.client.get("/cliente/sair")
        self.assertEqual(response.status_code, 303)
        data = self.cookie()
        self.assertNotIn("cliente_id", data)
        self.assertNotIn("cliente_autenticado", data)
        self.assertEqual(data["user_role"], "admin")
        await self.assert_logged_out()

    async def test_shared_phone_with_distinct_birth_dates_selects_matching_customer(self):
        from app.models import Cliente
        async with self.sessions() as db:
            db.add(Cliente(nome="Outro cliente fictício", telefone="5500000000000",
                           data_nascimento=date(2001, 1, 1)))
            await db.commit()
        response = await self.login(birth="2001")
        self.assertEqual(response.headers["location"], "/cliente/meus-agendamentos")
        self.assertEqual(self.cookie()["cliente_id"], 2)
        response = await self.login()
        self.assertEqual(response.headers["location"], "/cliente/meus-agendamentos")
        self.assertEqual(self.cookie()["cliente_id"], 1)
