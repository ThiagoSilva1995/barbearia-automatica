"""Base integral fictícia: consentimento, telefones, aliases e ausência de segmentação."""
from datetime import date,time,timedelta
from decimal import Decimal
from unittest.mock import patch
import unittest
from sqlalchemy import select,func
import test_promotions_alerts_integration as initial
from test_promotions_alerts_activation import Inputs
base=initial.base
setUpModule=base.setUpModule

class PublicoFixtures(initial.AlertIntegrationFixtures):
    async def preparar_publico(self):
        from app.models import Cliente,Barbeiro,Servico,Agendamento
        from app.services.ofertas_whatsapp_campanhas import CentralAvisos
        async with self.sessions.begin() as db:
            (await db.get(Servico,1)).preco=Decimal('80.00')
            if not await db.get(Barbeiro,2):db.add(Barbeiro(id=2,nome='Outro profissional',telefone='5500000000000'))
            if not await db.get(Servico,2):db.add(Servico(id=2,nome='Outro serviço',preco=Decimal('40.00'),duracao_minutos=20))
            telefones={2:'11900000001',3:'5511900000002',4:'5511900000003',5:'5511900000004',6:'123',7:'5511900000005'}
            db.add_all([Cliente(id=i,nome=f'Cliente fictício {i}',telefone=n,data_nascimento=date(2000,1,i),
                parabens_enviado=i==5) for i,n in telefones.items()])
            await db.flush()
            outro=await db.get(Servico,2)
            db.add(Agendamento(cliente_id=1,barbeiro_id=2,data=date(2020,1,2),hora=time(10),
                duracao_minutos=20,pago=True,is_confirmed=True,servicos=[outro]))
            db.add(Agendamento(cliente_id=5,barbeiro_id=2,data=date(2020,1,2),hora=time(11),
                duracao_minutos=20,pago=True,is_confirmed=True,servicos=[outro]))
        self.adapter=CentralAvisos(**self.config);self.app.state.promocoes_avisos=self.adapter
        for identifier in (1,3,4):
            self.role('cliente',cliente=identifier);await self.aderir()
        self.role('cliente',cliente=4)
        c=await self.contexto()
        r=await self.http.post('/cliente/preferencias/ofertas',data={'csrf_token':c['csrf_token'],'acao':'revogar'})
        self.assertEqual(r.status_code,303,r.text)
        self.role('cliente',cliente=7);r=await self.pedir();self.assertEqual(r.status_code,202,r.text)
        self.role('admin')

    async def calcular(self,*,bloquear=False):
        async with self.sessions() as db:return await self.adapter.calcular_publico(db,bloquear=bloquear)

