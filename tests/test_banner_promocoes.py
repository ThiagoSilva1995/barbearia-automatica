"""Testes do Banner Automático Clássico Barbearia (1080x1080 PNG) e envio sendMedia simulado."""
import base64
from datetime import date, time
from decimal import Decimal
import io
import logging
import unittest
from unittest.mock import AsyncMock, patch

import httpx
from PIL import Image

import test_auth_access as base
from test_alerta_diario_promocoes import AlertaDiarioFixtures, dt_sp

setUpModule = base.setUpModule


def _promo_dict(
    titulo,
    *,
    tipo_alvo="SERVICO",
    tipo_desconto="PRECO_FIXO",
    valor=Decimal("35.00"),
    escopo_produtos=None,
    escopo_barbeiros="TODOS",
    itens=("Corte Social",),
    barbeiros=(),
    hora_inicio=None,
    hora_fim=None,
    descricao=None,
):
    return {
        "promocao": {
            "titulo": titulo,
            "tipo_alvo": tipo_alvo,
            "tipo_desconto": tipo_desconto,
            "valor_beneficio": valor,
            "escopo_produtos": escopo_produtos,
            "escopo_barbeiros": escopo_barbeiros,
            "hora_inicio": hora_inicio,
            "hora_fim": hora_fim,
            "descricao": descricao,
        },
        "itens": list(itens),
        "barbeiros": list(barbeiros),
    }


