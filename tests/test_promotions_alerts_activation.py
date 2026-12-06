"""Etapa2: painel real, prévia/409/nonce e intenção na mesma transação."""
import asyncio
from html.parser import HTMLParser
from unittest.mock import patch
import unittest
from decimal import Decimal
from datetime import timedelta
from sqlalchemy import select,func
import test_promotions_alerts_integration as initial
AlertIntegrationFixtures=initial.AlertIntegrationFixtures
base=initial.base
setUpModule=base.setUpModule

class Inputs(HTMLParser):
    def __init__(self):super().__init__();self.fields={}
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if tag=='input' and attrs.get('name') and attrs.get('type')=='hidden':
            self.fields.setdefault(attrs['name'],[]).append(attrs.get('value',''))
    def data(self):return {k:v[0] if len(v)==1 else v for k,v in self.fields.items()}

class ActivationFixtures(AlertIntegrationFixtures):
    async def preparar_ativacao(self):
        from app.models import Servico
        from app.services.ofertas_whatsapp_campanhas import CentralAvisos
        async with self.sessions.begin() as db:(await db.get(Servico,1)).preco=Decimal('80.00')
        self.adapter=CentralAvisos(**self.config);self.app.state.promocoes_avisos=self.adapter
        await self.aderir();self.role('admin')

    async def formulario(self,**changes):
        r=await self.http.get('/admin/promocoes');self.assertEqual(r.status_code,200,r.text)
        inputs=Inputs();inputs.feed(r.text)
        data=dict(csrf_token=inputs.data()['csrf_token'],titulo='Oferta local fictícia',descricao='Condições < & >',
            tipo_alvo='SERVICO',tipo_desconto='PRECO_FIXO',valor_beneficio='40.00',ativa='1',
            servico_ids='1',escopo_barbeiros='TODOS')
        data.update(changes);return data

    def aceite_html(self,response):
        self.assertIn(response.status_code,(200,409),response.text)
        inputs=Inputs();inputs.feed(response.text);data=inputs.data()
        self.assertIn('alerta_token',data,response.text);return data

    async def nova(self,**changes):
        return await self.http.post('/admin/promocoes/salvar',data=await self.formulario(**changes))

    async def gravar(self):
        r=await self.nova();data=self.aceite_html(r)
        saved=await self.http.post('/admin/promocoes/salvar',data=data)
        self.assertEqual(saved.status_code,303,saved.text)
        return data

    async def contagens(self):
        from app.models.promocao import Promocao
        from app.models.ofertas_whatsapp import CampanhaOferta,DestinatarioOferta
        async with self.sessions() as db:
            return [await db.scalar(select(func.count()).select_from(m)) for m in (Promocao,CampanhaOferta,DestinatarioOferta)]

    async def alterar_estado(self,ativa):
        from app.models.promocao import Promocao
        async with self.sessions() as db:p=await db.scalar(select(Promocao))
        csrf=(await self.formulario())['csrf_token']
        return await self.http.post(f'/admin/promocoes/{p.id}/alternar',data=dict(csrf_token=csrf,chave=p.chave,versao=str(p.versao),ativa='1' if ativa else '0'))

