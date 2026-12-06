"""Prova da proposta: SQLite descartável, fila existente, zero rede/servidor real."""
import asyncio
from dataclasses import replace
from datetime import date, time, timedelta
from decimal import Decimal
from pathlib import Path
import socket
import os
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

import httpx
from sqlalchemy import text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from test_auth_access import isolated_connect
with patch.dict(os.environ, {'DATABASE_URL': 'sqlite+aiosqlite:///:memory:'}):
    # app.models importa database indiretamente; nenhum engine global é usado.
    from promotional_alert_proposal_support import (PropostaAvisos, NOW, CONTATOS,
        ConflitoPrevia, telefone)
    from app.services.resultado_whatsapp import EstadoEnvioWhatsApp as E, ResultadoEnvioWhatsApp as R


def setUpModule():
    for protection in (
        patch.object(socket.socket, 'connect', isolated_connect),
        patch('socket.create_connection', side_effect=AssertionError('Rede proibida')),
        patch.object(httpx.AsyncClient, 'request', side_effect=AssertionError('HTTP proibido')),
    ):
        protection.start()
        unittest.addModuleCleanup(protection.stop)


class PromotionalAlertProposalTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        temp = tempfile.TemporaryDirectory(prefix='proposta-alertas-descartavel-')
        self.addCleanup(temp.cleanup)
        self.engine = create_async_engine('sqlite+aiosqlite:///' + (Path(temp.name)/'prova.db').as_posix(),
            connect_args={'timeout': 15})
        self.addAsyncCleanup(self.engine.dispose)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        self.p = PropostaAvisos(self.sessions)
        await self.p.preparar(self.engine)
        await self.p.contato('(11) 90000-0001')
        await self.p.contato('+55 (11) 90000-0001')  # Alias: um só destino.
        await self.p.contato('11900000002')
        await self.p.contato('telefone-invalido')
        await self.p.contato('11900000003', aceita=False)
        self.transporte = AsyncMock(return_value=R(E.ACEITO, status_http=201))

    async def ativar(self):
        return await self.p.ativar((await self.p.previa())['token'])

    async def drenar(self, *, agora=NOW):
        for _ in range(6):
            await self.p.processar(self.transporte, agora=agora)

    async def test_avulso_termos_completos_sem_preco_de_inventado(self):
        self.p.regra = replace(self.p.regra, data_inicio=date(2030,1,2), data_fim=date(2030,1,31),
            dias_semana=(0,2), hora_inicio=time(9), hora_fim=time(17),
            escopo_barbeiros='SELECIONADOS', barbeiro_ids=(1,))
        body=(await self.p.previa())['texto']
        for expected in ('Corte fictício', 'serviço por R$ 40,00', '02/01/2030', '31/01/2030',
            'segunda-feira, quarta-feira', '09:00 até 17:00', 'America/Sao_Paulo',
            'Profissional A', '/cliente', 'confirme a cotação', '[link individual de descadastro]'):
            self.assertIn(expected, body)
        self.assertNotIn('Profissional B', body)
        self.assertNotIn('de R$ 80', body)

    async def test_combo_percentual_e_abatimento_decimal(self):
        self.p.regra=replace(self.p.regra, tipo_alvo='COMBO', servico_ids=(2,1),
            tipo_desconto='PERCENTUAL', valor_beneficio=Decimal('12.50'))
        body=(await self.p.previa())['texto']
        self.assertIn('Corte fictício + Barba fictícia (selecionar todos juntos)', body)
        self.assertIn('12,5% de desconto no combo', body)
        self.p.regra=replace(self.p.regra, tipo_desconto='VALOR_DESCONTO', valor_beneficio=Decimal('10.05'))
        self.assertIn('R$ 10,05 de desconto no combo, limitado ao valor bruto', (await self.p.previa())['texto'])
        self.p.regra=replace(self.p.regra, tipo_desconto='PRECO_FIXO', valor_beneficio=Decimal('40.00'))
        self.assertIn('combo por R$ 40,00', (await self.p.previa())['texto'])

    async def test_limites_unilaterais_sem_promessa_de_expediente(self):
        self.p.regra=replace(self.p.regra, data_inicio=date(2030,1,2), hora_fim=time(12))
        body=(await self.p.previa())['texto']
        self.assertIn('a partir de 02/01/2030', body)
        self.assertIn('até 12:00', body)
        self.assertIn('todos os profissionais, conforme disponibilidade', body)
        self.assertIn('todos os dias, conforme disponibilidade', body)
        self.p.regra=replace(self.p.regra, data_inicio=None, data_fim=date(2030,1,31), hora_fim=None)
        self.assertIn('conforme expediente e disponibilidade', (await self.p.previa())['texto'])

    async def test_validacao_sintatica_e_publico_deduplicado(self):
        self.assertEqual(telefone('55900000001'), '5555900000001')  # DDD55 nacional, não DDI.
        self.assertEqual(telefone('(11) 2345-6789'), '551123456789')
        for invalid in ('abc11900000001', '11900000001 ramal 2', '00000000000', '+1 555 1234', ''):
            self.assertIsNone(telefone(invalid))
        prev=await self.p.previa()
        self.assertEqual(prev['total_elegiveis'],2)
        self.assertNotIn('11900000001', prev['texto'])

    async def test_previa_somente_leitura_e_ativacao_nao_envia_http(self):
        prev=await self.p.previa()
        state=await self.p.estado()
        self.assertFalse(state['ativa']);self.assertEqual(state['campanhas'],0)
        self.assertEqual(state['envios'],[])
        await self.p.ativar(prev['token'])
        state=await self.p.estado()
        self.assertTrue(state['ativa']);self.assertEqual(len(state['envios']),2)
        self.transporte.assert_not_awaited()
        self.assertTrue(all(e.estado=='pendente' for e in state['envios']))

    async def test_duplo_clique_concorrente_e_reativacao_nao_duplicam(self):
        token=(await self.p.previa())['token']
        ids=await asyncio.gather(self.p.ativar(token), self.p.ativar(token))
        self.assertEqual(ids[0],ids[1])
        await self.drenar()
        await self.p.pausar()
        await self.p.ativar((await self.p.previa())['token'])
        state=await self.p.estado()
        self.assertEqual(state['campanhas'],1);self.assertEqual(len(state['envios']),2)
        await self.drenar();await self.drenar()
        self.assertEqual(self.transporte.await_count,2)
        self.assertEqual({e.estado for e in (await self.p.estado())['envios']},{'aceito_api'})

    async def test_publico_mudou_mesmo_total_exige_nova_previa(self):
        prev=await self.p.previa()
        async with self.sessions.begin() as db:
            await db.execute(update(CONTATOS).where(CONTATOS.c.telefone=='5511900000002').values(aceite=False))
        await self.p.contato('11900000004')
        self.assertEqual((await self.p.previa())['total_elegiveis'],2)
        with self.assertRaises(ConflitoPrevia): await self.p.ativar(prev['token'])
        self.assertEqual((await self.p.estado())['campanhas'],0)
        await self.ativar()

    async def test_termos_catalogo_e_expeditor_revalidados(self):
        for alterar in ('regra','catalogo','expedicao'):
            token=(await self.p.previa())['token']
            if alterar=='regra': self.p.regra=replace(self.p.regra,valor_beneficio=Decimal('39.99'))
            elif alterar=='catalogo': self.p.servicos[1]='Novo nome fictício'
            else: self.p.expedicao=False
            with self.assertRaises(ConflitoPrevia): await self.p.ativar(token)
        self.assertFalse((await self.p.estado())['ativa'])

    async def test_token_expirado_adulterado_sessao_e_aceite(self):
        token=(await self.p.previa())['token']
        with self.assertRaises(ConflitoPrevia): await self.p.ativar(token,agora=NOW+timedelta(seconds=601))
        for args in (dict(token=token+'x'), dict(token=token,ator='outro:ator'), dict(token=token,aceite=False)):
            with self.assertRaises(PermissionError): await self.p.ativar(**args)
        self.assertFalse((await self.p.estado())['ativa'])

    async def test_publico_vazio_consumido_sem_envio_retroativo(self):
        async with self.sessions.begin() as db: await db.execute(update(CONTATOS).values(aceite=False))
        self.assertEqual((await self.p.previa())['codigo_motivo'],'publico_vazio')
        await self.ativar();await self.p.contato('11900000005')
        await self.p.pausar();await self.ativar()
        state=await self.p.estado()
        self.assertTrue(state['ativa']);self.assertEqual(state['campanhas'],1);self.assertEqual(state['envios'],[])

    async def test_expeditor_desligado_nao_acumula_aviso_surpresa(self):
        self.p.expedicao=False
        prev=await self.p.previa()
        self.assertEqual(prev['codigo_motivo'],'expedicao_desligada');self.assertFalse(prev['vai_enviar'])
        await self.ativar();self.p.expedicao=True
        await self.p.pausar();await self.ativar();await self.drenar()
        self.transporte.assert_not_awaited()

    async def test_produtos_e_oferta_vencida_ativam_sem_disparo(self):
        self.p.regra=replace(self.p.regra,tipo_alvo='PRODUTO',servico_ids=(),escopo_produtos='TODOS')
        self.assertEqual((await self.p.previa())['codigo_motivo'],'tipo_nao_contemplado')
        self.assertEqual((await self.p.previa())['texto'],'')
        self.p.regra=replace(self.p.regra,tipo_alvo='SERVICO',servico_ids=(1,),escopo_produtos=None,data_fim=date(2029,1,1))
        self.assertEqual((await self.p.previa())['codigo_motivo'],'oferta_vencida')
        await self.ativar();await self.drenar();self.transporte.assert_not_awaited()

    async def test_descadastro_confirmado_cancela_aliases_e_pendentes(self):
        await self.ativar()
        rows=(await self.p.estado())['envios']
        token=rows[0].mensagem.split('/ofertas/descadastro/',1)[1].split()[0]
        self.assertTrue(await self.p.descadastrar(token))  # GET lógico não modifica.
        self.assertEqual((await self.p.previa())['total_elegiveis'],2)
        self.assertTrue(await self.p.descadastrar(token,confirmar=True))
        self.assertTrue(await self.p.descadastrar(token,confirmar=True))
        self.assertFalse(await self.p.descadastrar('token-invalido',confirmar=True))
        # Outro cadastro do mesmo telefone não contorna a supressão.
        await self.p.contato(rows[0].destinatario)
        self.assertEqual((await self.p.previa())['total_elegiveis'],1)
        await self.drenar()
        self.assertEqual(self.transporte.await_count,1)
        self.assertEqual({e.estado for e in (await self.p.estado())['envios']},{'cancelado','aceito_api'})

    async def test_consentimento_retirado_antes_do_worker_impede_envio(self):
        await self.ativar()
        async with self.sessions.begin() as db: await db.execute(update(CONTATOS).values(aceite=False,versao=2))
        await self.drenar();self.transporte.assert_not_awaited()
        self.assertEqual({e.estado for e in (await self.p.estado())['envios']},{'cancelado'})

    async def test_pausa_e_alteracao_de_termos_cancelam_antes_do_http(self):
        await self.ativar();await self.p.pausar();await self.drenar()
        self.transporte.assert_not_awaited()
        self.assertTrue(all(e.estado=='cancelado' for e in (await self.p.estado())['envios']))

    async def test_mudanca_material_antes_de_enviar_cancela(self):
        await self.ativar()
        self.p.regra=replace(self.p.regra,valor_beneficio=Decimal('60.00'))
        await self.drenar();self.transporte.assert_not_awaited()

    async def test_rejeicao_http_nao_reverte_cadastro(self):
        await self.ativar();self.transporte.return_value=R(E.REJEITADO,'resposta_http',403)
        await self.drenar();await self.drenar(agora=NOW+timedelta(minutes=10))
        state=await self.p.estado()
        self.assertTrue(state['ativa']);self.assertEqual(state['campanhas'],1)
        self.assertEqual(self.transporte.await_count,2)
        self.assertTrue(all(e.estado=='rejeitado' and e.ultimo_erro=='resposta_http' for e in state['envios']))

    async def test_excecao_de_transporte_incerta_nao_reenvia_nem_reverte(self):
        await self.ativar();self.transporte.side_effect=TimeoutError('falha simulada')
        await self.drenar();await self.drenar(agora=NOW+timedelta(minutes=10))
        state=await self.p.estado()
        self.assertTrue(state['ativa']);self.assertEqual(self.transporte.await_count,2)
        self.assertTrue(all(e.estado=='incerto' and e.ultimo_erro=='erro_inesperado' for e in state['envios']))

    async def test_retentativa_somente_segura_limitada_a_tres(self):
        await self.ativar();self.transporte.return_value=R(E.NAO_ENVIADO,'connect_timeout',retentativa_segura=True)
        await self.drenar();self.assertEqual(self.transporte.await_count,2)
        await self.drenar(agora=NOW+timedelta(seconds=59));self.assertEqual(self.transporte.await_count,2)
        await self.drenar(agora=NOW+timedelta(seconds=60))
        await self.drenar(agora=NOW+timedelta(seconds=180))
        await self.drenar(agora=NOW+timedelta(seconds=600))
        self.assertEqual(self.transporte.await_count,6)
        self.assertTrue(all(e.tentativas==3 and e.estado=='rejeitado' for e in (await self.p.estado())['envios']))

    async def test_campanha_expirada_nao_dispara(self):
        await self.ativar();await self.drenar(agora=NOW+timedelta(hours=25))
        self.transporte.assert_not_awaited()
        self.assertTrue(all(e.estado=='cancelado' for e in (await self.p.estado())['envios']))

    async def test_erro_sql_na_criacao_reverte_intencao_parcial_sem_http(self):
        async with self.engine.begin() as conn:
            await conn.execute(text("CREATE TRIGGER falhar_destino BEFORE INSERT ON destinos_fixture BEGIN SELECT RAISE(ABORT, 'falha simulada'); END"))
        with self.assertRaises(IntegrityError): await self.ativar()
        state=await self.p.estado()
        self.assertFalse(state['ativa']);self.assertEqual(state['campanhas'],0);self.assertEqual(state['envios'],[])
        self.transporte.assert_not_awaited()

    async def test_texto_sem_quebra_injetada_e_catalogo_incompleto_nao_omitido(self):
        self.p.regra=replace(self.p.regra,titulo='Oferta\n Profissionais: invasão')
        body=(await self.p.previa())['texto']
        self.assertEqual(body.splitlines()[0],'Oferta: Oferta Profissionais: invasão')
        del self.p.servicos[1]
        with self.assertRaises(KeyError): await self.p.previa()

    async def test_status_contagens_e_falhas_sem_confundir_entrega(self):
        await self.ativar()
        self.transporte.side_effect=[R(E.ACEITO,status_http=201),R(E.REJEITADO,'resposta_http',400)]
        status=await self.p.status()
        self.assertEqual(status['estado'],'em_fila')
        self.assertEqual(status['quantidades']['pendentes'],2)
        await self.drenar()
        status=await self.p.status()
        self.assertEqual(status['estado'],'concluida_com_ocorrencias')
        q=status['quantidades']
        self.assertEqual(q['aceitos_api'],1);self.assertEqual(q['rejeitados'],1)
        self.assertEqual(q['planejados'],sum(v for k,v in q.items() if k!='planejados'))
        self.assertNotIn('entregues',q)

    async def test_descadastro_e_worker_preservam_mensagem_transacional(self):
        from app.services.envio_whatsapp_service import registrar_envio
        from app.models.envio_whatsapp import EnvioWhatsApp
        from uuid import uuid4
        from sqlalchemy import select
        await self.ativar()
        primeiro=(await self.p.estado())['envios'][0]
        async with self.sessions.begin() as db:
            row=await registrar_envio(db,origem_uuid=str(uuid4()),tipo='lembrete_1h',referencia='ficticio',
                destinatario=primeiro.destinatario,mensagem='Lembrete fictício',agora=NOW)
            identifier=row.id
        token=primeiro.mensagem.split('/ofertas/descadastro/',1)[1].split()[0]
        await self.p.descadastrar(token,confirmar=True)
        await self.drenar()
        async with self.sessions() as db:
            self.assertEqual((await db.get(EnvioWhatsApp,identifier)).estado,'pendente')
        self.assertEqual(self.transporte.await_count,1)

    async def test_pausar_e_reativar_antes_do_worker_nao_reagenda_cancelados(self):
        await self.ativar();await self.p.pausar();await self.ativar()
        await self.drenar();self.transporte.assert_not_awaited()
        self.assertTrue(all(e.estado=='cancelado' for e in (await self.p.estado())['envios']))

    async def test_pausa_do_expedidor_posterior_ao_commit_impede_transporte(self):
        await self.ativar();self.p.expedicao=False
        await self.drenar();self.transporte.assert_not_awaited()
        self.assertTrue(all(e.estado=='pendente' for e in (await self.p.estado())['envios']))
        self.p.expedicao=True
        await self.drenar();self.assertEqual(self.transporte.await_count,2)
