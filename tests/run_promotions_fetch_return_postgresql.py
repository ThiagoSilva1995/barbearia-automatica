"""Transporte opt-in em PostgreSQL descartável, reaproveitando isolamento e limpeza."""
import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import run_postgresql_validation as infra
from promotion_phase2_support import Phase2Fixtures
from test_promotions_fetch_return import FetchReturnCases
OriginalCase=infra.PostgreSQLValidationTests

class FetchReturnPostgreSQLTests(FetchReturnCases,Phase2Fixtures,unittest.IsolatedAsyncioTestCase):
    remove_schema=OriginalCase.remove_schema
    async def asyncSetUp(self):
        await OriginalCase.asyncSetUp(self)
        await self.preparar_fase2();await self.preparar_retorno()

if __name__=='__main__':
    infra.PostgreSQLValidationTests=FetchReturnPostgreSQLTests
    raise SystemExit(infra.main())
