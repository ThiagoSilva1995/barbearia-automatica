import datetime as dt
import os
import sys
import unittest
from pathlib import Path

import httpx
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

    async def test_cadastro_servico_rejeita_imagem_javascript(self):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://testserver",
            follow_redirects=False,
        ) as client:
            await client.post("/login", data={"senha": "senha-admin-teste-123"})
            resp = await client.post(
                "/servicos",
                data={
                    "nome": "Corte Invalido",
                    "preco": "35.00",
                    "duracao_minutos": "30",
                    "categoria": "Cortes",
                    "imagem_url": "javascript:alert(1)",
                },
            )
            self.assertEqual(resp.status_code, 303)
            self.assertIn("erro=", resp.headers["location"])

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


if __name__ == "__main__":
    unittest.main()
