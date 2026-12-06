"""Etapa3: materializador/worker reais, rede bloqueada e transportes AsyncMock."""
import asyncio
from datetime import timedelta
from unittest.mock import patch
import unittest
from uuid import uuid4
from sqlalchemy import select,func,update,text
import test_promotions_alerts_activation as activation
from test_promotions_alerts_integration import base
setUpModule=base.setUpModule

class WorkerFixtures(activation.ActivationFixtures):
    async def preparar_worker(self):
        from app.services.ofertas_whatsapp_worker import ExpedidorOfertas
        await self.gravar()
        async def aguardar(segundos):self.now+=timedelta(seconds=segundos)
        self.worker=ExpedidorOfertas(self.sessions,self.adapter,aguardar=aguardar)

    async def destinatario(self):
        from app.models.ofertas_whatsapp import DestinatarioOferta
        async with self.sessions() as db:return await db.scalar(select(DestinatarioOferta))

    async def status_atual(self):
        r=await self.destinatario()
        return await self.http.get('/admin/promocoes/avisos/'+r.campanha_id+'/status')

class Etapa3Cases:
    async def test_materializacao_idempotente_cifrada_e_descadastro_funcional(self):
        from app.models.ofertas_whatsapp import TokenDescadastroOferta
        self.assertEqual(await self.worker.materializar(),1)
        antes=await self.destinatario();self.assertNotIn('5511900000001',antes.payload_cifrado)
        self.assertEqual(await self.worker.materializar(),0)
        self.assertEqual((await self.destinatario()).payload_cifrado,antes.payload_cifrado)
        async with self.sessions() as db:self.assertEqual(await db.scalar(select(func.count()).select_from(TokenDescadastroOferta)),1)
        texto=self.adapter.abrir(antes.payload_cifrado)['mensagem']
        token=texto.split('/ofertas/descadastro/',1)[1].split()[0]
        r=await self.http.get('/ofertas/descadastro/'+token)
        import re
        csrf=re.search('name="csrf_token" value="([^"]+)"',r.text).group(1)
        self.assertEqual((await self.http.post('/ofertas/descadastro/'+token,data={'csrf_token':csrf})).status_code,200)
        await self.worker.executar_ciclo_simulado(limite=1);self.oferta_mock.assert_not_awaited()
        self.assertEqual((await self.destinatario()).estado,'cancelado')

    async def test_envio_simulado_status_e_preservacao_promocao(self):
        report=await self.worker.executar_ciclo_simulado(limite=1)
        self.assertEqual(report['tentativas'],1);self.assertEqual(self.oferta_mock.await_count,1)
        r=await self.status_atual();self.assertEqual(r.status_code,200,r.text)
        data=r.json();self.assertEqual(data['quantidades']['aceitos_api'],1)
        self.assertEqual(data['total_programados'],1);self.assertEqual(data['total_elegiveis'],1)
        self.assertNotIn('5511900000001',r.text);self.assertNotIn('mensagem',data)
        self.assertEqual(data['estado'],'concluida')

    async def test_falha_http_nao_reverte_nem_repete(self):
        from app.services.resultado_whatsapp import ResultadoEnvioWhatsApp as R,EstadoEnvioWhatsApp as E
        self.oferta_mock.return_value=R(E.REJEITADO,'resposta_http',500)
        await self.worker.executar_ciclo_simulado(limite=1);await self.worker.executar_ciclo_simulado(limite=1)
        self.assertEqual(self.oferta_mock.await_count,1);self.assertEqual((await self.destinatario()).estado,'rejeitado')
        self.assertEqual(await self.contagens(),[1,1,1])

    async def test_incerto_nao_repete_automaticamente(self):
        from app.services.resultado_whatsapp import ResultadoEnvioWhatsApp as R,EstadoEnvioWhatsApp as E
        self.oferta_mock.return_value=R(E.INCERTO,'transporte_incerto')
        await self.worker.executar_ciclo_simulado(limite=1);self.now+=timedelta(minutes=10)
        await self.worker.executar_ciclo_simulado(limite=1)
        self.assertEqual(self.oferta_mock.await_count,1);self.assertEqual((await self.destinatario()).estado,'incerto')

    async def test_conexao_segura_maximo_tres_tentativas(self):
        from app.services.resultado_whatsapp import ResultadoEnvioWhatsApp as R,EstadoEnvioWhatsApp as E
        self.oferta_mock.return_value=R(E.NAO_ENVIADO,'connect_timeout',retentativa_segura=True)
        for salto in (0,61,121):
            self.now+=timedelta(seconds=salto);await self.worker.executar_ciclo_simulado(limite=1)
        await self.worker.executar_ciclo_simulado(limite=1)
        r=await self.destinatario();self.assertEqual(r.tentativas,3);self.assertEqual(r.estado,'rejeitado')
        self.assertEqual(self.oferta_mock.await_count,3)

    async def test_expiracao_e_janela_nao_prorrogam_prazo(self):
        antes=await self.destinatario();self.now=self.now.replace(hour=22)
        await self.worker.executar_ciclo_simulado(limite=1);self.oferta_mock.assert_not_awaited()
        self.assertEqual((await self.destinatario()).expira_em,antes.expira_em)
        self.now=antes.expira_em+timedelta(seconds=1);await self.worker.manter()
        self.assertEqual((await self.destinatario()).estado,'cancelado');self.oferta_mock.assert_not_awaited()

    async def test_limite_global100_hora_e_lote(self):
        from app.models.ofertas_whatsapp import TentativaOferta
        r=await self.destinatario()
        async with self.sessions.begin() as db:
            db.add_all([TentativaOferta(destinatario_id=r.id,iniciado_em=self.now) for _ in range(100)])
        result=await self.worker.executar_ciclo_simulado(limite=1)
        self.assertEqual(result['motivo'],'limite_hora');self.oferta_mock.assert_not_awaited()
        self.now+=timedelta(seconds=3601)
        await self.worker.executar_ciclo_simulado(limite=1);self.assertEqual(self.oferta_mock.await_count,1)
        with self.assertRaises(ValueError):await self.worker.executar_ciclo_simulado(limite=26)
        with self.assertRaises(ValueError):await self.worker.materializar(limite=101)

    async def test_lease_impede_dois_workers_simultaneos(self):
        ready=asyncio.Event();release=asyncio.Event()
        from app.services.resultado_whatsapp import ResultadoEnvioWhatsApp as R,EstadoEnvioWhatsApp as E
        async def enviar(*args):ready.set();await asyncio.wait_for(release.wait(),6);return R(E.ACEITO,status_http=201)
        self.oferta_mock.side_effect=enviar
        t=asyncio.create_task(self.worker.executar_ciclo_simulado(limite=1))
        try:
            await asyncio.wait_for(ready.wait(),5)
            segundo=await self.worker.executar_ciclo_simulado(limite=1)
            self.assertEqual(segundo['motivo'],'lease_indisponivel');self.assertEqual(self.oferta_mock.await_count,1)
        finally:release.set();await asyncio.wait_for(t,6)

    async def test_worker_interrompido_incerto_sem_repeticao(self):
        from app.models.ofertas_whatsapp import DestinatarioOferta
        r=await self.destinatario()
        async with self.sessions.begin() as db:
            row=await db.get(DestinatarioOferta,r.id);row.estado='enviando';row.tentativas=1
            row.reserva_token=str(uuid4());row.reservado_ate=self.now-timedelta(seconds=1);row.iniciado_em=self.now-timedelta(minutes=3)
        await self.worker.manter();await self.worker.executar_ciclo_simulado(limite=1)
        self.assertEqual((await self.destinatario()).estado,'incerto');self.oferta_mock.assert_not_awaited()

    async def test_status_autorizado_sem_pii_e_sem_mutacao(self):
        self.role(None);self.assertEqual((await self.status_atual()).status_code,401)
        self.role('recepcao');self.assertEqual((await self.status_atual()).status_code,403)
        self.role('super_admin');r=await self.status_atual();self.assertEqual(r.status_code,200,r.text)
        q=r.json()['quantidades'];self.assertEqual(q['planejados'],sum(v for k,v in q.items() if k!='planejados'))
        self.assertEqual((await self.destinatario()).estado,'pendente')
        self.assertEqual((await self.http.get('/admin/promocoes/avisos/invalido/status')).status_code,404)

    async def test_retencao_remove_payload_preserva_dedup_e_token(self):
        await self.worker.executar_ciclo_simulado(limite=1)
        self.assertIsNotNone((await self.destinatario()).payload_cifrado)
        self.now+=timedelta(days=31);await self.worker.manter()
        row=await self.destinatario();self.assertIsNone(row.payload_cifrado);self.assertTrue(row.conteudo_removido)
        self.assertEqual(row.estado,'aceito_api');self.assertEqual(await self.worker.materializar(),0)
        self.assertEqual(await self.contagens(),[1,1,1])

    async def test_real_off_sem_http_mesmo_com_intencoes(self):
        self.adapter.simulacao=False
        r=await self.worker.executar_ciclo_simulado(limite=1)
        self.assertEqual(r['motivo'],'expedicao_desligada');self.oferta_mock.assert_not_awaited()
        self.assertFalse(self.adapter.expedicao_real_habilitada)

    async def correr(self,acao,primeiro_envio):
        from app.services.resultado_whatsapp import ResultadoEnvioWhatsApp as R,EstadoEnvioWhatsApp as E
        ready=asyncio.Event();release=asyncio.Event();http=asyncio.Event();end=asyncio.Event();entradas={};pids={}
        original=self.adapter.lock
        async def registrar(db,nome='mutacao'):
            if self.engine.dialect.name=='postgresql':pids[nome]=await db.scalar(text('SELECT pg_backend_pid()'))
            entradas.setdefault(nome,asyncio.Event()).set();await original(db,nome)
        self.adapter.lock=registrar
        primeiro='enviar' if primeiro_envio else 'revogar' if acao=='revogar' else 'alternar'
        async def hook(nome,db):
            if nome==primeiro:ready.set();await asyncio.wait_for(release.wait(),7)
        self.adapter.apos_lock=hook
        async def enviar(*args):http.set();await asyncio.wait_for(end.wait(),7);return R(E.INCERTO,'transporte_incerto')
        self.oferta_mock.side_effect=enviar
        async def cancelar():
            if acao=='revogar':
                async with self.sessions.begin() as db:await self.adapter.revogar_cliente(db,1)
            else:self.assertEqual((await self.alterar_estado(False)).status_code,303)
        tasks=[]
        try:
            a=asyncio.create_task(self.worker.executar_ciclo_simulado(limite=1) if primeiro_envio else cancelar());tasks.append(a)
            await asyncio.wait_for(ready.wait(),6)
            b=asyncio.create_task(cancelar() if primeiro_envio else self.worker.executar_ciclo_simulado(limite=1));tasks.append(b)
            alvo=('revogar' if acao=='revogar' else 'alternar') if primeiro_envio else 'lease'
            if self.engine.dialect.name=='postgresql':
                for _ in range(150):
                    if alvo in pids:
                        async with self.sessions() as db:
                            bloqueado=await db.scalar(text('SELECT EXISTS(SELECT 1 FROM pg_locks WHERE pid=:pid AND NOT granted)'),{'pid':pids[alvo]})
                        if bloqueado:break
                    await asyncio.sleep(.02)
                else:self.fail('Sem contenção PostgreSQL observada.')
            else:await asyncio.sleep(.1);self.assertFalse(b.done())
            release.set()
            if primeiro_envio:
                await asyncio.wait_for(http.wait(),6);await asyncio.wait_for(b,6)
                self.assertEqual((await self.destinatario()).estado,'enviando');end.set()
            await asyncio.wait_for(asyncio.gather(*tasks),7)
            self.adapter.apos_lock=None
            await self.worker.executar_ciclo_simulado(limite=1)
            self.assertEqual((await self.destinatario()).estado,'incerto' if primeiro_envio else 'cancelado')
            self.assertEqual(self.oferta_mock.await_count,1 if primeiro_envio else 0)
        finally:
            release.set();end.set();self.adapter.apos_lock=None
            for task in tasks:
                if not task.done():task.cancel()
            await asyncio.gather(*tasks,return_exceptions=True)

    async def test_revogar_antes_impede_envio(self):await self.correr('revogar',False)
    async def test_revogar_depois_preserva_incerto_sem_reenvio(self):await self.correr('revogar',True)
    async def test_pausar_antes_impede_envio(self):await self.correr('pausar',False)
    async def test_pausar_depois_preserva_incerto_sem_reenvio(self):await self.correr('pausar',True)

    async def test_retencao_das_evidencias_24_meses_sem_perder_supressao(self):
        from app.models.ofertas_whatsapp import EvidenciaOferta
        async with self.sessions.begin() as db:await self.adapter.revogar_cliente(db,1)
        self.now+=timedelta(days=732);await self.worker.manter()
        async with self.sessions() as db:
            rows=(await db.scalars(select(EvidenciaOferta))).all()
            self.assertTrue(rows);self.assertTrue(all(r.snapshot_cifrado is None for r in rows))
            self.assertTrue((await self.adapter.destino(db,'5511900000001')).suprimido)
        self.assertEqual((await self.destinatario()).estado,'cancelado');self.oferta_mock.assert_not_awaited()

    async def test_combo_real_com_restricoes_ate_transporte_simulado(self):
        from app.models import Servico,Barbeiro
        from decimal import Decimal
        async with self.sessions.begin() as db:
            if not await db.get(Servico,2):db.add(Servico(id=2,nome='Barba fictícia',preco=Decimal('40.00'),duracao_minutos=20))
            profissional=(await db.get(Barbeiro,1)).nome
            servico2=(await db.get(Servico,2)).nome
        r=await self.nova(titulo='Combo local',tipo_alvo='COMBO',servico_ids=['1','2'],
            tipo_desconto='PERCENTUAL',valor_beneficio='12.50',escopo_barbeiros='SELECIONADOS',barbeiro_ids='1',
            dias_semana=['2','3'],data_inicio='2030-01-02',data_fim='2030-01-07',hora_inicio='09:15',hora_fim='12:45')
        for texto in (servico2,profissional,'12,5%','quarta-feira','09:15','12:45'):
            self.assertIn(texto,r.text)
        r=await self.http.post('/admin/promocoes/salvar',data=self.aceite_html(r))
        self.assertEqual(r.status_code,303,r.text)
        await self.worker.executar_ciclo_simulado(limite=2)
        self.assertEqual(self.oferta_mock.await_count,2)
        textos=[call.args[1] for call in self.oferta_mock.await_args_list]
        combos=[texto for texto in textos if 'Combo: ' in texto]
        self.assertEqual(len(combos),1)
        for trecho in (servico2,profissional,'12,5%','selecionar todos juntos','/ofertas/descadastro/'):
            self.assertIn(trecho,combos[0])
        self.assertEqual(await self.contagens(),[2,2,2])

class Etapa3SQLiteTests(Etapa3Cases,WorkerFixtures,unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await activation.initial.Etapa1SQLiteTests.asyncSetUp(self)
        await self.preparar_ativacao();await self.preparar_worker()
