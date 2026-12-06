"""Validação ponta a ponta da preparação 8003 do Alerta Diário (Opção A/B) em PostgreSQL 15.18 descartável."""
import asyncio
from datetime import date
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import AsyncMock, patch
from urllib.parse import urlencode

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import run_postgresql_validation as infra
import test_auth_access as base
from test_alerta_diario_8003_preparation import AlertaDiario8003Cases, _env_base

OriginalCase = infra.PostgreSQLValidationTests


class AlertaDiario8003PostgreSQLTests(AlertaDiario8003Cases, unittest.IsolatedAsyncioTestCase):
    remove_schema = OriginalCase.remove_schema

    async def asyncSetUp(self):
        await OriginalCase.asyncSetUp(self)

    async def test_08_cadeia_completa_12_22_24_opcao_a_e_reversao_22(self):
        from html.parser import HTMLParser
        import httpx
        from sqlalchemy import delete, inspect, select
        from app.models import Cliente, Configuracao
        from app.models.alerta_diario_promocao import PromocaoAlertaConfig
        from app.models.promocao import Promocao
        from app.services import alerta_diario_promocoes_service, whatsapp_service
        from migrar_promocoes_8003 import aplicar as aplicar_22, validar_instalacao
        from migrar_alerta_diario_promocoes import (
            aplicar as aplicar_24,
            reverter as reverter_24,
            validar_instalacao_alerta_diario,
        )
        from promocoes_8003_app import criar_app, proteger_inicio

        # 1) Confirma exatamente 12 tabelas base
        async with self.engine.connect() as conn:
            self.assertEqual(len(await conn.run_sync(lambda c: inspect(c).get_table_names())), 12)

        # 2) Migra 12 -> 22 tabelas
        async with self.engine.begin() as conn:
            await aplicar_22(conn, autorizado=True)
        async with self.engine.connect() as conn:
            await validar_instalacao(conn)
            self.assertEqual(len(await conn.run_sync(lambda c: inspect(c).get_table_names())), 22)

        # 3) Startup alerta_diario=True recusa em 22 tabelas
        app_recusado = self._app_descartavel()
        proteger_inicio(
            app_recusado,
            self.engine,
            lifespan_original=app_recusado.router.lifespan_context,
            alerta_diario=True,
        )
        with self.assertRaises(RuntimeError):
            async with app_recusado.router.lifespan_context(app_recusado):
                pass

        # 4) Migra 22 -> 24 tabelas e valida
        async with self.engine.begin() as conn:
            await aplicar_24(conn, autorizado=True)
        async with self.engine.connect() as conn:
            await validar_instalacao_alerta_diario(conn)
            self.assertEqual(len(await conn.run_sync(lambda c: inspect(c).get_table_names())), 24)

        # 5) Sobe promocoes_8003_app em modo Opção A e valida CRUD + prévia + cliente limpo + zero disparo
        async with self.sessions() as db:
            db.add(Configuracao(nome_fantasia="Barbearia PG 8003"))
            db.add(Cliente(nome="Cliente PG", telefone="73994445566", data_nascimento=date(1993, 2, 2)))
            await db.commit()

        app = self._app_descartavel(incluir_cliente=True)
        loop_mock = AsyncMock(side_effect=AssertionError("Opção A não pode iniciar loop"))
        wa_mock = AsyncMock(side_effect=AssertionError("Opção A não pode enviar WhatsApp"))

        with (
            patch.dict(os.environ, _env_base(PROMOCOES_8003_ALERTA_DIARIO="1", PROMOCOES_8003_ALERTA_DIARIO_DISPARO_REAL="0")),
            patch("app.main.app", app),
            patch("app.database.engine", self.engine),
            patch("app.database.AsyncSessionLocal", self.sessions),
            patch.object(alerta_diario_promocoes_service, "iniciar_loop_alerta_diario", new=loop_mock),
            patch.object(whatsapp_service, "enviar_mensagem_detalhada", new=wa_mock),
        ):
            candidate = criar_app()
            async with candidate.router.lifespan_context(candidate):
                self.assertTrue(candidate.state.alerta_diario_promocoes)
                self.assertFalse(candidate.state.alerta_diario_disparo_real)
                self.assertIsNone(candidate.state.alerta_diario_task)
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=candidate),
                    base_url="http://testserver",
                    follow_redirects=False,
                ) as client:
                    client.cookies.set(
                        "session",
                        base.session_cookie({"is_logged": True, "user_role": "admin", "user_name": "Admin PG"}),
                        domain="testserver.local",
                        path="/",
                    )
                    r1 = await client.get("/admin/promocoes")
                    self.assertEqual(r1.status_code, 200)

                    class Csrf(HTMLParser):
                        token = None
                        def handle_starttag(self, tag, attrs):
                            d = dict(attrs)
                            if tag == "input" and d.get("name") == "csrf_token":
                                self.token = d["value"]

                    parser = Csrf()
                    parser.feed(r1.text)
                    r2 = await client.post(
                        "/admin/promocoes/salvar",
                        content=urlencode([
                            ("csrf_token", parser.token),
                            ("titulo", "Oferta PG Opção A"),
                            ("tipo_alvo", "SERVICO"),
                            ("tipo_desconto", "PRECO_FIXO"),
                            ("valor_beneficio", "28.00"),
                            ("servico_ids", "1"),
                            ("escopo_barbeiros", "TODOS"),
                            ("ativa", "0"),
                            ("ativa", "1"),
                            ("notificar_whatsapp", "0"),
                            ("notificar_whatsapp", "1"),
                        ]),
                        headers={"Content-Type": "application/x-www-form-urlencoded"},
                    )
                    self.assertEqual(r2.status_code, 303)

                    r3 = await client.get("/admin/promocoes")
                    self.assertEqual(r3.status_code, 200)
                    self.assertIn("Ver banner e legenda de hoje", r3.text)
                    self.assertIn('src="/admin/promocoes/banner-hoje.png"', r3.text)
                    self.assertIn("Oferta PG Opção A", r3.text)
                    self.assertNotIn("73994445566", r3.text)

                    r_banner = await client.get("/admin/promocoes/banner-hoje.png")
                    self.assertEqual(r_banner.status_code, 200)
                    self.assertEqual(r_banner.headers.get("content-type"), "image/png")
                    self.assertTrue(r_banner.content.startswith(b"\x89PNG\r\n\x1a\n"))

                    self.assertEqual((await client.get("/cliente/preferencias/ofertas")).status_code, 404)

        loop_mock.assert_not_called()
        wa_mock.assert_not_called()

        # 6) Remove config de teste e reverte 24 -> 22 tabelas íntegras
        async with self.sessions() as db:
            await db.execute(delete(PromocaoAlertaConfig))
            await db.commit()
        async with self.engine.begin() as conn:
            await reverter_24(conn, autorizado=True)
        async with self.engine.connect() as conn:
            await validar_instalacao(conn)
            self.assertEqual(len(await conn.run_sync(lambda c: inspect(c).get_table_names())), 22)
            self.assertIsNotNone(await conn.scalar(select(Promocao.id).where(Promocao.titulo == "Oferta PG Opção A")))


if __name__ == "__main__":
    infra.PostgreSQLValidationTests = AlertaDiario8003PostgreSQLTests
    raise SystemExit(infra.main())
