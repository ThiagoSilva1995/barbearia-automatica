"""Ciclo de avisos em SQLite; mesmos casos reutilizados pelo runner PostgreSQL."""
import asyncio
from dataclasses import replace
from datetime import datetime, date, timedelta, timezone
import os
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import AsyncMock, patch
import httpx
from sqlalchemy import select, update, text
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from test_auth_access import isolated_connect
with patch.dict(os.environ,{'DATABASE_URL':'sqlite+aiosqlite:///:memory:'}):
    from promotional_alert_lifecycle_support import (CicloAvisos, PREFS, DESAFIOS,
        CONTATOS, NOW, janela, proxima_janela, validade, limites)
    from app.models.envio_whatsapp import EnvioWhatsApp
    from app.services.envio_whatsapp_service import (reservar_proximo, marcar_envio_iniciado,
        recuperar_reservas)
    from app.services.resultado_whatsapp import EstadoEnvioWhatsApp as E, ResultadoEnvioWhatsApp as R


def setUpModule():
    for protection in (patch.object(socket.socket,'connect',isolated_connect),
        patch('socket.create_connection',side_effect=AssertionError('Rede proibida')),
        patch.object(httpx.AsyncClient,'request',side_effect=AssertionError('HTTP proibido'))):
        protection.start();unittest.addModuleCleanup(protection.stop)