class PublicoCases:
    async def test_base_inteira_balanco_invalidos_duplicados_descadastro(self):
        data=await self.calcular()
        self.assertEqual(data['contagens'],dict(total_clientes=7,cadastros_telefone_invalido=1,
            cadastros_telefone_valido=6,telefones_unicos_validos=5,cadastros_duplicados=1,
            destinos_descadastrados=1,destinos_sem_autorizacao=2,destinos_elegiveis=2))
        self.assertEqual(len(data['destinatarios']),2)
        self.assertTrue(all(set(d)=={'destino_id','preferencia_id','versao','geracao'} for d in data['destinatarios']))
        self.assertEqual(await self.publico(),data['destinatarios'])
        self.assertEqual((await self.calcular(bloquear=True))['contagens'],data['contagens'])
        self.oferta_mock.assert_not_awaited()

    async def test_profissional_servico_e_historico_nao_segmentam_previa(self):
        from app.routers.admin_promocoes import templates
        r=await self.http.get('/admin/promocoes');csrf=Inputs();csrf.feed(r.text)
        dados=dict(csrf_token=csrf.data()['csrf_token'],titulo='Oferta para a base inteira',tipo_alvo='SERVICO',
            tipo_desconto='PRECO_FIXO',valor_beneficio='10.00',ativa='1',servico_ids='1',
            escopo_barbeiros='SELECIONADOS',barbeiro_ids='1')
        original=templates.TemplateResponse
        for servicos,profissional,alvo in (('1','1','SERVICO'),('2','2','SERVICO'),(['1','2'],'2','COMBO')):
            dados.update(servico_ids=servicos,barbeiro_ids=profissional,tipo_alvo=alvo)
            with patch.object(templates,'TemplateResponse',wraps=original) as render:
                r=await self.http.post('/admin/promocoes/salvar',data=dados)
            self.assertEqual(r.status_code,200,r.text)
            previa=render.call_args.args[1]['alerta_previa']
            self.assertEqual(previa['total_clientes_cadastrados'],7)
            self.assertEqual(previa['total_elegiveis'],2)
            self.assertEqual(previa['total_programados'],2)
            self.assertEqual(previa['exclusoes'],dict(telefone_invalido=1,duplicidade=1,sem_autorizacao=2,descadastro=1))
            self.assertEqual(previa['total_clientes_cadastrados'],previa['total_elegiveis']+sum(previa['exclusoes'].values()))
            self.assertIsNone(previa['motivo_sem_envio'])
            self.assertIn('2 destinos elegíveis; 2 avisos programados',previa['motivo'])
            self.assertEqual(previa['base_clientes']['total_clientes'],7)
            self.assertEqual(previa['base_clientes']['destinos_elegiveis'],2)
            self.assertNotIn('5511900000001',r.text)
            self.assertNotIn('Cliente fictício',r.text)
        # Cliente3 é elegível mesmo sem qualquer agendamento; cliente1 tem histórico com outro profissional/serviço.
        from app.models import Agendamento
        async with self.sessions() as db:self.assertEqual(await db.scalar(select(func.count()).select_from(Agendamento).where(Agendamento.cliente_id==3)),0)
        self.oferta_mock.assert_not_awaited()

    async def test_duplicados_ambos_autorizados_nao_geram_dois_envios_e_link_bloqueia_ambos(self):
        import re
        from app.models import Cliente
        from app.models.ofertas_whatsapp import PreferenciaOferta,TitularOferta
        # Cliente 2 compartilha o número canônico de cliente 1; ambos passam a estar autorizados.
        self.now+=timedelta(seconds=61)
        self.role('cliente',cliente=2);await self.aderir()
        # Dois cadastros sem autorização no mesmo telefone canônico (cliente 5 + cliente 9).
        async with self.sessions.begin() as db:
            db.add(Cliente(id=9,nome='Duplicado sem optin',telefone='(11) 90000-0004',data_nascimento=date(2000,1,9)))
            prefs=(await db.scalars(select(PreferenciaOferta)
                .join(TitularOferta,PreferenciaOferta.titular_id==TitularOferta.id)
                .where(TitularOferta.cliente_id.in_((1,2)),PreferenciaOferta.estado=='ativo'))).all()
            menor_pref=min(p.id for p in prefs)
            self.assertEqual(len(prefs),2)
        data=await self.calcular()
        c=data['contagens']
        self.assertEqual(c,dict(total_clientes=8,cadastros_telefone_invalido=1,cadastros_telefone_valido=7,
            telefones_unicos_validos=5,cadastros_duplicados=2,destinos_descadastrados=1,
            destinos_sem_autorizacao=2,destinos_elegiveis=2))
        self.assertEqual(c['total_clientes'],c['destinos_elegiveis']+c['cadastros_telefone_invalido']
            +c['cadastros_duplicados']+c['destinos_descadastrados']+c['destinos_sem_autorizacao'])
        self.assertEqual(len(data['destinatarios']),2)
        self.assertIn(menor_pref,[d['preferencia_id'] for d in data['destinatarios']])
        # Descadastro por link público bloqueia o destino canônico e impede ambos os cadastros duplicados.
        token=await self.link()
        url='/ofertas/descadastro/'+token
        r=await self.http.get(url);self.assertEqual(r.status_code,200)
        csrf=re.search('name="csrf_token" value="([^"]+)"',r.text).group(1)
        self.assertEqual((await self.http.post(url,data={'csrf_token':csrf})).status_code,200)
        c=(await self.calcular())['contagens']
        self.assertEqual(c['destinos_descadastrados'],2);self.assertEqual(c['destinos_elegiveis'],1)
        self.assertEqual(c['cadastros_duplicados'],2)
        self.assertEqual(c['total_clientes'],c['destinos_elegiveis']+c['cadastros_telefone_invalido']
            +c['cadastros_duplicados']+c['destinos_descadastrados']+c['destinos_sem_autorizacao'])
        self.oferta_mock.assert_not_awaited()

    async def test_previa_409_desatualizada_expirada_e_motivo_sem_envio_agregados(self):
        from app.models import Cliente
        from app.routers.admin_promocoes import templates
        r=await self.http.get('/admin/promocoes');csrf=Inputs();csrf.feed(r.text)
        dados=dict(csrf_token=csrf.data()['csrf_token'],titulo='Oferta com resumo 409',tipo_alvo='SERVICO',
            tipo_desconto='PRECO_FIXO',valor_beneficio='10.00',ativa='1',servico_ids='1',escopo_barbeiros='TODOS')
        original=templates.TemplateResponse
        with patch.object(templates,'TemplateResponse',wraps=original) as render:
            r=await self.http.post('/admin/promocoes/salvar',data=dados)
        self.assertEqual(r.status_code,200,r.text)
        confirmar_form=Inputs();confirmar_form.feed(r.text);campos=confirmar_form.data()
        # Alteração na base de clientes (novo cadastro inválido sem mudar elegíveis) deve gerar 409 com resumo atualizado.
        async with self.sessions.begin() as db:
            db.add(Cliente(id=10,nome='Sem telefone valido',telefone='   ',data_nascimento=date(2000,1,10)))
        with patch.object(templates,'TemplateResponse',wraps=original) as render:
            r=await self.http.post('/admin/promocoes/salvar',data=campos)
        self.assertEqual(r.status_code,409,r.text)
        ctx=render.call_args.args[1];previa=ctx['alerta_previa']
        self.assertEqual(ctx['alerta_codigo'],'previa_desatualizada')
        self.assertEqual(previa['total_clientes_cadastrados'],8)
        self.assertEqual(previa['exclusoes'],dict(telefone_invalido=2,duplicidade=1,sem_autorizacao=2,descadastro=1))
        self.assertEqual(previa['total_clientes_cadastrados'],previa['total_elegiveis']+sum(previa['exclusoes'].values()))
        self.assertNotIn('Sem telefone valido',r.text);self.assertNotIn('5511900000001',r.text)
        # Expiração da prévia (409 previa_expirada) também entrega resumo completo + motivo_sem_envio quando expedição off.
        confirmar_form=Inputs();confirmar_form.feed(r.text);campos=confirmar_form.data()
        self.now+=timedelta(seconds=601)
        self.adapter.enviar_oferta=None
        with patch.object(templates,'TemplateResponse',wraps=original) as render:
            r=await self.http.post('/admin/promocoes/salvar',data=campos)
        self.assertEqual(r.status_code,409,r.text)
        ctx=render.call_args.args[1];previa=ctx['alerta_previa']
        self.assertEqual(ctx['alerta_codigo'],'previa_expirada')
        self.assertEqual(previa['total_clientes_cadastrados'],8)
        self.assertEqual(previa['total_elegiveis'],2)
        self.assertEqual(previa['total_programados'],0)
        self.assertEqual(previa['motivo_sem_envio'],'A expedição está desligada.')
        self.assertIn('2 destinos elegíveis; 0 avisos programados',previa['motivo'])
        self.assertEqual(previa['exclusoes'],dict(telefone_invalido=2,duplicidade=1,sem_autorizacao=2,descadastro=1))
        self.oferta_mock.assert_not_awaited()

    async def test_descadastro_de_alias_bloqueia_numero_e_novos_duplicados(self):
        from app.models import Cliente
        async with self.sessions.begin() as db:
            await self.adapter.revogar_cliente(db,2)
            db.add(Cliente(id=8,nome='Outro cadastro fictício',telefone='+5511900000001',data_nascimento=date(2000,1,8)))
        c=(await self.calcular())['contagens']
        self.assertEqual(c['total_clientes'],8);self.assertEqual(c['cadastros_duplicados'],2)
        self.assertEqual(c['destinos_descadastrados'],2);self.assertEqual(c['destinos_elegiveis'],1)
        self.oferta_mock.assert_not_awaited()

    async def test_cliente_antigo_so_entra_apos_aceite_e_codigo(self):
        self.role('cliente',cliente=5);self.assertEqual((await self.contexto())['estado'],'nao_autorizado')
        self.assertEqual((await self.calcular())['contagens']['destinos_elegiveis'],2)
        self.now+=timedelta(seconds=61)
        r=await self.pedir();self.assertEqual(r.status_code,202,r.text)
        self.assertEqual((await self.calcular())['contagens']['destinos_elegiveis'],2)
        r=await self.confirmar(r);self.assertEqual(r.status_code,200,r.text)
        c=(await self.calcular())['contagens'];self.assertEqual(c['total_clientes'],7)
        self.assertEqual(c['destinos_elegiveis'],3);self.assertEqual(c['destinos_sem_autorizacao'],1)
        self.oferta_mock.assert_not_awaited()

    async def test_telefone_corrigido_nao_herda_consentimento(self):
        from app.models import Cliente
        async with self.sessions.begin() as db:
            (await db.get(Cliente,1)).telefone='123'
            (await db.get(Cliente,6)).telefone='+5511900000004'
        c=(await self.calcular())['contagens']
        self.assertEqual(c['total_clientes'],7);self.assertEqual(c['cadastros_telefone_invalido'],1)
        self.assertEqual(c['destinos_elegiveis'],1);self.assertEqual(c['destinos_sem_autorizacao'],3)
        self.oferta_mock.assert_not_awaited()

    async def test_base_em_lotes_nao_e_truncada_nem_ganha_optin(self):
        from app.models import Cliente
        async with self.sessions.begin() as db:
            db.add_all([Cliente(id=i,nome=f'Legado fictício {i}',telefone='55119'+str(10000000+i),data_nascimento=date(2000,1,1))
                for i in range(8,431)])
        c=(await self.calcular())['contagens']
        self.assertEqual(c['total_clientes'],430);self.assertEqual(c['cadastros_telefone_invalido'],1)
        self.assertEqual(c['cadastros_duplicados'],1);self.assertEqual(c['telefones_unicos_validos'],428)
        self.assertEqual(c['destinos_elegiveis'],2);self.assertEqual(c['destinos_descadastrados'],1)
        self.assertEqual(c['destinos_sem_autorizacao'],425);self.oferta_mock.assert_not_awaited()

class PublicoSQLiteTests(PublicoCases,PublicoFixtures,unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await initial.Etapa1SQLiteTests.asyncSetUp(self);await self.preparar_publico()
