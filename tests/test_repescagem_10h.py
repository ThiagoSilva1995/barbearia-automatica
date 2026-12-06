"""Testes da Repescagem Automática às 10:00 (SQLite descartável; WhatsApp 100% simulado)."""
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
import unittest
from unittest.mock import AsyncMock, patch

import pytz
from sqlalchemy import func, inspect, select, text, update

from test_alerta_diario_promocoes import AlertaDiarioFixtures, dt_sp
import test_auth_access as base

setUpModule = base.setUpModule
TZ_SP = pytz.timezone("America/Sao_Paulo")


class Repescagem10hFixtures(AlertaDiarioFixtures):
    async def preparar_repescagem_10h(self, key: str):
        await self.preparar_alerta_diario(key, instalar_22_e_24=True)
        from migrar_familia_agendamentos import aplicar as aplicar_27
        from migrar_repescagem_10h import aplicar as aplicar_29

        async with self.engine.begin() as conn:
            await aplicar_27(conn, autorizado=True)
            await aplicar_29(conn, autorizado=True)

        self.prom_app.state.alerta_diario_repescagem_10h = True


class Repescagem10hCases:
    async def test_01_migracao_aditiva_27_para_29_e_reverter_preserva_dados(self):
        from app.models.alerta_repescagem_promocao import PromocaoAlertaEnviadaDia
        from migrar_familia_agendamentos import validar_instalacao_familia
        from migrar_repescagem_10h import (
            aplicar,
            estado_estrutura_repescagem,
            reverter,
            validar_instalacao_repescagem,
        )

        async with self.engine.connect() as conn:
            await validar_instalacao_repescagem(conn)
            tabelas_29 = await conn.run_sync(lambda c: set(inspect(c).get_table_names()))
            self.assertTrue(
                {"promocao_alertas_enviadas_dia", "promocao_alertas_repescagem"} <= tabelas_29
            )
            self.assertEqual(len(tabelas_29), 29)

        # Sem autorização recusa
        with self.assertRaises(PermissionError):
            async with self.engine.begin() as conn:
                await reverter(conn, autorizado=False)

        # Com registro em promocao_alertas_enviadas_dia recusa sem ignorar_registros=True
        promo = await self.criar_promo_direto(titulo="Promo Persistente")
        async with self.sessions() as db:
            db.add(
                PromocaoAlertaEnviadaDia(
                    data_envio=date(2030, 1, 7),
                    promocao_id=promo.id,
                    rodada=1,
                    criado_em=datetime.now(timezone.utc),
                )
            )
            await db.commit()

        with self.assertRaises(RuntimeError):
            async with self.engine.begin() as conn:
                await reverter(conn, autorizado=True, ignorar_registros=False)

        # Reverter com ignorar_registros=True restaura 27 tabelas preservando promoções existentes
        async with self.engine.begin() as conn:
            await reverter(conn, autorizado=True, ignorar_registros=True)
            await validar_instalacao_familia(conn)
            self.assertEqual(await estado_estrutura_repescagem(conn), "ausente")
            tabelas_27 = await conn.run_sync(lambda c: set(inspect(c).get_table_names()))
            self.assertEqual(len(tabelas_27), 27)

        # Reaplicar restaura 29 tabelas
        async with self.engine.begin() as conn:
            await aplicar(conn, autorizado=True)
            await validar_instalacao_repescagem(conn)

    async def test_02_dia_normal_sem_novidades_apos_08h_zero_envio_as_10h(self):
        from app.services.alerta_diario_promocoes_service import executar_disparo_diario

        await self.criar_promo_direto(titulo="Promo Fixa 08h")
        envios_img = []

        async def enviar_img(tel, png, legenda):
            envios_img.append((tel, png, legenda))
            return True

        # 08:00: Rodada 1 envia para os 3 telefones válidos
        res_08 = await executar_disparo_diario(
            self.sessions,
            enviar_fn=AsyncMock(return_value=True),
            enviar_imagem_fn=enviar_img,
            relogio=lambda: dt_sp(2030, 1, 7, 8, 0),
            espacamento_segundos=0,
            habilitar_repescagem_10h=True,
        )
        self.assertEqual(res_08["enviados"], 3)
        self.assertNotIn("repescagem_10h", res_08)
        self.assertEqual(len(envios_img), 3)

        # 10:00: nenhuma promoção nova -> sem_novidades_10h e ZERO envios extras
        envios_img.clear()
        res_10 = await executar_disparo_diario(
            self.sessions,
            enviar_fn=AsyncMock(return_value=True),
            enviar_imagem_fn=enviar_img,
            relogio=lambda: dt_sp(2030, 1, 7, 10, 0),
            espacamento_segundos=0,
            habilitar_repescagem_10h=True,
        )
        self.assertEqual(res_10["enviados"], 0)
        self.assertEqual(res_10["ja_enviados"], 3)
        self.assertIn("repescagem_10h", res_10)
        self.assertFalse(res_10["repescagem_10h"]["executado"])
        self.assertEqual(res_10["repescagem_10h"]["motivo"], "sem_novidades_10h")
        self.assertEqual(len(envios_img), 0)

    async def test_03_duas_novidades_0925_nao_disparam_0930_e_disparam_1_banner_10h(self):
        from app.models.alerta_repescagem_promocao import (
            PromocaoAlertaEnviadaDia,
            PromocaoAlertaRepescagem,
        )
        from app.services import banner_promocoes_service
        from app.services.alerta_diario_promocoes_service import executar_disparo_diario

        await self.criar_promo_direto(titulo="Promo Original 08h")
        envios_r1 = []

        async def enviar_img_r1(tel, png, legenda):
            envios_r1.append((tel, png, legenda))
            return True

        # 08:00: Rodada 1 envia apenas "Promo Original 08h"
        res_08 = await executar_disparo_diario(
            self.sessions,
            enviar_fn=AsyncMock(return_value=True),
            enviar_imagem_fn=enviar_img_r1,
            relogio=lambda: dt_sp(2030, 1, 7, 8, 0),
            espacamento_segundos=0,
            habilitar_repescagem_10h=True,
        )
        self.assertEqual(res_08["enviados"], 3)

        # 09:25: Dono cria 2 novas promoções ("Degradê" e "Social")
        p_degrade = await self.criar_promo_direto(titulo="Degradê", valor_beneficio=Decimal("30.00"))
        p_social = await self.criar_promo_direto(titulo="Social", valor_beneficio=Decimal("25.00"))

        # 09:30: Ainda antes das 10:00 -> NÃO dispara nada!
        envios_0930 = []
        res_0930 = await executar_disparo_diario(
            self.sessions,
            enviar_fn=AsyncMock(return_value=True),
            enviar_imagem_fn=AsyncMock(side_effect=lambda *a: envios_0930.append(a) or True),
            relogio=lambda: dt_sp(2030, 1, 7, 9, 30),
            espacamento_segundos=0,
            habilitar_repescagem_10h=True,
        )
        self.assertEqual(res_0930["enviados"], 0)
        self.assertNotIn("repescagem_10h", res_0930)
        self.assertEqual(len(envios_0930), 0)

        # 10:00: Dispara 1 único banner agrupando APENAS as 2 novidades ("Degradê" e "Social")
        envios_10h = []

        async def enviar_img_10h(tel, png, legenda):
            envios_10h.append((tel, png, legenda))
            return True

        with patch.object(
            banner_promocoes_service,
            "gerar_banner_promocoes_png",
            wraps=banner_promocoes_service.gerar_banner_promocoes_png,
        ) as spy_banner:
            res_10 = await executar_disparo_diario(
                self.sessions,
                enviar_fn=AsyncMock(return_value=True),
                enviar_imagem_fn=enviar_img_10h,
                relogio=lambda: dt_sp(2030, 1, 7, 10, 0),
                espacamento_segundos=0,
                habilitar_repescagem_10h=True,
            )
            # Gera 1 único PNG para todos os 3 destinatários, contendo APENAS as 2 novidades!
            self.assertEqual(spy_banner.call_count, 1)
            promos_no_banner = spy_banner.call_args.args[2]
            titulos_banner = [
                item["titulo"] if item.get("_item_banner_pronto") else item["promocao"].titulo
                for item in promos_no_banner
            ]
            self.assertEqual(titulos_banner, ["Degradê", "Social"])

        rep = res_10["repescagem_10h"]
        self.assertTrue(rep["executado"])
        self.assertEqual(rep["motivo"], "concluido")
        self.assertEqual(rep["qtd_promocoes"], 2)
        self.assertEqual(rep["enviados"], 3)
        self.assertEqual(len(envios_10h), 3)
        for _, png, legenda in envios_10h:
            self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
            self.assertTrue(legenda.startswith("Novidades de hoje (07/01/2030) na Barbearia Teste!"))

        # Confere gravação de rodada=2 para as 2 novidades e 3 registros em promocao_alertas_repescagem
        async with self.sessions() as db:
            rodadas = dict(
                (
                    await db.execute(
                        select(
                            PromocaoAlertaEnviadaDia.promocao_id,
                            PromocaoAlertaEnviadaDia.rodada,
                        ).where(PromocaoAlertaEnviadaDia.data_envio == date(2030, 1, 7))
                    )
                ).all()
            )
            self.assertEqual(rodadas[p_degrade.id], 2)
            self.assertEqual(rodadas[p_social.id], 2)
            qtd_rep = await db.scalar(select(func.count()).select_from(PromocaoAlertaRepescagem))
            self.assertEqual(qtd_rep, 3)

        # 10:01: Reexecução -> ZERO mensagens e SEM regenerar PNG
        envios_1001 = []
        with patch.object(
            banner_promocoes_service,
            "gerar_banner_promocoes_png",
            wraps=banner_promocoes_service.gerar_banner_promocoes_png,
        ) as spy_banner_2:
            res_1001 = await executar_disparo_diario(
                self.sessions,
                enviar_fn=AsyncMock(return_value=True),
                enviar_imagem_fn=AsyncMock(side_effect=lambda *a: envios_1001.append(a) or True),
                relogio=lambda: dt_sp(2030, 1, 7, 10, 1),
                espacamento_segundos=0,
                habilitar_repescagem_10h=True,
            )
            self.assertEqual(spy_banner_2.call_count, 0)
        self.assertEqual(len(envios_1001), 0)
        self.assertEqual(res_1001["repescagem_10h"]["motivo"], "sem_novidades_10h")

    async def test_04_sem_promocoes_08h_cria_0930_r1_dispara_e_10h_nao_duplica(self):
        from app.services.alerta_diario_promocoes_service import executar_disparo_diario

        # 08:00: sem promoções -> nada enviado
        res_08 = await executar_disparo_diario(
            self.sessions,
            enviar_fn=AsyncMock(return_value=True),
            enviar_imagem_fn=AsyncMock(return_value=True),
            relogio=lambda: dt_sp(2030, 1, 7, 8, 0),
            espacamento_segundos=0,
            habilitar_repescagem_10h=True,
        )
        self.assertEqual(res_08["motivo"], "sem_promocoes_hoje")

        # 09:30: cria 1 promoção -> a própria Rodada 1 dispara às 09:30
        await self.criar_promo_direto(titulo="Promo Tardia 09h30")
        mock_img = AsyncMock(return_value=True)
        res_0930 = await executar_disparo_diario(
            self.sessions,
            enviar_fn=AsyncMock(return_value=True),
            enviar_imagem_fn=mock_img,
            relogio=lambda: dt_sp(2030, 1, 7, 9, 30),
            espacamento_segundos=0,
            habilitar_repescagem_10h=True,
        )
        self.assertEqual(res_0930["enviados"], 3)
        self.assertEqual(mock_img.await_count, 3)

        # 10:00: NÃO duplica!
        mock_img.reset_mock()
        res_10 = await executar_disparo_diario(
            self.sessions,
            enviar_fn=AsyncMock(return_value=True),
            enviar_imagem_fn=mock_img,
            relogio=lambda: dt_sp(2030, 1, 7, 10, 0),
            espacamento_segundos=0,
            habilitar_repescagem_10h=True,
        )
        self.assertEqual(res_10["repescagem_10h"]["motivo"], "sem_novidades_10h")
        self.assertEqual(mock_img.await_count, 0)

    async def test_05_regra_de_transicao_r1_sem_tabela_enviadas_identifica_apenas_mais_novas(self):
        from app.models.alerta_diario_promocao import PromocaoAlertaDiario
        from app.models.promocao import Promocao
        from app.services import banner_promocoes_service
        from app.services.alerta_diario_promocoes_service import executar_disparo_diario

        # Simula cenário de transição:
        # 1) Promoção antiga criada às 07:30 UTC (10:30 UTC == 07:30 SP, aqui usando UTC explícito)
        t_antiga = datetime(2030, 1, 7, 10, 0, tzinfo=timezone.utc)
        t_r1 = datetime(2030, 1, 7, 11, 0, tzinfo=timezone.utc)
        t_nova = datetime(2030, 1, 7, 12, 25, tzinfo=timezone.utc)

        p_antiga = await self.criar_promo_direto(titulo="Promo Antiga R1")
        p_nova_1 = await self.criar_promo_direto(titulo="Novidade Transicao 1")
        p_nova_2 = await self.criar_promo_direto(titulo="Novidade Transicao 2")

        async with self.sessions() as db:
            await db.execute(
                update(Promocao)
                .where(Promocao.id == p_antiga.id)
                .values(criada_em=t_antiga, atualizada_em=t_antiga)
            )
            await db.execute(
                update(Promocao)
                .where(Promocao.id.in_([p_nova_1.id, p_nova_2.id]))
                .values(criada_em=t_nova, atualizada_em=t_nova)
            )
            # Rodada 1 já gravou os 3 telefones em promocao_alertas_diarios SEM gravar promocao_alertas_enviadas_dia
            for tel in ("5573991112233", "5573992223344", "5555993334455"):
                db.add(
                    PromocaoAlertaDiario(
                        data_envio=date(2030, 1, 7),
                        telefone_canonico=tel,
                        estado="aceito_api",
                        qtd_promocoes=1,
                        criado_em=t_r1,
                        atualizado_em=t_r1,
                    )
                )
            await db.commit()

        envios = []
        with patch.object(
            banner_promocoes_service,
            "gerar_banner_promocoes_png",
            wraps=banner_promocoes_service.gerar_banner_promocoes_png,
        ) as spy_banner:
            res_10 = await executar_disparo_diario(
                self.sessions,
                enviar_fn=AsyncMock(return_value=True),
                enviar_imagem_fn=AsyncMock(side_effect=lambda *a: envios.append(a) or True),
                relogio=lambda: dt_sp(2030, 1, 7, 10, 0),
                espacamento_segundos=0,
                habilitar_repescagem_10h=True,
            )
            self.assertEqual(spy_banner.call_count, 1)
            titulos = [
                item["titulo"] if item.get("_item_banner_pronto") else item["promocao"].titulo
                for item in spy_banner.call_args.args[2]
            ]
            self.assertEqual(titulos, ["Novidade Transicao 1", "Novidade Transicao 2"])

        self.assertEqual(res_10["repescagem_10h"]["enviados"], 3)
        self.assertEqual(len(envios), 3)

    async def test_06_desconectado_10h_nao_queima_repescagem_e_envia_1002_ao_reconectar(self):
        from app.models.alerta_repescagem_promocao import PromocaoAlertaRepescagem
        from app.services.alerta_diario_promocoes_service import executar_disparo_diario

        await self.criar_promo_direto(titulo="Promo 08h")
        await executar_disparo_diario(
            self.sessions,
            enviar_fn=AsyncMock(return_value=True),
            enviar_imagem_fn=AsyncMock(return_value=True),
            relogio=lambda: dt_sp(2030, 1, 7, 8, 0),
            espacamento_segundos=0,
            habilitar_repescagem_10h=True,
        )

        # Cria novidade às 09:20
        await self.criar_promo_direto(titulo="Novidade Reconexao")

        # 10:00: WhatsApp desconectado -> não envia e NÃO grava em promocao_alertas_repescagem
        mock_img = AsyncMock(return_value=True)
        res_10 = await executar_disparo_diario(
            self.sessions,
            enviar_fn=AsyncMock(return_value=True),
            enviar_imagem_fn=mock_img,
            verificar_conexao_fn=AsyncMock(return_value=False),
            relogio=lambda: dt_sp(2030, 1, 7, 10, 0),
            espacamento_segundos=0,
            habilitar_repescagem_10h=True,
        )
        self.assertFalse(res_10["repescagem_10h"]["executado"])
        self.assertEqual(res_10["repescagem_10h"]["motivo"], "whatsapp_desconectado")
        mock_img.assert_not_awaited()

        async with self.sessions() as db:
            qtd_rep = await db.scalar(select(func.count()).select_from(PromocaoAlertaRepescagem))
            self.assertEqual(qtd_rep, 0)

        # 10:02: Reconecta -> envia normalmente com legenda singular "Novidade de hoje..."
        res_1002 = await executar_disparo_diario(
            self.sessions,
            enviar_fn=AsyncMock(return_value=True),
            enviar_imagem_fn=mock_img,
            verificar_conexao_fn=AsyncMock(return_value=True),
            relogio=lambda: dt_sp(2030, 1, 7, 10, 2),
            espacamento_segundos=0,
            habilitar_repescagem_10h=True,
        )
        self.assertTrue(res_1002["repescagem_10h"]["executado"])
        self.assertEqual(res_1002["repescagem_10h"]["enviados"], 3)
        self.assertEqual(mock_img.await_count, 3)
        legenda = mock_img.await_args_list[0].args[2]
        self.assertTrue(legenda.startswith("Novidade de hoje (07/01/2030) na Barbearia Teste!"))

    async def test_07_flags_8003_e_contexto_painel_repescagem(self):
        import promocoes_8003_app as app8003

        # Flag exige alerta_diario=True e familia=True
        with self.assertRaises(RuntimeError):
            app8003._validar_flags_alerta_diario(alerta_diario=True, familia=False, repescagem_10h=True)
        with self.assertRaises(RuntimeError):
            app8003._validar_flags_alerta_diario(alerta_diario=False, familia=False, repescagem_10h=True)
        with self.assertRaises(RuntimeError):
            app8003._validar_flags_alerta_diario(avisos_v2=True, repescagem_10h=True)

        # Combinação válida aceita
        app8003._validar_flags_alerta_diario(
            alerta_diario=True,
            alerta_diario_disparo_real=True,
            familia=True,
            repescagem_10h=True,
        )

        # Painel /admin/promocoes recebe repescagem_10h_ativa=True sem alterar horario_disparo="08:00"
        from app.routers import admin_promocoes

        self.role("admin")
        with patch.object(
            admin_promocoes.templates,
            "TemplateResponse",
            wraps=admin_promocoes.templates.TemplateResponse,
        ) as render:
            resp = await self.prom_client.get("/admin/promocoes")
        self.assertEqual(resp.status_code, 200)
        ctx = render.call_args.args[1]
        self.assertTrue(ctx["repescagem_10h_ativa"])
        self.assertEqual(ctx["alerta_hoje_resumo"]["horario_disparo"], "08:00")
        self.assertTrue(ctx["alerta_hoje_resumo"]["repescagem_10h_ativa"])
        self.assertEqual(ctx["alerta_hoje_resumo"]["horario_repescagem"], "10:00")

        # Com alerta_diario_repescagem_10h = False, não expõe repescagem no resumo nem texto extra no HTML
        self.prom_app.state.alerta_diario_repescagem_10h = False
        try:
            with patch.object(
                admin_promocoes.templates,
                "TemplateResponse",
                wraps=admin_promocoes.templates.TemplateResponse,
            ) as render_off:
                resp_off = await self.prom_client.get("/admin/promocoes")
            self.assertEqual(resp_off.status_code, 200)
            ctx_off = render_off.call_args.args[1]
            self.assertFalse(ctx_off["repescagem_10h_ativa"])
            self.assertFalse(ctx_off["alerta_hoje_resumo"]["repescagem_10h_ativa"])
            self.assertNotIn("horario_repescagem", ctx_off["alerta_hoje_resumo"])
            self.assertNotIn("(+ 10:00 se houver novidade)", resp_off.text)
        finally:
            self.prom_app.state.alerta_diario_repescagem_10h = True

    async def test_08_cliente_novo_as_0930_recebe_apenas_p1_e_nao_cancela_repescagem_de_p2_as_10h(self):
        from app.models import Cliente
        from app.models.alerta_repescagem_promocao import PromocaoAlertaEnviadaDia
        from app.services import banner_promocoes_service
        from app.services.alerta_diario_promocoes_service import executar_disparo_diario

        # 08:00: P1 vai para os 3 clientes iniciais da base
        p1 = await self.criar_promo_direto(titulo="P1 Manha 08h")
        res_08 = await executar_disparo_diario(
            self.sessions,
            enviar_fn=AsyncMock(return_value=True),
            enviar_imagem_fn=AsyncMock(return_value=True),
            relogio=lambda: dt_sp(2030, 1, 7, 8, 0),
            espacamento_segundos=0,
            habilitar_repescagem_10h=True,
        )
        self.assertEqual(res_08["enviados"], 3)

        # 09:20: Dono cria P2
        p2 = await self.criar_promo_direto(titulo="P2 Novidade 09h20", valor_beneficio=Decimal("20.00"))

        # 09:30: Novo cliente C4 se cadastra
        async with self.sessions() as db:
            db.add(
                Cliente(
                    nome="Cliente C4 Novo",
                    telefone="73994445566",
                    data_nascimento=date(1998, 8, 20),
                )
            )
            await db.commit()

        # 09:31: Loop roda catch-up da Rodada 1 -> C4 deve receber APENAS P1, e P2 NÃO pode virar rodada=1!
        envios_0931 = []
        with patch.object(
            banner_promocoes_service,
            "gerar_banner_promocoes_png",
            wraps=banner_promocoes_service.gerar_banner_promocoes_png,
        ) as spy_0931:
            res_0931 = await executar_disparo_diario(
                self.sessions,
                enviar_fn=AsyncMock(return_value=True),
                enviar_imagem_fn=AsyncMock(side_effect=lambda *a: envios_0931.append(a) or True),
                relogio=lambda: dt_sp(2030, 1, 7, 9, 31),
                espacamento_segundos=0,
                habilitar_repescagem_10h=True,
            )
            self.assertEqual(spy_0931.call_count, 1)
            titulos_0931 = [
                item["titulo"] if item.get("_item_banner_pronto") else item["promocao"].titulo
                for item in spy_0931.call_args.args[2]
            ]
            self.assertEqual(titulos_0931, ["P1 Manha 08h"])

        self.assertEqual(res_0931["enviados"], 1)
        self.assertEqual([e[0] for e in envios_0931], ["5573994445566"])

        async with self.sessions() as db:
            rodadas_antes_10h = dict(
                (
                    await db.execute(
                        select(
                            PromocaoAlertaEnviadaDia.promocao_id,
                            PromocaoAlertaEnviadaDia.rodada,
                        ).where(PromocaoAlertaEnviadaDia.data_envio == date(2030, 1, 7))
                    )
                ).all()
            )
            self.assertEqual(rodadas_antes_10h, {p1.id: 1})
            self.assertNotIn(p2.id, rodadas_antes_10h)

        # 10:00: Toda a base (3 antigos) + C4 (4 no total) recebem P2 em 1 banner único sem duplicar P2!
        envios_10h = []
        with patch.object(
            banner_promocoes_service,
            "gerar_banner_promocoes_png",
            wraps=banner_promocoes_service.gerar_banner_promocoes_png,
        ) as spy_10h:
            res_10h = await executar_disparo_diario(
                self.sessions,
                enviar_fn=AsyncMock(return_value=True),
                enviar_imagem_fn=AsyncMock(side_effect=lambda *a: envios_10h.append(a) or True),
                relogio=lambda: dt_sp(2030, 1, 7, 10, 0),
                espacamento_segundos=0,
                habilitar_repescagem_10h=True,
            )
            self.assertEqual(spy_10h.call_count, 1)
            titulos_10h = [
                item["titulo"] if item.get("_item_banner_pronto") else item["promocao"].titulo
                for item in spy_10h.call_args.args[2]
            ]
            self.assertEqual(titulos_10h, ["P2 Novidade 09h20"])

        self.assertEqual(res_10h["enviados"], 0)  # R1 já concluída para todos os 4
        rep = res_10h["repescagem_10h"]
        self.assertTrue(rep["executado"])
        self.assertEqual(rep["enviados"], 4)
        self.assertEqual(
            sorted(e[0] for e in envios_10h),
            ["5555993334455", "5573991112233", "5573992223344", "5573994445566"],
        )


class Repescagem10hSQLiteTests(Repescagem10hCases, Repescagem10hFixtures, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await base.PaymentRollbackTests.asyncSetUp(self)
        await self.preparar_repescagem_10h(base.TEST_KEY)


if __name__ == "__main__":
    unittest.main()