class LifecycleCases:
    async def preparar_ciclo(self):
        self.p=CicloAvisos(self.sessions)
        await self.p.preparar(self.engine)
        self.numero='5511900000001'
        await self.p.contato(self.numero)
        await self.p.contato(self.numero)  # Alias não duplica envio.
        self.p.expedicao=True
        self.p.https_validado=True  # Evidência SINTÉTICA; nenhum HTTPS público é validado aqui.
        self.transporte=AsyncMock(return_value=R(E.ACEITO,status_http=201))

    async def ativar(self):
        return await self.p.ativar((await self.p.previa())['token'])

    async def drenar(self,agora=NOW):
        for _ in range(3):await self.p.processar(self.transporte,agora=agora)

    async def estado(self):return await self.p.estado()

    async def nao_verificado(self):
        async with self.sessions.begin() as db:
            await db.execute(update(PREFS).values(estado='nao_autorizado',verificado_em=None))
            await db.execute(update(CONTATOS).values(aceite=False))

    async def test_aceite_sem_posse_nao_entra_no_publico(self):
        await self.nao_verificado()
        for aceite in (False,None,'1'):
            with self.assertRaises(ValueError):await self.p.solicitar_codigo(self.numero,aceite=aceite)
        nonce,code=await self.p.solicitar_codigo(self.numero,aceite=True)
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(PREFS.c.estado).where(PREFS.c.telefone==self.numero)),'pendente_verificacao')
        self.assertEqual((await self.p.previa())['total_elegiveis'],0)
        self.assertEqual(await self.p.confirmar_codigo(nonce,code),'confirmado')
        self.assertEqual((await self.p.previa())['total_elegiveis'],1)
        self.assertEqual(await self.p.confirmar_codigo(nonce,code),'confirmado')

    async def test_codigo_vinculado_a_titular_sessao_e_numero(self):
        await self.nao_verificado()
        nonce,code=await self.p.solicitar_codigo(self.numero,aceite=True)
        self.assertEqual(await self.p.confirmar_codigo(nonce,code,sessao='outra'),'invalido')
        self.assertEqual(await self.p.confirmar_codigo(nonce,code,titular='outro'),'invalido')
        self.assertEqual((await self.p.previa())['total_elegiveis'],0)
        self.assertEqual(await self.p.confirmar_codigo(nonce,code),'confirmado')
        async with self.sessions() as db:
            row=(await db.execute(select(DESAFIOS).where(DESAFIOS.c.id==nonce))).mappings().one()
            self.assertNotEqual(row['codigo_hash'],code)
            self.assertEqual(row['telefone'],self.numero)

    async def test_codigo_expira_em_cinco_minutos(self):
        await self.nao_verificado()
        nonce,code=await self.p.solicitar_codigo(self.numero,aceite=True)
        self.assertEqual(await self.p.confirmar_codigo(nonce,code,agora=NOW+timedelta(minutes=5)),'expirado')
        self.assertEqual((await self.p.previa())['total_elegiveis'],0)

    async def test_cinco_erros_bloqueiam_e_tentativas_persistem(self):
        await self.nao_verificado()
        nonce,code=await self.p.solicitar_codigo(self.numero,aceite=True)
        errado='000000' if code!='000000' else '111111'
        for _ in range(4):self.assertEqual(await self.p.confirmar_codigo(nonce,errado),'codigo_invalido')
        self.assertEqual(await self.p.confirmar_codigo(nonce,errado),'bloqueado')
        self.assertEqual(await self.p.confirmar_codigo(nonce,code),'invalidado')
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(DESAFIOS.c.tentativas).where(DESAFIOS.c.id==nonce)),5)

    async def test_cooldown_limite_hora_e_substituicao_de_codigo(self):
        await self.nao_verificado()
        antigo,code=await self.p.solicitar_codigo(self.numero,aceite=True)
        with self.assertRaises(ValueError):await self.p.solicitar_codigo(self.numero,aceite=True,agora=NOW+timedelta(seconds=59))
        await self.p.solicitar_codigo(self.numero,aceite=True,agora=NOW+timedelta(seconds=60))
        await self.p.solicitar_codigo(self.numero,aceite=True,agora=NOW+timedelta(seconds=120))
        with self.assertRaises(ValueError):await self.p.solicitar_codigo(self.numero,aceite=True,agora=NOW+timedelta(seconds=180))
        self.assertEqual(await self.p.confirmar_codigo(antigo,code),'invalidado')

    async def test_revogacao_invalida_desafio_pendente_e_verificacao_antiga(self):
        nonce,code=await self.p.solicitar_codigo(self.numero,aceite=True)
        await self.p.revogar(self.numero)
        self.assertEqual(await self.p.confirmar_codigo(nonce,code),'invalidado')
        self.assertEqual((await self.p.previa())['total_elegiveis'],0)

    async def test_reinscricao_exige_novo_codigo_e_nao_ressuscita_campanha(self):
        await self.ativar()
        nonce,code=await self.p.solicitar_codigo(self.numero,aceite=True)
        self.assertEqual(await self.p.confirmar_codigo(nonce,code),'confirmado')
        await self.p.revogar(self.numero)
        self.assertEqual(await self.p.confirmar_codigo(nonce,code),'invalidado')
        novo,codigo=await self.p.solicitar_codigo(self.numero,aceite=True,agora=NOW+timedelta(seconds=60))
        self.assertEqual((await self.p.previa())['total_elegiveis'],0)
        self.assertEqual(await self.p.confirmar_codigo(novo,codigo,agora=NOW+timedelta(seconds=61)),'confirmado')
        await self.drenar();self.transporte.assert_not_awaited()
        self.assertEqual((await self.p.previa())['total_elegiveis'],1)
        self.assertEqual((await self.estado())['envios'][0].estado,'cancelado')

    async def test_link_antigo_continua_revogando_apos_reinscricao(self):
        await self.ativar()
        link=(await self.estado())['envios'][0].mensagem.split('/ofertas/descadastro/')[1].split()[0]
        self.assertTrue(await self.p.descadastrar(link))
        self.assertEqual((await self.p.previa())['total_elegiveis'],1)
        self.assertTrue(await self.p.descadastrar(link,confirmar=True))
        nonce,code=await self.p.solicitar_codigo(self.numero,aceite=True)
        self.assertEqual(await self.p.confirmar_codigo(nonce,code),'confirmado')
        self.assertEqual((await self.p.previa())['total_elegiveis'],1)
        self.assertTrue(await self.p.descadastrar(link,confirmar=True))
        self.assertTrue(await self.p.descadastrar(link,confirmar=True))
        self.assertEqual((await self.p.previa())['total_elegiveis'],0)

    async def test_trocar_numero_nao_transfere_consentimento(self):
        await self.p.revogar(self.numero)
        await self.p.contato('11900000002',aceita=False,verificado=False)
        self.assertEqual((await self.p.previa())['total_elegiveis'],0)
        novo,code=await self.p.solicitar_codigo('11900000002',aceite=True)
        self.assertEqual(await self.p.confirmar_codigo(novo,code),'confirmado')
        self.assertEqual((await self.p.previa())['total_elegiveis'],1)

    async def reservar(self):
        async with self.sessions.begin() as db:return await reservar_proximo(db,agora=NOW,tipos=('promocao_ativacao',))

    async def test_revogar_cancela_pendente_e_reservado(self):
        await self.ativar();await self.reservar()
        self.assertEqual((await self.estado())['envios'][0].estado,'reservado')
        await self.p.revogar(self.numero);await self.drenar()
        self.assertEqual((await self.estado())['envios'][0].estado,'cancelado')
        self.transporte.assert_not_awaited()

    async def test_pausar_cancela_pendente_e_reservado(self):
        await self.ativar();await self.reservar();await self.p.pausar()
        await self.drenar();self.transporte.assert_not_awaited()
        self.assertFalse((await self.estado())['ativa'])
        self.assertEqual((await self.estado())['envios'][0].estado,'cancelado')

    async def test_resultado_incerto_nao_tem_repeticao_automatica(self):
        await self.ativar();self.transporte.return_value=R(E.INCERTO,'transporte_incerto')
        await self.drenar();await self.drenar(NOW+timedelta(minutes=10))
        self.assertEqual(self.transporte.await_count,1)
        row=(await self.estado())['envios'][0]
        self.assertEqual(row.estado,'incerto');self.assertEqual(row.tentativas,1)
        self.assertTrue((await self.estado())['ativa'])

    async def test_worker_morto_apos_marcar_enviando_vira_incerto_sem_repetir(self):
        await self.ativar();reserva=await self.reservar()
        async with self.sessions.begin() as db:self.assertTrue(await marcar_envio_iniciado(db,reserva,agora=NOW))
        async with self.sessions.begin() as db:await recuperar_reservas(db,agora=NOW+timedelta(seconds=121))
        await self.drenar(NOW+timedelta(seconds=122))
        self.transporte.assert_not_awaited()
        self.assertEqual((await self.estado())['envios'][0].estado,'incerto')

    async def esperar_bloqueado(self,acao,task):
        if self.engine.dialect.name=='postgresql':
            await asyncio.wait_for(self.p.entrou[acao].wait(),4)
            async with self.sessions() as db:
                for _ in range(150):
                    if await db.scalar(text('SELECT EXISTS (SELECT 1 FROM pg_locks WHERE pid=:pid AND NOT granted)'),{'pid':self.p.pids[acao]}):
                        self.assertFalse(task.done());return
                    await asyncio.sleep(.02)
            self.fail('Não foi observado lock PostgreSQL concorrente.')
        else:
            await asyncio.sleep(.08)
            self.assertFalse(task.done())

    async def concorrencia(self,acao,*,envio_primeiro):
        await self.ativar()
        pronto=asyncio.Event();liberar=asyncio.Event();http=asyncio.Event();fim_http=asyncio.Event()
        primeiro='enviar' if envio_primeiro else acao
        async def hook(nome,db):
            if nome==primeiro:
                pronto.set();await asyncio.wait_for(liberar.wait(),6)
        self.p.apos_lock=hook
        async def transporte(*args):
            http.set();await asyncio.wait_for(fim_http.wait(),6)
            return R(E.INCERTO,'transporte_incerto')
        self.transporte.side_effect=transporte
        async def cancelar():
            if acao=='pausar':await self.p.pausar()
            else:await self.p.revogar(self.numero)
        tasks=[]
        try:
            first=asyncio.create_task(self.p.processar(self.transporte) if envio_primeiro else cancelar());tasks.append(first)
            await asyncio.wait_for(pronto.wait(),5)
            second=asyncio.create_task(cancelar() if envio_primeiro else self.p.processar(self.transporte));tasks.append(second)
            await self.esperar_bloqueado(acao if envio_primeiro else 'enviar',second)
            liberar.set()
            if envio_primeiro:
                await asyncio.wait_for(http.wait(),5)
                await asyncio.wait_for(second,5)  # Cancelamento conclui sem esperar HTTP.
                self.assertEqual((await self.estado())['envios'][0].estado,'enviando')
                fim_http.set()
            await asyncio.wait_for(asyncio.gather(*tasks),6)
            await self.drenar(NOW+timedelta(minutes=10))
            row=(await self.estado())['envios'][0]
            self.assertEqual(row.estado,'incerto' if envio_primeiro else 'cancelado')
            self.assertEqual(self.transporte.await_count,1 if envio_primeiro else 0)
        finally:
            liberar.set();fim_http.set()
            for task in tasks:
                if not task.done():task.cancel()
            await asyncio.gather(*tasks,return_exceptions=True)

    async def test_revogacao_vence_corrida_e_impede_envio(self):await self.concorrencia('revogar',envio_primeiro=False)
    async def test_envio_vence_corrida_revogacao_e_incerto_nao_repete(self):await self.concorrencia('revogar',envio_primeiro=True)
    async def test_pausa_vence_corrida_e_impede_envio(self):await self.concorrencia('pausar',envio_primeiro=False)
    async def test_envio_vence_corrida_pausa_e_incerto_nao_repete(self):await self.concorrencia('pausar',envio_primeiro=True)

    async def test_https_nao_validado_bloqueia_mesmo_com_fila(self):
        await self.ativar();self.p.https_validado=False
        await self.drenar();self.transporte.assert_not_awaited()
        self.assertEqual((await self.estado())['envios'][0].estado,'pendente')

    async def test_janela_nove_a_dezenove_fuso_e_proximo_inicio(self):
        antes=datetime(2030,1,2,11,59,59,tzinfo=timezone.utc)
        inicio=datetime(2030,1,2,12,tzinfo=timezone.utc)
        fim=datetime(2030,1,2,22,tzinfo=timezone.utc)
        self.assertFalse(janela(antes));self.assertTrue(janela(inicio));self.assertFalse(janela(fim))
        self.assertEqual(proxima_janela(antes),inicio)
        self.assertEqual(proxima_janela(fim),inicio+timedelta(days=1))
        await self.ativar();await self.drenar(fim);self.transporte.assert_not_awaited()

    async def test_validade_24h_limitada_ao_fim_local_da_regra(self):
        self.assertEqual(validade(self.p.regra,NOW),NOW+timedelta(hours=24))
        regra=replace(self.p.regra,data_fim=date(2030,1,2))
        self.assertEqual(validade(regra,NOW),datetime(2030,1,3,2,59,59,999999,tzinfo=timezone.utc))
        tarde=datetime(2030,1,2,23,tzinfo=timezone.utc)
        self.assertGreaterEqual(proxima_janela(tarde),validade(regra,tarde))

    async def test_limites_lote_e_publico_sem_truncamento_silencioso(self):
        self.assertTrue(limites(1000,25));self.assertFalse(limites(1001,25))
        for invalido in (0,26,True):
            with self.assertRaises(ValueError):limites(10,invalido)
        with self.assertRaises(ValueError):limites(-1)


class PromotionalAlertLifecycleSQLiteTests(LifecycleCases,unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        temp=tempfile.TemporaryDirectory(prefix='ciclo-ofertas-descartavel-')
        self.addCleanup(temp.cleanup)
        self.engine=create_async_engine('sqlite+aiosqlite:///'+(Path(temp.name)/'prova.db').as_posix(),connect_args={'timeout':10})
        self.addAsyncCleanup(self.engine.dispose)
        self.sessions=async_sessionmaker(self.engine,expire_on_commit=False)
        await self.preparar_ciclo()
