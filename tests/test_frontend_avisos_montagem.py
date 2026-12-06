"""Navegação HTTP das rotas reais na montagem compartilhável com o Frontend."""
from html.parser import HTMLParser
from pathlib import Path
import re
import socket
import sys
import unittest
import httpx
from frontend_avisos_fixture import ambiente_avisos_frontend

class Formularios(HTMLParser):
    def __init__(self,html):super().__init__();self.forms=[];self.atual=None;self.feed(html)
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='form':self.atual={'acao':a.get('action',''),'campos':{}};self.forms.append(self.atual)
        if tag=='input' and self.atual is not None and a.get('name') and a.get('type')=='hidden':
            self.atual['campos'].setdefault(a['name'],[]).append(a.get('value',''))
    def handle_endtag(self,tag):
        if tag=='form':self.atual=None
    def dados(self,acao):
        f=next(f for f in self.forms if f['acao']==acao)
        return {k:v[0] if len(v)==1 else v for k,v in f['campos'].items()}

class MontagemAvisosFrontendTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.main_antes='app.main' in sys.modules
        self.ctx=ambiente_avisos_frontend();self.amb=await self.ctx.__aenter__()
        self.http=httpx.AsyncClient(transport=httpx.ASGITransport(app=self.amb.app),base_url='http://testserver',follow_redirects=False)
        async def limpar():
            await self.http.aclose();caminho=self.amb.db_path
            await self.ctx.__aexit__(None,None,None)
            self.assertFalse(caminho.exists());self.assertFalse(caminho.parent.exists())
        self.addAsyncCleanup(limpar)

    async def contexto(self):
        r=await self.http.get('/__fixture',headers={'Accept':'application/json'})
        self.assertEqual(r.status_code,200,r.text);return r.json()

    async def perfil(self,perfil):
        csrf=(await self.contexto())['fixture_csrf']
        r=await self.http.post('/__fixture/perfil',data={'fixture_csrf':csrf,'perfil':perfil})
        self.assertEqual(r.status_code,303,r.text)

    async def controlar(self,acao,valor='1'):
        csrf=(await self.contexto())['fixture_csrf']
        r=await self.http.post('/__fixture/controle',data={'fixture_csrf':csrf,'acao':acao,'valor':valor})
        self.assertEqual(r.status_code,303,r.text)

    async def aderir(self):
        await self.perfil('cliente_1')
        r=await self.http.get('/cliente/preferencias/ofertas',headers={'Accept':'application/json'})
        self.assertEqual(r.status_code,200);csrf=r.json()['csrf_token']
        r=await self.http.post('/cliente/preferencias/ofertas/verificar-posse',data={
            'csrf_token':csrf,'ofertas_aceite':'1','ofertas_texto_versao':'1'})
        self.assertEqual(r.status_code,202,r.text);self.assertNotIn('codigo',r.json())
        codigo=(await self.contexto())['mensagens'][-1]['codigo']
        r=await self.http.post('/cliente/preferencias/ofertas/confirmar-posse',data={
            'csrf_token':csrf,'desafio_id':r.json()['desafio_id'],'codigo':codigo})
        self.assertEqual(r.status_code,200,r.text);self.assertEqual(r.json()['estado'],'ativo')
        await self.perfil('admin')

    async def previa(self,**extras):
        r=await self.http.get('/admin/promocoes');self.assertEqual(r.status_code,200,r.text)
        csrf=Formularios(r.text).dados('/admin/promocoes/salvar')['csrf_token']
        dados=dict(csrf_token=csrf,titulo='Oferta da montagem',tipo_alvo='SERVICO',tipo_desconto='PRECO_FIXO',
            valor_beneficio='40.00',servico_ids='1',ativa='1',escopo_barbeiros='TODOS')
        dados.update(extras)
        return await self.http.post('/admin/promocoes/salvar',data=dados)

    async def confirmar(self,r):
        return await self.http.post('/admin/promocoes/salvar',data=Formularios(r.text).dados('/admin/promocoes/salvar'))

    async def salvar(self,**extra):
        r=await self.previa(**extra);self.assertEqual(r.status_code,200,r.text)
        r=await self.confirmar(r);self.assertEqual(r.status_code,303,r.text)
        return r

    async def test_montagem_real_temporaria_sem_main_e_controles_protegidos(self):
        c=await self.contexto();self.assertTrue(c['sintetico']);self.assertFalse(c['expedicao_real_habilitada'])
        self.assertEqual('app.main' in sys.modules,self.main_antes)
        self.assertEqual((await self.http.post('/__fixture/perfil',data={'perfil':'admin'})).status_code,403)
        await self.perfil('admin');r=await self.http.get('/admin/promocoes');self.assertEqual(r.status_code,200)
        self.assertIn("connect-src 'self'",r.headers['content-security-policy'])
        self.assertEqual((await self.http.get('/agendamentos')).status_code,404)
        self.assertTrue(self.amb.db_path.exists())

    async def test_otp_painel_status_e_transporte_injetado(self):
        await self.aderir();await self.salvar()
        c=await self.contexto();self.assertEqual(len(c['mensagens']),1)
        status=c['campanhas'][0]['status_url']
        r=await self.http.get(status);self.assertEqual(r.json()['quantidades']['pendentes'],1)
        await self.controlar('ciclo')
        r=await self.http.get(status);self.assertEqual(r.json()['quantidades']['aceitos_api'],1)
        c=await self.contexto();self.assertEqual(c['ultimo_ciclo']['tentativas'],1)
        self.assertEqual([m['tipo'] for m in c['mensagens']],['codigo','oferta'])
        self.assertFalse(c['expedicao_real_habilitada'])

    async def test_mudanca_de_catalogo_409_preserva_operacao_ate_novo_clique(self):
        await self.aderir();r=await self.previa();self.assertEqual(r.status_code,200)
        await self.controlar('catalogo','90.00')
        r=await self.confirmar(r);self.assertEqual(r.status_code,409,r.text)
        self.assertEqual((await self.contexto())['campanhas'],[])
        r=await self.confirmar(r);self.assertEqual(r.status_code,303,r.text)
        c=await self.contexto();self.assertEqual(c['campanhas'][0]['total_programados'],1)
        self.assertEqual(len(c['mensagens']),1)

    async def test_relogio_e_publico_real_reapresentam_previa(self):
        await self.aderir();r=await self.previa()
        await self.controlar('avancar','601');r=await self.confirmar(r)
        self.assertEqual(r.status_code,409);self.assertIn('expirou',r.text)
        await self.controlar('publico','1');r=await self.confirmar(r)
        self.assertEqual(r.status_code,409,r.text)
        self.assertRegex(r.text,r'data-alerta-total-programados[^>]*>0</dd>')
        self.assertIn('Não há destino com consentimento e posse verificados.',r.text)
        self.assertEqual((await self.contexto())['campanhas'],[])
        r=await self.confirmar(r);self.assertEqual(r.status_code,303)
        self.assertEqual((await self.contexto())['campanhas'][0]['estado'],'sem_aviso')

    async def test_incerto_controlado_na_fixture_nao_repete(self):
        await self.aderir();await self.salvar();await self.controlar('modo','incerto')
        await self.controlar('ciclo');await self.controlar('ciclo')
        c=await self.contexto();self.assertEqual(c['campanhas'][0]['quantidades']['incertos'],1)
        self.assertEqual(sum(m['tipo']=='oferta' for m in c['mensagens']),1)

    async def test_link_de_mensagem_simulada_cancela_pendentes_por_post(self):
        await self.aderir();await self.salvar();await self.controlar('ciclo')
        m=(await self.contexto())['mensagens'][-1]['mensagem']
        token=m.split('/ofertas/descadastro/',1)[1].split()[0]
        await self.salvar(titulo='Outra oferta sintética')
        c=await self.contexto();self.assertEqual(sum(v['quantidades']['pendentes'] for v in c['campanhas']),1)
        r=await self.http.get('/ofertas/descadastro/'+token)
        self.assertEqual(r.status_code,200)
        self.assertEqual(sum(v['quantidades']['pendentes'] for v in (await self.contexto())['campanhas']),1)
        csrf=Formularios(r.text).dados('')['csrf_token']
        r=await self.http.post('/ofertas/descadastro/'+token,data={'csrf_token':csrf});self.assertEqual(r.status_code,200)
        c=await self.contexto();self.assertEqual(sum(v['quantidades']['cancelados'] for v in c['campanhas']),1)
        await self.controlar('ciclo')
        self.assertEqual(sum(m['tipo']=='oferta' for m in (await self.contexto())['mensagens']),1)

    async def test_ponte_desligada_preserva303_e_nenhum_envio(self):
        await self.aderir();await self.controlar('ponte','0')
        r=await self.previa();self.assertEqual(r.status_code,303,r.text)
        self.assertEqual((await self.contexto())['campanhas'],[])
        await self.controlar('ciclo');self.assertEqual(len((await self.contexto())['mensagens']),1)
        await self.controlar('ponte','1');self.assertEqual((await self.http.get('/admin/promocoes')).status_code,200)

    async def test_rede_externa_e_portas_reservadas_recusadas(self):
        with self.assertRaises(AssertionError):socket.getaddrinfo('whatsapp.invalid',80)
        with socket.socket() as sock:
            with self.assertRaises(AssertionError):sock.connect(('192.0.2.1',443))
        with self.assertRaises(ValueError):
            async with ambiente_avisos_frontend(base_url='http://127.0.0.1:8003'):pass
