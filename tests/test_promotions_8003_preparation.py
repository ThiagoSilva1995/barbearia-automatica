"""Preparação8003: só fixtures descartáveis; não importa entrada candidata por startup."""
from exclusoes_test_support import excluir_com_csrf
from contextlib import asynccontextmanager
from datetime import date
from decimal import Decimal
import os
import unittest
from unittest.mock import patch,AsyncMock
from sqlalchemy import text,select,update
import test_auth_access as base
setUpModule=base.setUpModule

class PreparationCases:
    async def install(self):
        from migrar_promocoes_8003 import aplicar
        async with self.engine.begin() as conn:await aplicar(conn,autorizado=True)

    async def test_explicit_authorization_required_before_sql(self):
        from migrar_promocoes_8003 import aplicar
        class Forbidden:
            def __getattr__(self,name):raise AssertionError('SQL sem autorização')
        for flag in (False,None,1):
            with self.assertRaises(PermissionError):await aplicar(Forbidden(),autorizado=flag)

    async def test_ddl_rolls_back_if_second_structure_fails(self):
        from migrar_promocoes_8003 import aplicar,estado_estrutura
        async with self.engine.begin() as conn:
            with patch('migrar_historico_financeiro.criar_estrutura_financeira',new=AsyncMock(side_effect=RuntimeError('Falha fictícia'))):
                with self.assertRaises(RuntimeError):await aplicar(conn,autorizado=True)
            self.assertEqual(await estado_estrutura(conn),'ausente')

    async def test_outer_rollback_does_not_leave_tables(self):
        from migrar_promocoes_8003 import aplicar,estado_estrutura
        async with self.engine.connect() as conn:
            transaction=await conn.begin()
            await aplicar(conn,autorizado=True)
            await transaction.rollback()
            self.assertEqual(await estado_estrutura(conn),'ausente')

    async def test_existing_financial_only_is_refused_without_promotion_ddl(self):
        from migrar_historico_financeiro import criar_estrutura_financeira
        from migrar_promocoes_8003 import aplicar
        from sqlalchemy import inspect
        async with self.engine.begin() as conn:await criar_estrutura_financeira(conn,autorizado=True)
        async with self.engine.begin() as conn:
            with self.assertRaises(RuntimeError):await aplicar(conn,autorizado=True)
            names=await conn.run_sync(lambda c:inspect(c).get_table_names())
        self.assertNotIn('promocoes',names);self.assertIn('pagamentos_registrados',names)

    async def test_activation_refuses_missing_schema_and_does_not_migrate(self):
        from migrar_promocoes_8003 import validar_instalacao,estado_estrutura
        async with self.engine.connect() as conn:
            with self.assertRaises(RuntimeError):await validar_instalacao(conn)
            self.assertEqual(await estado_estrutura(conn),'ausente')
        await self.install()
        async with self.engine.connect() as conn:
            await validar_instalacao(conn)
            self.assertEqual(await estado_estrutura(conn),'completo')

    async def test_factory_requires_activation_and_strong_config_before_main(self):
        from promocoes_8003_app import criar_app
        with patch.dict(os.environ,{'PROMOCOES_8003_ATIVAR':'0'}):
            with self.assertRaises(RuntimeError):criar_app()
        with patch.dict(os.environ,{'PROMOCOES_8003_ATIVAR':'1','SECRET_KEY':'curta'}):
            with self.assertRaises(RuntimeError):criar_app()

    async def test_joint_activation_contingency_honors_existing_guarantee(self):
        import httpx
        from fastapi import FastAPI,Depends
        from fastapi.staticfiles import StaticFiles
        from starlette.middleware.sessions import SessionMiddleware
        from app.core.auth import require_staff_page,require_staff_api
        from app.database import get_db
        from app.routers import agenda,cadastros,api_agendamentos
        from app.models import Servico,Configuracao
        from app.models.pagamento_registrado import PagamentoRegistrado
        from app.services.promocao_service import RegraPromocao
        from app.services.promocao_admin_service import salvar_promocao,definir_estado
        from app.services.relatorio_financeiro_service import consultar_relatorio_financeiro
        from promocoes_8003_app import montar
        from promotion_phase3_support import Phase3Fixtures
        await self.install()
        async with self.sessions() as db:
            await db.execute(update(Servico).where(Servico.id==1).values(preco=Decimal('80')))
            self.promo=await salvar_promocao(db,RegraPromocao(1,'Garantia Fictícia40','SERVICO','PRECO_FIXO',Decimal('40'),servico_ids=(1,)))
            await db.commit()
        await Phase3Fixtures.garantir(self)
        async with self.sessions() as db:
            await definir_estado(db,self.promo.id,chave=self.promo.chave,versao=1,ativa=False);await db.commit()
        app=FastAPI();app.add_middleware(SessionMiddleware,secret_key=base.TEST_KEY)
        app.include_router(agenda.router,dependencies=[Depends(require_staff_page)])
        app.include_router(cadastros.router,dependencies=[Depends(require_staff_page)])
        app.include_router(api_agendamentos.router,dependencies=[Depends(require_staff_api)])
        app.mount('/static',StaticFiles(directory='app/static'),name='static')
        montar(app,chave=base.TEST_KEY,contingencia=True)
        self.assertTrue(app.state.exibir_menu_promocoes)
        self.assertTrue(all(getattr(app.state,k,None) is not None for k in ('promocoes','promocoes_caixa','registro_financeiro')))
        async def banco():
            async with self.sessions() as db:
                try:yield db;await db.commit()
                except BaseException:await db.rollback();raise
        app.dependency_overrides[get_db]=banco
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://testserver',follow_redirects=False) as client:
            client.cookies.set('session',base.session_cookie({'is_logged':True,'user_role':'admin','user_name':'Preparação Fictícia'}),domain='testserver.local',path='/')
            for method,path in (('POST','/marcar-horario'),('POST','/cliente/agendar/confirmar'),('PUT','/api/agendamentos/1'),('POST','/fila-espera/confirmar/1/aceitar')):
                r=await client.request(method,path);self.assertEqual(r.status_code,503,r.text)
            r=await client.get('/api/agendamentos/1/promocoes-caixa',params={'servicos_explicitos':'1','servico_ids':1,'produtos_qtd':'{}'})
            self.assertEqual(r.status_code,200,r.text);q=r.json();self.assertEqual(q['liquido'],'40.00')
            r=await client.post('/confirmar-pagamento/1',data={'servico':'1','caixa_cotacao':q['caixa_cotacao'],'caixa_aceite':'1'})
            self.assertEqual(r.status_code,303,r.text);self.assertNotIn('erro=',r.headers.get('location',''))
            r=await excluir_com_csrf(client,'/excluir-servico/1');self.assertEqual(r.status_code,303,r.text);self.assertIn('erro=',r.headers['location'])
        async with self.sessions() as db:
            self.assertEqual((await db.scalar(select(PagamentoRegistrado))).total_geral,Decimal('40'))
            report=await consultar_relatorio_financeiro(db,periodos={'periodo':(date(2030,1,2),date(2030,1,2))},historico_habilitado=True,promocoes_habilitadas=True)
            self.assertEqual(report['periodo']['registrado']['total'],Decimal('40'))

    async def test_configured_factory_starts_only_after_schema_check_without_jobs(self):
        from fastapi import FastAPI
        from fastapi.staticfiles import StaticFiles
        from starlette.middleware.sessions import SessionMiddleware
        import httpx
        from promocoes_8003_app import criar_app
        await self.install()
        app=FastAPI();app.add_middleware(SessionMiddleware,secret_key=base.TEST_KEY)
        app.mount('/static',StaticFiles(directory='app/static'),name='static')
        jobs=[]
        @asynccontextmanager
        async def original(instance):
            jobs.append('iniciado');yield
        app.router.lifespan_context=original
        environment={'PROMOCOES_8003_ATIVAR':'1','PROMOCOES_8003_AUTOMACOES':'0','PROMOCOES_8003_CONTINGENCIA':'0',
                     'SECRET_KEY':base.TEST_KEY,'EVOLUTION_API_KEY':'ficticia','EVOLUTION_API_URL':'http://whatsapp.invalid','EVOLUTION_INSTANCE_NAME':'ficticia'}
        from app.database import get_db
        async def banco():
            async with self.sessions() as db:
                try:yield db;await db.commit()
                except BaseException:await db.rollback();raise
        app.dependency_overrides[get_db]=banco
        with patch.dict(os.environ,environment),patch('app.main.app',app),patch('app.database.engine',self.engine):
            candidate=criar_app()
            async with candidate.router.lifespan_context(candidate):
                self.assertTrue(candidate.state.exibir_menu_promocoes)
                async with httpx.AsyncClient(transport=httpx.ASGITransport(app=candidate),base_url='http://testserver') as client:
                    client.cookies.set('session',base.session_cookie({'is_logged':True,'user_role':'admin','user_name':'Fictício'}),domain='testserver.local',path='/')
                    r=await client.get('/admin/promocoes');self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(jobs,[])

    async def test_startup_refuses_schema_before_calling_original_jobs(self):
        from fastapi import FastAPI
        from promocoes_8003_app import proteger_inicio
        app=FastAPI();jobs=[]
        @asynccontextmanager
        async def original(instance):
            jobs.append(True);yield
        proteger_inicio(app,self.engine,lifespan_original=original,automacoes=True)
        with self.assertRaises(RuntimeError):
            async with app.router.lifespan_context(app):pass
        self.assertEqual(jobs,[])

class Promotions8003PreparationTests(PreparationCases,unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await base.PaymentRollbackTests.asyncSetUp(self)
        async with self.engine.connect() as conn:
            await conn.execute(text('PRAGMA foreign_keys=ON'));await conn.commit()
