"""Ciclo promocional em container PostgreSQL novo/tmpfs, sem8003 ou Evolution."""
import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import run_postgresql_validation as infra
from test_promotions_alert_lifecycle import LifecycleCases
OriginalCase=infra.PostgreSQLValidationTests

class PromotionalAlertLifecyclePostgreSQLTests(LifecycleCases,unittest.IsolatedAsyncioTestCase):
    remove_schema=OriginalCase.remove_schema
    async def asyncSetUp(self):
        await OriginalCase.asyncSetUp(self)
        await self.preparar_ciclo()

if __name__=='__main__':
    infra.PostgreSQLValidationTests=PromotionalAlertLifecyclePostgreSQLTests
    raise SystemExit(infra.main())
