"""Testes do Alerta Diário simples de promoções (SQLite descartável; WhatsApp 100% simulado)."""
import asyncio
from datetime import date, datetime, time
from decimal import Decimal
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

import pytz
from sqlalchemy import delete, func, inspect, select, text

from promotion_test_support import PromotionFixtures
import test_auth_access as base

setUpModule = base.setUpModule
TZ_SP = pytz.timezone('America/Sao_Paulo')


def dt_sp(ano, mes, dia, hora=8, minuto=0):
    return TZ_SP.localize(datetime(ano, mes, dia, hora, minuto))


class AlertaDiarioFixtures(PromotionFixtures):
    async def preparar_alerta_diario(self, key, *, instalar_22_e_24=True):
        if self.engine.dialect.name == 'sqlite':
            async with self.engine.connect() as conn:
                await conn.execute(text('PRAGMA foreign_keys=ON'))
                await conn.commit()
        if instalar_22_e_24:
            from migrar_promocoes_8003 import aplicar as aplicar_22
            from migrar_alerta_diario_promocoes import aplicar as aplicar_24
            async with self.engine.begin() as conn:
                await aplicar_22(conn, autorizado=True)
                await aplicar_24(conn, autorizado=True)
        else:
            from migrar_promocoes import criar_estrutura_promocoes
            from migrar_alerta_diario_promocoes import criar_estrutura_alerta_diario
            async with self.engine.begin() as conn:
                await criar_estrutura_promocoes(conn, autorizado=True)
                await criar_estrutura_alerta_diario(conn, autorizado=True)

        await self.preparar_painel(key)
        self.relogio_atual = lambda: dt_sp(2030, 1, 7, 8, 0)  # Segunda-feira 07/01/2030 08:00
        self.prom_app.state.alerta_diario_promocoes = SimpleNamespace(
            relogio=lambda: self.relogio_atual()
        )
        await self._preparar_clientes_base()

    async def _preparar_clientes_base(self):
        from app.models import Cliente, Configuracao

        async with self.sessions() as db:
            cfg = await db.scalar(select(Configuracao).limit(1))
            if cfg is None:
                db.add(Configuracao(nome_fantasia='Barbearia Teste'))
            else:
                cfg.nome_fantasia = 'Barbearia Teste'
            # Mantém o cliente inicial (5500000000000 - inválido) e adiciona clientes válidos + duplicado + inválido.
            db.add_all([
                Cliente(nome='João Silva', telefone='(73) 99111-2233', data_nascimento=date(1995, 5, 10)),
                Cliente(nome='João Duplicado', telefone='5573991112233', data_nascimento=date(1996, 6, 11)),
                Cliente(nome='Maria Souza', telefone='73992223344', data_nascimento=date(1992, 3, 12)),
                Cliente(nome='Pedro RS', telefone='55993334455', data_nascimento=date(1990, 4, 15)),
                Cliente(nome='Inválido Curto', telefone='12345', data_nascimento=date(1990, 1, 1)),
                Cliente(nome='Inválido Repetido', telefone='73999999999', data_nascimento=date(1990, 1, 2)),
            ])
            await db.commit()

    async def criar_promo_direto(
        self,
        *,
        titulo,
        tipo_alvo='SERVICO',
        tipo_desconto='PRECO_FIXO',
        valor_beneficio=Decimal('25.00'),
        ativa=True,
        escopo_produtos=None,
        escopo_barbeiros='TODOS',
        servico_ids=(1,),
        produto_ids=(),
        barbeiro_ids=(),
        dias_semana=(),
        data_inicio=None,
        data_fim=None,
        hora_inicio=None,
        hora_fim=None,
        descricao=None,
        notificar_whatsapp=True,
        gravar_config=True,
    ):
        from app.services.promocao_service import RegraPromocao
        from app.services.promocao_admin_service import salvar_promocao
        from app.services.alerta_diario_promocoes_service import salvar_config_notificar_whatsapp

        regra = RegraPromocao(
            id=1,
            titulo=titulo,
            tipo_alvo=tipo_alvo,
            tipo_desconto=tipo_desconto,
            valor_beneficio=Decimal(valor_beneficio),
            ativa=ativa,
            escopo_produtos=escopo_produtos,
            escopo_barbeiros=escopo_barbeiros,
            servico_ids=servico_ids if tipo_alvo in ('SERVICO', 'COMBO') else (),
            produto_ids=produto_ids if escopo_produtos == 'SELECIONADOS' else (),
            barbeiro_ids=barbeiro_ids if escopo_barbeiros == 'SELECIONADOS' else (),
            dias_semana=dias_semana,
            data_inicio=data_inicio,
            data_fim=data_fim,
            hora_inicio=hora_inicio,
            hora_fim=hora_fim,
        )
        async with self.sessions() as db:
            obj = await salvar_promocao(db, regra, descricao=descricao)
            if gravar_config:
                await salvar_config_notificar_whatsapp(db, obj.id, notificar_whatsapp)
            await db.commit()
            return obj


