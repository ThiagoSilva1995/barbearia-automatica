"""Integração V2 de recorrência em PostgreSQL novo/tmpfs/loopback; nenhum serviço em uso."""
import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run_postgresql_validation as infra
from test_promotions_alerts_v2_routes import V2RoutesCases, V2RoutesFixtures

OriginalCase = infra.PostgreSQLValidationTests


class V2RoutesPostgreSQLTests(V2RoutesCases, V2RoutesFixtures, unittest.IsolatedAsyncioTestCase):
    remove_schema = OriginalCase.remove_schema

    async def asyncSetUp(self):
        await OriginalCase.asyncSetUp(self)
        await self.preparar_avisos()
        await self.preparar_v2()


if __name__ == '__main__':
    infra.PostgreSQLValidationTests = V2RoutesPostgreSQLTests
    raise SystemExit(infra.main())
