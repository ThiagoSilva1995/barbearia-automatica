"""Contrato V2 em SQLite; casos reutilizados em PostgreSQL descartável."""
import asyncio
from dataclasses import replace
from datetime import datetime,date,time,timedelta,timezone
from decimal import Decimal
from pathlib import Path
import tempfile
import unittest
from unittest.mock import AsyncMock,patch
from sqlalchemy import select,text,event
from sqlalchemy.ext.asyncio import create_async_engine,async_sessionmaker
import test_auth_access as base
setUpModule=base.setUpModule
M=datetime(2030,1,7,11,tzinfo=timezone.utc)  # Segunda08:00 America/Sao_Paulo.

class RecurrenceFixtures:
    async def preparar_recorrencia(self):
        from app.services.promocao_service import RegraPromocao
        from app.services.resultado_whatsapp import ResultadoEnvioWhatsApp as R,EstadoEnvioWhatsApp as E
        from promotion_recurrence_support import ProvaRecorrencia
        regra=RegraPromocao(id=1,titulo='Oferta fictícia',tipo_alvo='SERVICO',tipo_desconto='PRECO_FIXO',
            valor_beneficio=Decimal('40.00'),servico_ids=(1,),data_inicio=date(2030,1,7),data_fim=date(2030,1,31),
            hora_inicio=time(14),hora_fim=time(16))
        self.p=ProvaRecorrencia(self.sessions,regra,M);await self.p.criar(self.engine)
        self.enviar=AsyncMock(return_value=R(E.ACEITO,status_http=201))

