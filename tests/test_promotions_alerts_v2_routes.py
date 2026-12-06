"""Integração HTTP, persistência e fila V2 de recorrência (SQLite/PostgreSQL descartáveis)."""
import asyncio
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from html.parser import HTMLParser
import re
import unittest
from unittest.mock import patch
from sqlalchemy import select, func
import test_promotions_alerts_integration as initial
from app.services.resultado_whatsapp import ResultadoEnvioWhatsApp as R, EstadoEnvioWhatsApp as E

base = initial.base
setUpModule = base.setUpModule
QUARTA_09H_BRT = datetime(2030, 1, 2, 12, 0, tzinfo=timezone.utc)


class InputsComForm(HTMLParser):
    def __init__(self):
        super().__init__()
        self.fields = {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'input' and a.get('name') and a.get('type') == 'hidden':
            self.fields.setdefault(a['name'], []).append(a.get('value', ''))

    def data(self):
        return {k: v[0] if len(v) == 1 else v for k, v in self.fields.items()}


class V2RoutesFixtures(initial.AlertIntegrationFixtures):
    async def preparar_v2(self):
        from app.models import Cliente, Barbeiro, Servico
        from app.services.ofertas_whatsapp_campanhas import CentralAvisos
        from app.services.ofertas_whatsapp_worker import ExpedidorOfertas

        self.now = QUARTA_09H_BRT
        async with self.sessions.begin() as db:
            (await db.get(Servico, 1)).preco = Decimal('80.00')
            if not await db.get(Barbeiro, 2):
                db.add(Barbeiro(id=2, nome='Profissional B', telefone='5500000000000'))
            if not await db.get(Servico, 2):
                db.add(Servico(id=2, nome='Barba fictícia', preco=Decimal('40.00'), duracao_minutos=20))
            extras = {
                2: '5511900000002',
                3: '5511900000003',
                4: '123',
                5: '11900000001',  # duplicado do cliente 1
            }
            for cid, tel in extras.items():
                if not await db.get(Cliente, cid):
                    db.add(Cliente(id=cid, nome=f'Cliente fictício {cid}', telefone=tel, data_nascimento=date(2000, 1, cid)))
        self.adapter = CentralAvisos(**self.config, politica_versao=2)
        self.app.state.promocoes_avisos = self.adapter

        async def aguardar(segundos):
            self.now += timedelta(seconds=segundos)

        self.worker = ExpedidorOfertas(self.sessions, self.adapter, aguardar=aguardar)

        # Cliente 1 opt-in ativo; cliente 3 revogado; cliente 2 sem opt-in inicial.
        self.role('cliente', cliente=1)
        await self.aderir()
        self.role('cliente', cliente=3)
        await self.aderir()
        c3 = await self.contexto()
        r = await self.http.post('/cliente/preferencias/ofertas', data={'csrf_token': c3['csrf_token'], 'acao': 'revogar'})
        self.assertEqual(r.status_code, 303, r.text)
        self.role('admin')

    async def csrf_painel(self):
        r = await self.http.get('/admin/promocoes')
        self.assertEqual(r.status_code, 200, r.text)
        p = InputsComForm()
        p.feed(r.text)
        return p.data()['csrf_token']

    async def form_promocao(self, **changes):
        csrf = await self.csrf_painel()
        dados = {
            'csrf_token': csrf,
            'titulo': 'Oferta semanal teste',
            'descricao': 'Desconto nas segundas à tarde',
            'tipo_alvo': 'SERVICO',
            'tipo_desconto': 'PRECO_FIXO',
            'valor_beneficio': '50.00',
            'ativa': '1',
            'servico_ids': '1',
            'escopo_barbeiros': 'TODOS',
            'avisos_agenda.modalidade': 'semanal',
        }
        dados.update(changes)
        return dados

    def campos_confirmacao(self, response, dados_enviados=None):
        self.assertIn(response.status_code, (200, 409), response.text)
        p = InputsComForm()
        p.feed(response.text)
        hidden = p.data()
        self.assertIn('alerta_token', hidden, response.text)
        return hidden

    async def criar_e_confirmar(self, **changes):
        dados = await self.form_promocao(**changes)
        r_prev = await self.http.post('/admin/promocoes/salvar', data=dados)
        self.assertEqual(r_prev.status_code, 200, r_prev.text)
        confirm = self.campos_confirmacao(r_prev, dados)
        r_conf = await self.http.post('/admin/promocoes/salvar', data=confirm)
        self.assertEqual(r_conf.status_code, 303, r_conf.text)
        return r_prev, r_conf, confirm

    async def obter_plano(self):
        from app.models.ofertas_whatsapp import PlanoAvisoOferta
        async with self.sessions() as db:
            return await db.scalar(select(PlanoAvisoOferta).order_by(PlanoAvisoOferta.criado_em.desc()))

    async def obter_promocao_atual(self):
        from app.models.promocao import Promocao
        async with self.sessions() as db:
            return await db.scalar(select(Promocao).order_by(Promocao.id.desc()))

    async def post_alternar(self, ativa, *, extra=None):
        p = await self.obter_promocao_atual()
        csrf = await self.csrf_painel()
        dados = {
            'csrf_token': csrf,
            'chave': p.chave,
            'versao': str(p.versao),
            'ativa': '1' if ativa else '0',
        }
        if extra:
            dados.update(extra)
        return await self.http.post(f'/admin/promocoes/{p.id}/alternar', data=dados), dados


class V2RoutesCases:
    async def test_semanal_08h_primeira_ativacao_agenda_e_dispara_na_segunda_simulado(self):
        from app.routers.admin_promocoes import templates
        from app.models.ofertas_whatsapp import OcorrenciaAvisoOferta, IntencaoEnvioOferta, ConsumoSlotOferta

        original = templates.TemplateResponse
        dados = await self.form_promocao(
            titulo='Segunda da Barba',
            dias_semana='0',
            hora_inicio='14:00',
            hora_fim='16:00',
            **{'avisos_agenda.modalidade': 'semanal'},
        )
        with patch.object(templates, 'TemplateResponse', wraps=original) as render:
            r_prev = await self.http.post('/admin/promocoes/salvar', data=dados)
        self.assertEqual(r_prev.status_code, 200, r_prev.text)
        previa = render.call_args.args[1]['alerta_previa']
        self.assertEqual(previa['politica_versao'], 2)
        self.assertEqual(previa['avisos_agenda'], {
            'modalidade': 'semanal',
            'fuso': 'America/Sao_Paulo',
            'dia_semana': 0,
            'hora_local': '08:00',
            'pontual_em': None,
        })
        # Próxima segunda-feira às 08:00 America/Sao_Paulo = 2030-01-07T11:00:00+00:00
        self.assertEqual(previa['proximo_aviso_em'], '2030-01-07T11:00:00+00:00')
        self.assertEqual(previa['estado_agenda'], 'ativa')
        self.assertEqual(previa['estado_programacao'], 'agendado_para_depois')
        self.assertTrue(previa['vai_agendar'])
        self.assertFalse(previa['vai_enviar'])
        self.assertEqual(previa['total_clientes_cadastrados'], 5)
        self.assertEqual(previa['total_elegiveis'], 1)
        self.assertEqual(previa['total_programados'], 0)
        self.assertEqual(previa['exclusoes'], {
            'telefone_invalido': 1,
            'duplicidade': 1,
            'sem_autorizacao': 1,
            'descadastro': 1,
        })
        self.assertEqual(previa['validade_desconto'], {
            'data_inicio': None,
            'data_fim': None,
            'dias_semana': [0],
            'hora_inicio': '14:00:00',
            'hora_fim': '16:00:00',
            'fuso': 'America/Sao_Paulo',
        })
        self.assertIn('Ativar e agendar aviso', r_prev.text)
        self.assertNotIn('5511900000001', r_prev.text)
        self.oferta_mock.assert_not_awaited()

        # Confirmação
        confirm = self.campos_confirmacao(r_prev, dados)
        r_conf = await self.http.post('/admin/promocoes/salvar', data=confirm)
        self.assertEqual(r_conf.status_code, 303, r_conf.text)

        plano = await self.obter_plano()
        self.assertTrue(plano.ativa)
        self.assertEqual(plano.ativacao_seq, 1)
        self.assertEqual(plano.modalidade, 'semanal')
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(OcorrenciaAvisoOferta)), 0)
            self.assertEqual(await db.scalar(select(func.count()).select_from(IntencaoEnvioOferta)), 0)

        # Painel após redirect exibe "Aviso agendado para depois"
        r_painel = await self.http.get('/admin/promocoes?msg=sucesso')
        self.assertEqual(r_painel.status_code, 200, r_painel.text)
        self.assertIn('Aviso agendado para depois', r_painel.text)

        # Status JSON antes de segunda 08h
        r_status = await self.http.get(f'/admin/promocoes/avisos/{plano.id}/status')
        self.assertEqual(r_status.status_code, 200, r_status.text)
        st = r_status.json()
        self.assertEqual(st['politica_versao'], 2)
        self.assertEqual(st['estado'], 'sem_aviso')
        self.assertEqual(st['estado_programacao'], 'agendado_para_depois')
        self.assertEqual(st['estado_agenda'], 'ativa')
        self.assertEqual(st['proximo_aviso_em'], '2030-01-07T11:00:00+00:00')

        # Ciclo na quarta-feira não envia nada
        rep_quarta = await self.worker.executar_ciclo_simulado(limite=10)
        self.assertEqual(rep_quarta['tentativas'], 0)
        self.oferta_mock.assert_not_awaited()

        # Avança para segunda 07/01/2030 às 08:00 America/Sao_Paulo (11:00 UTC)
        self.now = datetime(2030, 1, 7, 11, 0, tzinfo=timezone.utc)
        rep_segunda = await self.worker.executar_ciclo_simulado(limite=10)
        self.assertEqual(rep_segunda['tentativas'], 1)
        self.assertEqual(self.oferta_mock.await_count, 1)
        self.assertEqual(self.oferta_mock.await_args.args[0], '5511900000001')

        # Conferir consumo único e payload cifrado
        async with self.sessions() as db:
            intencao = await db.scalar(select(IntencaoEnvioOferta))
            self.assertEqual(intencao.estado, 'aceito_api')
            self.assertNotIn('5511900000001', intencao.payload_cifrado)
            consumo = await db.scalar(select(ConsumoSlotOferta))
            self.assertEqual(consumo.estado, 'aceito_api')
            self.assertEqual(consumo.tentativas, 1)

        # Status após envio na segunda 08h01 já aponta próxima segunda (14/01 às 08h BRT)
        self.now = datetime(2030, 1, 7, 11, 1, tzinfo=timezone.utc)
        st2 = (await self.http.get(f'/admin/promocoes/avisos/{plano.id}/status')).json()
        self.assertEqual(st2['estado'], 'concluida')
        self.assertEqual(st2['quantidades']['aceitos_api'], 1)
        self.assertEqual(st2['proximo_aviso_em'], '2030-01-14T11:00:00+00:00')
        self.assertNotIn('5511900000001', str(st2))

        # Segundo ciclo às 08h02 não reenvia a mesma semana
        rep_dup = await self.worker.executar_ciclo_simulado(limite=10)
        self.assertEqual(rep_dup['tentativas'], 0)
        self.assertEqual(self.oferta_mock.await_count, 1)

    async def test_relampago_pontual_valido_agendamento_e_disparo_na_hora(self):
        # Quarta 02/01/2030 14:00 BRT (17:00 UTC); desconto termina hoje às 16:00 BRT.
        self.now = datetime(2030, 1, 2, 17, 0, tzinfo=timezone.utc)
        await self.criar_e_confirmar(
            titulo='Relâmpago da Tarde',
            data_inicio='2030-01-02',
            data_fim='2030-01-02',
            hora_inicio='14:00',
            hora_fim='16:00',
            **{
                'avisos_agenda.modalidade': 'pontual',
                'avisos_agenda.pontual_em': '2030-01-02T15:59',
            },
        )
        plano = await self.obter_plano()
        st = (await self.http.get(f'/admin/promocoes/avisos/{plano.id}/status')).json()
        self.assertEqual(st['avisos_agenda']['modalidade'], 'pontual')
        self.assertEqual(st['avisos_agenda']['pontual_em'], '2030-01-02T18:59:00+00:00')
        self.assertEqual(st['proximo_aviso_em'], '2030-01-02T18:59:00+00:00')
        self.assertEqual(st['estado_programacao'], 'agendado_para_depois')

        # Antes das 15:59 não envia
        self.now = datetime(2030, 1, 2, 18, 58, tzinfo=timezone.utc)
        self.assertEqual((await self.worker.executar_ciclo_simulado(limite=10))['tentativas'], 0)
        self.oferta_mock.assert_not_awaited()

        # Exatamente às 15:59 BRT (18:59 UTC) dispara antes do término às 16:00 BRT
        self.now = datetime(2030, 1, 2, 18, 59, tzinfo=timezone.utc)
        rep = await self.worker.executar_ciclo_simulado(limite=10)
        self.assertEqual(rep['tentativas'], 1)
        self.assertEqual(self.oferta_mock.await_count, 1)

        st_fim = (await self.http.get(f'/admin/promocoes/avisos/{plano.id}/status')).json()
        self.assertEqual(st_fim['estado'], 'concluida')
        self.assertEqual(st_fim['estado_agenda'], 'encerrada')
        self.assertIsNone(st_fim['proximo_aviso_em'])

    async def test_relampago_pontual_422_horario_aviso_inviavel_json_e_html_sem_gravar(self):
        from app.routers.admin_promocoes import templates
        from app.models.promocao import Promocao
        from app.models.ofertas_whatsapp import PlanoAvisoOferta, SlotAvisoOferta, IntencaoEnvioOferta

        # Agora = quarta 02/01/2030 14:00 BRT. Data final = quinta 03/01, mas dias_semana=[2] (só quarta), hora_fim=16:00.
        self.now = datetime(2030, 1, 2, 17, 0, tzinfo=timezone.utc)
        esperado_detail = {
            'codigo': 'horario_aviso_inviavel',
            'campo': 'avisos_agenda.pontual_em',
            'mensagem': 'O aviso deve ocorrer antes do término da validade do desconto.',
            'proximo_aviso_em': None,
        }
        original = templates.TemplateResponse
        for horario_inviavel in ('2030-01-02T16:00', '2030-01-02T17:00', '2030-01-03T10:00'):
            dados = await self.form_promocao(
                titulo='Relâmpago inviável',
                data_inicio='2030-01-02',
                data_fim='2030-01-03',
                dias_semana='2',
                hora_inicio='14:00',
                hora_fim='16:00',
                **{
                    'avisos_agenda.modalidade': 'pontual',
                    'avisos_agenda.pontual_em': horario_inviavel,
                },
            )
            # 1) Chamada JSON retorna 422 estruturado
            r_json = await self.http.post(
                '/admin/promocoes/salvar',
                data=dados,
                headers={'Accept': 'application/json'},
            )
            self.assertEqual(r_json.status_code, 422, r_json.text)
            self.assertEqual(r_json.json(), {'detail': esperado_detail})

            # 2) Chamada HTML retorna 422 preservando campos + erro_detalhe
            with patch.object(templates, 'TemplateResponse', wraps=original) as render:
                r_html = await self.http.post('/admin/promocoes/salvar', data=dados)
            self.assertEqual(r_html.status_code, 422, r_html.text)
            ctx = render.call_args.args[1]
            self.assertEqual(ctx['erro'], esperado_detail['mensagem'])
            self.assertEqual(ctx['erro_detalhe'], esperado_detail)
            self.assertEqual(ctx['valores']['titulo'], 'Relâmpago inviável')
            self.assertEqual(ctx['valores']['avisos_agenda.pontual_em'], horario_inviavel)
            self.assertIn(esperado_detail['mensagem'], r_html.text)

        # Nada gravado no banco e zero envios
        async with self.sessions() as db:
            for model in (Promocao, PlanoAvisoOferta, SlotAvisoOferta, IntencaoEnvioOferta):
                self.assertEqual(await db.scalar(select(func.count()).select_from(model)), 0)
        self.oferta_mock.assert_not_awaited()

    async def test_pontual_422_passado_fora_da_janela_formato_e_modalidade_desconhecida(self):
        from app.models.promocao import Promocao
        from app.models.ofertas_whatsapp import PlanoAvisoOferta

        casos = [
            ({'avisos_agenda.modalidade': 'pontual', 'avisos_agenda.pontual_em': '2030-01-02T08:30'}, 'horario_aviso_passado', 'avisos_agenda.pontual_em'),
            ({'avisos_agenda.modalidade': 'pontual', 'avisos_agenda.pontual_em': '2030-01-03T07:59'}, 'horario_aviso_fora_da_janela', 'avisos_agenda.pontual_em'),
            ({'avisos_agenda.modalidade': 'pontual', 'avisos_agenda.pontual_em': '2030-01-03T19:00'}, 'horario_aviso_fora_da_janela', 'avisos_agenda.pontual_em'),
            ({'avisos_agenda.modalidade': 'pontual', 'avisos_agenda.pontual_em': '2030-01-03T10:00:30-03:00'}, 'horario_aviso_invalido', 'avisos_agenda.pontual_em'),
            ({'avisos_agenda.modalidade': 'pontual', 'avisos_agenda.pontual_em': ''}, 'horario_aviso_obrigatorio', 'avisos_agenda.pontual_em'),
            ({'avisos_agenda.modalidade': 'diario'}, 'modalidade_aviso_invalida', 'avisos_agenda.modalidade'),
            ({'avisos_agenda.modalidade': 'semanal', 'avisos_agenda.pontual_em': '2030-01-03T10:00'}, 'pontual_em_nao_permitido', 'avisos_agenda.pontual_em'),
        ]
        for extra, codigo, campo in casos:
            dados = await self.form_promocao(**extra)
            r = await self.http.post('/admin/promocoes/salvar', data=dados, headers={'Accept': 'application/json'})
            self.assertEqual(r.status_code, 422, f'{extra} -> {r.status_code} {r.text}')
            detail = r.json()['detail']
            self.assertEqual(detail['codigo'], codigo)
            self.assertEqual(detail['campo'], campo)
            self.assertIsNone(detail['proximo_aviso_em'])

        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(Promocao)), 0)
            self.assertEqual(await db.scalar(select(func.count()).select_from(PlanoAvisoOferta)), 0)

    async def test_pausa_cancela_pendentes_suspende_futuras_e_preserva_config(self):
        from app.models.ofertas_whatsapp import IntencaoEnvioOferta, OcorrenciaAvisoOferta

        await self.criar_e_confirmar(titulo='Semanal para pausa', **{'avisos_agenda.modalidade': 'semanal'})
        plano = await self.obter_plano()

        # Segunda 08:00 BRT: materializa intenção pendente sem enviar ainda
        self.now = datetime(2030, 1, 7, 11, 0, tzinfo=timezone.utc)
        self.assertEqual(await self.worker.materializar(), 1)
        async with self.sessions() as db:
            self.assertEqual((await db.scalar(select(IntencaoEnvioOferta))).estado, 'pendente')

        # Pausa na mesma transação cancela pendente e suspende futuras
        r_pausa, _ = await self.post_alternar(False)
        self.assertEqual(r_pausa.status_code, 303, r_pausa.text)

        async with self.sessions() as db:
            intencao = await db.scalar(select(IntencaoEnvioOferta))
            self.assertEqual(intencao.estado, 'cancelado')
            self.assertEqual(intencao.ultimo_erro, 'promocao_pausada')
            plano_db = await db.get(type(plano), plano.id)
            self.assertFalse(plano_db.ativa)
            self.assertEqual(plano_db.modalidade, 'semanal')

        st = (await self.http.get(f'/admin/promocoes/avisos/{plano.id}/status')).json()
        self.assertEqual(st['estado_agenda'], 'pausada')
        self.assertEqual(st['estado_programacao'], 'pausada')
        self.assertIsNone(st['proximo_aviso_em'])
        self.assertEqual(st['avisos_agenda']['modalidade'], 'semanal')
        self.assertEqual(st['quantidades']['cancelados'], 1)

        # Ciclo na mesma segunda e na próxima segunda não envia nem cria ocorrência
        self.assertEqual((await self.worker.executar_ciclo_simulado(limite=10))['tentativas'], 0)
        self.now = datetime(2030, 1, 14, 11, 0, tzinfo=timezone.utc)
        self.assertEqual((await self.worker.executar_ciclo_simulado(limite=10))['tentativas'], 0)
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(OcorrenciaAvisoOferta)), 1)
        self.oferta_mock.assert_not_awaited()

    async def test_reativacao_recibo_idempotente_coincidencia_15min_e_consumo_unico(self):
        from app.routers.admin_promocoes import templates
        from app.models.ofertas_whatsapp import PlanoAvisoOferta, SlotAvisoOferta, OcorrenciaAvisoOferta, IntencaoEnvioOferta

        await self.criar_e_confirmar(titulo='Semanal reativação', **{'avisos_agenda.modalidade': 'semanal'})
        plano = await self.obter_plano()

        # Segunda 07/01 às 08:00 BRT: envia normalmente para cliente 1 (aceito_api).
        self.now = datetime(2030, 1, 7, 11, 0, tzinfo=timezone.utc)
        self.assertEqual((await self.worker.executar_ciclo_simulado(limite=10))['tentativas'], 1)
        self.assertEqual(self.oferta_mock.await_count, 1)

        # Cliente 2 adere após o primeiro envio da segunda 08h.
        self.role('cliente', cliente=2)
        await self.aderir()
        self.role('admin')

        # Pausa às 08:04 BRT e reativa às 08:05 BRT (coincidência < 15 min com segunda 08:00!).
        self.now = datetime(2030, 1, 7, 11, 4, tzinfo=timezone.utc)
        r_pausa, _ = await self.post_alternar(False)
        self.assertEqual(r_pausa.status_code, 303, r_pausa.text)

        self.now = datetime(2030, 1, 7, 11, 5, tzinfo=timezone.utc)
        original = templates.TemplateResponse
        with patch.object(templates, 'TemplateResponse', wraps=original) as render:
            r_prev, dados_alt = await self.post_alternar(True)
        self.assertEqual(r_prev.status_code, 200, r_prev.text)
        previa = render.call_args.args[1]['alerta_previa']
        self.assertTrue(previa['reativacao'])
        self.assertTrue(previa['compartilha_ocorrencia'])
        self.assertEqual(previa['destinos_ja_consumidos'], 1)
        self.assertEqual(previa['total_elegiveis'], 2)
        self.assertEqual(previa['total_programados'], 1)  # somente cliente 2!
        self.assertEqual(previa['proximo_aviso_em'], '2030-01-07T11:00:00+00:00')
        self.assertEqual(previa['ocorrencia']['origens'], ['reativacao', 'semanal'])

        # Confirmação concorrente (duplo clique) idempotente por recibo!
        confirm = self.campos_confirmacao(r_prev, dados_alt)
        prom = await self.obter_promocao_atual()
        resps = await asyncio.gather(*[
            self.http.post(f'/admin/promocoes/{prom.id}/alternar', data=confirm) for _ in range(2)
        ])
        self.assertTrue(all(r.status_code == 303 for r in resps), [r.text for r in resps])

        # Executa ciclo: envia APENAS para cliente 2 (cliente 1 NÃO recebe duplicado no mesmo slot!).
        self.now = datetime(2030, 1, 7, 11, 6, tzinfo=timezone.utc)
        rep = await self.worker.executar_ciclo_simulado(limite=10)
        self.assertEqual(rep['tentativas'], 1)
        self.assertEqual(self.oferta_mock.await_count, 2)
        self.assertEqual(self.oferta_mock.await_args.args[0], '5511900000002')

        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(SlotAvisoOferta)), 1)
            self.assertEqual(await db.scalar(select(func.count()).select_from(OcorrenciaAvisoOferta)), 2)
            plano_db = await db.get(PlanoAvisoOferta, plano.id)
            self.assertEqual(plano_db.ativacao_seq, 2)

        # Pausa novamente e tenta reexecutar o recibo antigo -> NÃO reativa!
        r_pausa2, _ = await self.post_alternar(False)
        self.assertEqual(r_pausa2.status_code, 303, r_pausa2.text)
        r_replay = await self.http.post(f'/admin/promocoes/{prom.id}/alternar', data=confirm)
        self.assertEqual(r_replay.status_code, 303, r_replay.text)
        prom_apos = await self.obter_promocao_atual()
        self.assertFalse(prom_apos.ativa)

        # Reativação na terça-feira 07:30 BRT (fora da janela) -> abertura às 08:00 BRT de terça!
        self.now = datetime(2030, 1, 8, 10, 30, tzinfo=timezone.utc)
        with patch.object(templates, 'TemplateResponse', wraps=original) as render:
            r_prev_ter, dados_ter = await self.post_alternar(True)
        self.assertEqual(r_prev_ter.status_code, 200, r_prev_ter.text)
        prev_ter = render.call_args.args[1]['alerta_previa']
        self.assertEqual(prev_ter['proximo_aviso_em'], '2030-01-08T11:00:00+00:00')
        self.assertEqual(prev_ter['ocorrencia']['origens'], ['reativacao'])
        self.assertEqual(prev_ter['total_programados'], 2)
        r_conf_ter = await self.http.post(
            f'/admin/promocoes/{prom_apos.id}/alternar',
            data=self.campos_confirmacao(r_prev_ter, dados_ter),
        )
        self.assertEqual(r_conf_ter.status_code, 303, r_conf_ter.text)
        st_ter = (await self.http.get(f'/admin/promocoes/avisos/{plano.id}/status')).json()
        self.assertEqual(st_ter['estado'], 'em_fila')
        self.assertEqual(st_ter['proximo_aviso_em'], '2030-01-08T11:00:00+00:00')
        self.assertIn('reativacao', st_ter['ocorrencia']['origens'])

        # Antes das 08h não envia; às 08h envia para os 2 clientes!
        self.assertEqual((await self.worker.executar_ciclo_simulado(limite=10))['tentativas'], 0)
        self.now = datetime(2030, 1, 8, 11, 0, tzinfo=timezone.utc)
        self.assertEqual((await self.worker.executar_ciclo_simulado(limite=10))['tentativas'], 2)
        self.assertEqual(self.oferta_mock.await_count, 4)

    async def test_incerto_nao_duplica_apos_pausa_e_reativacao_no_mesmo_slot(self):
        self.oferta_mock.return_value = R(E.INCERTO, 'transporte_incerto')
        await self.criar_e_confirmar(titulo='Incerto slot único', **{'avisos_agenda.modalidade': 'semanal'})
        self.now = datetime(2030, 1, 7, 11, 0, tzinfo=timezone.utc)
        self.assertEqual((await self.worker.executar_ciclo_simulado(limite=10))['tentativas'], 1)
        self.assertEqual(self.oferta_mock.await_count, 1)

        # Pausa e reativa às 08:05 BRT no mesmo slot -> cliente 1 bloqueado por resultado incerto!
        self.now = datetime(2030, 1, 7, 11, 4, tzinfo=timezone.utc)
        self.assertEqual((await self.post_alternar(False))[0].status_code, 303)
        self.now = datetime(2030, 1, 7, 11, 5, tzinfo=timezone.utc)
        r_prev, dados_alt = await self.post_alternar(True)
        self.assertEqual(r_prev.status_code, 200, r_prev.text)
        prom = await self.obter_promocao_atual()
        r_conf = await self.http.post(
            f'/admin/promocoes/{prom.id}/alternar',
            data=self.campos_confirmacao(r_prev, dados_alt),
        )
        self.assertEqual(r_conf.status_code, 303, r_conf.text)

        self.oferta_mock.return_value = R(E.ACEITO, status_http=201)
        self.assertEqual((await self.worker.executar_ciclo_simulado(limite=10))['tentativas'], 0)
        self.assertEqual(self.oferta_mock.await_count, 1)

    async def test_409_previa_desatualizada_expirada_e_token_v1_recusado(self):
        from app.models import Servico

        dados = await self.form_promocao(titulo='Teste 409 V2', **{'avisos_agenda.modalidade': 'primeira_ativacao'})
        r_prev = await self.http.post('/admin/promocoes/salvar', data=dados)
        self.assertEqual(r_prev.status_code, 200, r_prev.text)
        confirm = self.campos_confirmacao(r_prev, dados)

        # 1) Mudança de catálogo gera 409 e novo token
        async with self.sessions.begin() as db:
            (await db.get(Servico, 1)).preco = Decimal('95.00')
        r_409 = await self.http.post('/admin/promocoes/salvar', data=confirm)
        self.assertEqual(r_409.status_code, 409, r_409.text)
        confirm2 = self.campos_confirmacao(r_409, dados)
        self.assertNotEqual(confirm['alerta_token'], confirm2['alerta_token'])

        # 2) Expiração > 600s gera 409
        self.now += timedelta(seconds=601)
        r_exp = await self.http.post('/admin/promocoes/salvar', data=confirm2)
        self.assertEqual(r_exp.status_code, 409, r_exp.text)
        self.assertIn('expirou', r_exp.text)
        confirm3 = self.campos_confirmacao(r_exp, dados)

        # 3) Token forjado com salt V1 é recusado com 403
        token_v1 = self.adapter.signer.dumps({'ator': 'qualquer', 'op': 'x', 'nonce': 'n'})
        forjado = dict(confirm3, alerta_token=token_v1)
        r_403 = await self.http.post('/admin/promocoes/salvar', data=forjado)
        self.assertEqual(r_403.status_code, 403, r_403.text)

        # 4) Nova confirmação válida persiste
        r_ok = await self.http.post('/admin/promocoes/salvar', data=confirm3)
        self.assertEqual(r_ok.status_code, 303, r_ok.text)

    async def test_permissoes_csrf_desativado_e_legado_sem_conversao_semanal(self):
        from app.models.promocao import Promocao
        from app.routers.admin_promocoes import templates
        from app.services.promocao_service import RegraPromocao
        from app.services.promocao_admin_service import salvar_promocao

        # 1) Promoção legada sem PlanoAvisoOferta permanece em primeira_ativacao (nunca semanal!)
        async with self.sessions.begin() as db:
            regra_legada = RegraPromocao(
                id=1, titulo='Legada antiga', tipo_alvo='SERVICO', tipo_desconto='PRECO_FIXO',
                valor_beneficio=Decimal('60.00'), ativa=True, escopo_produtos=None,
                escopo_barbeiros='TODOS', servico_ids=(1,), produto_ids=(), barbeiro_ids=(),
                dias_semana=(), data_inicio=None, data_fim=None, hora_inicio=None, hora_fim=None,
            )
            legada = await salvar_promocao(db, regra_legada)
        original = templates.TemplateResponse
        with patch.object(templates, 'TemplateResponse', wraps=original) as render:
            r_list = await self.http.get(f'/admin/promocoes?editar={legada.id}')
        self.assertEqual(r_list.status_code, 200, r_list.text)
        ctx = render.call_args.args[1]
        self.assertEqual(ctx['politica_versao'], 2)
        self.assertEqual(ctx['promocoes_avisos_v2'][legada.id]['avisos_agenda']['modalidade'], 'primeira_ativacao')
        self.assertEqual(ctx['valores']['avisos_agenda.modalidade'], 'primeira_ativacao')

        # 2) Modalidade desativado não dispara nem na reativação
        await self.criar_e_confirmar(titulo='Sem avisos', **{'avisos_agenda.modalidade': 'desativado'})
        plano = await self.obter_plano()
        st = (await self.http.get(f'/admin/promocoes/avisos/{plano.id}/status')).json()
        self.assertEqual(st['estado_agenda'], 'desativada')
        self.assertEqual(st['estado_programacao'], 'desativada')
        self.assertIsNone(st['proximo_aviso_em'])

        # 3) Permissões: super_admin (200), recepcao (403), visitante (303 / 401), CSRF inválido (403)
        self.role('super_admin')
        self.assertEqual((await self.http.get(f'/admin/promocoes/avisos/{plano.id}/status')).status_code, 200)
        self.assertEqual((await self.http.post('/admin/promocoes/salvar', data={'csrf_token': 'invalido'})).status_code, 403)
        self.role('recepcao')
        self.assertEqual((await self.http.get('/admin/promocoes')).status_code, 403)
        self.assertEqual((await self.http.get(f'/admin/promocoes/avisos/{plano.id}/status')).status_code, 403)
        self.role(None)
        self.assertEqual((await self.http.get('/admin/promocoes')).status_code, 303)
        self.assertEqual((await self.http.get(f'/admin/promocoes/avisos/{plano.id}/status')).status_code, 401)
        self.oferta_mock.assert_not_awaited()

    async def test_regressao_a1_legada_ativa_edicao_e_pausa_preservam_ativacao_seq(self):
        from app.models.ofertas_whatsapp import PlanoAvisoOferta, OcorrenciaAvisoOferta
        from app.routers.admin_promocoes import templates
        from app.services.promocao_service import RegraPromocao
        from app.services.promocao_admin_service import salvar_promocao

        # 1) Promoção legada ativa sem PlanoAvisoOferta e sem CampanhaOferta editada para semanal
        async with self.sessions.begin() as db:
            regra1 = RegraPromocao(
                id=1, titulo='Legada ativa cron', tipo_alvo='SERVICO', tipo_desconto='PRECO_FIXO',
                valor_beneficio=Decimal('55.00'), ativa=True, escopo_produtos=None,
                escopo_barbeiros='TODOS', servico_ids=(1,), produto_ids=(), barbeiro_ids=(),
                dias_semana=(), data_inicio=None, data_fim=None, hora_inicio=None, hora_fim=None,
            )
            legada1 = await salvar_promocao(db, regra1)
        dados_ed = await self.form_promocao(
            id=str(legada1.id), chave=legada1.chave, versao=str(legada1.versao),
            titulo='Legada ativa semanal', valor_beneficio='55.00', ativa='1',
            **{'avisos_agenda.modalidade': 'semanal'},
        )
        r_prev = await self.http.post('/admin/promocoes/salvar', data=dados_ed)
        self.assertEqual(r_prev.status_code, 200, r_prev.text)
        r_conf = await self.http.post('/admin/promocoes/salvar', data=self.campos_confirmacao(r_prev))
        self.assertEqual(r_conf.status_code, 303, r_conf.text)
        async with self.sessions() as db:
            plano1 = await db.scalar(select(PlanoAvisoOferta).where(PlanoAvisoOferta.promocao_chave == legada1.chave))
            self.assertIsNotNone(plano1)
            self.assertEqual(plano1.ativacao_seq, 1)
            self.assertTrue(plano1.ativa)
        # Cron na segunda 08h cria ocorrência sem violar ck_ofertas_ocorrencia_seq
        self.now = datetime(2030, 1, 7, 11, 0, tzinfo=timezone.utc)
        self.assertEqual(await self.worker.programar_ocorrencias_devidas(), 1)
        async with self.sessions() as db:
            occ = await db.scalar(select(OcorrenciaAvisoOferta).where(OcorrenciaAvisoOferta.plano_id == plano1.id))
            self.assertIsNotNone(occ)
            self.assertEqual(occ.ativacao_seq, 1)

        # 2) Promoção legada ativa sem CampanhaOferta pausada mantém ativacao_seq=1 e reativa como reativação
        self.now = QUARTA_09H_BRT
        async with self.sessions.begin() as db:
            regra2 = RegraPromocao(
                id=1, titulo='Legada ativa pausa', tipo_alvo='SERVICO', tipo_desconto='PRECO_FIXO',
                valor_beneficio=Decimal('50.00'), ativa=True, escopo_produtos=None,
                escopo_barbeiros='TODOS', servico_ids=(1,), produto_ids=(), barbeiro_ids=(),
                dias_semana=(), data_inicio=None, data_fim=None, hora_inicio=None, hora_fim=None,
            )
            legada2 = await salvar_promocao(db, regra2)
        csrf = await self.csrf_painel()
        r_pausa = await self.http.post(f'/admin/promocoes/{legada2.id}/alternar', data={
            'csrf_token': csrf, 'chave': legada2.chave, 'versao': str(legada2.versao), 'ativa': '0',
        })
        self.assertEqual(r_pausa.status_code, 303, r_pausa.text)
        async with self.sessions() as db:
            plano2 = await db.scalar(select(PlanoAvisoOferta).where(PlanoAvisoOferta.promocao_chave == legada2.chave))
            self.assertFalse(plano2.ativa)
            self.assertEqual(plano2.ativacao_seq, 1)
        # Reativar deve classificar como reativação (não primeira ativação)
        original = templates.TemplateResponse
        csrf2 = await self.csrf_painel()
        with patch.object(templates, 'TemplateResponse', wraps=original) as render:
            r_reat = await self.http.post(f'/admin/promocoes/{legada2.id}/alternar', data={
                'csrf_token': csrf2, 'chave': legada2.chave, 'versao': str(legada2.versao + 1), 'ativa': '1',
            })
        self.assertEqual(r_reat.status_code, 200, r_reat.text)
        previa_reat = render.call_args.args[1]['alerta_previa']
        self.assertTrue(previa_reat['reativacao'])
        self.assertEqual(previa_reat['ocorrencia']['origens'], ['reativacao'])

    async def test_regressao_a2_editar_validade_pontual_sem_alterar_horario_retorna_422(self):
        # Agora = quarta 02/01/2030 14:00 BRT; desconto válido 14:00-17:00; aviso pontual 16:00.
        self.now = datetime(2030, 1, 2, 17, 0, tzinfo=timezone.utc)
        await self.criar_e_confirmar(
            titulo='Pontual editável',
            data_inicio='2030-01-02',
            data_fim='2030-01-02',
            hora_inicio='14:00',
            hora_fim='17:00',
            **{
                'avisos_agenda.modalidade': 'pontual',
                'avisos_agenda.pontual_em': '2030-01-02T16:00',
            },
        )
        prom = await self.obter_promocao_atual()
        # Encurtar hora_fim para 16:00 ou 15:30 mantendo pontual_em=16:00 deve retornar HTTP 422 horario_aviso_inviavel
        for novo_fim in ('16:00', '15:30'):
            dados_ed = await self.form_promocao(
                id=str(prom.id), chave=prom.chave, versao=str(prom.versao),
                titulo='Pontual editável', data_inicio='2030-01-02', data_fim='2030-01-02',
                hora_inicio='14:00', hora_fim=novo_fim, ativa='1',
                **{
                    'avisos_agenda.modalidade': 'pontual',
                    'avisos_agenda.pontual_em': '2030-01-02T16:00',
                },
            )
            r_json = await self.http.post('/admin/promocoes/salvar', data=dados_ed, headers={'Accept': 'application/json'})
            self.assertEqual(r_json.status_code, 422, r_json.text)
            self.assertEqual(r_json.json()['detail']['codigo'], 'horario_aviso_inviavel')
            self.assertEqual(r_json.json()['detail']['campo'], 'avisos_agenda.pontual_em')
            self.assertIsNone(r_json.json()['detail']['proximo_aviso_em'])

            r_html = await self.http.post('/admin/promocoes/salvar', data=dados_ed)
            self.assertEqual(r_html.status_code, 422, r_html.text)
            self.assertIn('O aviso deve ocorrer antes do término da validade do desconto.', r_html.text)

        # Nada gravado: hora_fim continua 17:00
        prom_apos = await self.obter_promocao_atual()
        self.assertEqual(prom_apos.hora_fim, time(17, 0))
        self.assertEqual(prom_apos.versao, prom.versao)

        # Pausar a mesma promoção pontual sem alterar pontual_em continua permitido (303)
        r_pausa, _ = await self.post_alternar(False)
        self.assertEqual(r_pausa.status_code, 303, r_pausa.text)

    async def test_regressao_a3_status_semanal_concluida_e_com_ocorrencias(self):
        await self.criar_e_confirmar(titulo='Semanal status A3', **{'avisos_agenda.modalidade': 'semanal'})
        plano = await self.obter_plano()

        # Semana 1 (07/01 08:00 BRT): aceito_api -> concluida + próximo aviso da próxima segunda
        self.now = datetime(2030, 1, 7, 11, 0, tzinfo=timezone.utc)
        self.assertEqual((await self.worker.executar_ciclo_simulado(limite=10))['tentativas'], 1)
        self.now = datetime(2030, 1, 7, 11, 1, tzinfo=timezone.utc)
        st1 = (await self.http.get(f'/admin/promocoes/avisos/{plano.id}/status')).json()
        self.assertEqual(st1['estado'], 'concluida')
        self.assertEqual(st1['estado_programacao'], 'concluida')
        self.assertEqual(st1['estado_agenda'], 'ativa')
        self.assertEqual(st1['proximo_aviso_em'], '2030-01-14T11:00:00+00:00')
        self.assertIn('1 avisos programados', st1['detalhe'])
        self.assertNotIn('0 avisos programados agora', st1['detalhe'])

        # Semana 2 (14/01 08:00 BRT): falha HTTP 500 -> concluida_com_ocorrencias + próximo aviso da semana 3
        self.oferta_mock.return_value = R(E.REJEITADO, 'resposta_http', 500)
        self.now = datetime(2030, 1, 14, 11, 0, tzinfo=timezone.utc)
        self.assertEqual((await self.worker.executar_ciclo_simulado(limite=10))['tentativas'], 1)
        self.now = datetime(2030, 1, 14, 11, 1, tzinfo=timezone.utc)
        st2 = (await self.http.get(f'/admin/promocoes/avisos/{plano.id}/status')).json()
        self.assertEqual(st2['estado'], 'concluida_com_ocorrencias')
        self.assertEqual(st2['estado_programacao'], 'concluida_com_ocorrencias')
        self.assertEqual(st2['estado_agenda'], 'ativa')
        self.assertEqual(st2['quantidades']['rejeitados'], 1)
        self.assertEqual(st2['proximo_aviso_em'], '2030-01-21T11:00:00+00:00')
        self.assertIn('1 avisos programados', st2['detalhe'])

    async def test_regressao_a4_reagendar_promocao_ativa_exige_previa_e_recibo(self):
        from app.models.ofertas_whatsapp import ReciboOperacaoAvisoOferta

        # Cria promoção ativa em modalidade desativado
        await self.criar_e_confirmar(titulo='Ativa sem aviso inicial', **{'avisos_agenda.modalidade': 'desativado'})
        prom = await self.obter_promocao_atual()
        plano = await self.obter_plano()
        self.assertEqual(plano.modalidade, 'desativado')
        self.assertEqual(plano.ativacao_seq, 1)

        # 1) Alterar ativa de desativado -> semanal exige prévia (200) e não grava antes da confirmação
        dados_sem = await self.form_promocao(
            id=str(prom.id), chave=prom.chave, versao=str(prom.versao),
            titulo='Ativa sem aviso inicial', ativa='1',
            **{'avisos_agenda.modalidade': 'semanal'},
        )
        r_prev = await self.http.post('/admin/promocoes/salvar', data=dados_sem)
        self.assertEqual(r_prev.status_code, 200, r_prev.text)
        self.assertIn('Ativar e agendar aviso', r_prev.text)
        self.assertEqual((await self.obter_plano()).modalidade, 'desativado')

        # Confirmação concorrente idempotente por recibo mantém ativacao_seq=1
        confirm_sem = self.campos_confirmacao(r_prev)
        self.assertEqual(confirm_sem.get('avisos_agenda.modalidade'), 'semanal')
        resps = await asyncio.gather(*[self.http.post('/admin/promocoes/salvar', data=confirm_sem) for _ in range(2)])
        self.assertTrue(all(r.status_code == 303 for r in resps))
        plano_sem = await self.obter_plano()
        self.assertEqual(plano_sem.modalidade, 'semanal')
        self.assertEqual(plano_sem.ativacao_seq, 1)
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(ReciboOperacaoAvisoOferta)), 2)

        # 2) Alterar ativa para pontual e depois trocar pontual_em também exigem prévia (200)
        prom = await self.obter_promocao_atual()
        dados_p1 = await self.form_promocao(
            id=str(prom.id), chave=prom.chave, versao=str(prom.versao),
            titulo='Ativa sem aviso inicial', ativa='1',
            **{'avisos_agenda.modalidade': 'pontual', 'avisos_agenda.pontual_em': '2030-01-03T10:00'},
        )
        r_prev_p1 = await self.http.post('/admin/promocoes/salvar', data=dados_p1)
        self.assertEqual(r_prev_p1.status_code, 200, r_prev_p1.text)
        confirm_p1 = self.campos_confirmacao(r_prev_p1)
        self.assertEqual(confirm_p1.get('avisos_agenda.pontual_em'), '2030-01-03T10:00')
        self.assertEqual((await self.http.post('/admin/promocoes/salvar', data=confirm_p1)).status_code, 303)

        prom = await self.obter_promocao_atual()
        dados_p2 = await self.form_promocao(
            id=str(prom.id), chave=prom.chave, versao=str(prom.versao),
            titulo='Ativa sem aviso inicial', ativa='1',
            **{'avisos_agenda.modalidade': 'pontual', 'avisos_agenda.pontual_em': '2030-01-03T11:00'},
        )
        r_prev_p2 = await self.http.post('/admin/promocoes/salvar', data=dados_p2)
        self.assertEqual(r_prev_p2.status_code, 200, r_prev_p2.text)
        self.assertEqual((await self.http.post('/admin/promocoes/salvar', data=self.campos_confirmacao(r_prev_p2))).status_code, 303)

        # 3) Mudar ativa para desativado continua salvando direto (303 sem prévia)
        prom = await self.obter_promocao_atual()
        dados_off = await self.form_promocao(
            id=str(prom.id), chave=prom.chave, versao=str(prom.versao),
            titulo='Ativa sem aviso inicial', ativa='1',
            **{'avisos_agenda.modalidade': 'desativado'},
        )
        r_off = await self.http.post('/admin/promocoes/salvar', data=dados_off)
        self.assertEqual(r_off.status_code, 303, r_off.text)
        self.assertEqual((await self.obter_plano()).modalidade, 'desativado')


