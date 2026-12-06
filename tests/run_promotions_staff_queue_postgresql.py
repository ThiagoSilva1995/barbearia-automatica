"""Contrato administrativo/fila em PostgreSQL temporário do executor seguro."""
import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import run_postgresql_validation as infra
from promotion_phase2_support import Phase2Fixtures
from test_promotions_staff_queue_contract import StaffQueueContractCases
OriginalCase=infra.PostgreSQLValidationTests

class StaffQueuePostgreSQLTests(StaffQueueContractCases,Phase2Fixtures,unittest.IsolatedAsyncioTestCase):
    remove_schema=OriginalCase.remove_schema
    async def asyncSetUp(self):
        await OriginalCase.asyncSetUp(self)
        await self.preparar_fase2();self.montar_static()

if __name__=='__main__':
    infra.PostgreSQLValidationTests=StaffQueuePostgreSQLTests
    raise SystemExit(infra.main())
