"""Validação da Repescagem Automática às 10:00 em PostgreSQL 15.18 descartável (tmpfs/loopback)."""
import asyncio
from pathlib import Path
import sys
import unittest
from unittest.mock import AsyncMock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import run_postgresql_validation as infra
from test_alerta_diario_promocoes import dt_sp
from test_repescagem_10h import Repescagem10hCases, Repescagem10hFixtures

OriginalCase = infra.PostgreSQLValidationTests


class Repescagem10hPostgreSQLTests(
    Repescagem10hCases, Repescagem10hFixtures, unittest.IsolatedAsyncioTestCase
):
    remove_schema = OriginalCase.remove_schema

    async def asyncSetUp(self):
        await OriginalCase.asyncSetUp(self)
        await self.preparar_repescagem_10h(infra.KEY)

    async def test_09_concorrencia_real_postgresql_dois_workers_as_10h(self):
        """Dois workers simultâneos às 10:00 garantem exatamente 1 envio de novidade por telefone."""
        from sqlalchemy import func, select

        from app.models.alerta_repescagem_promocao import PromocaoAlertaRepescagem
        from app.services.alerta_diario_promocoes_service import executar_disparo_diario

        await self.criar_promo_direto(titulo="Promo 08h PG")
        await executar_disparo_diario(
            self.sessions,
            enviar_fn=AsyncMock(return_value=True),
            enviar_imagem_fn=AsyncMock(return_value=True),
            relogio=lambda: dt_sp(2030, 1, 7, 8, 0),
            espacamento_segundos=0,
            habilitar_repescagem_10h=True,
        )

        # Cria novidade às 09:25
        await self.criar_promo_direto(titulo="Novidade Concorrencia PG")
        envios = []

        async def enviar_img_pg(telefone, _png, _legenda):
            await asyncio.sleep(0.05)
            envios.append(telefone)
            return True

        resultados = await asyncio.gather(
            executar_disparo_diario(
                self.sessions,
                enviar_fn=AsyncMock(return_value=True),
                enviar_imagem_fn=enviar_img_pg,
                relogio=lambda: dt_sp(2030, 1, 7, 10, 0),
                espacamento_segundos=0,
                habilitar_repescagem_10h=True,
            ),
            executar_disparo_diario(
                self.sessions,
                enviar_fn=AsyncMock(return_value=True),
                enviar_imagem_fn=enviar_img_pg,
                relogio=lambda: dt_sp(2030, 1, 7, 10, 0),
                espacamento_segundos=0,
                habilitar_repescagem_10h=True,
            ),
        )

        total_enviados = sum(r["repescagem_10h"]["enviados"] for r in resultados)
        total_ja = sum(r["repescagem_10h"]["ja_enviados"] for r in resultados)
        self.assertEqual(total_enviados, 3)
        self.assertEqual(total_ja, 3)
        self.assertEqual(sorted(envios), ["5555993334455", "5573991112233", "5573992223344"])

        async with self.sessions() as db:
            qtd = await db.scalar(select(func.count()).select_from(PromocaoAlertaRepescagem))
            self.assertEqual(qtd, 3)


if __name__ == "__main__":
    infra.PostgreSQLValidationTests = Repescagem10hPostgreSQLTests
    raise SystemExit(infra.main())