class V2RoutesSQLiteTests(V2RoutesCases, V2RoutesFixtures, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from pathlib import Path
        import tempfile
        from sqlalchemy import event
        from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
        from app.database import Base
        import app.models.notificacao
        import app.models.auditoria

        self._tmp = tempfile.TemporaryDirectory(prefix='v2-routes-')
        self.addCleanup(self._tmp.cleanup)
        db_file = Path(self._tmp.name) / 'v2.db'
        self.engine = create_async_engine('sqlite+aiosqlite:///' + db_file.as_posix(), connect_args={'timeout': 10})

        def fk(conn, _):
            c = conn.cursor()
            c.execute('PRAGMA foreign_keys=ON')
            c.close()

        event.listen(self.engine.sync_engine, 'connect', fk)
        self.addAsyncCleanup(self.engine.dispose)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        await self.preparar_avisos()
        await self.preparar_v2()

    async def test_fixture_v2_opt_in_e_limpeza(self):
        import httpx
        from frontend_avisos_fixture import ambiente_avisos_frontend

        async with ambiente_avisos_frontend(politica_versao=2) as amb:
            db_path = amb.db_path
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=amb.app), base_url='http://testserver', follow_redirects=False) as http:
                fx = (await http.get('/__fixture', headers={'Accept': 'application/json'})).json()
                self.assertEqual(fx['politica_versao'], 2)
                self.assertFalse(fx['expedicao_real_habilitada'])
                csrf = fx['fixture_csrf']
                self.assertEqual((await http.post('/__fixture/perfil', data={'fixture_csrf': csrf, 'perfil': 'admin'})).status_code, 303)
                self.assertEqual((await http.post('/__fixture/controle', data={'fixture_csrf': csrf, 'acao': 'definir_agora', 'valor': '2030-01-07T08:00:00-03:00'})).status_code, 303)
                fx2 = (await http.get('/__fixture', headers={'Accept': 'application/json'})).json()
                self.assertEqual(fx2['agora'], '2030-01-07T11:00:00+00:00')
                self.assertEqual((await http.post('/__fixture/controle', data={'fixture_csrf': csrf, 'acao': 'programar', 'valor': '1'})).status_code, 303)
        self.assertFalse(db_path.exists())


if __name__ == '__main__':
    unittest.main()
