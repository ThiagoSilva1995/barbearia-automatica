"""Integração de avisos: somente PostgreSQL novo/tmpfs/loopback e mocks."""
import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import run_postgresql_validation as infra
from test_promotions_alerts_integration import Etapa1Cases,AlertIntegrationFixtures
OriginalCase=infra.PostgreSQLValidationTests
class Etapa1PostgreSQLTests(Etapa1Cases,AlertIntegrationFixtures,unittest.IsolatedAsyncioTestCase):
    remove_schema=OriginalCase.remove_schema
    async def asyncSetUp(self):
        await OriginalCase.asyncSetUp(self);await self.preparar_avisos()
if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(add_help=False);parser.add_argument('--etapa',choices=('1','2','3','todas'),default='1')
    args,rest=parser.parse_known_args();sys.argv=[sys.argv[0],*rest]
    chosen=Etapa1PostgreSQLTests
    if args.etapa=='2':
        from test_promotions_alerts_activation import Etapa2Cases,ActivationFixtures
        class Etapa2PostgreSQLTests(Etapa2Cases,ActivationFixtures,unittest.IsolatedAsyncioTestCase):
            remove_schema=OriginalCase.remove_schema
            async def asyncSetUp(self):
                await OriginalCase.asyncSetUp(self);await self.preparar_avisos();await self.preparar_ativacao()
        chosen=Etapa2PostgreSQLTests
    if args.etapa=='3':
        from test_promotions_alerts_worker import Etapa3Cases,WorkerFixtures
        class Etapa3PostgreSQLTests(Etapa3Cases,WorkerFixtures,unittest.IsolatedAsyncioTestCase):
            remove_schema=OriginalCase.remove_schema
            async def asyncSetUp(self):
                await OriginalCase.asyncSetUp(self);await self.preparar_avisos();await self.preparar_ativacao();await self.preparar_worker()
        chosen=Etapa3PostgreSQLTests
    if args.etapa=='todas':
        from test_promotions_alerts_activation import Etapa2Cases
        from test_promotions_alerts_worker import Etapa3Cases,WorkerFixtures
        etapa2=set(unittest.defaultTestLoader.getTestCaseNames(Etapa2Cases))
        etapa3=set(unittest.defaultTestLoader.getTestCaseNames(Etapa3Cases))
        class TodasEtapasPostgreSQLTests(Etapa1Cases,Etapa2Cases,Etapa3Cases,WorkerFixtures,unittest.IsolatedAsyncioTestCase):
            remove_schema=OriginalCase.remove_schema
            async def asyncSetUp(self):
                await OriginalCase.asyncSetUp(self);await self.preparar_avisos()
                if self._testMethodName in etapa2|etapa3:await self.preparar_ativacao()
                if self._testMethodName in etapa3:await self.preparar_worker()
        chosen=TodasEtapasPostgreSQLTests
    infra.PostgreSQLValidationTests=chosen
    raise SystemExit(infra.main())
