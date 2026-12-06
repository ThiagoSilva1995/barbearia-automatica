"""Contrato V2 em PostgreSQL novo/tmpfs/loopback; nenhum serviço em uso."""
import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import run_postgresql_validation as infra
from test_promotions_alerts_recurrence import RecurrenceCases,RecurrenceFixtures
OriginalCase=infra.PostgreSQLValidationTests
class RecurrencePostgreSQLTests(RecurrenceCases,RecurrenceFixtures,unittest.IsolatedAsyncioTestCase):
    remove_schema=OriginalCase.remove_schema
    async def asyncSetUp(self):
        await OriginalCase.asyncSetUp(self);await self.preparar_recorrencia()
if __name__=='__main__':
    infra.PostgreSQLValidationTests=RecurrencePostgreSQLTests
    raise SystemExit(infra.main())
