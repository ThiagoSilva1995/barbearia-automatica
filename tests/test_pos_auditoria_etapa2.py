"""Etapa 2: rotas reais, SQLite/PostgreSQL descartáveis e transporte simulado."""
import re
import json
import unittest
from datetime import date, time
from decimal import Decimal
from unittest.mock import AsyncMock, patch
from sqlalchemy import select, func, update, event
from fastapi import Depends
from promotion_phase3_support import Phase3Fixtures
import test_auth_access as base
setUpModule = base.setUpModule


class Etapa2Fixtures(Phase3Fixtures):
    async def preparar_etapa2(self):
        from app.models.familia_agendamento import BaseFamilia
        from app.models import Barbeiro
        from app.routers.familia_agendamentos import router
        from app.core.auth import require_staff_page
        await self.preparar_caixa()
        async with self.engine.begin() as conn:
            await conn.run_sync(BaseFamilia.metadata.create_all)
        async with self.sessions.begin() as db:
            if not await db.get(Barbeiro, 2):db.add(Barbeiro(id=2, nome='Outro profissional fictício', telefone='5500000000002'))
        self.phase_app.state.familia_agendamentos = True
        self.phase_app.include_router(router)
        self.notificar_grupo = AsyncMock()
        for destino, mock in [
            ('app.routers.familia_agendamentos._notificar_grupo_criado', self.notificar_grupo),
            ('app.routers.cliente_publico.enviar_notificacoes_cancelamento', AsyncMock()),
            ('app.routers.cliente_publico.registrar_auditoria', AsyncMock()),
            ('app.routers.agenda.NotificacaoService.criar_notificacao', AsyncMock()),
        ]:
            p = patch(destino, new=mock);p.start();self.addCleanup(p.stop)

    async def csrf(self, path):
        r = await self.phase_client.get(path)
        self.assertEqual(r.status_code, 200, r.text)
        token = re.search(r'name="csrf_token" value="([^"]+)"', r.text)
        self.assertIsNotNone(token, r.text)
        return token.group(1)

    async def totais(self):
        from app.models import Agendamento
        from app.models.promocao import SnapshotPromocoes
        from app.models.familia_agendamento import AgendamentoGrupo, AgendamentoGrupoItem
        async with self.sessions() as db:
            return [await db.scalar(select(func.count()).select_from(m))
                    for m in (Agendamento, AgendamentoGrupo, AgendamentoGrupoItem, SnapshotPromocoes)]

    def participantes(self, individual=False):
        return [dict(nome_avulso='Pessoa fictícia A', barbeiro_id=1, data='2030-01-03', hora='10:00', servico_ids=[1]),
                dict(nome_avulso='Pessoa fictícia B', barbeiro_id=2 if individual else 1,
                     data='2030-01-03', hora='10:00' if individual else '10:20', servico_ids=[1])]

    async def cotar_grupo(self, participantes=None, *, admin=False):
        payload = dict(participantes=participantes or self.participantes())
        if admin:payload['cliente_id'] = 1
        r = await self.phase_client.post('/marcar-horario-grupo/cotacao' if admin else '/cliente/agendar/grupo/cotacao', json=payload)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    async def reservar_grupo(self, q=None, participantes=None, *, admin=False, form=False):
        payload = dict(participantes=participantes or self.participantes())
        if admin:payload['cliente_id'] = 1
        if q:payload.update(promocoes_cotacao=q['cotacao_token'], promocoes_aceite='1')
        path = '/marcar-horario-grupo' if admin else '/cliente/agendar/grupo/confirmar'
        if form:
            payload['participantes_json'] = json.dumps(payload.pop('participantes'))
            return await self.phase_client.post(path, data=payload, headers={'Accept':'application/json'})
        return await self.phase_client.post(path, json=payload)