class RecurrenceCases:
    async def test_semanal_segunda08_independe_de_desconto14(self):
        self.p.agora=M-timedelta(seconds=1);self.assertIsNone(await self.p.cron())
        self.p.agora=M;await self.p.cron();await self.p.processar(self.enviar)
        e=await self.p.estado();self.assertEqual(len(e['envios']),1)
        self.assertEqual(e['slots'][0]['aviso_em'],M);self.assertEqual(self.enviar.await_count,1)
        self.assertIn('14:00',e['envios'][0].mensagem)
        self.assertEqual(e['envios'][0].estado,'aceito_api')

    async def test_semanas_sao_ocorrencias_distintas_sem_replay(self):
        await self.p.cron();await self.p.processar(self.enviar);await self.p.cron();await self.p.processar(self.enviar)
        self.assertEqual(self.enviar.await_count,1)
        self.p.agora=M+timedelta(days=7);await self.p.cron();await self.p.processar(self.enviar)
        self.assertEqual(self.enviar.await_count,2);self.assertEqual(len((await self.p.estado())['slots']),2)

    async def test_pontual_na_hora_definida_expira_no_fim_do_desconto(self):
        from app.services.ofertas_whatsapp_ocorrencias import AgendaAvisos
        instante=M+timedelta(hours=5)  #13:00 local; desconto14–16.
        self.p.agenda=AgendaAvisos('pontual',instante)
        self.p.regra=replace(self.p.regra,data_fim=date(2030,1,7))
        self.p.agora=instante-timedelta(seconds=1);self.assertIsNone(await self.p.cron())
        self.p.agora=instante;await self.p.cron();await self.p.processar(self.enviar)
        e=await self.p.estado();self.assertEqual(e['slots'][0]['aviso_em'],instante)
        from app.services.envio_whatsapp_service import _utc_banco
        self.assertEqual(_utc_banco(e['envios'][0].expira_em),M+timedelta(hours=8))  #16:00 local.
        self.p.agora=instante+timedelta(days=1);await self.p.cron();await self.p.processar(self.enviar)
        self.assertEqual(self.enviar.await_count,1)

    async def verificar_termino_pontual(self,delta,viavel):
        from app.services.ofertas_whatsapp_ocorrencias import AgendaAvisos
        from app.services.envio_whatsapp_service import _utc_banco
        fim=M+timedelta(hours=8)  # Segunda 16h; terça é a data final, mas não é elegível.
        alvo=fim+delta
        self.p.regra=replace(self.p.regra,data_fim=date(2030,1,8),dias_semana=(0,))
        self.p.agenda=AgendaAvisos('pontual',alvo)
        self.p.agora=M+timedelta(hours=6)  # Previsão consultada às 14h, antes do término.
        proximo=await self.p.proximo()
        if viavel:self.assertEqual(proximo.aviso_em,alvo)
        else:self.assertIsNone(proximo)
        self.assertIsNone(await self.p.cron())
        await self.p.processar(self.enviar);self.enviar.assert_not_awaited()
        self.p.agora=alvo
        await self.p.cron();await self.p.processar(self.enviar)
        e=await self.p.estado()
        if viavel:
            self.assertEqual(self.enviar.await_count,1)
            self.assertEqual(len(e['envios']),1)
            self.assertEqual(_utc_banco(e['envios'][0].expira_em),fim)
            self.assertEqual(e['envios'][0].estado,'aceito_api')
        else:
            self.enviar.assert_not_awaited()
            for chave in ('slots','ocorrencias','consumos','envios'):self.assertEqual(e[chave],[])

    async def test_pontual_termino_antes(self):
        await self.verificar_termino_pontual(timedelta(minutes=-1),True)

    async def test_pontual_termino_no_limite(self):
        await self.verificar_termino_pontual(timedelta(0),False)

    async def test_pontual_termino_depois(self):
        await self.verificar_termino_pontual(timedelta(hours=1),False)

    async def test_pausar_cancela_reservado_e_suspende_futuras(self):
        from app.services.envio_whatsapp_service import reservar_proximo
        await self.p.cron()
        async with self.sessions.begin() as db:await reservar_proximo(db,agora=M,tipos=('promocao_ocorrencia',))
        await self.p.pausar();self.p.agora=M+timedelta(days=7)
        self.assertIsNone(await self.p.cron());self.assertIsNone(await self.p.proximo())
        await self.p.processar(self.enviar);self.enviar.assert_not_awaited()
        self.assertEqual((await self.p.estado())['envios'][0].estado,'cancelado')

    async def test_reativacao_valida_gera_novo_aviso_e_post_idempotente(self):
        await self.p.pausar();self.p.agora=M+timedelta(days=1,hours=2)
        await self.p.ativar('reativar-1');await self.p.ativar('reativar-1');await self.p.ativar('mesmo-estado')
        await self.p.processar(self.enviar)
        self.assertEqual(self.enviar.await_count,1);self.assertEqual(len((await self.p.estado())['ocorrencias']),1)

    async def test_reativar_fora_janela_coalesce_com_segunda08(self):
        self.p.agora=M-timedelta(hours=12)  #Domingo20:00 local.
        await self.p.pausar();await self.p.ativar('reativar-noite')
        await self.p.processar(self.enviar);self.enviar.assert_not_awaited()
        self.p.agora=M;await self.p.cron();await self.p.processar(self.enviar)
        e=await self.p.estado();self.assertEqual(len(e['slots']),1);self.assertEqual(len(e['envios']),1)
        self.assertEqual(set(e['ocorrencias'][0]['origens']),{'semanal','reativacao'})
        self.assertEqual(self.enviar.await_count,1)

    async def concorrencia(self,primeiro):
        await self.p.pausar();ready=asyncio.Event();release=asyncio.Event()
        async def hook(acao,db):
            if acao==primeiro:ready.set();await asyncio.wait_for(release.wait(),6)
        self.p.apos_lock=hook
        async def reativar():await self.p.ativar('concorrente')
        a=asyncio.create_task(reativar() if primeiro=='reativar' else self.p.cron());b=None
        try:
            await asyncio.wait_for(ready.wait(),5)
            b=asyncio.create_task(self.p.cron() if primeiro=='reativar' else reativar())
            if self.engine.dialect.name=='postgresql':
                outro='cron' if primeiro=='reativar' else 'reativar'
                for _ in range(150):
                    if outro in self.p.pids:
                        async with self.sessions() as db:
                            blocked=await db.scalar(text('SELECT EXISTS(SELECT 1 FROM pg_locks WHERE pid=:pid AND NOT granted)'),{'pid':self.p.pids[outro]})
                        if blocked:break
                    await asyncio.sleep(.02)
                else:self.fail('Contenção PostgreSQL não observada.')
            else:await asyncio.sleep(.08);self.assertFalse(b.done())
            release.set();await asyncio.wait_for(asyncio.gather(a,b),6)
            self.p.apos_lock=None;await self.p.processar(self.enviar)
            self.assertEqual(self.enviar.await_count,1)
            e=await self.p.estado();self.assertEqual(len(e['slots']),1);self.assertEqual(len(e['envios']),1)
        finally:
            release.set();self.p.apos_lock=None
            for t in (a,b):
                if t and not t.done():t.cancel()
            await asyncio.gather(*[t for t in (a,b) if t],return_exceptions=True)

    async def test_cron_e_reativacao_concorrentes_reativacao_primeiro(self):await self.concorrencia('reativar')
    async def test_cron_e_reativacao_concorrentes_cron_primeiro(self):await self.concorrencia('cron')

    async def test_aceito_na_mesma_ocorrencia_nao_repete_ao_reativar(self):
        await self.p.cron();await self.p.processar(self.enviar)
        self.p.agora=M+timedelta(minutes=5);await self.p.pausar();await self.p.ativar('repetida-aceita')
        await self.p.cron();await self.p.processar(self.enviar)
        self.assertEqual(self.enviar.await_count,1)
        e=await self.p.estado();self.assertEqual(len(e['slots']),1);self.assertEqual(len(e['envios']),1)
        self.assertEqual(len(e['ocorrencias']),2)

    async def test_incerto_na_mesma_ocorrencia_nao_repete_ao_reativar(self):
        from app.services.resultado_whatsapp import ResultadoEnvioWhatsApp as R,EstadoEnvioWhatsApp as E
        self.enviar.return_value=R(E.INCERTO,'transporte_incerto')
        await self.p.cron();await self.p.processar(self.enviar)
        self.p.agora=M+timedelta(minutes=5);await self.p.pausar();await self.p.ativar('repetida-incerta')
        await self.p.cron();await self.p.processar(self.enviar)
        self.assertEqual(self.enviar.await_count,1);self.assertEqual((await self.p.estado())['envios'][0].estado,'incerto')

    async def test_cancelado_sem_iniciar_pode_ser_substituido_na_reativacao(self):
        await self.p.cron();await self.p.pausar();await self.p.ativar('substituir-cancelado')
        await self.p.cron();await self.p.processar(self.enviar)
        e=await self.p.estado();self.assertEqual(len(e['envios']),2)
        self.assertEqual({r.estado for r in e['envios']},{'cancelado','aceito_api'});self.assertEqual(self.enviar.await_count,1)

    async def test_promocao_vencida_nao_avisa_ao_reativar(self):
        self.p.regra=replace(self.p.regra,data_inicio=date(2030,1,1),data_fim=date(2030,1,6))
        await self.p.pausar();await self.p.ativar('vencida');await self.p.cron();await self.p.processar(self.enviar)
        self.assertIsNone(await self.p.proximo());self.assertEqual((await self.p.estado())['envios'],[])
        self.enviar.assert_not_awaited()

    async def test_pontual_fora_janela_e_instante_sem_fuso_rejeitados(self):
        from app.services.ofertas_whatsapp_ocorrencias import AgendaAvisos
        for instante in (M-timedelta(minutes=1),M+timedelta(hours=11),datetime(2030,1,7,8)):
            with self.assertRaises(ValueError):AgendaAvisos('pontual',instante)

    async def test_falha_antes_consumo_reverte_marcacao_e_reserva(self):
        import promotion_recurrence_support as mod
        await self.p.cron();original=mod.marcar_envio_iniciado
        async def falhar(*args,**kwargs):await original(*args,**kwargs);raise RuntimeError('Falha simulada')
        with patch.object(mod,'marcar_envio_iniciado',new=falhar):
            with self.assertRaises(RuntimeError):await self.p.processar(self.enviar)
        e=await self.p.estado();self.assertEqual(e['envios'][0].estado,'pendente');self.assertEqual(e['consumos'],[])
        self.enviar.assert_not_awaited()
        await self.p.processar(self.enviar);self.assertEqual(self.enviar.await_count,1)

    async def test_repeticao_segura_no_mesmo_envio_limitada_a_tres(self):
        from app.services.resultado_whatsapp import ResultadoEnvioWhatsApp as R,EstadoEnvioWhatsApp as E
        self.enviar.return_value=R(E.NAO_ENVIADO,'connect_timeout',retentativa_segura=True)
        await self.p.cron()
        for seconds in (0,60,180):self.p.agora=M+timedelta(seconds=seconds);await self.p.processar(self.enviar)
        await self.p.processar(self.enviar)
        self.assertEqual(self.enviar.await_count,3);self.assertEqual((await self.p.estado())['envios'][0].estado,'rejeitado')

    async def test_snapshot_publico_uma_vez_por_ocorrencia(self):
        await self.p.cron();self.p.contatos.append(('11900000002',True))
        await self.p.cron();await self.p.processar(self.enviar);await self.p.processar(self.enviar)
        self.assertEqual(self.enviar.await_count,1)
        self.p.agora=M+timedelta(days=7);await self.p.cron()
        await self.p.processar(self.enviar);await self.p.processar(self.enviar)
        self.assertEqual(self.enviar.await_count,3)

    async def test_atraso_alem15min_nao_repassa_ocorrencias_perdidas(self):
        self.p.agora=M+timedelta(minutes=15)
        self.assertIsNone(await self.p.cron());self.assertEqual((await self.p.proximo()).aviso_em,M+timedelta(days=7))
        self.assertEqual((await self.p.estado())['envios'],[])

    async def test_primeira_ativacao_semanal_aguarda_horario(self):
        from promotion_recurrence_support import PLAN
        from sqlalchemy import update
        async with self.sessions.begin() as db:await db.execute(update(PLAN).where(PLAN.c.id==self.p.plano).values(ativo=False,epoca=0))
        self.p.agora=M-timedelta(days=1)
        await self.p.ativar('primeira-semanal');self.assertEqual((await self.p.estado())['envios'],[])
        self.assertEqual((await self.p.proximo()).aviso_em,M)
        self.p.agora=M;await self.p.cron();await self.p.processar(self.enviar)
        self.assertEqual(self.enviar.await_count,1)

    async def test_modo_legado_primeira_ativacao_sem_recorrencia(self):
        from promotion_recurrence_support import PLAN
        from app.services.ofertas_whatsapp_ocorrencias import AgendaAvisos
        from sqlalchemy import update
        self.p.agenda=AgendaAvisos('primeira_ativacao')
        async with self.sessions.begin() as db:await db.execute(update(PLAN).where(PLAN.c.id==self.p.plano).values(ativo=False,epoca=0))
        self.p.agora=M+timedelta(hours=2)
        await self.p.ativar('primeira-legada');await self.p.processar(self.enviar)
        self.assertEqual(self.enviar.await_count,1);self.assertIsNone(await self.p.proximo())

class RecurrenceSQLiteTests(RecurrenceCases,RecurrenceFixtures,unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        temp=tempfile.TemporaryDirectory(prefix='recorrencia-avisos-');self.addCleanup(temp.cleanup)
        self.engine=create_async_engine('sqlite+aiosqlite:///'+(Path(temp.name)/'prova.db').as_posix(),connect_args={'timeout':10})
        def fk(conn,record):
            cursor=conn.cursor();cursor.execute('PRAGMA foreign_keys=ON');cursor.close()
        event.listen(self.engine.sync_engine,'connect',fk)
        self.addAsyncCleanup(self.engine.dispose);self.sessions=async_sessionmaker(self.engine,expire_on_commit=False)
        await self.preparar_recorrencia()