class BannerPromocoesUnitTests(unittest.IsolatedAsyncioTestCase):
    def _validar_png(self, raw: bytes):
        self.assertIsInstance(raw, bytes)
        self.assertTrue(raw.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertLess(len(raw), 1_500_000)
        with Image.open(io.BytesIO(raw)) as img:
            self.assertEqual(img.format, "PNG")
            self.assertEqual(img.size, (1080, 1080))
            self.assertEqual(img.mode, "RGB")

    def test_geracao_png_1_2_3_e_5_promocoes_textos_longos_e_validacao(self):
        from app.services.banner_promocoes_service import (
            formatar_legenda_banner_dia,
            gerar_banner_promocoes_png,
        )

        dia = date(2026, 12, 3)
        p1 = _promo_dict(
            "Promoção Cortes",
            tipo_alvo="COMBO",
            tipo_desconto="PRECO_FIXO",
            valor=Decimal("50.00"),
            itens=("Barba Premium", "Degradê Navalhado"),
        )
        p2 = _promo_dict(
            "Pomada Modeladora",
            tipo_alvo="PRODUTO",
            tipo_desconto="PERCENTUAL",
            valor=Decimal("20.00"),
            escopo_produtos="SELECIONADOS",
            itens=("Pomada Matte",),
            hora_inicio=time(8, 30),
            hora_fim=time(12, 0),
            descricao="Efeito matte e fixação forte durante todo o dia.",
        )
        p3 = _promo_dict(
            "Desconto em Todos os Produtos",
            tipo_alvo="PRODUTO",
            tipo_desconto="VALOR_DESCONTO",
            valor=Decimal("15.00"),
            escopo_produtos="TODOS",
            itens=(),
            escopo_barbeiros="SELECIONADOS",
            barbeiros=("Thales", "Carlos"),
        )
        p4 = _promo_dict("Oferta Especial Quatro com Título Muito Extenso Para Testar Quebra e Truncamento\n\t\x00Seguro")
        p5 = _promo_dict("Quinta Oferta Extra", valor=Decimal("29.90"))

        # 1, 2, 3 e 5 promoções -> todos geram PNG 1080x1080 RGB válido e leve (com logo oficial)
        for qtd, lista in ((1, [p1]), (2, [p1, p2]), (3, [p1, p2, p3]), (5, [p1, p2, p3, p4, p5])):
            raw = gerar_banner_promocoes_png(
                "Barbearia do Thales",
                dia,
                lista,
                endereco="Av. Central, 450 - Centro" if qtd == 2 else "Rua Exemplo, 123 - Centro",
            )
            self._validar_png(raw)

        # Fallback limpo sem logo e sem foto de fundo gera PNG válido diferente do banner oficial
        from pathlib import Path

        raw_com_logo = gerar_banner_promocoes_png("Barbearia do Thales", dia, [p1])
        raw_sem_logo = gerar_banner_promocoes_png(
            "Barbearia do Thales",
            dia,
            [p1],
            logo_path=Path("caminho/inexistente/logo.png"),
        )
        raw_sem_fundo = gerar_banner_promocoes_png(
            "Barbearia do Thales",
            dia,
            [p1],
            fundo_path=Path("caminho/inexistente/fundo.jpg"),
        )
        self._validar_png(raw_com_logo)
        self._validar_png(raw_sem_logo)
        self._validar_png(raw_sem_fundo)
        self.assertNotEqual(raw_com_logo, raw_sem_logo)
        self.assertNotEqual(raw_com_logo, raw_sem_fundo)

        # Lista vazia -> ValueError
        with self.assertRaises(ValueError):
            gerar_banner_promocoes_png("Barbearia do Thales", dia, [])

        # Legendas singular e plural
        self.assertEqual(
            formatar_legenda_banner_dia("Barbearia do Thales", dia, 1),
            "Bom dia! Confira a oferta de hoje (03/12/2026) na Barbearia do Thales. Agende já o seu horário!",
        )
        self.assertEqual(
            formatar_legenda_banner_dia("Barbearia do Thales", dia, 2),
            "Bom dia! Confira as ofertas de hoje (03/12/2026) na Barbearia do Thales. Agende já o seu horário!",
        )
        with self.assertRaises(ValueError):
            formatar_legenda_banner_dia("Barbearia do Thales", dia, 0)

    def test_legenda_funciona_sem_pil_importado_e_fallback_beneficio_vazio(self):
        import importlib.util
        from pathlib import Path
        import sys

        banner_path = Path(__file__).resolve().parents[1] / "app" / "services" / "banner_promocoes_service.py"
        with patch.dict(
            sys.modules,
            {"PIL": None, "PIL.Image": None, "PIL.ImageDraw": None, "PIL.ImageFont": None},
        ):
            spec = importlib.util.spec_from_file_location("banner_sem_pil_teste", banner_path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            legenda = mod.formatar_legenda_banner_dia("Barbearia Sem PIL", date(2026, 12, 3), 1)
            self.assertEqual(
                legenda,
                "Bom dia! Confira a oferta de hoje (03/12/2026) na Barbearia Sem PIL. Agende já o seu horário!",
            )
            self.assertEqual(mod._fmt_beneficio_banner("OUTRO", "   \n\t "), "OFERTA")

    async def test_whatsapp_enviar_imagem_detalhada_contrato_sendmedia_e_privacidade(self):
        from app.services import whatsapp_service
        from app.services.resultado_whatsapp import EstadoEnvioWhatsApp

        png_fake = b"\x89PNG\r\n\x1a\nconteudo-binario-ficticio"
        chamadas = []

        class FakeAsyncClient:
            def __init__(self, *, timeout, resposta_ou_erro):
                self.timeout = timeout
                self._resp = resposta_ou_erro

            async def __aenter__(self):
                return self

            async def __aexit__(self, *_exc):
                return False

            async def post(self, url, *, json, headers):
                chamadas.append({"url": url, "json": json, "headers": headers, "timeout": self.timeout})
                if isinstance(self._resp, Exception):
                    raise self._resp
                return self._resp

        # 1) 201 ACEITO + conferência completa do payload Evolution v1.8.0 e zero log de PII/base64
        resp_201 = httpx.Response(201, json={"key": {"id": "abc"}})
        with (
            patch.object(whatsapp_service.httpx, "AsyncClient", side_effect=lambda timeout=30.0: FakeAsyncClient(timeout=timeout, resposta_ou_erro=resp_201)),
            self.assertLogs(whatsapp_service.__name__, level=logging.INFO) as logs,
        ):
            r = await whatsapp_service.enviar_imagem_detalhada(
                "(73) 99111-2233",
                png_fake,
                "Bom dia! Oferta secreta",
                nome_arquivo="oferta_hoje.png",
            )
        self.assertEqual(r.estado, EstadoEnvioWhatsApp.ACEITO)
        self.assertEqual(r.status_http, 201)
        self.assertTrue(r.aceito)

        req = chamadas[-1]
        self.assertEqual(req["timeout"], 30.0)
        self.assertEqual(req["url"], f"{whatsapp_service.EVOLUTION_API_URL}/message/sendMedia/{whatsapp_service.INSTANCE_NAME}")
        self.assertEqual(req["headers"]["apikey"], whatsapp_service.API_KEY)
        payload = req["json"]
        self.assertEqual(payload["number"], "5573991112233")
        self.assertEqual(payload["options"], {"delay": 1200, "presence": "composing"})
        media = payload["mediaMessage"]
        self.assertEqual(media["mediatype"], "image")
        self.assertEqual(media["mimetype"], "image/png")
        self.assertEqual(media["caption"], "Bom dia! Oferta secreta")
        self.assertEqual(media["fileName"], "oferta_hoje.png")
        self.assertFalse(media["media"].startswith("data:"))
        self.assertEqual(base64.b64decode(media["media"]), png_fake)

        # Nenhum log contém telefone, legenda, base64 ou apikey
        texto_logs = "\n".join(logs.output)
        for sensivel in ("99111", "Oferta secreta", media["media"], whatsapp_service.API_KEY):
            self.assertNotIn(sensivel, texto_logs)

        # 2) Classificação 400 -> REJEITADO, 500 -> INCERTO, ConnectTimeout -> NAO_ENVIADO, TransportError -> INCERTO
        cenarios = (
            (httpx.Response(400), EstadoEnvioWhatsApp.REJEITADO, False),
            (httpx.Response(500), EstadoEnvioWhatsApp.INCERTO, False),
            (httpx.ConnectTimeout("timeout"), EstadoEnvioWhatsApp.NAO_ENVIADO, True),
            (httpx.ReadError("read-err"), EstadoEnvioWhatsApp.INCERTO, False),
        )
        for resp_ou_erro, estado_esperado, retentativa in cenarios:
            with patch.object(
                whatsapp_service.httpx,
                "AsyncClient",
                side_effect=lambda timeout=30.0, r=resp_ou_erro: FakeAsyncClient(timeout=timeout, resposta_ou_erro=r),
            ):
                res = await whatsapp_service.enviar_imagem_detalhada("73991112233", png_fake, "Legenda")
            self.assertEqual(res.estado, estado_esperado)
            self.assertEqual(res.retentativa_segura, retentativa)


class BannerPromocoesIntegrationTests(AlertaDiarioFixtures, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await base.PaymentRollbackTests.asyncSetUp(self)
        await self.preparar_alerta_diario(base.TEST_KEY, instalar_22_e_24=True)

    async def test_executar_disparo_diario_envia_banner_uma_geracao_por_ciclo_e_fallback_texto(self):
        from app.services import alerta_diario_promocoes_service as svc
        from app.services import banner_promocoes_service as banner_svc

        await self.criar_promo_direto(
            titulo="Promoção Banner Segunda",
            tipo_alvo="COMBO",
            tipo_desconto="PRECO_FIXO",
            valor_beneficio=Decimal("50.00"),
            servico_ids=(1, 2),
            dias_semana=(0,),
        )

        # 1) Com enviar_imagem_fn: gera PNG 1 única vez para os 3 destinatários
        enviar_texto = AsyncMock(return_value=True)
        enviar_img = AsyncMock(return_value=True)
        with patch.object(
            banner_svc,
            "gerar_banner_promocoes_png",
            wraps=banner_svc.gerar_banner_promocoes_png,
        ) as gerar_spy:
            res = await svc.executar_disparo_diario(
                self.sessions,
                enviar_fn=enviar_texto,
                enviar_imagem_fn=enviar_img,
                relogio=lambda: dt_sp(2030, 1, 7, 8, 0),
                espacamento_segundos=0,
            )

        self.assertTrue(res["executado"])
        self.assertEqual(res["enviados"], 3)
        gerar_spy.assert_called_once()
        enviar_texto.assert_not_awaited()
        self.assertEqual(enviar_img.await_count, 3)

        png_enviado = enviar_img.await_args_list[0].args[1]
        legenda_enviada = enviar_img.await_args_list[0].args[2]
        self.assertTrue(png_enviado.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertIn("oferta de hoje (07/01/2030) na Barbearia Teste", legenda_enviada)
        # Mesmo PNG enviado aos 3 clientes
        self.assertEqual(enviar_img.await_args_list[1].args[1], png_enviado)

        # Reexecução no mesmo dia -> 0 reenvios
        enviar_img.reset_mock()
        res_dup = await svc.executar_disparo_diario(
            self.sessions,
            enviar_fn=enviar_texto,
            enviar_imagem_fn=enviar_img,
            relogio=lambda: dt_sp(2030, 1, 7, 8, 15),
            espacamento_segundos=0,
        )
        self.assertEqual((res_dup["enviados"], res_dup["ja_enviados"]), (0, 3))
        enviar_img.assert_not_awaited()

        # 2) Fallback seguro para texto se geração do PNG falhar inesperadamente (outro dia segunda: 14/01/2030)
        enviar_texto2 = AsyncMock(return_value=True)
        enviar_img2 = AsyncMock(return_value=True)
        with patch.object(banner_svc, "gerar_banner_promocoes_png", side_effect=RuntimeError("erro-pillow-simulado")):
            res_fb = await svc.executar_disparo_diario(
                self.sessions,
                enviar_fn=enviar_texto2,
                enviar_imagem_fn=enviar_img2,
                relogio=lambda: dt_sp(2030, 1, 14, 8, 0),
                espacamento_segundos=0,
            )
        self.assertTrue(res_fb["executado"])
        self.assertEqual(res_fb["enviados"], 3)
        enviar_img2.assert_not_awaited()
        self.assertEqual(enviar_texto2.await_count, 3)
        self.assertIn("Promoção Banner Segunda", enviar_texto2.await_args_list[0].args[1])

    async def test_rota_banner_hoje_png_permissoes_estados_e_resumo_sem_pii(self):
        from app.services.alerta_diario_promocoes_service import obter_resumo_alerta_hoje

        # 1) Anônimo -> 303 /login
        self.role(None)
        r_anon = await self.prom_client.get("/admin/promocoes/banner-hoje.png")
        self.assertEqual(r_anon.status_code, 303)
        self.assertIn("/login", r_anon.headers.get("location", ""))

        # 2) Recepção -> 403
        self.role("recepcao")
        r_rec = await self.prom_client.get("/admin/promocoes/banner-hoje.png")
        self.assertEqual(r_rec.status_code, 403)

        # 3) Admin, sem promoções hoje -> 404 e resumo tem_banner_hoje=False
        self.role("admin")
        r_vazio = await self.prom_client.get("/admin/promocoes/banner-hoje.png")
        self.assertEqual(r_vazio.status_code, 404)
        async with self.sessions() as db:
            resumo_vazio = await obter_resumo_alerta_hoje(db, relogio=lambda: dt_sp(2030, 1, 7, 8, 0))
        self.assertFalse(resumo_vazio["tem_banner_hoje"])
        self.assertIsNone(resumo_vazio["legenda_banner_preview"])

        # 4) Com promoção válida hoje -> 200 image/png + Cache-Control: no-store + PNG 1080x1080
        await self.criar_promo_direto(titulo="Oferta Rota Banner", dias_semana=(0,))
        r_ok = await self.prom_client.get("/admin/promocoes/banner-hoje.png")
        self.assertEqual(r_ok.status_code, 200)
        self.assertEqual(r_ok.headers.get("content-type"), "image/png")
        self.assertEqual(r_ok.headers.get("cache-control"), "no-store")
        self.assertTrue(r_ok.content.startswith(b"\x89PNG\r\n\x1a\n"))
        with Image.open(io.BytesIO(r_ok.content)) as img:
            self.assertEqual(img.size, (1080, 1080))

        async with self.sessions() as db:
            resumo_ok = await obter_resumo_alerta_hoje(db, relogio=lambda: dt_sp(2030, 1, 7, 8, 0))
        self.assertTrue(resumo_ok["tem_banner_hoje"])
        self.assertIn("oferta de hoje (07/01/2030) na Barbearia Teste", resumo_ok["legenda_banner_preview"])
        for pii in ("João", "Maria", "Pedro", "99111", "99222", "99333"):
            self.assertNotIn(pii, str(resumo_ok))

        # 5) Modo desligado -> 404 sem erro
        self.prom_app.state.alerta_diario_promocoes = None
        r_off = await self.prom_client.get("/admin/promocoes/banner-hoje.png")
        self.assertEqual(r_off.status_code, 404)

    async def test_protecao_whatsapp_desconectado_aguarda_reconexao_e_nao_regenera_png_apos_envio(self):
        from sqlalchemy import select
        from app.models.alerta_diario_promocao import PromocaoAlertaDiario
        from app.services import banner_promocoes_service, whatsapp_service
        from app.services.alerta_diario_promocoes_service import executar_disparo_diario
        from app.services.resultado_whatsapp import EstadoEnvioWhatsApp, ResultadoEnvioWhatsApp

        await self.criar_promo_direto(titulo="Oferta Reconexão", dias_semana=(0,))

        enviar_texto = AsyncMock(return_value=True)
        enviar_img = AsyncMock(
            return_value=ResultadoEnvioWhatsApp(EstadoEnvioWhatsApp.ACEITO, status_http=201)
        )
        checar_off = AsyncMock(return_value=False)

        with patch.object(
            banner_promocoes_service,
            "gerar_banner_promocoes_png",
            wraps=banner_promocoes_service.gerar_banner_promocoes_png,
        ) as spy_png:
            # 1) WhatsApp desconectado às 08:00 -> não reserva, não gera PNG, não envia!
            res_off = await executar_disparo_diario(
                self.sessions,
                enviar_fn=enviar_texto,
                enviar_imagem_fn=enviar_img,
                verificar_conexao_fn=checar_off,
                relogio=lambda: dt_sp(2030, 1, 7, 8, 0),
                espacamento_segundos=0,
            )
            self.assertFalse(res_off["executado"])
            self.assertEqual(res_off["motivo"], "whatsapp_desconectado")
            self.assertEqual(res_off["enviados"], 0)
            checar_off.assert_awaited_once()
            enviar_img.assert_not_awaited()
            self.assertEqual(spy_png.call_count, 0)

            async with self.sessions() as db:
                linhas = (await db.execute(select(PromocaoAlertaDiario))).scalars().all()
            self.assertEqual(len(linhas), 0)

            # 2) Às 08:01 WhatsApp reconecta ("open") -> gera PNG 1x e envia os 3 normalmente!
            checar_on = AsyncMock(return_value=True)
            res_on = await executar_disparo_diario(
                self.sessions,
                enviar_fn=enviar_texto,
                enviar_imagem_fn=enviar_img,
                verificar_conexao_fn=checar_on,
                relogio=lambda: dt_sp(2030, 1, 7, 8, 1),
                espacamento_segundos=0,
            )
            self.assertTrue(res_on["executado"])
            self.assertEqual(res_on["enviados"], 3)
            self.assertEqual(spy_png.call_count, 1)
            checar_on.assert_awaited_once()

            # 3) Às 08:02 todos já enviados -> não gera PNG novamente nem consulta Evolution!
            checar_pos = AsyncMock(return_value=True)
            res_pos = await executar_disparo_diario(
                self.sessions,
                enviar_fn=enviar_texto,
                enviar_imagem_fn=enviar_img,
                verificar_conexao_fn=checar_pos,
                relogio=lambda: dt_sp(2030, 1, 7, 8, 2),
                espacamento_segundos=0,
            )
            self.assertTrue(res_pos["executado"])
            self.assertEqual(res_pos["enviados"], 0)
            self.assertEqual(res_pos["ja_enviados"], 3)
            self.assertEqual(spy_png.call_count, 1)
            checar_pos.assert_not_awaited()

        # 4) Valida whatsapp_service.verificar_instancia_conectada (open/close/500/ConnectError)
        def _cliente_fake(resp_ou_exc):
            class _FakeClient:
                async def __aenter__(self):
                    return self

                async def __aexit__(self, *args):
                    return False

                async def get(self, url, headers=None):
                    if isinstance(resp_ou_exc, Exception):
                        raise resp_ou_exc
                    return resp_ou_exc

            return _FakeClient()

        with patch.object(whatsapp_service, "EVOLUTION_API_URL", "http://evo.local"), \
             patch.object(whatsapp_service, "INSTANCE_NAME", "inst-teste"), \
             patch.object(whatsapp_service, "API_KEY", "chave-teste"):
            r_open = httpx.Response(200, json={"instance": {"state": "open"}})
            with patch.object(whatsapp_service.httpx, "AsyncClient", return_value=_cliente_fake(r_open)):
                self.assertTrue(await whatsapp_service.verificar_instancia_conectada())

            r_close = httpx.Response(200, json={"instance": {"state": "close"}})
            with patch.object(whatsapp_service.httpx, "AsyncClient", return_value=_cliente_fake(r_close)):
                self.assertFalse(await whatsapp_service.verificar_instancia_conectada())

            r_500 = httpx.Response(500, json={"error": "err"})
            with patch.object(whatsapp_service.httpx, "AsyncClient", return_value=_cliente_fake(r_500)):
                self.assertFalse(await whatsapp_service.verificar_instancia_conectada())

            with patch.object(
                whatsapp_service.httpx,
                "AsyncClient",
                return_value=_cliente_fake(httpx.ConnectError("offline")),
            ):
                self.assertFalse(await whatsapp_service.verificar_instancia_conectada())


if __name__ == "__main__":
    unittest.main()