class Etapa2Cases:
    async def test_previa_leitura_separa_publico_programacao_e_expiracao(self):
        from app.routers.admin_promocoes import templates
        original=templates.TemplateResponse
        with patch.object(templates,'TemplateResponse',wraps=original) as render:
            r=await self.nova()
        self.assertEqual(r.status_code,200,r.text);self.assertEqual(await self.contagens(),[0,0,0])
        previa=render.call_args.args[1]['alerta_previa']
        self.assertIn('1 destinos elegíveis; 1 avisos programados',previa['motivo'])
        self.assertIsNone(previa['motivo_sem_envio'])
        self.assertEqual(previa['total_clientes_cadastrados'],1)
        self.assertEqual(previa['exclusoes'],dict(telefone_invalido=0,duplicidade=0,sem_autorizacao=0,descadastro=0))
        self.assertRegex(r.text,r'data-alerta-total-elegiveis[^>]*>1</dd>')
        self.assertRegex(r.text,r'data-alerta-total-programados[^>]*>1</dd>')
        self.assertIn('pendentes podem expirar',r.text.lower())
        self.assertNotIn('5511900000001',r.text)
        self.oferta_mock.assert_not_awaited()

    async def test_confirmacao_atomica_e_duplo_clique_concorrente(self):
        r=await self.nova();data=self.aceite_html(r)
        responses=await asyncio.gather(*[self.http.post('/admin/promocoes/salvar',data=data) for _ in range(2)])
        self.assertTrue(all(r.status_code==303 for r in responses),[r.text for r in responses])
        self.assertEqual(await self.contagens(),[1,1,1]);self.oferta_mock.assert_not_awaited()

    async def test_publico_revogado_gera409_sem_salvar(self):
        r=await self.nova();data=self.aceite_html(r)
        async with self.sessions.begin() as db:await self.adapter.revogar_cliente(db,1)
        r=await self.http.post('/admin/promocoes/salvar',data=data)
        self.assertEqual(r.status_code,409,r.text);self.assertEqual(await self.contagens(),[0,0,0])
        self.assertRegex(r.text,r'data-alerta-total-programados[^>]*>0</dd>')
        self.assertIn('Não há destino com consentimento e posse verificados.',r.text)
        r=await self.http.post('/admin/promocoes/salvar',data=self.aceite_html(r))
        self.assertEqual(r.status_code,303,r.text);self.assertEqual(await self.contagens(),[1,1,0])

    async def test_catalogo_alterado_exige_novo_clique(self):
        from app.models import Servico
        r=await self.nova();data=self.aceite_html(r)
        async with self.sessions.begin() as db:(await db.get(Servico,1)).preco=Decimal('100.00')
        r=await self.http.post('/admin/promocoes/salvar',data=data)
        self.assertEqual(r.status_code,409,r.text);self.assertEqual(await self.contagens(),[0,0,0])
        data=self.aceite_html(r)
        self.assertEqual((await self.http.post('/admin/promocoes/salvar',data=data)).status_code,303)
        self.assertEqual(await self.contagens(),[1,1,1])

    async def test_previa_expirada_renova_token_sem_auto_confirmar(self):
        r=await self.nova();old=self.aceite_html(r);self.now+=timedelta(seconds=601)
        r=await self.http.post('/admin/promocoes/salvar',data=old)
        self.assertEqual(r.status_code,409,r.text);self.assertEqual(await self.contagens(),[0,0,0])
        novo=self.aceite_html(r);self.assertNotEqual(old['alerta_token'],novo['alerta_token'])
        self.assertEqual((await self.http.post('/admin/promocoes/salvar',data=novo)).status_code,303)

    async def test_rollback_intencao_reverte_promocao_sem_http(self):
        r=await self.nova();data=self.aceite_html(r)
        with patch.object(self.adapter,'registrar_operacao',side_effect=RuntimeError('falha simulada')):
            response=await self.http.post('/admin/promocoes/salvar',data=data)
        self.assertEqual(response.status_code,503,response.text);self.assertEqual(await self.contagens(),[0,0,0])
        self.oferta_mock.assert_not_awaited()

    async def test_desligado_preserva303_sem_consultar_tabelas_opcionais(self):
        self.app.state.promocoes_avisos=None
        r=await self.nova();self.assertEqual(r.status_code,303,r.text)
        self.assertEqual(await self.contagens(),[1,0,0])

    async def test_publico_elegivel_com_expedicao_off_programa_zero(self):
        self.adapter.enviar_oferta=None
        r=await self.nova()
        self.assertRegex(r.text,r'data-alerta-total-elegiveis[^>]*>1</dd>')
        self.assertRegex(r.text,r'data-alerta-total-programados[^>]*>0</dd>')
        self.assertIn('A expedição está desligada.',r.text)
        self.assertIn('Ativar sem aviso',r.text)
        r=await self.http.post('/admin/promocoes/salvar',data=self.aceite_html(r))
        self.assertEqual(r.status_code,303,r.text);self.assertEqual(await self.contagens(),[1,1,0])

    async def test_rascunho_primeira_ativacao_e_pausa_sem_repetir(self):
        r=await self.nova(ativa='0');self.assertEqual(r.status_code,303,r.text)
        self.assertEqual(await self.contagens(),[1,1,0])
        r=await self.alterar_estado(True);data=self.aceite_html(r)
        from app.models.promocao import Promocao
        async with self.sessions() as db:p=await db.scalar(select(Promocao))
        r=await self.http.post(f'/admin/promocoes/{p.id}/alternar',data=data)
        self.assertEqual(r.status_code,303,r.text);self.assertEqual(await self.contagens(),[1,1,1])
        self.assertEqual((await self.alterar_estado(False)).status_code,303)
        self.assertEqual((await self.alterar_estado(True)).status_code,303)
        self.assertEqual(await self.contagens(),[1,1,1])
        from app.models.ofertas_whatsapp import DestinatarioOferta
        async with self.sessions() as db:self.assertEqual(await db.scalar(select(DestinatarioOferta.estado)),'cancelado')

    async def test_admin_superadmin_e_recepcao(self):
        self.role('recepcao')
        self.assertEqual((await self.http.get('/admin/promocoes')).status_code,403)
        self.role('super_admin');await self.gravar()
        self.assertEqual(await self.contagens(),[1,1,1])

    async def test_versao_do_rascunho_mudou_reapresenta_previa(self):
        from app.models.promocao import Promocao
        self.assertEqual((await self.nova(ativa='0')).status_code,303)
        r=await self.alterar_estado(True);data=self.aceite_html(r)
        async with self.sessions.begin() as db:
            p=await db.scalar(select(Promocao));p.titulo='Outro título confirmado';p.versao+=1
            identifier=p.id
        r=await self.http.post(f'/admin/promocoes/{identifier}/alternar',data=data)
        self.assertEqual(r.status_code,409,r.text)
        novo=self.aceite_html(r);self.assertEqual(novo['versao'],'2')
        self.assertIn('Outro título confirmado',r.text);self.assertEqual(await self.contagens(),[1,1,0])
        r=await self.http.post(f'/admin/promocoes/{identifier}/alternar',data=novo)
        self.assertEqual(r.status_code,303,r.text);self.assertEqual(await self.contagens(),[1,1,1])

    async def test_publico_excedido_nao_trunca_e_nao_programa(self):
        from unittest.mock import AsyncMock
        fake=[dict(destino_id=f'00000000-0000-0000-0000-{i:012d}',preferencia_id='ficticia',versao=1,geracao=1) for i in range(1001)]
        contagens_fake=dict(total_clientes=1001,cadastros_telefone_invalido=0,cadastros_telefone_valido=1001,
            telefones_unicos_validos=1001,cadastros_duplicados=0,destinos_descadastrados=0,
            destinos_sem_autorizacao=0,destinos_elegiveis=1001)
        with patch.object(self.adapter,'calcular_publico',new=AsyncMock(return_value=dict(destinatarios=fake,contagens=contagens_fake))):
            r=await self.nova()
            self.assertRegex(r.text,r'data-alerta-total-elegiveis[^>]*>1001</dd>')
            self.assertRegex(r.text,r'data-alerta-total-programados[^>]*>0</dd>')
            self.assertIn('O público excede',r.text)
            r=await self.http.post('/admin/promocoes/salvar',data=self.aceite_html(r))
            self.assertEqual(r.status_code,303,r.text)
        self.assertEqual(await self.contagens(),[1,1,0]);self.oferta_mock.assert_not_awaited()

class Etapa2SQLiteTests(Etapa2Cases,ActivationFixtures,unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await initial.Etapa1SQLiteTests.asyncSetUp(self);await self.preparar_ativacao()
