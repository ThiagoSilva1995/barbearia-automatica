"""Público integral: PostgreSQL novo/tmpfs, sem banco existente ou WhatsApp real."""
import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import run_postgresql_validation as infra
from test_promotions_alerts_publico import PublicoCases,PublicoFixtures
OriginalCase=infra.PostgreSQLValidationTests
class PublicoPostgreSQLTests(PublicoCases,PublicoFixtures,unittest.IsolatedAsyncioTestCase):
    remove_schema=OriginalCase.remove_schema
    async def asyncSetUp(self):
        await OriginalCase.asyncSetUp(self);await self.preparar_avisos();await self.preparar_publico()
if __name__=='__main__':
    infra.PostgreSQLValidationTests=PublicoPostgreSQLTests
    raise SystemExit(infra.main())
