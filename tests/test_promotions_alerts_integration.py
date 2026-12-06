"""Endpoints/serviços reais de avisos, bancos descartáveis e WhatsApp simulado."""
import asyncio
from dataclasses import replace
from datetime import datetime,date,timedelta,timezone
from decimal import Decimal
from pathlib import Path
import json
import re
import tempfile
import unittest
from unittest.mock import AsyncMock
import httpx
from cryptography.fernet import Fernet
from fastapi import FastAPI
from starlette.middleware.sessions import SessionMiddleware
from sqlalchemy import select,func,update,event,text
from sqlalchemy.ext.asyncio import create_async_engine,async_sessionmaker
import test_auth_access as base
setUpModule=base.setUpModule
NOW=datetime(2030,1,2,12,tzinfo=timezone.utc)

class AlertIntegrationFixtures:
    async def preparar_avisos(self):
        from app.database import get_db
        from app.models import Cliente,Barbeiro,Servico
        from app.models.ofertas_whatsapp import BaseOfertas
        from app.services.ofertas_whatsapp_service import AvisosPromocionais
        from app.services.resultado_whatsapp import ResultadoEnvioWhatsApp,EstadoEnvioWhatsApp
        from app.routers.ofertas_whatsapp import montar_ofertas
        from app.routers.admin_promocoes import router as painel
        from migrar_promocoes import criar_estrutura_promocoes
        from migrar_avisos_promocionais import criar_estrutura_avisos
        async with self.sessions.begin() as db:
            c=await db.get(Cliente,1)
            if c:c.telefone='5511900000001'
            else:db.add(Cliente(id=1,nome='Cliente fictício',telefone='5511900000001',data_nascimento=date(2000,1,1)))
            if not await db.get(Barbeiro,1):db.add(Barbeiro(id=1,nome='Profissional A',telefone='5500000000000'))
            if not await db.get(Servico,1):db.add(Servico(id=1,nome='Corte fictício',preco=Decimal('80.00'),duracao_minutos=20))
        async with self.engine.begin() as conn:
            await criar_estrutura_promocoes(conn,autorizado=True)
            await criar_estrutura_avisos(conn,autorizado=True)
        self.now=NOW
        self.codigo_mock=AsyncMock(return_value=ResultadoEnvioWhatsApp(EstadoEnvioWhatsApp.ACEITO,status_http=201))
        self.oferta_mock=AsyncMock(return_value=ResultadoEnvioWhatsApp(EstadoEnvioWhatsApp.ACEITO,status_http=201))
        self.config=dict(chaves_indices={'v1':b'i'*32},versao_indice='v1',chave_cifra=Fernet.generate_key(),
            chave_otp=b'o'*32,chave_assinatura=b's'*32,base_url='https://barbearia.example',
            simulacao=True,enviar_codigo=self.codigo_mock,enviar_oferta=self.oferta_mock,relogio=lambda:self.now)
        self.adapter=AvisosPromocionais(**self.config)
        self.app=FastAPI();self.app.add_middleware(SessionMiddleware,secret_key=base.TEST_KEY)
        self.app.include_router(painel);montar_ofertas(self.app,self.adapter)
        async def banco():
            async with self.sessions() as db:
                try:yield db;await db.commit()
                except BaseException:await db.rollback();raise
        self.app.dependency_overrides[get_db]=banco
        self.http=httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app,raise_app_exceptions=False),
            base_url='http://testserver',follow_redirects=False)
        self.addAsyncCleanup(self.http.aclose)
        self.role('cliente')

    def role(self,role,cliente=1):
        self.http.cookies.clear()
        data=({'cliente_id':cliente,'cliente_autenticado':True,'cliente_nome':'Cliente fictício'} if role=='cliente'
            else {'is_logged':True,'user_role':role,'user_name':'Operador fictício'} if role else {})
        if data:self.http.cookies.set('session',base.session_cookie(data),domain='testserver.local',path='/')

    async def contexto(self):
        r=await self.http.get('/cliente/preferencias/ofertas')
        self.assertEqual(r.status_code,200,r.text);return r.json()

    async def pedir(self,**changes):
        data={'csrf_token':(await self.contexto())['csrf_token'],'ofertas_aceite':'1','ofertas_texto_versao':'1'}
        data.update(changes)
        return await self.http.post('/cliente/preferencias/ofertas/verificar-posse',data=data)

    async def confirmar(self,response,codigo=None):
        if codigo is None:codigo=re.search(r'\b([0-9]{6})\b',self.codigo_mock.await_args.args[1]).group(1)
        return await self.http.post('/cliente/preferencias/ofertas/confirmar-posse',data={
            'csrf_token':(await self.contexto())['csrf_token'],'desafio_id':response.json()['desafio_id'],'codigo':codigo})

    async def aderir(self):
        r=await self.pedir();self.assertEqual(r.status_code,202,r.text)
        result=await self.confirmar(r);self.assertEqual(result.status_code,200,result.text)
        return r

    async def publico(self):
        async with self.sessions() as db:return await self.adapter.publico(db)

    async def link(self):
        async with self.sessions.begin() as db:
            p,d,_=await self.adapter.preferencia(db,1)
            return await self.adapter.novo_token_descadastro(db,d.id)

