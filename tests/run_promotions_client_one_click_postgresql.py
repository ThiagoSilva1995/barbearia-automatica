"""Clique final público em PostgreSQL exclusivo/temporário; sem acesso à8003."""
import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import run_postgresql_validation as infra
from test_promotions_client_one_click import OneClickCases,OneClickFixtures
OriginalCase=infra.PostgreSQLValidationTests

class ClientOneClickPostgreSQLTests(OneClickCases,OneClickFixtures,unittest.IsolatedAsyncioTestCase):
    remove_schema=OriginalCase.remove_schema
    async def asyncSetUp(self):
        await OriginalCase.asyncSetUp(self)
        await self.prepare_public()

if __name__=='__main__':
    infra.PostgreSQLValidationTests=ClientOneClickPostgreSQLTests
    raise SystemExit(infra.main())