class AlertaDiarioCases:
    async def test_01_promocao_so_segunda_envia_segunda_e_nao_terca(self):
        from app.services.alerta_diario_promocoes_service import executar_disparo_diario

        # 07/01/2030 = segunda (weekday=0); 08/01/2030 = terça (weekday=1)
        await self.criar_promo_direto(
            titulo='Segunda do Corte',
            dias_semana=(0,),
            valor_beneficio=Decimal('25.00'),
        )
        enviar_mock = AsyncMock(return_value=True)

        res_seg = await executar_disparo_diario(
            self.sessions,
            enviar_fn=enviar_mock,
            relogio=lambda: dt_sp(2030, 1, 7, 8, 0),
            espacamento_segundos=0,
        )
        self.assertTrue(res_seg['executado'])
        self.assertEqual(res_seg['qtd_promocoes'], 1)
        self.assertEqual(res_seg['total_destinatarios'], 3)
        self.assertEqual(res_seg['enviados'], 3)
        self.assertEqual(enviar_mock.await_count, 3)

        # Terça-feira às 08:00: não envia!
        enviar_mock.reset_mock()
        res_ter = await executar_disparo_diario(
            self.sessions,
            enviar_fn=enviar_mock,
            relogio=lambda: dt_sp(2030, 1, 8, 8, 0),
            espacamento_segundos=0,
        )
        self.assertFalse(res_ter['executado'])
        self.assertEqual(res_ter['motivo'], 'sem_promocoes_hoje')
        self.assertEqual(res_ter['enviados'], 0)
        enviar_mock.assert_not_awaited()

    async def test_02_promocoes_so_terca_e_so_quarta_disparam_nos_respectivos_dias(self):
        from app.services.alerta_diario_promocoes_service import executar_disparo_diario

        await self.criar_promo_direto(titulo='Terça Top', dias_semana=(1,))
        await self.criar_promo_direto(titulo='Quarta VIP', dias_semana=(2,))

        enviar_mock = AsyncMock(return_value=True)
        # Segunda (07/01/2030) -> nenhuma
        res_seg = await executar_disparo_diario(
            self.sessions, enviar_fn=enviar_mock, relogio=lambda: dt_sp(2030, 1, 7, 8, 0), espacamento_segundos=0
        )
        self.assertFalse(res_seg['executado'])
        self.assertEqual(res_seg['motivo'], 'sem_promocoes_hoje')

        # Terça (08/01/2030) -> só Terça Top
        res_ter = await executar_disparo_diario(
            self.sessions, enviar_fn=enviar_mock, relogio=lambda: dt_sp(2030, 1, 8, 8, 0), espacamento_segundos=0
        )
        self.assertTrue(res_ter['executado'])
        self.assertEqual(res_ter['enviados'], 3)
        texto_ter = enviar_mock.await_args_list[0].args[1]
        self.assertIn('Terça Top', texto_ter)
        self.assertNotIn('Quarta VIP', texto_ter)

        # Quarta (09/01/2030) -> só Quarta VIP
        enviar_mock.reset_mock()
        res_qua = await executar_disparo_diario(
            self.sessions, enviar_fn=enviar_mock, relogio=lambda: dt_sp(2030, 1, 9, 8, 0), espacamento_segundos=0
        )
        self.assertTrue(res_qua['executado'])
        self.assertEqual(res_qua['enviados'], 3)
        texto_qua = enviar_mock.await_args_list[0].args[1]
        self.assertIn('Quarta VIP', texto_qua)
        self.assertNotIn('Terça Top', texto_qua)

    async def test_03_promocao_semana_ou_mes_todo_envia_todo_dia_dentro_do_periodo(self):
        from app.services.alerta_diario_promocoes_service import executar_disparo_diario

        await self.criar_promo_direto(
            titulo='Mês de Janeiro',
            dias_semana=(),
            data_inicio=date(2030, 1, 7),
            data_fim=date(2030, 1, 9),
        )
        enviar_mock = AsyncMock(return_value=True)

        # Antes do período (06/01) -> não envia
        r_antes = await executar_disparo_diario(
            self.sessions, enviar_fn=enviar_mock, relogio=lambda: dt_sp(2030, 1, 6, 8, 0), espacamento_segundos=0
        )
        self.assertFalse(r_antes['executado'])

        # Durante segunda (07/01), terça (08/01), quarta (09/01) -> envia todo dia
        for dia in (7, 8, 9):
            enviar_mock.reset_mock()
            r = await executar_disparo_diario(
                self.sessions, enviar_fn=enviar_mock, relogio=lambda: dt_sp(2030, 1, dia, 8, 0), espacamento_segundos=0
            )
            self.assertTrue(r['executado'], f'Dia {dia} deveria enviar')
            self.assertEqual(r['enviados'], 3)

        # Após o período (10/01) -> não envia
        enviar_mock.reset_mock()
        r_depois = await executar_disparo_diario(
            self.sessions, enviar_fn=enviar_mock, relogio=lambda: dt_sp(2030, 1, 10, 8, 0), espacamento_segundos=0
        )
        self.assertFalse(r_depois['executado'])
        enviar_mock.assert_not_awaited()

    async def test_04_multiplas_promocoes_servico_combo_produto_agrupadas_em_1_mensagem(self):
        from app.services.alerta_diario_promocoes_service import executar_disparo_diario

        # Terça-feira 08/01/2030 (weekday=1)
        await self.criar_promo_direto(
            titulo='Terça do Corte',
            tipo_alvo='SERVICO',
            tipo_desconto='PRECO_FIXO',
            valor_beneficio=Decimal('25.00'),
            servico_ids=(1,),
            dias_semana=(1,),
            hora_inicio=time(8, 30),
            hora_fim=time(12, 0),
            descricao='Somente pela manhã!',
        )
        await self.criar_promo_direto(
            titulo='Combo Completo do Mês',
            tipo_alvo='COMBO',
            tipo_desconto='VALOR_DESCONTO',
            valor_beneficio=Decimal('10.00'),
            servico_ids=(1, 2),
            dias_semana=(),
            data_inicio=date(2030, 1, 1),
            data_fim=date(2030, 1, 31),
        )
        await self.criar_promo_direto(
            titulo='Semana dos Produtos',
            tipo_alvo='PRODUTO',
            escopo_produtos='TODOS',
            tipo_desconto='PERCENTUAL',
            valor_beneficio=Decimal('15.00'),
            dias_semana=(),
        )
        await self.criar_promo_direto(
            titulo='Produto Selecionado',
            tipo_alvo='PRODUTO',
            escopo_produtos='SELECIONADOS',
            produto_ids=(1,),
            tipo_desconto='PERCENTUAL',
            valor_beneficio=Decimal('20.00'),
            dias_semana=(1,),
            gravar_config=False,  # Sem linha em promocao_alerta_config -> assume True por padrão!
        )

        enviar_mock = AsyncMock(return_value=True)
        res = await executar_disparo_diario(
            self.sessions,
            enviar_fn=enviar_mock,
            relogio=lambda: dt_sp(2030, 1, 8, 8, 0),
            espacamento_segundos=0,
        )
        self.assertTrue(res['executado'])
        self.assertEqual(res['qtd_promocoes'], 4)
        self.assertEqual(res['total_destinatarios'], 3)
        self.assertEqual(res['enviados'], 3)
        # Apenas 1 chamada por destinatário único (3 total, não 12)!
        self.assertEqual(enviar_mock.await_count, 3)

        from app.models import Produto, Servico
        async with self.sessions() as db:
            nomes_servicos = sorted(
                (await db.scalars(select(Servico.nome).where(Servico.id.in_([1, 2])))).all()
            )
            nome_produto_1 = await db.scalar(select(Produto.nome).where(Produto.id == 1))

        texto = enviar_mock.await_args_list[0].args[1]
        self.assertIn('Bom dia!', texto)
        self.assertIn('Barbearia Teste', texto)
        self.assertIn('08/01/2030', texto)
        self.assertIn('Terça do Corte', texto)
        self.assertIn('R$ 25,00', texto)
        self.assertIn('das 08:30 às 12:00', texto)
        self.assertIn('Somente pela manhã!', texto)
        self.assertIn('Combo Completo do Mês', texto)
        self.assertIn(' + '.join(nomes_servicos), texto)
        self.assertIn('R$ 10,00 de desconto', texto)
        self.assertIn('Semana dos Produtos', texto)
        self.assertIn('Todos os produtos', texto)
        self.assertIn('15% OFF', texto)
        self.assertIn('Produto Selecionado', texto)
        self.assertIn(nome_produto_1, texto)
        self.assertIn('20% OFF', texto)

    async def test_05_promocao_pausada_ou_notificar_false_ou_removida_nao_dispara(self):
        from app.services.alerta_diario_promocoes_service import executar_disparo_diario
        from app.services.promocao_admin_service import definir_estado, remover_promocao

        await self.criar_promo_direto(titulo='Pausada', ativa=False)
        await self.criar_promo_direto(titulo='Sem WhatsApp', ativa=True, notificar_whatsapp=False)
        promo_ativa = await self.criar_promo_direto(titulo='Vai Pausar', ativa=True, notificar_whatsapp=True)

        # Pausa imediatamente antes das 08:00
        async with self.sessions() as db:
            await definir_estado(db, promo_ativa.id, chave=promo_ativa.chave, versao=promo_ativa.versao, ativa=False)
            await db.commit()

        enviar_mock = AsyncMock(return_value=True)
        res = await executar_disparo_diario(
            self.sessions, enviar_fn=enviar_mock, relogio=lambda: dt_sp(2030, 1, 7, 8, 0), espacamento_segundos=0
        )
        self.assertFalse(res['executado'])
        self.assertEqual(res['motivo'], 'sem_promocoes_hoje')
        enviar_mock.assert_not_awaited()

        # Reativa e depois remove -> para imediatamente e cascata apaga config
        promo2 = await self.criar_promo_direto(titulo='Vai Remover', ativa=True, notificar_whatsapp=True)
        async with self.sessions() as db:
            await remover_promocao(db, promo2.id, chave=promo2.chave, versao=promo2.versao)
            await db.commit()
        from app.models.alerta_diario_promocao import PromocaoAlertaConfig
        async with self.sessions() as db:
            self.assertIsNone(await db.get(PromocaoAlertaConfig, promo2.id))

        res2 = await executar_disparo_diario(
            self.sessions, enviar_fn=enviar_mock, relogio=lambda: dt_sp(2030, 1, 7, 8, 5), espacamento_segundos=0
        )
        self.assertFalse(res2['executado'])
        enviar_mock.assert_not_awaited()

    async def test_06_telefones_invalidos_ignorados_e_duplicados_deduplicados(self):
        from app.services.alerta_diario_promocoes_service import (
            executar_disparo_diario,
            listar_telefones_unicos_clientes,
            normalizar_telefone_br,
        )

        # Confere casos de borda do normalizador (incluindo DDD 55 do RS!)
        self.assertEqual(normalizar_telefone_br('(73) 99111-2233'), '5573991112233')
        self.assertEqual(normalizar_telefone_br('5573991112233'), '5573991112233')
        self.assertEqual(normalizar_telefone_br('55993334455'), '5555993334455')
        self.assertEqual(normalizar_telefone_br('5555993334455'), '5555993334455')
        self.assertIsNone(normalizar_telefone_br('12345'))
        self.assertIsNone(normalizar_telefone_br('5500000000000'))
        self.assertIsNone(normalizar_telefone_br('73999999999'))
        self.assertIsNone(normalizar_telefone_br(''))
        self.assertIsNone(normalizar_telefone_br(None))

        async with self.sessions() as db:
            unicos, invalidos, duplicados = await listar_telefones_unicos_clientes(db)
        self.assertEqual(unicos, ['5573991112233', '5573992223344', '5555993334455'])
        self.assertEqual(invalidos, 3)  # 5500000000000 + 12345 + 73999999999
        self.assertEqual(duplicados, 1)  # 5573991112233 duplicado

        await self.criar_promo_direto(titulo='Oferta Geral')
        enviar_mock = AsyncMock(return_value=True)
        res = await executar_disparo_diario(
            self.sessions, enviar_fn=enviar_mock, relogio=lambda: dt_sp(2030, 1, 7, 8, 0), espacamento_segundos=0
        )
        self.assertEqual(res['total_destinatarios'], 3)
        self.assertEqual(res['enviados'], 3)
        destinatarios = [c.args[0] for c in enviar_mock.await_args_list]
        self.assertEqual(destinatarios, ['5573991112233', '5573992223344', '5555993334455'])

    async def test_07_reexecucao_no_mesmo_dia_zero_reenvios_e_classificacao_estados(self):
        from app.models.alerta_diario_promocao import PromocaoAlertaDiario
        from app.services.alerta_diario_promocoes_service import executar_disparo_diario
        from app.services.resultado_whatsapp import EstadoEnvioWhatsApp, ResultadoEnvioWhatsApp

        await self.criar_promo_direto(titulo='Oferta Segunda')

        # 1º telefone aceito, 2º falha (rejeitado), 3º exceção -> incerto
        async def enviar_misto(telefone, _texto):
            if telefone == '5573991112233':
                return ResultadoEnvioWhatsApp(EstadoEnvioWhatsApp.ACEITO, status_http=201)
            if telefone == '5573992223344':
                return ResultadoEnvioWhatsApp(EstadoEnvioWhatsApp.REJEITADO, 'resposta_http', 400)
            raise RuntimeError('timeout-simulado')

        r1 = await executar_disparo_diario(
            self.sessions, enviar_fn=enviar_misto, relogio=lambda: dt_sp(2030, 1, 7, 8, 0), espacamento_segundos=0
        )
        self.assertEqual((r1['enviados'], r1['falhas'], r1['incertos'], r1['ja_enviados']), (1, 1, 1, 0))

        # Reexecução às 08:15 no mesmo dia -> ZERO reenvios!
        enviar_segundo = AsyncMock(return_value=True)
        r2 = await executar_disparo_diario(
            self.sessions, enviar_fn=enviar_segundo, relogio=lambda: dt_sp(2030, 1, 7, 8, 15), espacamento_segundos=0
        )
        self.assertTrue(r2['executado'])
        self.assertEqual((r2['enviados'], r2['falhas'], r2['incertos'], r2['ja_enviados']), (0, 0, 0, 3))
        enviar_segundo.assert_not_awaited()

        async with self.sessions() as db:
            estados = dict(
                (await db.execute(select(PromocaoAlertaDiario.telefone_canonico, PromocaoAlertaDiario.estado))).all()
            )
        self.assertEqual(
            estados,
            {
                '5573991112233': 'aceito_api',
                '5573992223344': 'falha',
                '5555993334455': 'incerto',
            },
        )

    async def test_08_fora_da_janela_0759_e_1200_nao_dispara(self):
        from app.services.alerta_diario_promocoes_service import executar_disparo_diario

        await self.criar_promo_direto(titulo='Oferta Todo Dia')
        enviar_mock = AsyncMock(return_value=True)

        for hora, minuto in ((7, 59), (12, 0), (14, 30), (23, 59)):
            res = await executar_disparo_diario(
                self.sessions,
                enviar_fn=enviar_mock,
                relogio=lambda h=hora, m=minuto: dt_sp(2030, 1, 7, h, m),
                espacamento_segundos=0,
            )
            self.assertFalse(res['executado'])
            self.assertEqual(res['motivo'], 'fora_da_janela')
            self.assertEqual(res['enviados'], 0)
        enviar_mock.assert_not_awaited()

        # 11:59 ainda está dentro de [08:00, 12:00)
        res_ok = await executar_disparo_diario(
            self.sessions,
            enviar_fn=enviar_mock,
            relogio=lambda: dt_sp(2030, 1, 7, 11, 59),
            espacamento_segundos=0,
        )
        self.assertTrue(res_ok['executado'])
        self.assertEqual(res_ok['enviados'], 3)

    async def test_09_concorrencia_garante_envio_unico_por_telefone(self):
        from app.models.alerta_diario_promocao import PromocaoAlertaDiario
        from app.services.alerta_diario_promocoes_service import executar_disparo_diario

        await self.criar_promo_direto(titulo='Concorrência Segunda')
        envios_registrados: list[str] = []

        async def enviar_lento(telefone, _texto):
            await asyncio.sleep(0.03)
            envios_registrados.append(telefone)
            return True

        r1, r2 = await asyncio.gather(
            executar_disparo_diario(
                self.sessions, enviar_fn=enviar_lento, relogio=lambda: dt_sp(2030, 1, 7, 8, 0), espacamento_segundos=0
            ),
            executar_disparo_diario(
                self.sessions, enviar_fn=enviar_lento, relogio=lambda: dt_sp(2030, 1, 7, 8, 0), espacamento_segundos=0
            ),
        )
        self.assertEqual(r1['enviados'] + r2['enviados'], 3)
        self.assertEqual(r1['ja_enviados'] + r2['ja_enviados'], 3)
        self.assertEqual(sorted(envios_registrados), ['5555993334455', '5573991112233', '5573992223344'])
        async with self.sessions() as db:
            total_linhas = await db.scalar(select(func.count()).select_from(PromocaoAlertaDiario))
        self.assertEqual(total_linhas, 3)

    async def test_10_painel_admin_promocoes_contexto_sem_pii_e_notificar_whatsapp(self):
        from app.models.alerta_diario_promocao import PromocaoAlertaConfig
        from app.routers import admin_promocoes
        from app.services.alerta_diario_promocoes_service import executar_disparo_diario

        capturados = []
        original_template = admin_promocoes.templates.TemplateResponse

        def capturar(name, context, status_code=200, **kwargs):
            capturados.append(context)
            return original_template(name, context, status_code=status_code, **kwargs)

        with patch.object(admin_promocoes.templates, 'TemplateResponse', side_effect=capturar):
            # 1) GET inicial (sem promoções): exibir_alerta_diario=True, padrão '1' na criação
            r_get = await self.prom_client.get('/admin/promocoes')
            self.assertEqual(r_get.status_code, 200, r_get.text)
            ctx = capturados[-1]
            self.assertTrue(ctx['exibir_alerta_diario'])
            self.assertEqual(ctx['valores']['notificar_whatsapp'], '1')
            resumo = ctx['alerta_hoje_resumo']
            self.assertEqual(resumo['data_hoje'], '07/01/2030')
            self.assertEqual(resumo['horario_disparo'], '08:00')
            self.assertEqual(resumo['qtd_promocoes_hoje'], 0)
            self.assertEqual(resumo['qtd_destinatarios_validos'], 3)
            self.assertEqual(resumo['qtd_enviados_hoje'], 0)
            self.assertIsNone(resumo['mensagem_preview'])

            # 2) Criar promoção SEM enviar notificar_whatsapp -> padrão True ('1')
            r_create = await self.criar(titulo='Oferta Padrão', dias_semana=['0'])
            self.assertEqual(r_create.status_code, 303, r_create.text)
            promo1 = await self.promocao()
            async with self.sessions() as db:
                cfg1 = await db.get(PromocaoAlertaConfig, promo1.id)
                self.assertIsNotNone(cfg1)
                self.assertTrue(cfg1.notificar_whatsapp)

            # 3) GET com promoção válida hoje -> preview preenchido e ZERO PII!
            r_list = await self.prom_client.get('/admin/promocoes')
            self.assertEqual(r_list.status_code, 200)
            ctx2 = capturados[-1]
            self.assertEqual(ctx2['notificar_whatsapp_mapa'][promo1.id], True)
            resumo2 = ctx2['alerta_hoje_resumo']
            self.assertEqual(resumo2['qtd_promocoes_hoje'], 1)
            self.assertIn('Oferta Padrão', resumo2['mensagem_preview'])
            # Garante zero PII (nem nome nem telefone de cliente no resumo!)
            resumo_str = str(resumo2)
            for pii in ('João', 'Maria', 'Pedro', '99111', '99222', '99333', '5573'):
                self.assertNotIn(pii, resumo_str)

            # 4) Editar desmarcando notificar_whatsapp='0'
            r_edit_get = await self.prom_client.get('/admin/promocoes', params={'editar': promo1.id})
            self.assertEqual(r_edit_get.status_code, 200)
            self.assertEqual(capturados[-1]['valores']['notificar_whatsapp'], '1')

            r_edit_post = await self.criar(
                id=str(promo1.id),
                chave=promo1.chave,
                versao=str(promo1.versao),
                titulo='Oferta Editada',
                dias_semana=['0'],
                notificar_whatsapp='0',
            )
            self.assertEqual(r_edit_post.status_code, 303, r_edit_post.text)
            r_edit_get2 = await self.prom_client.get('/admin/promocoes', params={'editar': promo1.id})
            self.assertEqual(r_edit_get2.status_code, 200)
            self.assertEqual(capturados[-1]['valores']['notificar_whatsapp'], '0')
            self.assertEqual(capturados[-1]['notificar_whatsapp_mapa'][promo1.id], False)
            self.assertEqual(capturados[-1]['alerta_hoje_resumo']['qtd_promocoes_hoje'], 0)
            self.assertIsNone(capturados[-1]['alerta_hoje_resumo']['mensagem_preview'])

            # 5) Valor inválido -> 400 sem gravar
            promo1_atual = await self.promocao()
            r_bad = await self.criar(
                id=str(promo1_atual.id),
                chave=promo1_atual.chave,
                versao=str(promo1_atual.versao),
                titulo='Inválida',
                notificar_whatsapp='invalido',
            )
            self.assertEqual(r_bad.status_code, 400)

            # 6) Reabilitar notificar_whatsapp='1', disparar, e verificar qtd_enviados_hoje=3 no resumo
            r_re = await self.criar(
                id=str(promo1_atual.id),
                chave=promo1_atual.chave,
                versao=str(promo1_atual.versao),
                titulo='Oferta Reativada',
                dias_semana=['0'],
                notificar_whatsapp='1',
            )
            self.assertEqual(r_re.status_code, 303)
            await executar_disparo_diario(
                self.sessions,
                enviar_fn=AsyncMock(return_value=True),
                relogio=lambda: dt_sp(2030, 1, 7, 8, 0),
                espacamento_segundos=0,
            )
            await self.prom_client.get('/admin/promocoes')
            self.assertEqual(capturados[-1]['alerta_hoje_resumo']['qtd_enviados_hoje'], 3)

            # 7) Alternar (pausar) funciona direto sem burocracia de prévia, mesmo se promocoes_avisos existir
            self.prom_app.state.promocoes_avisos = SimpleNamespace(
                antes_operacao=AsyncMock(side_effect=AssertionError('Não deve chamar prévia V2'))
            )
            promo_final = await self.promocao()
            token = await self.token()
            r_pause = await self.prom_client.post(
                f'/admin/promocoes/{promo_final.id}/alternar',
                data={'csrf_token': token, 'chave': promo_final.chave, 'versao': str(promo_final.versao), 'ativa': '0'},
            )
            self.assertEqual(r_pause.status_code, 303, r_pause.text)
            self.assertFalse((await self.promocao()).ativa)

            # 8) Modo desligado preservado (exibir_alerta_diario=False, resumo=None)
            self.prom_app.state.alerta_diario_promocoes = None
            self.prom_app.state.promocoes_avisos = None
            r_off = await self.prom_client.get('/admin/promocoes')
            self.assertEqual(r_off.status_code, 200)
            self.assertFalse(capturados[-1]['exibir_alerta_diario'])
            self.assertEqual(capturados[-1]['notificar_whatsapp_mapa'], {})
            self.assertIsNone(capturados[-1]['alerta_hoje_resumo'])

    async def test_11_migracao_22_para_24_validacao_reversao_e_isolamento_base(self):
        from migrar_alerta_diario_promocoes import (
            aplicar,
            estado_estrutura_alerta_diario,
            reverter,
            validar_instalacao_alerta_diario,
        )
        from app.database import Base
        from app.main import app as main_app

        # Isolamento de Base e app/main.py
        self.assertNotIn('promocao_alerta_config', Base.metadata.tables)
        self.assertNotIn('promocao_alertas_diarios', Base.metadata.tables)
        self.assertIsNone(getattr(main_app.state, 'alerta_diario_promocoes', None))

        # Já está instalado em 24 tabelas
        async with self.engine.connect() as conn:
            await validar_instalacao_alerta_diario(conn)
            total_24 = len(await conn.run_sync(lambda sync: inspect(sync).get_table_names()))
            self.assertEqual(total_24, 24)
            # Reaplicar falha
            with self.assertRaises(RuntimeError):
                await aplicar(conn, autorizado=True)
            # Sem autorização falha
            with self.assertRaises(PermissionError):
                await aplicar(conn, autorizado=False)
            with self.assertRaises(PermissionError):
                await reverter(conn, autorizado=False)

        # Reverter com tabelas vazias volta para 22 tabelas e reaplicar volta para 24
        async with self.engine.begin() as conn:
            await reverter(conn, autorizado=True)
            self.assertEqual(await estado_estrutura_alerta_diario(conn), 'ausente')
            total_22 = len(await conn.run_sync(lambda sync: inspect(sync).get_table_names()))
            self.assertEqual(total_22, 22)
            await aplicar(conn, autorizado=True)
            await validar_instalacao_alerta_diario(conn)
            total_24_pos = len(await conn.run_sync(lambda sync: inspect(sync).get_table_names()))
            self.assertEqual(total_24_pos, 24)

    async def test_12_cliente_publico_sem_exibir_preferencias_ofertas(self):
        import inspect as pyinspect
        from app.routers import cliente_publico

        fonte = pyinspect.getsource(cliente_publico)
        self.assertNotIn('exibir_preferencias_ofertas', fonte)

    @staticmethod
    def _checkboxes_form(html, form_id='promocoes-form'):
        from html.parser import HTMLParser

        class Checkboxes(HTMLParser):
            def __init__(self):
                super().__init__()
                self.ativo = False
                self.itens = {}

            def handle_starttag(self, tag, attrs):
                d = dict(attrs)
                if tag == 'form':
                    self.ativo = d.get('id') == form_id
                elif self.ativo and tag == 'input' and d.get('type') == 'checkbox':
                    nome = d.get('name')
                    if nome in ('ativa', 'notificar_whatsapp'):
                        self.itens[nome] = 'checked' in d

            def handle_endtag(self, tag):
                if tag == 'form':
                    self.ativo = False

        parser = Checkboxes()
        parser.feed(html)
        return parser.itens

    async def test_13_html_nova_promocao_checkboxes_ativa_e_notificar_marcados(self):
        from app.routers import admin_promocoes

        capturados = []
        original_template = admin_promocoes.templates.TemplateResponse

        def capturar(name, context, status_code=200, **kwargs):
            capturados.append(context)
            return original_template(name, context, status_code=status_code, **kwargs)

        with patch.object(admin_promocoes.templates, 'TemplateResponse', side_effect=capturar):
            # Modo alerta diário ativo: ambos checkboxes marcados na tela de nova promoção
            r_on = await self.prom_client.get('/admin/promocoes')
            self.assertEqual(r_on.status_code, 200, r_on.text)
            self.assertEqual(capturados[-1]['valores'], {'ativa': True, 'notificar_whatsapp': '1'})
            checks_on = self._checkboxes_form(r_on.text)
            self.assertEqual(checks_on, {'ativa': True, 'notificar_whatsapp': True})

            # Modo alerta diário desligado: valores == {} preservado, ativa marcado, notificar ausente
            self.prom_app.state.alerta_diario_promocoes = None
            r_off = await self.prom_client.get('/admin/promocoes')
            self.assertEqual(r_off.status_code, 200, r_off.text)
            self.assertEqual(capturados[-1]['valores'], {})
            checks_off = self._checkboxes_form(r_off.text)
            self.assertEqual(checks_off, {'ativa': True})

    async def test_14_submissao_estilo_navegador_hidden_mais_checkbox_e_erro_400(self):
        from urllib.parse import urlencode
        from app.models.alerta_diario_promocao import PromocaoAlertaConfig
        from app.models.promocao import Promocao

        async def post_tuplas(pares):
            return await self.prom_client.post(
                '/admin/promocoes/salvar',
                content=urlencode(pares),
                headers={'Content-Type': 'application/x-www-form-urlencoded'},
            )

        token = await self.token()
        base_tuplas = [
            ('csrf_token', token),
            ('titulo', 'Navegador Marcado'),
            ('tipo_alvo', 'SERVICO'),
            ('tipo_desconto', 'PRECO_FIXO'),
            ('valor_beneficio', '25.00'),
            ('servico_ids', '1'),
            ('escopo_barbeiros', 'TODOS'),
            ('ativa', '0'),
            ('ativa', '1'),
        ]

        # 1) Checkbox marcado: hidden '0' + checkbox '1' -> True
        r1 = await post_tuplas(base_tuplas + [('notificar_whatsapp', '0'), ('notificar_whatsapp', '1')])
        self.assertEqual(r1.status_code, 303, r1.text)
        async with self.sessions() as db:
            p1 = await db.scalar(select(Promocao).where(Promocao.titulo == 'Navegador Marcado'))
            cfg1 = await db.get(PromocaoAlertaConfig, p1.id)
            self.assertIsNotNone(cfg1)
            self.assertTrue(cfg1.notificar_whatsapp)

        # 2) Checkbox desmarcado: apenas hidden '0' -> False
        tuplas_desmarcado = [
            (k, 'Navegador Desmarcado' if k == 'titulo' else v) for k, v in base_tuplas
        ] + [('notificar_whatsapp', '0')]
        r2 = await post_tuplas(tuplas_desmarcado)
        self.assertEqual(r2.status_code, 303, r2.text)
        async with self.sessions() as db:
            p2 = await db.scalar(select(Promocao).where(Promocao.titulo == 'Navegador Desmarcado'))
            cfg2 = await db.get(PromocaoAlertaConfig, p2.id)
            self.assertIsNotNone(cfg2)
            self.assertFalse(cfg2.notificar_whatsapp)

        # 3) Erro 400 preservando checkbox desmarcado ('0')
        tuplas_erro_0 = [
            (k, 'NaN' if k == 'valor_beneficio' else v) for k, v in base_tuplas
        ] + [('notificar_whatsapp', '0')]
        r3 = await post_tuplas(tuplas_erro_0)
        self.assertEqual(r3.status_code, 400)
        self.assertFalse(self._checkboxes_form(r3.text)['notificar_whatsapp'])

        # 4) Erro 400 preservando checkbox marcado ('0' + '1')
        tuplas_erro_1 = [
            (k, 'NaN' if k == 'valor_beneficio' else v) for k, v in base_tuplas
        ] + [('notificar_whatsapp', '0'), ('notificar_whatsapp', '1')]
        r4 = await post_tuplas(tuplas_erro_1)
        self.assertEqual(r4.status_code, 400)
        self.assertTrue(self._checkboxes_form(r4.text)['notificar_whatsapp'])

        # 5) Lista com elemento inválido além de '1' -> rejeita 400
        r5 = await post_tuplas(base_tuplas + [('notificar_whatsapp', 'invalido'), ('notificar_whatsapp', '1')])
        self.assertEqual(r5.status_code, 400)

    async def test_15_corte_limpo_janela_e_sleep_antes_da_reserva(self):
        from app.models.alerta_diario_promocao import PromocaoAlertaDiario
        from app.services import alerta_diario_promocoes_service as svc

        await self.criar_promo_direto(titulo='Oferta Lote Longo')

        # Parte A: janela fecha durante o lote (08:00 na abertura e 1º destinatário; 12:00 antes do 2º)
        instantes = iter([
            dt_sp(2030, 1, 7, 11, 59),  # abertura da função
            dt_sp(2030, 1, 7, 11, 59),  # antes de reservar 1º telefone
            dt_sp(2030, 1, 7, 12, 0),   # antes de reservar 2º telefone -> encerra
        ])
        enviar_mock = AsyncMock(return_value=True)
        res = await svc.executar_disparo_diario(
            self.sessions,
            enviar_fn=enviar_mock,
            relogio=lambda: next(instantes),
            espacamento_segundos=0,
        )
        self.assertTrue(res['executado'])
        self.assertEqual(res['motivo'], 'janela_encerrada')
        self.assertEqual(res['enviados'], 1)
        self.assertEqual(enviar_mock.await_count, 1)
        async with self.sessions() as db:
            linhas = (await db.scalars(select(PromocaoAlertaDiario))).all()
        self.assertEqual(len(linhas), 1)
        self.assertEqual(linhas[0].estado, 'aceito_api')

        # Parte B: cancelamento durante o sleep não deixa o próximo telefone preso em 'enviando'
        # Usa outro dia (08/01/2030) para testar lote limpo com sleep > 0
        async def cancelar_no_sleep(_segundos):
            raise asyncio.CancelledError('cancelamento-simulado-no-sleep')

        enviar_mock2 = AsyncMock(return_value=True)
        with patch.object(svc.asyncio, 'sleep', side_effect=cancelar_no_sleep) as sleep_mock:
            with self.assertRaises(asyncio.CancelledError):
                await svc.executar_disparo_diario(
                    self.sessions,
                    enviar_fn=enviar_mock2,
                    relogio=lambda: dt_sp(2030, 1, 8, 8, 0),
                    espacamento_segundos=2.0,
                )
        sleep_mock.assert_awaited_once_with(2.0)
        self.assertEqual(enviar_mock2.await_count, 1)
        async with self.sessions() as db:
            linhas_dia8 = (
                await db.scalars(
                    select(PromocaoAlertaDiario).where(PromocaoAlertaDiario.data_envio == date(2030, 1, 8))
                )
            ).all()
        self.assertEqual(len(linhas_dia8), 1)
        self.assertEqual(linhas_dia8[0].estado, 'aceito_api')
        self.assertFalse(any(l.estado == 'enviando' for l in linhas_dia8))


class AlertaDiarioSQLiteTests(AlertaDiarioCases, AlertaDiarioFixtures, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await base.PaymentRollbackTests.asyncSetUp(self)
        await self.preparar_alerta_diario(base.TEST_KEY, instalar_22_e_24=True)


if __name__ == '__main__':
    unittest.main()
