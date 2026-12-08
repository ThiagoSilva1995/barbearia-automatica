import datetime as dt
import os
import re
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

os.environ.setdefault("SECRET_KEY", "chave-teste-servicos-midia-123456")
os.environ.setdefault("ADMIN_PASSWORD", "senha-admin-teste-123")

from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.agendamento import Agendamento  # noqa: E402
from app.models.barbeiro import Barbeiro  # noqa: E402
from app.models.cliente import Cliente  # noqa: E402
from app.models.configuracao import Configuracao  # noqa: E402
from app.models.servico import Servico  # noqa: E402


class ServicosMidiaERepetirUltimoTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.Session = async_sessionmaker(self.engine, class_=AsyncSession, expire_on_commit=False)

        async def _override_get_db():
            async with self.Session() as session:
                yield session
                await session.commit()

        app.dependency_overrides[get_db] = _override_get_db

        async with self.Session() as db:
            db.add(Configuracao(admin_senha="senha-admin-teste-123"))
            await db.commit()

    async def asyncTearDown(self):
        app.dependency_overrides.clear()
        await self.engine.dispose()

    async def test_cadastro_servico_com_categoria_e_imagem_valida(self):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://testserver",
            follow_redirects=False,
        ) as client:
            login = await client.post("/login", data={"senha": "senha-admin-teste-123"})
            self.assertEqual(login.status_code, 303)

            resp = await client.post(
                "/servicos",
                data={
                    "nome": "Degrade Navalhado Teste",
                    "preco": "45.00",
                    "duracao_minutos": "40",
                    "categoria": "Cortes",
                    "imagem_url": "/static/img/degrade.jpg",
                },
            )
            self.assertEqual(resp.status_code, 303)
            self.assertIn("msg=", resp.headers["location"])

            page = await client.get("/servicos")
            self.assertEqual(page.status_code, 200)
            self.assertIn("Degrade Navalhado Teste", page.text)

    async def test_cadastro_servico_normaliza_categoria_case_insensitive_e_rejeita_invalida(self):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://testserver",
            follow_redirects=False,
        ) as client:
            await client.post("/login", data={"senha": "senha-admin-teste-123"})

            resp_ok = await client.post(
                "/servicos",
                data={
                    "nome": "Corte Case Insensitive",
                    "preco": "40.00",
                    "duracao_minutos": "30",
                    "categoria": "  cortes  ",
                    "imagem_url": "https://cdn.exemplo.invalid/corte.jpg",
                },
            )
            self.assertEqual(resp_ok.status_code, 303)
            self.assertIn("msg=", resp_ok.headers["location"])

            resp_inv = await client.post(
                "/servicos",
                data={
                    "nome": "Corte Categoria Invalida",
                    "preco": "40.00",
                    "duracao_minutos": "30",
                    "categoria": "Desconhecida",
                },
            )
            self.assertEqual(resp_inv.status_code, 303)
            self.assertIn("erro=", resp_inv.headers["location"])

        async with self.Session() as db:
            serv_ok = (
                await db.execute(select(Servico).where(Servico.nome == "Corte Case Insensitive"))
            ).scalars().first()
            serv_inv = (
                await db.execute(select(Servico).where(Servico.nome == "Corte Categoria Invalida"))
            ).scalars().first()
        self.assertIsNotNone(serv_ok)
        self.assertEqual(serv_ok.categoria, "Cortes")
        self.assertIsNone(serv_inv)

    async def test_cadastro_servico_rejeita_imagem_javascript(self):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://testserver",
            follow_redirects=False,
        ) as client:
            await client.post("/login", data={"senha": "senha-admin-teste-123"})
            casos_invalidos = [
                ("Corte Invalido Js", "javascript:alert(1)"),
                ("Corte Invalido Data", "data:image/svg+xml,<svg/>"),
                ("Corte Invalido Traversal", "/static/../segredo.txt"),
                ("Corte Invalido Traversal Enc", "/static/%2e%2e/segredo.txt"),
                ("Corte Invalido Backslash", "/static/img\\x.jpg"),
                ("Corte Invalido Sem Host", "https://"),
                ("Corte Invalido Sem Host Path", "https:///foto.png"),
            ]
            for nome, url in casos_invalidos:
                with self.subTest(nome=nome, url=url):
                    resp = await client.post(
                        "/servicos",
                        data={
                            "nome": nome,
                            "preco": "35.00",
                            "duracao_minutos": "30",
                            "categoria": "Cortes",
                            "imagem_url": url,
                        },
                    )
                    self.assertEqual(resp.status_code, 303)
                    self.assertIn("erro=", resp.headers["location"])

        async with self.Session() as db:
            total = await db.scalar(select(func.count(Servico.id)))
        self.assertEqual(total, 0)

    async def test_cliente_agendar_exibe_repetir_ultimo_quando_ha_historico_pago(self):
        async with self.Session() as db:
            cliente = Cliente(
                nome="Cliente Historico",
                telefone="73999990011",
                data_nascimento=dt.date(1995, 5, 10),
            )
            barbeiro = Barbeiro(nome="Joao", telefone="73988880011")
            servico = Servico(
                nome="Corte Social Teste",
                preco=35,
                duracao_minutos=30,
                categoria="Cortes",
                imagem_url="/static/img/social.jpg",
            )
            db.add_all([cliente, barbeiro, servico])
            await db.flush()
            ag = Agendamento(
                cliente_id=cliente.id,
                barbeiro_id=barbeiro.id,
                data=dt.date(2025, 1, 10),
                hora=dt.time(10, 0),
                duracao_minutos=30,
                pago=True,
                is_confirmed=True,
            )
            ag.servicos.append(servico)
            db.add(ag)
            await db.commit()

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://testserver",
            follow_redirects=False,
        ) as client:
            login = await client.post(
                "/cliente/acessar",
                data={"telefone": "73999990011", "data_nascimento": "1995"},
            )
            self.assertEqual(login.status_code, 303)

            page = await client.get("/cliente/agendar")
            self.assertEqual(page.status_code, 200)
            self.assertIn("btn-repetir-ultimo", page.text)
            self.assertIn("/static/img/social.jpg", page.text)
            self.assertIn('data-categoria="Cortes"', page.text)

    async def test_repetir_ultimo_ignora_hoje_futuro_pago_e_grupo_familia(self):
        from app.models.familia_agendamento import (
            AgendamentoGrupo,
            AgendamentoGrupoItem,
            BaseFamilia,
            ClienteDependente,
        )

        async with self.engine.begin() as conn:
            await conn.run_sync(BaseFamilia.metadata.create_all)

        class _FixedDateTime(dt.datetime):
            @classmethod
            def now(cls, tz=None):
                base = cls(2026, 12, 7, 12, 0, 0)
                return tz.localize(base) if tz is not None else base

        async with self.Session() as db:
            cliente_misto = Cliente(
                nome="Cliente Misto Familia",
                telefone="73999990077",
                data_nascimento=dt.date(1994, 4, 15),
            )
            cliente_so_familia = Cliente(
                nome="Cliente So Familia",
                telefone="73999990088",
                data_nascimento=dt.date(1993, 3, 12),
            )
            barbeiro = Barbeiro(nome="Carlos", telefone="73988880077")
            serv_indiv = Servico(
                nome="Corte Titular Elegivel",
                preco=35,
                duracao_minutos=30,
                categoria="Cortes",
            )
            serv_hoje_futuro = Servico(
                nome="Corte Hoje Futuro",
                preco=40,
                duracao_minutos=30,
                categoria="Cortes",
            )
            serv_familia = Servico(
                nome="Corte Dependente Familia",
                preco=30,
                duracao_minutos=30,
                categoria="Cortes",
            )
            db.add_all(
                [
                    cliente_misto,
                    cliente_so_familia,
                    barbeiro,
                    serv_indiv,
                    serv_hoje_futuro,
                    serv_familia,
                ]
            )
            await db.flush()

            # 1) Passado de hoje (10:00 <= 12:00), individual, pago -> ELEGÍVEL
            ag_elegivel = Agendamento(
                cliente_id=cliente_misto.id,
                barbeiro_id=barbeiro.id,
                data=dt.date(2026, 12, 7),
                hora=dt.time(10, 0),
                duracao_minutos=30,
                pago=True,
                is_confirmed=True,
            )
            ag_elegivel.servicos.append(serv_indiv)

            # 2) Futuro de hoje (15:00 > 12:00), pago -> DEVE SER IGNORADO
            ag_hoje_futuro = Agendamento(
                cliente_id=cliente_misto.id,
                barbeiro_id=barbeiro.id,
                data=dt.date(2026, 12, 7),
                hora=dt.time(15, 0),
                duracao_minutos=30,
                pago=True,
                is_confirmed=True,
            )
            ag_hoje_futuro.servicos.append(serv_hoje_futuro)

            # 3) Passado de hoje (11:00 <= 12:00), pago, mas em grupo Família -> DEVE SER IGNORADO
            ag_familia = Agendamento(
                cliente_id=cliente_misto.id,
                barbeiro_id=barbeiro.id,
                data=dt.date(2026, 12, 7),
                hora=dt.time(11, 0),
                duracao_minutos=30,
                pago=True,
                is_confirmed=True,
            )
            ag_familia.servicos.append(serv_familia)

            # Cliente cujo único histórico pago/passado é de grupo Família -> sem botão
            ag_so_fam = Agendamento(
                cliente_id=cliente_so_familia.id,
                barbeiro_id=barbeiro.id,
                data=dt.date(2026, 12, 6),
                hora=dt.time(10, 0),
                duracao_minutos=30,
                pago=True,
                is_confirmed=True,
            )
            ag_so_fam.servicos.append(serv_familia)

            db.add_all([ag_elegivel, ag_hoje_futuro, ag_familia, ag_so_fam])
            await db.flush()

            dep = ClienteDependente(cliente_id=cliente_misto.id, nome="Filho Teste")
            grupo_misto = AgendamentoGrupo(cliente_id=cliente_misto.id)
            grupo_so_fam = AgendamentoGrupo(cliente_id=cliente_so_familia.id)
            db.add_all([dep, grupo_misto, grupo_so_fam])
            await db.flush()

            db.add_all(
                [
                    AgendamentoGrupoItem(
                        agendamento_id=ag_familia.id,
                        grupo_id=grupo_misto.id,
                        dependente_id=dep.id,
                        nome_atendido="Filho Teste",
                        ordem=1,
                    ),
                    AgendamentoGrupoItem(
                        agendamento_id=ag_so_fam.id,
                        grupo_id=grupo_so_fam.id,
                        dependente_id=None,
                        nome_atendido="Cliente So Familia",
                        ordem=1,
                    ),
                ]
            )
            await db.commit()
            expected_serv_id = str(serv_indiv.id)

        with patch("app.routers.cliente_publico.datetime", _FixedDateTime):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app),
                base_url="http://testserver",
                follow_redirects=False,
            ) as client:
                login = await client.post(
                    "/cliente/acessar",
                    data={"telefone": "73999990077", "data_nascimento": "1994"},
                )
                self.assertEqual(login.status_code, 303)
                page = await client.get("/cliente/agendar")
                self.assertEqual(page.status_code, 200)
                self.assertIn('id="btn-repetir-ultimo"', page.text)
                m_serv = re.search(
                    r'id="btn-repetir-ultimo"[^>]*data-servicos="([^"]+)"',
                    page.text,
                    flags=re.S,
                )
                self.assertIsNotNone(m_serv)
                self.assertEqual(m_serv.group(1), expected_serv_id)

            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app),
                base_url="http://testserver",
                follow_redirects=False,
            ) as client2:
                login2 = await client2.post(
                    "/cliente/acessar",
                    data={"telefone": "73999990088", "data_nascimento": "1993"},
                )
                self.assertEqual(login2.status_code, 303)
                page2 = await client2.get("/cliente/agendar")
                self.assertEqual(page2.status_code, 200)
                self.assertNotIn("btn-repetir-ultimo", page2.text)


if __name__ == "__main__":
    unittest.main()
