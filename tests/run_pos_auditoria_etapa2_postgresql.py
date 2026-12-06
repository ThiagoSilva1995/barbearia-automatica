"""Etapa 2 em PostgreSQL novo/tmpfs/loopback; nenhum banco em uso."""
import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import run_postgresql_validation as infra
from test_pos_auditoria_etapa2 import Etapa2Cases,Etapa2Fixtures
OriginalCase=infra.PostgreSQLValidationTests
class Etapa2PostgreSQLTests(Etapa2Cases,Etapa2Fixtures,unittest.IsolatedAsyncioTestCase):
    remove_schema=OriginalCase.remove_schema
    async def asyncSetUp(self):
        await OriginalCase.asyncSetUp(self);await self.preparar_etapa2()
if __name__=='__main__':
    infra.PostgreSQLValidationTests=Etapa2PostgreSQLTests
    raise SystemExit(infra.main())
