"""Validação do Alerta Diário simples de promoções em PostgreSQL 15.18 descartável (tmpfs/loopback)."""
import asyncio
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import run_postgresql_validation as infra
from test_alerta_diario_promocoes import AlertaDiarioCases, AlertaDiarioFixtures, dt_sp

OriginalCase = infra.PostgreSQLValidationTests


class AlertaDiarioPostgreSQLTests(AlertaDiarioCases, AlertaDiarioFixtures, unittest.IsolatedAsyncioTestCase):
    remove_schema = OriginalCase.remove_schema

    async def asyncSetUp(self):
        await OriginalCase.asyncSetUp(self)
        await self.preparar_alerta_diario(infra.KEY, instalar_22_e_24=True)

    async def test_13_concorrencia_pesada_postgresql_tres_workers(self):
        from sqlalchemy import func, select
        from app.models.alerta_diario_promocao import PromocaoAlertaDiario
        from app.services.alerta_diario_promocoes_service import executar_disparo_diario

        await self.criar_promo_direto(titulo='Concorrência PG 3 Workers')
        envios = []

        async def enviar_pg(telefone, _texto):
            await asyncio.sleep(0.05)
            envios.append(telefone)
            return True

        resultados = await asyncio.gather(
            executar_disparo_diario(
                self.sessions, enviar_fn=enviar_pg, relogio=lambda: dt_sp(2030, 1, 7, 8, 0), espacamento_segundos=0
            ),
            executar_disparo_diario(
                self.sessions, enviar_fn=enviar_pg, relogio=lambda: dt_sp(2030, 1, 7, 8, 0), espacamento_segundos=0
            ),
            executar_disparo_diario(
                self.sessions, enviar_fn=enviar_pg, relogio=lambda: dt_sp(2030, 1, 7, 8, 0), espacamento_segundos=0
            ),
        )
        self.assertEqual(sum(r['enviados'] for r in resultados), 3)
        self.assertEqual(sum(r['ja_enviados'] for r in resultados), 6)
        self.assertEqual(sorted(envios), ['5555993334455', '5573991112233', '5573992223344'])
        async with self.sessions() as db:
            total = await db.scalar(select(func.count()).select_from(PromocaoAlertaDiario))
        self.assertEqual(total, 3)


if __name__ == '__main__':
    infra.PostgreSQLValidationTests = AlertaDiarioPostgreSQLTests
    raise SystemExit(infra.main())
