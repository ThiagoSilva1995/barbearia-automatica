import datetime as dt
import os
import re
import sys
import unittest
from pathlib import Path

import httpx
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

os.environ.setdefault("SECRET_KEY", "chave-teste-paginacao-123456")
os.environ.setdefault("ADMIN_PASSWORD", "senha-admin-teste-123")

from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.agendamento import Agendamento  # noqa: E402
from app.models.barbeiro import Barbeiro  # noqa: E402
from app.models.cliente import Cliente  # noqa: E402
from app.models.configuracao import Configuracao  # noqa: E402
from app.models.servico import Servico  # noqa: E402


class MeusAgendamentosPaginacaoTests(unittest.IsolatedAsyncioTestCase):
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
            cliente = Cliente(
                nome="Cliente Paginacao",
                telefone="11999990011",
                data_nascimento=dt.date(1990, 5, 10),
            )
            barbeiro = Barbeiro(nome="Barbeiro Paginacao", telefone="11988887777")
            servico = Servico(nome="Corte Paginacao", preco=40.0, duracao_minutos=30)
            db.add_all([cliente, barbeiro, servico])
            await db.flush()

            base_data = dt.date(2026, 12, 1)
            for i in range(15):
                agd = Agendamento(
                    cliente_id=cliente.id,
                    barbeiro_id=barbeiro.id,
                    data=base_data + dt.timedelta(days=i),
                    hora=dt.time(10, 0),
                    duracao_minutos=30,
                    pago=False,
                    is_confirmed=True,
                )
                agd.servicos.append(servico)
                db.add(agd)

            await db.commit()

    async def asyncTearDown(self):
        app.dependency_overrides.clear()
        await self.engine.dispose()

    async def _autenticar_cliente(self, client: httpx.AsyncClient):
        resp = await client.post(
            "/cliente/acessar",
            data={"telefone": "11999990011", "data_nascimento": "1990"},
        )
        self.assertEqual(resp.status_code, 303)

    @staticmethod
    def _contar_agendamentos_html(html: str) -> int:
        return len(re.findall(r"Corte Paginacao", html))

    async def test_paginacao_15_agendamentos_e_limites(self):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://testserver",
            follow_redirects=False,
        ) as client:
            await self._autenticar_cliente(client)

            resp_p1 = await client.get("/cliente/meus-agendamentos")
            self.assertEqual(resp_p1.status_code, 200)
            self.assertEqual(self._contar_agendamentos_html(resp_p1.text), 10)

            resp_p2 = await client.get("/cliente/meus-agendamentos?pagina=2")
            self.assertEqual(resp_p2.status_code, 200)
            self.assertEqual(self._contar_agendamentos_html(resp_p2.text), 5)

            resp_acima = await client.get("/cliente/meus-agendamentos?pagina=99")
            self.assertEqual(resp_acima.status_code, 200)
            self.assertEqual(self._contar_agendamentos_html(resp_acima.text), 5)

            resp_zero = await client.get("/cliente/meus-agendamentos?pagina=0")
            self.assertEqual(resp_zero.status_code, 422)

            resp_neg = await client.get("/cliente/meus-agendamentos?pagina=-1")
            self.assertEqual(resp_neg.status_code, 422)


if __name__ == "__main__":
    unittest.main()