class Etapa1Cases:
    async def test_autenticacao_csrf_e_get_sem_escrita(self):
        from app.models.ofertas_whatsapp import TitularOferta
        self.role(None)
        self.assertEqual((await self.http.get('/cliente/preferencias/ofertas')).status_code,401)
        self.role('admin')
        self.assertEqual((await self.http.get('/cliente/preferencias/ofertas')).status_code,401)
        self.role('cliente');await self.contexto()
        async with self.sessions() as db:self.assertEqual(await db.scalar(select(func.count()).select_from(TitularOferta)),0)
        self.assertEqual((await self.http.post('/cliente/preferencias/ofertas/verificar-posse',data={'ofertas_aceite':'1'})).status_code,403)

    async def test_aceite_codigo_publico_e_idempotencia(self):
        r=await self.pedir(ofertas_aceite='0');self.assertEqual(r.status_code,400)
        r=await self.pedir();self.assertEqual(r.status_code,202,r.text)
        self.assertEqual(await self.publico(),[])
        codigo=re.search(r'\b([0-9]{6})\b',self.codigo_mock.await_args.args[1]).group(1)
        self.assertNotIn(codigo,r.text)
        self.assertEqual((await self.confirmar(r)).status_code,200)
        self.assertEqual((await self.confirmar(r)).status_code,200)
        self.assertEqual(len(await self.publico()),1)
        self.oferta_mock.assert_not_awaited()

    async def test_cinco_erros_persistem_e_bloqueiam(self):
        from app.models.ofertas_whatsapp import DesafioOferta
        r=await self.pedir();codigo=re.search(r'\b([0-9]{6})\b',self.codigo_mock.await_args.args[1]).group(1)
        errado='000000' if codigo!='000000' else '111111'
        for _ in range(5):self.assertEqual((await self.confirmar(r,errado)).status_code,400)
        self.assertEqual((await self.confirmar(r,codigo)).status_code,409)
        async with self.sessions() as db:
            d=await db.get(DesafioOferta,r.json()['desafio_id']);self.assertEqual(d.tentativas,5);self.assertEqual(d.estado,'bloqueado')
        self.assertEqual(await self.publico(),[])

    async def test_expiracao_sessao_e_limite_compartilhado(self):
        r=await self.pedir()
        self.assertEqual((await self.pedir()).status_code,429)
        self.now+=timedelta(minutes=5)
        self.assertEqual((await self.confirmar(r)).status_code,400)
        r=await self.pedir();self.role('cliente')
        self.assertEqual((await self.confirmar(r)).status_code,400)
        self.assertEqual(await self.publico(),[])

    async def test_descadastro_get_csrf_post_reinscricao_link_antigo(self):
        await self.aderir();link=await self.link();url='/ofertas/descadastro/'+link
        r=await self.http.get(url)
        self.assertEqual(r.status_code,200);self.assertEqual(r.headers['referrer-policy'],'no-referrer')
        self.assertNotIn('5511900000001',r.text);self.assertNotIn(link,r.text)
        self.assertEqual(len(await self.publico()),1)
        self.assertEqual((await self.http.post(url)).status_code,403)
        csrf=re.search('name="csrf_token" value="([^"]+)"',r.text).group(1)
        self.assertEqual((await self.http.post(url,data={'csrf_token':csrf})).status_code,200)
        self.assertEqual(await self.publico(),[])
        self.now+=timedelta(seconds=60);await self.aderir()
        self.assertEqual(len(await self.publico()),1)
        self.assertEqual((await self.http.post(url,data={'csrf_token':csrf})).status_code,200)
        self.assertEqual(await self.publico(),[])

    async def test_revogar_invalida_desafio_e_nao_autoriza_alias(self):
        r=await self.pedir()
        c=await self.contexto()
        self.assertEqual((await self.http.post('/cliente/preferencias/ofertas',data={'csrf_token':c['csrf_token'],'acao':'revogar'})).status_code,303)
        self.assertEqual((await self.confirmar(r)).status_code,409)
        self.assertEqual(await self.publico(),[])

    async def test_mudar_telefone_nao_transfere_autorizacao(self):
        from app.models import Cliente
        await self.aderir()
        async with self.sessions.begin() as db:(await db.get(Cliente,1)).telefone='5511900000002'
        self.assertEqual(await self.publico(),[])
        self.assertEqual((await self.contexto())['estado'],'nao_autorizado')

    async def test_transporte_codigo_falha_sem_ativar(self):
        from app.models.ofertas_whatsapp import DesafioOferta
        self.codigo_mock.side_effect=TimeoutError('fictício')
        self.assertEqual((await self.pedir()).status_code,503)
        async with self.sessions() as db:self.assertEqual(await db.scalar(select(DesafioOferta.estado)),'incerto')
        self.assertEqual(await self.publico(),[])

    async def test_expedicao_real_bloqueada_mesmo_configurada(self):
        self.adapter.simulacao=False
        self.assertFalse(self.adapter.expedicao_real_habilitada)
        self.assertEqual((await self.pedir()).status_code,503)
        self.codigo_mock.assert_not_awaited();self.oferta_mock.assert_not_awaited()

    async def test_rotacao_sem_perder_supressao_ou_token(self):
        from app.services.ofertas_whatsapp_service import AvisosPromocionais
        await self.aderir();link=await self.link()
        async with self.sessions.begin() as db:await self.adapter.descadastrar(db,link)
        cfg=dict(self.config);cfg.update(chaves_indices={'v1':b'i'*32,'v2':b'j'*32},versao_indice='v2')
        novo=AvisosPromocionais(**cfg)
        async with self.sessions.begin() as db:await novo.reindexar(db)
        cfg.update(chaves_indices={'v2':b'j'*32});novo=AvisosPromocionais(**cfg)
        async with self.sessions.begin() as db:
            self.assertTrue((await novo.destino(db,'5511900000001')).suprimido)
            await novo.descadastrar(db,link)
        self.assertEqual(await self.publico(),[])

    async def test_sem_token_publico_em_scope_do_access_log(self):
        await self.aderir();link=await self.link();captura={}
        async def scope_externo(scope,receive,send):
            await self.app(scope,receive,send);captura['path']=scope['path'];captura['raw']=scope.get('raw_path',b'')
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=scope_externo),base_url='http://testserver') as h:
            r=await h.get('/ofertas/descadastro/'+link)
        self.assertEqual(r.status_code,200);self.assertNotIn(link,captura['path']);self.assertNotIn(link.encode(),captura['raw'])

    async def test_historico_de_consentimento_cifrado_na_reinscricao(self):
        from app.models.ofertas_whatsapp import EvidenciaOferta
        await self.aderir()
        async with self.sessions.begin() as db:await self.adapter.revogar_cliente(db,1)
        self.now+=timedelta(seconds=60);await self.aderir()
        async with self.sessions() as db:
            rows=(await db.scalars(select(EvidenciaOferta).order_by(EvidenciaOferta.criado_em,EvidenciaOferta.id))).all()
            self.assertEqual(len(rows),5)
            self.assertEqual(sum(r.tipo=='posse_confirmada' for r in rows),2)
            self.assertEqual(sum(r.preservar_ate is None for r in rows),1)
            self.assertTrue(all('Quero receber' not in r.snapshot_cifrado for r in rows))
            self.assertTrue(any(self.adapter.abrir(r.snapshot_cifrado)['estado']=='revogado' for r in rows))

class Etapa1SQLiteTests(Etapa1Cases,AlertIntegrationFixtures,unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from app.database import Base
        self.temp=tempfile.TemporaryDirectory(prefix='avisos-integracao-');self.addCleanup(self.temp.cleanup)
        self.engine=create_async_engine('sqlite+aiosqlite:///'+(Path(self.temp.name)/'teste.db').as_posix(),connect_args={'timeout':10})
        def fk(conn,record):conn.execute('PRAGMA foreign_keys=ON')
        event.listen(self.engine.sync_engine,'connect',fk)
        self.addAsyncCleanup(self.engine.dispose)
        self.sessions=async_sessionmaker(self.engine,expire_on_commit=False)
        async with self.engine.begin() as c:await c.run_sync(Base.metadata.create_all)
        await self.preparar_avisos()