class Etapa2Cases:
    async def test_seis_gets_nao_modificam_banco_nem_notificam(self):
        sqls = []
        def observar(conn,cursor,stmt,params,context,many):sqls.append(stmt.lstrip().lower())
        event.listen(self.engine.sync_engine, 'before_cursor_execute', observar)
        antes = await self.totais()
        try:
            for path in ('/remover-agendamento/1','/excluir-cliente/1','/excluir-servico/1','/excluir-produto/1','/remover-barbeiro/1'):
                await self.csrf(path)
            self.set_role('cliente');await self.csrf('/cliente/cancelar/1')
            self.assertEqual(await self.totais(), antes)
            self.assertFalse(any(s.startswith(('insert ', 'update ', 'delete ')) for s in sqls))
            self.notificar_grupo.assert_not_awaited()
        finally:event.remove(self.engine.sync_engine, 'before_cursor_execute', observar)

    async def test_seis_posts_exigem_csrf_da_mesma_sessao(self):
        antes = await self.totais()
        for path in ('/remover-agendamento/1','/excluir-cliente/1','/excluir-servico/1','/excluir-produto/1','/remover-barbeiro/1','/cliente/cancelar/1'):
            self.set_role('cliente' if path.startswith('/cliente/') else 'admin')
            for dados in ({}, {'csrf_token':'inválido'}):
                r = await self.phase_client.post(path, data=dados)
                self.assertEqual(r.status_code, 403, r.text)
            token = await self.csrf(path)
            self.set_role('cliente' if path.startswith('/cliente/') else 'admin')
            self.assertEqual((await self.phase_client.post(path, data={'csrf_token':token})).status_code, 403)
        self.assertEqual(await self.totais(), antes)

    async def test_exclusao_agenda_preserva_filtros_e_revalida_pago(self):
        from app.models import Agendamento
        path = '/remover-agendamento/1?retorno_data=2030-01-02&retorno_barbeiro=1'
        token = await self.csrf(path)
        async with self.sessions.begin() as db:(await db.get(Agendamento,1)).pago = True
        r = await self.phase_client.post('/remover-agendamento/1', data={'csrf_token':token,'retorno_data':'2030-01-02','retorno_barbeiro':'1'})
        self.assertEqual(r.status_code,303,r.text)
        self.assertIn('data=2030-01-02',r.headers['location']);self.assertIn('barbeiro=1',r.headers['location'])
        self.assertIn('erro=',r.headers['location']);self.assertIsNotNone(await self.booking())

    async def test_post_agenda_remove_e_preserva_filtros(self):
        token = await self.csrf('/remover-agendamento/1')
        r = await self.phase_client.post('/remover-agendamento/1', data={'csrf_token':token,'retorno_data':'2030-01-02','retorno_barbeiro':'1'})
        self.assertEqual(r.status_code,303,r.text)
        self.assertIn('msg=removido',r.headers['location']);self.assertIn('barbeiro=1',r.headers['location'])
        self.assertIsNone(await self.booking())

    async def test_cliente_post_cancela_e_pago_posterior_e_bloqueado(self):
        from app.models import Agendamento
        self.set_role('cliente');token = await self.csrf('/cliente/cancelar/1')
        async with self.sessions.begin() as db:(await db.get(Agendamento,1)).pago = True
        r = await self.phase_client.post('/cliente/cancelar/1',data={'csrf_token':token})
        self.assertIn('erro=',r.headers['location']);self.assertIsNotNone(await self.booking())
        async with self.sessions.begin() as db:(await db.get(Agendamento,1)).pago = False
        r = await self.phase_client.post('/cliente/cancelar/1',data={'csrf_token':token})
        self.assertIn('msg=',r.headers['location']);self.assertIsNone(await self.booking())

    async def test_posse_e_permissoes_das_exclusoes_preservadas(self):
        from app.models import Cliente,Agendamento
        async with self.sessions.begin() as db:
            db.add(Cliente(id=99,nome='Outro titular fictício',telefone='5500000000099',data_nascimento=date(1990,1,1)))
            await db.flush();db.add(Agendamento(id=99,cliente_id=99,barbeiro_id=1,data=date(2030,1,4),hora=time(9)))
        self.set_role('cliente');token = await self.csrf('/cliente/cancelar/1')
        self.assertEqual((await self.phase_client.get('/cliente/cancelar/99')).status_code,303)
        r = await self.phase_client.post('/cliente/cancelar/99',data={'csrf_token':token})
        self.assertIn('erro=',r.headers['location'])
        async with self.sessions() as db:self.assertIsNotNone(await db.get(Agendamento,99))
        self.set_role('recepcao')
        for path in ('/excluir-servico/1','/excluir-produto/1','/remover-barbeiro/1'):
            self.assertEqual((await self.phase_client.get(path)).status_code,303)
            self.assertEqual((await self.phase_client.post(path)).status_code,303)
        self.set_role(None)
        self.assertEqual((await self.phase_client.get('/remover-agendamento/1')).status_code,303)
        self.assertEqual((await self.phase_client.post('/remover-agendamento/1')).status_code,303)

    async def test_catalogo_com_reserva_futura_continua_protegido(self):
        from app.models import Servico,Produto,Barbeiro
        await self.garantir()
        for path,model in (('/excluir-servico/1',Servico),('/excluir-produto/1',Produto),('/remover-barbeiro/1',Barbeiro)):
            token = await self.csrf(path)
            r = await self.phase_client.post(path,data={'csrf_token':token})
            self.assertEqual(r.status_code,303,r.text);self.assertIn('erro=',r.headers['location'])
            async with self.sessions() as db:self.assertIsNotNone(await db.get(model,1))
        self.assertEqual(len(await self.snapshots(1)),1)

    async def test_exclusoes_cadastros_sem_vinculos_sucesso_super_admin(self):
        from app.models import Cliente,Servico,Produto,Barbeiro
        async with self.sessions.begin() as db:
            db.add_all([Cliente(id=99,nome='Fictício livre',telefone='5500000000099',data_nascimento=date(1990,1,1)),
                Servico(id=99,nome='Serviço livre',preco=Decimal('10'),duracao_minutos=20),
                Produto(id=99,nome='Produto livre',preco=Decimal('10'),estoque=1),Barbeiro(id=99,nome='Profissional livre',telefone='5500000000099')])
        self.set_role('super_admin')
        for path,model in (('/excluir-cliente/99',Cliente),('/excluir-servico/99',Servico),('/excluir-produto/99',Produto),('/remover-barbeiro/99',Barbeiro)):
            r = await self.phase_client.post(path,data={'csrf_token':await self.csrf(path)})
            self.assertEqual(r.status_code,303,r.text);self.assertNotIn('erro=',r.headers['location'])
            async with self.sessions() as db:self.assertIsNone(await db.get(model,99))

    async def test_cliente_com_pago_nao_e_excluido(self):
        from app.models import Agendamento,Cliente
        token = await self.csrf('/excluir-cliente/1')
        async with self.sessions.begin() as db:(await db.get(Agendamento,1)).pago = True
        r = await self.phase_client.post('/excluir-cliente/1',data={'csrf_token':token})
        self.assertIn('erro=',r.headers['location'])
        async with self.sessions() as db:self.assertIsNotNone(await db.get(Cliente,1))

    async def test_familia_sequencia_cliente_salva_snapshots_na_reserva(self):
        self.set_role('cliente');q = await self.cotar_grupo()
        self.assertEqual(q['liquido'],'80.00');self.assertEqual([i['liquido'] for i in q['itens']],['40.00','40.00'])
        antes = await self.totais();r = await self.reservar_grupo(q)
        self.assertEqual(r.status_code,201,r.text);depois = await self.totais()
        self.assertEqual([b-a for a,b in zip(antes,depois)],[2,1,2,2])
        for i in r.json()['itens']:self.assertEqual((await self.snapshots(i['agendamento_id']))[0].valor_liquido,Decimal('40'))
        self.notificar_grupo.assert_awaited_once()

    async def test_familia_individual_admin_form_salva_snapshots(self):
        ps = self.participantes(True);q = await self.cotar_grupo(ps,admin=True)
        r = await self.reservar_grupo(q,ps,admin=True,form=True)
        self.assertEqual(r.status_code,201,r.text)
        for i in r.json()['itens']:self.assertEqual((await self.snapshots(i['agendamento_id']))[0].valor_liquido,Decimal('40'))
        self.assertEqual({i['hora'] for i in r.json()['itens']},{'10:00'})

    async def test_familia_aceite_ausente_ou_termos_alterados_nao_grava(self):
        from app.models.promocao import Promocao
        self.set_role('cliente');antes = await self.totais()
        r = await self.reservar_grupo();self.assertEqual(r.status_code,409,r.text)
        self.assertEqual(await self.totais(),antes)
        q = await self.cotar_grupo()
        async with self.sessions.begin() as db:await db.execute(update(Promocao).values(ativa=False))
        r = await self.reservar_grupo(q);self.assertEqual(r.status_code,409,r.text)
        self.assertEqual(r.json()['cotacao']['liquido'],'160.00');self.assertEqual(await self.totais(),antes)
        r = await self.reservar_grupo(r.json()['cotacao']);self.assertEqual(r.status_code,201,r.text)
        self.notificar_grupo.assert_awaited_once()

    async def test_familia_selecao_modificada_e_token_de_outra_sessao_exigem_aceite(self):
        self.set_role('cliente');q = await self.cotar_grupo();antes = await self.totais()
        ps = self.participantes();ps[1]['servico_ids'] = [2]
        self.assertEqual((await self.reservar_grupo(q,ps)).status_code,409)
        self.set_role('cliente')
        self.assertEqual((await self.reservar_grupo(q)).status_code,409)
        self.assertEqual(await self.totais(),antes)

    async def test_falha_apos_segundo_snapshot_reverte_grupo_inteiro_duas_modalidades(self):
        from app.services.promocao_cotacao_service import Aceite
        self.set_role('cliente');original = Aceite.gravar
        for individual in (False,True):
            ps = self.participantes(individual);q = await self.cotar_grupo(ps);antes = await self.totais();chamadas=[]
            async def falhar(obj,db,agendamento):
                await original(obj,db,agendamento);chamadas.append(agendamento.id)
                if len(chamadas)==2:raise ValueError('Falha simulada após segundo snapshot')
            with patch.object(Aceite,'gravar',new=falhar):r = await self.reservar_grupo(q,ps)
            self.assertEqual(r.status_code,400,r.text);self.assertEqual(len(chamadas),2)
            self.assertEqual(await self.totais(),antes)
        self.notificar_grupo.assert_not_awaited()

    async def test_familia_garantia_apos_pausa_catalogo_cobrado_por_atendimento(self):
        from app.models import Servico,Produto
        from app.models.promocao import Promocao
        from app.models.pagamento_registrado import PagamentoRegistrado
        self.set_role('cliente');r = await self.reservar_grupo(await self.cotar_grupo())
        self.assertEqual(r.status_code,201,r.text);ids = [i['agendamento_id'] for i in r.json()['itens']]
        async with self.sessions.begin() as db:
            await db.execute(update(Promocao).values(ativa=False));await db.execute(update(Servico).where(Servico.id==1).values(preco=Decimal('200')))
        self.set_role('admin')
        for identifier in ids:
            q = await self.phase_client.get(f'/api/agendamentos/{identifier}/promocoes-caixa',params={'servicos_explicitos':'1','servico_ids':'1','produtos_qtd':'{"1":1}'})
            self.assertEqual(q.status_code,200,q.text);self.assertEqual(q.json()['liquido'],'55.00')
            pago = await self.phase_client.post(f'/confirmar-pagamento/{identifier}',data={'servico':'1','produto_id':'1','quantidade':'1','caixa_cotacao':q.json()['caixa_cotacao'],'caixa_aceite':'1'})
            self.assertEqual(pago.status_code,303,pago.text);self.assertNotIn('erro=',pago.headers['location'])
        async with self.sessions() as db:
            valores = (await db.scalars(select(PagamentoRegistrado.total_geral).where(PagamentoRegistrado.agendamento_id.in_(ids)))).all()
            self.assertEqual(valores,[Decimal('55'),Decimal('55')]);self.assertEqual((await db.get(Produto,1)).estoque,3)

    async def test_remarcacao_individual_da_familia_exige_novo_aceite_sem_alterar_irmao(self):
        from app.models.promocao import Promocao
        self.set_role('cliente');r = await self.reservar_grupo(await self.cotar_grupo())
        self.assertEqual(r.status_code,201,r.text)
        primeiro,irmao = [i['agendamento_id'] for i in r.json()['itens']]
        original = (await self.snapshots(primeiro))[0]
        async with self.sessions.begin() as db:await db.execute(update(Promocao).values(ativa=False))
        form = {'barbeiro':'1','data':'2030-01-04','hora':'10:00','servico':'1'}
        r = await self.phase_client.post(f'/cliente/editar/{primeiro}',data=form)
        self.assertEqual(r.status_code,409,r.text);q = r.json()['cotacao']
        self.assertEqual(q['liquido'],'80.00')
        self.assertEqual((await self.snapshots(primeiro))[0].id,original.id)
        self.assertEqual((await self.booking(primeiro)).data,date(2030,1,3))
        r = await self.phase_client.post(f'/cliente/editar/{primeiro}',data={**form,'promocoes_cotacao':q['cotacao_token'],'promocoes_aceite':'1'})
        self.assertEqual(r.status_code,303,r.text);self.assertNotIn('erro=',r.headers['location'])
        snapshots = await self.snapshots(primeiro)
        self.assertEqual([v.valor_liquido for v in snapshots],[Decimal('40'),Decimal('80')])
        self.assertEqual([v.vigente for v in snapshots],[False,True])
        self.assertEqual((await self.snapshots(irmao))[0].valor_liquido,Decimal('40'))
        self.assertEqual((await self.booking(irmao)).data,date(2030,1,3))

    async def test_excluir_cliente_lista_preserva_busca_e_volta_da_ultima_pagina(self):
        from urllib.parse import parse_qs, urlsplit
        from app.models import Cliente
        from exclusoes_test_support import CamposConfirmacao
        q = 'Filtro & (A)'
        async with self.sessions.begin() as db:
            db.add_all([Cliente(id=100+i,nome=q+' '+str(i),telefone='5500000000'+str(100+i),data_nascimento=date(1990,1,1)) for i in range(26)])
        r = await self.phase_client.get('/excluir-cliente/125',params={'origem':'lista','q':q,'pagina':'2'})
        self.assertEqual(r.status_code,200,r.text)
        campos = CamposConfirmacao();campos.feed(r.text)
        self.assertEqual(campos.campos['q'],q);self.assertEqual(campos.campos['pagina'],'2')
        r = await self.phase_client.post('/excluir-cliente/125',data=campos.campos)
        self.assertEqual(r.status_code,303,r.text)
        destino = urlsplit(r.headers['location']);params = parse_qs(destino.query)
        self.assertEqual(destino.path,'/lista-clientes');self.assertEqual(params['q'],[q]);self.assertEqual(params['pagina'],['1'])
        self.assertIn('msg',params)

    async def test_familia_ordem_dos_servicos_sem_efeito_no_preco_preserva_aceite(self):
        self.set_role('cliente');ps = self.participantes(True);ps[0]['servico_ids'] = [1,2]
        q = await self.cotar_grupo(ps);ps[0]['servico_ids'] = [2,1]
        r = await self.reservar_grupo(q,ps)
        self.assertEqual(r.status_code,201,r.text)
        self.assertEqual((await self.snapshots(r.json()['itens'][0]['agendamento_id']))[0].valor_liquido,Decimal('80'))

    async def test_falha_na_paginacao_apos_excluir_preserva_resultado_e_busca(self):
        from urllib.parse import parse_qs, urlsplit
        from app.models import Cliente
        from exclusoes_test_support import CamposConfirmacao
        async with self.sessions.begin() as db:
            db.add(Cliente(id=99,nome='Cliente livre',telefone='5500000000099',data_nascimento=date(1990,1,1)))
        r = await self.phase_client.get('/excluir-cliente/99',params={'origem':'lista','q':'Cliente','pagina':'2'})
        campos = CamposConfirmacao();campos.feed(r.text)
        with patch('app.routers.cadastros.admin_service.get_pagina_clientes_com_visitas',new=AsyncMock(side_effect=RuntimeError('Falha fictícia de navegação'))):
            r = await self.phase_client.post('/excluir-cliente/99',data=campos.campos)
        self.assertEqual(r.status_code,303,r.text)
        params = parse_qs(urlsplit(r.headers['location']).query)
        self.assertIn('msg',params);self.assertNotIn('erro',params)
        self.assertEqual(params['q'],['Cliente']);self.assertEqual(params['pagina'],['1'])
        async with self.sessions() as db:self.assertIsNone(await db.get(Cliente,99))

    async def test_familia_modulo_desligado_preserva_fluxo_sem_snapshot(self):
        self.phase_app.state.promocoes = None;self.set_role('cliente')
        antes = await self.totais();r = await self.reservar_grupo()
        self.assertEqual(r.status_code,201,r.text);depois = await self.totais()
        self.assertEqual([b-a for a,b in zip(antes,depois)],[2,1,2,0])


class Etapa2SQLiteTests(Etapa2Cases,Etapa2Fixtures,unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await base.PaymentRollbackTests.asyncSetUp(self)
        await self.preparar_etapa2()
