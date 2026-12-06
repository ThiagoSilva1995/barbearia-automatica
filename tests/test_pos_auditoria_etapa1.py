"""Testes automatizados da Etapa 1 Pós-Auditoria (SQLite descartável, sem rede externa)."""
from __future__ import annotations
from exclusoes_test_support import excluir_com_csrf

import base64
from datetime import date, time
from decimal import Decimal
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import AsyncMock, patch
from urllib.parse import unquote_plus

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import httpx
from itsdangerous import TimestampSigner
from sqlalchemy import event, func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import selectinload
from sqlalchemy.pool import NullPool

import test_auth_access as base

setUpModule = base.setUpModule


class PosAuditoriaEtapa1Tests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self._tmpdir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.db_path = os.path.join(self._tmpdir.name, "etapa1.db")
        self.engine = create_async_engine(
            f"sqlite+aiosqlite:///{self.db_path}",
            echo=False,
            poolclass=NullPool,
        )
        self.sessions = async_sessionmaker(
            self.engine, class_=AsyncSession, expire_on_commit=False
        )

        from app.database import Base, get_db
        import app.models  # noqa: F401
        from app.models.auditoria import AuditoriaAgendamento  # noqa: F401
        from app.models.bloqueio import BloqueioHorario  # noqa: F401
        from app.models.fila_espera import FilaEspera  # noqa: F401
        from app.models.notificacao import Notificacao  # noqa: F401
        from app.routers import auth as auth_router

        auth_router._FALHAS_LOGIN.clear()

        @event.listens_for(self.engine.sync_engine, "connect")
        def _fk_on(dbapi_conn, _):
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()

        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        self.app = base.application

        async def _override_db():
            async with self.sessions() as s:
                try:
                    yield s
                    await s.commit()
                except Exception:
                    await s.rollback()
                    raise

        self.app.dependency_overrides[get_db] = _override_db

        from app.models import Barbeiro, Cliente, Configuracao, Produto, Servico

        async with self.sessions() as db:
            db.add(
                Configuracao(
                    nome_fantasia="Barbearia Etapa 1",
                    intervalo_minutos=30,
                    admin_senha="senha_admin_utf8_áé",
                )
            )
            db.add(Barbeiro(id=1, nome="Carlos", telefone="5573999990001"))
            db.add(
                Cliente(
                    id=1,
                    nome="Cliente Existente",
                    telefone="5573991112233",
                    data_nascimento=date(1995, 5, 10),
                )
            )
            db.add_all(
                [
                    Servico(id=1, nome="Corte", preco=Decimal("35.00"), duracao_minutos=30),
                    Servico(id=2, nome="Barba", preco=Decimal("25.00"), duracao_minutos=20),
                    Produto(id=1, nome="Pomada", preco=Decimal("30.00"), estoque=10),
                ]
            )
            await db.commit()

    async def asyncTearDown(self):
        from app.routers import auth as auth_router

        auth_router._FALHAS_LOGIN.clear()
        self.app.dependency_overrides.clear()
        await self.engine.dispose()
        self._tmpdir.cleanup()

    def _client(self, session_data: dict | None = None) -> httpx.AsyncClient:
        transport = httpx.ASGITransport(app=self.app)
        cookies = {"session": base.session_cookie(session_data)} if session_data else None
        return httpx.AsyncClient(
            transport=transport,
            base_url="http://testserver",
            cookies=cookies,
            follow_redirects=False,
        )

    def _decode_session_cookie(self, response: httpx.Response) -> dict:
        val = response.cookies.get("session")
        if not val:
            return {}
        payload = TimestampSigner(base.TEST_KEY).unsign(val)
        return json.loads(base64.b64decode(payload))

    async def test_01_cliente_cadastrar_validacao_duplicidade_normalizacao_e_rollback(self):
        from app.models import Cliente

        async with self._client() as client:
            # 1) Nome vazio/só espaços e telefone curto -> rejeita 303 amigável
            r_nome = await client.post(
                "/cliente/cadastrar",
                data={"nome": "   ", "telefone": "73998887766", "data_nascimento": "1998-04-12"},
            )
            self.assertEqual(r_nome.status_code, 303)
            self.assertIn("/cliente?erro=", r_nome.headers["location"])

            r_tel_curto = await client.post(
                "/cliente/cadastrar",
                data={"nome": "Maria", "telefone": "998887766", "data_nascimento": "1998-04-12"},
            )
            self.assertEqual(r_tel_curto.status_code, 303)
            self.assertIn("/cliente?erro=", r_tel_curto.headers["location"])

            r_data_inv = await client.post(
                "/cliente/cadastrar",
                data={"nome": "Maria", "telefone": "73998887766", "data_nascimento": "2099-01-01"},
            )
            self.assertEqual(r_data_inv.status_code, 303)
            self.assertIn("/cliente?erro=", r_data_inv.headers["location"])

            # 2) Tentativas de duplicar telefone já existente (com/sem DDI 55, máscara, 0+DDD)
            for variante in (
                "5573991112233",
                "(73) 99111-2233",
                "+55 (73) 99111-2233",
                "073991112233",
                "005573991112233",
            ):
                r_dup = await client.post(
                    "/cliente/cadastrar",
                    data={
                        "nome": "Tentativa Duplicada",
                        "telefone": variante,
                        "data_nascimento": "1995-05-10",
                    },
                )
                self.assertEqual(r_dup.status_code, 303)
                loc_decoded = unquote_plus(r_dup.headers["location"])
                self.assertIn("Este WhatsApp já possui cadastro", loc_decoded)

            # Confirma que não criou duplicata e que o cliente original continua autenticando
            async with self.sessions() as db:
                total = await db.scalar(select(func.count(Cliente.id)))
                self.assertEqual(total, 1)

            r_login_orig = await client.post(
                "/cliente/acessar",
                data={"telefone": "(73) 99111-2233", "data_nascimento": "1995"},
            )
            self.assertEqual(r_login_orig.status_code, 303)
            self.assertEqual(r_login_orig.headers["location"], "/cliente/meus-agendamentos")
            client.cookies.clear()

            # 3) Cadastro válido com DDD 55 e espaços ao redor -> strip + salva 5555998887766
            r_ok = await client.post(
                "/cliente/cadastrar",
                data={
                    "nome": "  Pedro Gaucho  ",
                    "telefone": "  (55) 99888-7766  ",
                    "data_nascimento": "1992-08-20",
                },
            )
            self.assertEqual(r_ok.status_code, 303)
            self.assertEqual(r_ok.headers["location"], "/cliente/agendar")
            async with self.sessions() as db:
                pedro = await db.scalar(select(Cliente).where(Cliente.id == 2))
                self.assertEqual(pedro.nome, "Pedro Gaucho")
                self.assertEqual(pedro.telefone, "5555998887766")

            # Login com DDD 55 funciona tanto com 11 dígitos quanto com +55
            for entrada_rs in ("55998887766", "+55 (55) 99888-7766"):
                client.cookies.clear()
                r_rs = await client.post(
                    "/cliente/acessar",
                    data={"telefone": entrada_rs, "data_nascimento": "1992"},
                )
                self.assertEqual(r_rs.status_code, 303)
                self.assertEqual(r_rs.headers["location"], "/cliente/meus-agendamentos")

            # 4) Exceção SQL inesperada no commit faz rollback, retorna 303 limpo e não vaza SQL
            client.cookies.clear()
            erro_sql = SQLAlchemyError("falha simulada\n[SQL: INSERT INTO clientes VALUES (...)]")
            # 1ª chamada (commit da rota) falha; a seguinte (commit final do get_db após rollback) segue normal.
            with patch.object(AsyncSession, "commit", new=AsyncMock(side_effect=[erro_sql, None])):
                r_err = await client.post(
                    "/cliente/cadastrar",
                    data={
                        "nome": "Teste Rollback",
                        "telefone": "73997776655",
                        "data_nascimento": "1994-02-10",
                    },
                )
            self.assertEqual(r_err.status_code, 303)
            loc_err = r_err.headers["location"]
            self.assertNotIn("\n", loc_err)
            self.assertNotIn("SQL", unquote_plus(loc_err))
            self.assertNotIn("INSERT", unquote_plus(loc_err))
            async with self.sessions() as db:
                self.assertEqual(await db.scalar(select(func.count(Cliente.id))), 2)

    async def test_02_redirects_erro_quote_plus_sem_quebra_header_nem_sql_cru(self):
        from app.models import Agendamento

        async with self.sessions() as db:
            agd = Agendamento(
                id=1,
                cliente_id=1,
                barbeiro_id=1,
                data=date(2030, 1, 2),
                hora=time(10, 0),
                duracao_minutos=30,
                pago=False,
            )
            db.add(agd)
            await db.commit()

        erro_negocio_multilinha = ValueError("Motivo controlado\nSegunda linha")
        erro_sql_cru = SQLAlchemyError("erro interno\n[SQL: UPDATE agendamentos SET ...]")

        # Rotas staff
        async with self._client({"is_logged": True, "user_role": "admin"}) as staff:
            with patch("app.routers.agenda.criar_agendamento", new=AsyncMock(side_effect=erro_negocio_multilinha)):
                r1 = await staff.post(
                    "/marcar-horario",
                    data={"cliente": "1", "barbeiro": "1", "data": "2030-01-02", "hora": "11:00", "servico": "1"},
                )
            self.assertEqual(r1.status_code, 303)
            self.assertNotIn("\n", r1.headers["location"])
            self.assertIn("%0A", r1.headers["location"])

            with patch(
                "app.routers.agenda.confirmar_pagamento_e_baixar_estoque",
                new=AsyncMock(side_effect=erro_negocio_multilinha),
            ):
                r2 = await staff.post("/confirmar-pagamento/1", data={"servico": "1"})
            self.assertEqual(r2.status_code, 303)
            self.assertNotIn("\n", r2.headers["location"])
            self.assertIn("%0A", r2.headers["location"])

            with patch("app.routers.agenda.verificar_disponibilidade", new=AsyncMock(side_effect=erro_sql_cru)):
                r3 = await staff.post(
                    "/editar-agendamento/1",
                    data={"cliente": "1", "barbeiro": "1", "data": "2030-01-02", "hora": "11:00", "servico": "1"},
                )
            self.assertEqual(r3.status_code, 303)
            self.assertNotIn("\n", r3.headers["location"])
            self.assertNotIn("SQL", unquote_plus(r3.headers["location"]))

            with patch("app.services.admin_service.atualizar_cliente", new=AsyncMock(side_effect=erro_negocio_multilinha)):
                r4 = await staff.post(
                    "/editar-cliente/1",
                    data={"nome": "Cliente", "telefone": "73991112233", "data_nascimento": "1995-05-10"},
                )
            self.assertEqual(r4.status_code, 303)
            self.assertNotIn("\n", r4.headers["location"])
            self.assertIn("%0A", r4.headers["location"])

            with patch("app.services.admin_service.atualizar_cliente", new=AsyncMock(side_effect=erro_sql_cru)):
                r4_sql = await staff.post(
                    "/editar-cliente/1",
                    data={"nome": "Cliente", "telefone": "73991112233", "data_nascimento": "1995-05-10"},
                )
            self.assertEqual(r4_sql.status_code, 303)
            self.assertNotIn("SQL", unquote_plus(r4_sql.headers["location"]))

            with patch("app.routers.cadastros.proteger_exclusao_catalogo", new=AsyncMock(side_effect=erro_sql_cru)):
                r5 = await excluir_com_csrf(staff,"/excluir-servico/1")
            self.assertEqual(r5.status_code, 303)
            self.assertNotIn("\n", r5.headers["location"])
            self.assertNotIn("SQL", unquote_plus(r5.headers["location"]))

        # Rotas cliente público
        sess_cli = {"cliente_id": 1, "cliente_autenticado": True, "cliente_nome": "Cliente Existente"}
        async with self._client(sess_cli) as cli:
            with patch("app.routers.cliente_publico.criar_agendamento", new=AsyncMock(side_effect=erro_negocio_multilinha)):
                rc1 = await cli.post(
                    "/cliente/agendar/confirmar",
                    data={"barbeiro": "1", "data": "2030-01-02", "hora": "11:00", "servico": "1"},
                )
            self.assertEqual(rc1.status_code, 303)
            self.assertNotIn("\n", rc1.headers["location"])
            self.assertIn("%0A", rc1.headers["location"])

            with patch("app.routers.cliente_publico.validar_horario_cliente", new=AsyncMock(side_effect=erro_negocio_multilinha)):
                rc2 = await cli.post(
                    "/cliente/editar/1",
                    data={"barbeiro": "1", "data": "2030-01-02", "hora": "11:00", "servico": "1"},
                )
            self.assertEqual(rc2.status_code, 303)
            self.assertNotIn("\n", rc2.headers["location"])
            self.assertIn("%0A", rc2.headers["location"])

            with patch("app.routers.cliente_publico.validar_horario_cliente", new=AsyncMock(side_effect=erro_sql_cru)):
                rc3 = await cli.post(
                    "/cliente/editar/1",
                    data={"barbeiro": "1", "data": "2030-01-02", "hora": "11:00", "servico": "1"},
                )
            self.assertEqual(rc3.status_code, 303)
            self.assertNotIn("\n", rc3.headers["location"])
            self.assertNotIn("SQL", unquote_plus(rc3.headers["location"]))

    async def test_03_phone_utils_ddd55_0055_vazio_e_api_clientes_telefone(self):
        from app.models import Cliente
        from app.utils.phone_utils import format_phone_for_display, format_phone_for_storage

        # Storage
        for entrada_vazia in ("", "   ", "---", "abc", "000"):
            self.assertEqual(format_phone_for_storage(entrada_vazia), "")

        self.assertEqual(format_phone_for_storage("55999998888"), "5555999998888")
        self.assertEqual(format_phone_for_storage("(55) 3222-3333"), "555532223333")
        self.assertEqual(format_phone_for_storage("5555999998888"), "5555999998888")
        self.assertEqual(format_phone_for_storage("005555999998888"), "5555999998888")
        self.assertEqual(format_phone_for_storage("005573999998888"), "5573999998888")
        self.assertEqual(format_phone_for_storage("073999998888"), "5573999998888")
        self.assertEqual(format_phone_for_storage("00000000000"), "5500000000000")

        # Display
        self.assertEqual(format_phone_for_display(""), "")
        self.assertEqual(format_phone_for_display("55999998888"), "+55 (55) 99999-8888")
        self.assertEqual(format_phone_for_display("5532223333"), "+55 (55) 3222-3333")
        self.assertEqual(format_phone_for_display("5555999998888"), "+55 (55) 99999-8888")
        self.assertEqual(format_phone_for_display("5573999999999"), "+55 (73) 99999-9999")

        # API /api/clientes/telefone/{telefone}
        async with self.sessions() as db:
            db.add_all(
                [
                    Cliente(nome="Final 55", telefone="5573999990055", data_nascimento=date(1990, 1, 1)),
                    Cliente(nome="Cliente RS", telefone="5555999998888", data_nascimento=date(1991, 2, 2)),
                ]
            )
            await db.commit()

        async with self._client({"is_logged": True, "user_role": "admin"}) as staff:
            for invalido in ("---", "abc", "55", "123"):
                r_404 = await staff.get(f"/api/clientes/telefone/{invalido}")
                self.assertEqual(r_404.status_code, 404, f"{invalido} deveria retornar 404")

            r_rs = await staff.get("/api/clientes/telefone/55999998888")
            self.assertEqual(r_rs.status_code, 200)
            dados = r_rs.json()
            self.assertEqual(len(dados), 1)
            self.assertEqual(dados[0]["nome"], "Cliente RS")

    async def test_04_edicao_publica_e_admin_deduplicam_servicos_e_preservam_regras(self):
        from app.models import Agendamento
        from app.models.servico import agendamento_servico

        async with self.sessions() as db:
            agd = Agendamento(
                id=1,
                cliente_id=1,
                barbeiro_id=1,
                data=date(2030, 1, 3),
                hora=time(10, 0),
                duracao_minutos=30,
                pago=False,
            )
            db.add(agd)
            await db.flush()
            await db.execute(agendamento_servico.insert().values(agendamento_id=1, servico_id=1))
            await db.commit()

        # 1) Edição pública: servico duplicado ["1", "2", "1", "2"] -> salva sem IntegrityError e duração 50min
        sess_cli = {"cliente_id": 1, "cliente_autenticado": True, "cliente_nome": "Cliente Existente"}
        async with self._client(sess_cli) as cli:
            with patch("app.routers.cliente_publico.enviar_notificacoes_alteracao", new=AsyncMock()):
                r_dup = await cli.post(
                    "/cliente/editar/1",
                    data={
                        "data": "2030-01-03",
                        "hora": "10:00",
                        "barbeiro": "1",
                        "servico": ["1", "2", "1", "2"],
                    },
                )
            self.assertEqual(r_dup.status_code, 303)
            self.assertIn("msg=", r_dup.headers["location"])

            async with self.sessions() as db:
                atual = await db.scalar(
                    select(Agendamento).options(selectinload(Agendamento.servicos)).where(Agendamento.id == 1)
                )
                self.assertEqual(atual.duracao_minutos, 50)
                self.assertEqual({s.id for s in atual.servicos}, {1, 2})

            # 2) Edição pública: servico vazio -> rejeita 303 amigável e preserva serviços existentes
            with patch("app.routers.cliente_publico.enviar_notificacoes_alteracao", new=AsyncMock()):
                r_vazio = await cli.post(
                    "/cliente/editar/1",
                    data={"data": "2030-01-03", "hora": "10:00", "barbeiro": "1"},
                )
            self.assertEqual(r_vazio.status_code, 303)
            self.assertIn("/cliente/editar/1?erro=", r_vazio.headers["location"])

            async with self.sessions() as db:
                atual2 = await db.scalar(
                    select(Agendamento).options(selectinload(Agendamento.servicos)).where(Agendamento.id == 1)
                )
                self.assertEqual({s.id for s in atual2.servicos}, {1, 2})

        # 3) Edição administrativa: servico duplicado + fallback de 30min quando vazio preservado!
        async with self._client({"is_logged": True, "user_role": "admin"}) as staff:
            r_adm_dup = await staff.post(
                "/editar-agendamento/1",
                data={
                    "cliente": "1",
                    "barbeiro": "1",
                    "data": "2030-01-03",
                    "hora": "14:00",
                    "servico": ["2", "1", "2"],
                },
            )
            self.assertEqual(r_adm_dup.status_code, 303)
            self.assertIn("msg=", r_adm_dup.headers["location"])

            r_adm_vazio = await staff.post(
                "/editar-agendamento/1",
                data={
                    "cliente": "1",
                    "barbeiro": "1",
                    "data": "2030-01-03",
                    "hora": "15:00",
                },
            )
            self.assertEqual(r_adm_vazio.status_code, 303)
            self.assertIn("msg=", r_adm_vazio.headers["location"])
            async with self.sessions() as db:
                atual_adm = await db.scalar(
                    select(Agendamento).options(selectinload(Agendamento.servicos)).where(Agendamento.id == 1)
                )
                self.assertEqual(atual_adm.duracao_minutos, 30)
                self.assertEqual([s.id for s in atual_adm.servicos], [])

    async def test_05_auth_compare_digest_limpa_sessao_cliente_e_protege_forca_bruta(self):
        from app.routers import auth as auth_router

        self.assertFalse(auth_router._senha_confere(None, "entrada-ficticia-para-teste"))
        self.assertFalse(auth_router._senha_confere("", ""))
        self.assertTrue(auth_router._senha_confere("senha_admin_utf8_áé", "senha_admin_utf8_áé"))

        # Login de staff limpa sessão prévia do cliente público
        sessao_mista = {
            "cliente_id": 1,
            "cliente_nome": "Cliente Existente",
            "cliente_autenticado": True,
        }
        async with self._client(sessao_mista) as client:
            r_ok = await client.post("/login", data={"senha": "senha_admin_utf8_áé"})
            self.assertEqual(r_ok.status_code, 303)
            self.assertEqual(r_ok.headers["location"], "/agendamentos")
            dados = self._decode_session_cookie(r_ok)
            self.assertTrue(dados["is_logged"])
            self.assertEqual(dados["user_role"], "admin")
            self.assertNotIn("cliente_id", dados)
            self.assertNotIn("cliente_nome", dados)
            self.assertNotIn("cliente_autenticado", dados)

        # Falhas consecutivas abaixo do limite são limpas ao acertar; 10 falhas bloqueiam a 11ª
        async with self._client() as client:
            for _ in range(3):
                r_fail = await client.post("/login", data={"senha": "errada"})
                self.assertEqual(r_fail.status_code, 303)
            r_acerto = await client.post("/login", data={"senha": "recepcao-ficticia"})
            self.assertEqual(r_acerto.status_code, 303)
            self.assertEqual(r_acerto.headers["location"], "/agendamentos")

            client.cookies.clear()
            for _ in range(10):
                await client.post("/login", data={"senha": "errada"})
            r_bloq = await client.post("/login", data={"senha": "recepcao-ficticia"})
            self.assertEqual(r_bloq.status_code, 303)
            self.assertIn("Muitas+tentativas", r_bloq.headers["location"])


if __name__ == "__main__":
    unittest.main()
