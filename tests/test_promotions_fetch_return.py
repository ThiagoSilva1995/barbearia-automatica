"""Retorno opt-in: transporte ASGI e navegação explícita, sem navegador/WhatsApp real."""
from datetime import datetime
from unittest.mock import AsyncMock,patch
from urllib.parse import urlsplit,parse_qs
import unittest
from sqlalchemy import update
from promotion_phase2_support import Phase2Fixtures
import test_auth_access as base
setUpModule=base.setUpModule
OPT={'X-Promocoes-Resposta':'destino-v1'}

class FetchReturnCases:
    async def preparar_retorno(self):
        from fastapi.staticfiles import StaticFiles
        from app.models import Cliente
        from app.routers.agenda import tz_br
        self.hoje=datetime.now(tz_br).date().isoformat()
        self.phase_app.mount('/static',StaticFiles(directory='app/static'),name='static')
        self.gets=[]
        @self.phase_app.middleware('http')
        async def count_gets(request,call_next):
            if request.method=='GET':self.gets.append((request.url.path,request.url.query))
            return await call_next(request)
        self.envio_aniversario=AsyncMock()
        async def aniversarios(*args,**kwargs):
            await self.envio_aniversario();return []
        replacement=patch('app.routers.agenda.enviar_parabens_aniversariantes',new=aniversarios)
        replacement.start();self.addCleanup(replacement.stop)
        async with self.sessions() as db:
            today=datetime.now(tz_br).date().replace(year=2000)
            await db.execute(update(Cliente).where(Cliente.id==1).values(data_nascimento=today,parabens_enviado=False))
            await db.commit()

    def data_form(self,hora='10:00'):
        return {'cliente':'1','barbeiro':'1','data':'2030-01-02','hora':hora,'servico':['1'],
                'retorno_data':self.hoje,'retorno_barbeiro':'1'}

    def destino(self,response,path):
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(response.headers.get('cache-control'),'no-store')
        self.assertNotIn('location',response.headers)
        self.assertEqual(response.history,[])
        result=response.json();self.assertEqual(result['codigo'],'navegar')
        self.assertEqual(urlsplit(result['destino']).path,path)
        self.assertEqual(self.gets,[]) # follow_redirects=True did not fetch the destination.
        return result['destino']

    async def navegar_uma_vez(self,destino,*,aniversario=False):
        self.envio_aniversario.assert_not_awaited()
        response=await self.phase_client.get(destino)
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(self.gets,[(urlsplit(destino).path,urlsplit(destino).query)])
        self.assertEqual(self.envio_aniversario.await_count,1 if aniversario else 0)

    async def test_admin_success_preserves_filters_without_automatic_get_or_send(self):
        q=await self.quote();self.gets.clear()
        r=await self.phase_client.post('/marcar-horario',data={**self.data_form(),**self.accepted(q)},headers=OPT,follow_redirects=True)
        dest=self.destino(r,'/agendamentos')
        self.assertEqual(parse_qs(urlsplit(dest).query)['data'],[self.hoje])
        self.assertEqual(parse_qs(urlsplit(dest).query)['barbeiro'],['1'])
        await self.navegar_uma_vez(dest,aniversario=True)
        self.assertEqual(len(await self.snapshots()),1)

    async def test_admin_error_preserves_exact_legacy_destination_and_filters(self):
        data={**self.data_form(),'servico':[]}
        old=await self.phase_client.post('/marcar-horario',data=data)
        self.assertEqual(old.status_code,303)
        self.gets.clear()
        r=await self.phase_client.post('/marcar-horario',data=data,headers=OPT,follow_redirects=True)
        dest=self.destino(r,'/marcar-horario');self.assertEqual(dest,old.headers['location'])
        params=parse_qs(urlsplit(dest).query)
        self.assertIn('erro',params);self.assertEqual(params['retorno_data'],[self.hoje]);self.assertEqual(params['retorno_barbeiro'],['1'])
        await self.navegar_uma_vez(dest)
        self.assertEqual(await self.snapshots(),[])

    async def test_admin_edit_success_and_error_return_once(self):
        data={**self.data_form(),'data':'invalida'}
        old=await self.phase_client.post('/editar-agendamento/1',data=data)
        self.gets.clear()
        r=await self.phase_client.post('/editar-agendamento/1',data=data,headers=OPT,follow_redirects=True)
        dest=self.destino(r,'/editar-agendamento/1');self.assertEqual(dest,old.headers['location'])
        self.assertEqual(parse_qs(urlsplit(dest).query)['retorno_data'],[self.hoje])
        await self.navegar_uma_vez(dest)
        q=await self.quote(agendamento_id=1);self.gets.clear()
        r=await self.phase_client.post('/editar-agendamento/1',data={**self.data_form(),**self.accepted(q)},headers=OPT,follow_redirects=True)
        dest=self.destino(r,'/agendamentos')
        self.assertEqual(parse_qs(urlsplit(dest).query)['barbeiro'],['1'])
        await self.navegar_uma_vez(dest,aniversario=True)

    async def test_customer_creation_and_edit_success_destinations(self):
        self.set_role('cliente')
        for url,hour,identifier in [('/cliente/agendar/confirmar','10:00',None),('/cliente/editar/1','11:00',1)]:
            q=await self.quote(hora=hour,agendamento_id=identifier);self.gets.clear()
            r=await self.phase_client.post(url,data={**self.data_form(hour),**self.accepted(q)},headers=OPT,follow_redirects=True)
            dest=self.destino(r,'/cliente/meus-agendamentos')
            await self.navegar_uma_vez(dest)

    async def test_customer_error_destinations_preserve_legacy_queries(self):
        self.set_role('cliente')
        for url,target in [('/cliente/agendar/confirmar','/cliente/agendar'),('/cliente/editar/1','/cliente/editar/1')]:
            data={**self.data_form(),'data':'invalida'}
            old=await self.phase_client.post(url,data=data);self.assertEqual(old.status_code,303)
            self.gets.clear()
            r=await self.phase_client.post(url,data=data,headers=OPT,follow_redirects=True)
            dest=self.destino(r,target);self.assertEqual(dest,old.headers['location'])
            self.assertIn('erro',parse_qs(urlsplit(dest).query))
            await self.navegar_uma_vez(dest)

    async def test_queue_success_and_error_do_not_follow_redirects(self):
        self.set_role('cliente');fid=await self.preparar_fila();q=await self.quote(fila_id=fid)
        self.gets.clear()
        r=await self.phase_client.post(f'/fila-espera/confirmar/{fid}/aceitar',data=self.accepted(q),headers=OPT,follow_redirects=True)
        dest=self.destino(r,'/cliente/meus-agendamentos');await self.navegar_uma_vez(dest)
        self.cascata.assert_awaited_once()
        self.gets.clear()
        r=await self.phase_client.post('/fila-espera/confirmar/999/aceitar',headers=OPT,follow_redirects=True)
        dest=self.destino(r,'/cliente/meus-agendamentos');self.assertIn('erro',parse_qs(urlsplit(dest).query))
        await self.navegar_uma_vez(dest)

    async def test_structured_409_never_becomes_navigation(self):
        self.gets.clear()
        r=await self.phase_client.post('/marcar-horario',data=self.data_form(),headers=OPT,follow_redirects=True)
        self.assertEqual(r.status_code,409,r.text)
        self.assertEqual(set(r.json()),{'codigo','mensagem','cotacao'})
        self.assertEqual(r.json()['codigo'],'cotacao_desatualizada')
        self.assertNotIn('location',r.headers);self.assertEqual(self.gets,[])
        self.assertEqual(await self.snapshots(),[])

    async def test_optin_is_explicit_and_inactive_mode_keeps_303(self):
        data={**self.data_form(),'servico':[]}
        for headers in ({},{'Accept':'application/json'},{'X-Promocoes-Resposta':'destino-v2'}):
            r=await self.phase_client.post('/marcar-horario',data=data,headers=headers)
            self.assertEqual(r.status_code,303,r.text);self.assertIn('location',r.headers)
        del self.phase_app.state.promocoes
        r=await self.phase_client.post('/marcar-horario',data=data,headers=OPT)
        self.assertEqual(r.status_code,303);self.assertIn('location',r.headers)

    async def test_expired_session_does_not_follow_login_and_keeps_legacy_auth(self):
        self.set_role(None);self.gets.clear()
        r=await self.phase_client.post('/marcar-horario',headers=OPT,follow_redirects=True)
        self.assertEqual(r.status_code,401,r.text);self.assertNotIn('location',r.headers);self.assertEqual(self.gets,[])
        old=await self.phase_client.post('/marcar-horario')
        self.assertEqual((old.status_code,old.headers.get('location')),(303,'/login'))
        for url in ('/cliente/agendar/confirmar','/cliente/editar/1','/fila-espera/confirmar/1/aceitar'):
            self.gets.clear()
            r=await self.phase_client.post(url,headers=OPT,follow_redirects=True)
            self.destino(r,'/cliente')

    async def test_return_rejects_external_or_unknown_destinations(self):
        from starlette.requests import Request
        from app.services.promocao_integracao import resposta_formulario
        request=Request({'type':'http','method':'POST','path':'/marcar-horario','root_path':'','scheme':'http',
            'query_string':b'','server':('testserver',80),'headers':[(b'x-promocoes-resposta',b'destino-v1')],'app':self.phase_app})
        for dest in ('https://example.invalid/','//example.invalid/','javascript:alert(1)','/%2f%2fexample.invalid','/outro-modulo','/agendamentos\\evil'):
            r=resposta_formulario(request,url=dest,status_code=303)
            self.assertEqual(r.status_code,503);self.assertNotIn('location',r.headers)

class PromotionsFetchReturnTests(FetchReturnCases,Phase2Fixtures,unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await base.PaymentRollbackTests.asyncSetUp(self)
        await self.preparar_fase2();await self.preparar_retorno()
