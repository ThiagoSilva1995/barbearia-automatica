"""Testes automatizados do Bloco 1 — Estabilidade Crítica (SQLite descartável, WhatsApp 100% simulado)."""
from __future__ import annotations

import asyncio
from datetime import date, datetime, time, timedelta
from decimal import Decimal
import io
import os
from pathlib import Path
import tempfile
import time as monotonic_time
import unittest
from unittest.mock import AsyncMock, patch

import httpx
from jinja2 import Environment, FileSystemLoader
import pytz
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

TZ_SP = pytz.timezone("America/Sao_Paulo")


class _FakeRequest:
    def __init__(self, session=None):
        self.session = session or {}
        self.query_params = {}
        self.url = type("URL", (), {"path": "/cliente/agendar"})()


class Bloco1EstabilidadeTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self._tmpdir.name, "bloco1.db")
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{self.db_path}", echo=False)
        self.sessions = async_sessionmaker(self.engine, class_=AsyncSession, expire_on_commit=False)

        from app.database import Base
        import app.models  # noqa: F401
        from app.models.notificacao import Notificacao  # noqa: F401
        from app.models.auditoria import AuditoriaAgendamento  # noqa: F401
        from app.models.bloqueio import BloqueioHorario  # noqa: F401
        from app.models.fila_espera import FilaEspera  # noqa: F401
        from app.models.alerta_diario_promocao import BaseAlertaDiario
        from app.models.alerta_repescagem_promocao import BaseRepescagemPromocao
        from app.models.familia_agendamento import BaseFamilia
        from app.models.promocao import BasePromocoes

        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            await conn.run_sync(BasePromocoes.metadata.create_all)
            await conn.run_sync(BaseAlertaDiario.metadata.create_all)
            await conn.run_sync(BaseFamilia.metadata.create_all)
            await conn.run_sync(BaseRepescagemPromocao.metadata.create_all)

    async def asyncTearDown(self):
        from app.services.whatsapp_service import aguardar_envios_background

        await aguardar_envios_background(timeout=2.0)
        await self.engine.dispose()
        self._tmpdir.cleanup()

    async def test_01_reminder_falha_no_primeiro_nao_causa_missing_greenlet_no_segundo(self):
        from app.models import Agendamento, Barbeiro, Cliente, Servico
        from app.services import reminder_service

        agora = datetime.now(TZ_SP)
        alvo = agora + timedelta(minutes=60)
        async with self.sessions() as db:
            b = Barbeiro(nome="Thales", telefone="73999990000")
            s = Servico(nome="Corte", preco=Decimal("40.00"), duracao_minutos=30)
            c1 = Cliente(nome="Cliente Um", telefone="73999990001", data_nascimento=date(1990, 5, 10))
            c2 = Cliente(nome="Cliente Dois", telefone="73999990002", data_nascimento=date(1992, 6, 15))
            db.add_all([b, s, c1, c2])
            await db.flush()
            a1 = Agendamento(
                cliente_id=c1.id, barbeiro_id=b.id, data=alvo.date(),
                hora=alvo.time().replace(second=0, microsecond=0),
                pago=False, duracao_minutos=30,
            )
            a1.servicos = [s]
            a2 = Agendamento(
                cliente_id=c2.id, barbeiro_id=b.id, data=alvo.date(),
                hora=(alvo + timedelta(minutes=1)).time().replace(second=0, microsecond=0),
                pago=False, duracao_minutos=30,
            )
            a2.servicos = [s]
            db.add_all([a1, a2])
            await db.commit()
            id1, id2 = a1.id, a2.id

        # 1º envio falha (False), 2º sucede (True): não pode ocorrer MissingGreenlet no 2º!
        sender = AsyncMock(side_effect=[False, True])
        with patch.object(reminder_service, "enviar_mensagem_automatica", new=sender):
            async with self.sessions() as db:
                await reminder_service.verificar_e_enviar_lembretes_agendamento(db)

        self.assertEqual(sender.await_count, 2)
        async with self.sessions() as db:
            r1 = await db.get(Agendamento, id1)
            r2 = await db.get(Agendamento, id2)
            self.assertFalse(r1.lembrete_1h_enviado)
            self.assertTrue(r2.lembrete_1h_enviado)

    async def test_02_reminder_adiado_quando_whatsapp_desconectado(self):
        from app.models import Agendamento, Barbeiro, Cliente, Servico
        from app.services import reminder_service

        agora = datetime.now(TZ_SP)
        alvo = agora + timedelta(minutes=30)
        async with self.sessions() as db:
            b = Barbeiro(nome="Thales", telefone="73999990000")
            s = Servico(nome="Corte", preco=Decimal("40.00"), duracao_minutos=30)
            c = Cliente(nome="Cliente Tres", telefone="73999990003", data_nascimento=date(1991, 1, 1))
            db.add_all([b, s, c])
            await db.flush()
            a = Agendamento(
                cliente_id=c.id, barbeiro_id=b.id, data=alvo.date(),
                hora=alvo.time().replace(second=0, microsecond=0),
                pago=False, duracao_minutos=30,
            )
            a.servicos = [s]
            db.add(a)
            await db.commit()
            agd_id = a.id

        sender = AsyncMock(return_value=True)
        offline = AsyncMock(return_value=False)
        online = AsyncMock(return_value=True)

        with patch.object(reminder_service, "enviar_mensagem_automatica", new=sender):
            async with self.sessions() as db:
                await reminder_service.verificar_e_enviar_lembretes_agendamento(
                    db, verificar_conexao_fn=offline
                )
            self.assertEqual(sender.await_count, 0)

            async with self.sessions() as db:
                await reminder_service.verificar_e_enviar_lembretes_agendamento(
                    db, verificar_conexao_fn=online
                )
            self.assertEqual(sender.await_count, 1)

        async with self.sessions() as db:
            a = await db.get(Agendamento, agd_id)
            self.assertTrue(a.lembrete_30min_enviado)

    async def test_03_enviar_parabens_painel_nao_dispara_whatsapp_em_get(self):
        from app.models import Cliente
        from app.services import whatsapp_service

        hoje = datetime.now(TZ_SP).date()
        async with self.sessions() as db:
            c = Cliente(
                nome="Aniversariante Hoje",
                telefone="5573999991111",
                data_nascimento=date(1995, hoje.month, hoje.day),
                parabens_enviado=False,
            )
            db.add(c)
            await db.commit()

            sender = AsyncMock(return_value=True)
            with patch.object(whatsapp_service, "enviar_mensagem_automatica", new=sender):
                r1 = await whatsapp_service.enviar_parabens_aniversariantes(db, [c])
                r2 = await whatsapp_service.enviar_parabens_aniversariantes(db, [c])

        self.assertEqual(sender.await_count, 0)
        self.assertEqual(len(r1), 1)
        self.assertEqual(r1[0]["status"], "pendente_manual")
        self.assertIn("https://wa.me/", r1[0]["link"])
        self.assertEqual(len(r2), 1)

    async def test_04_whatsapp_background_nao_trava_requisicao_lenta(self):
        from app.services import whatsapp_service

        concluido = asyncio.Event()

        async def _envio_lento(tel: str, msg: str) -> bool:
            await asyncio.sleep(0.35)
            concluido.set()
            return True

        inicio = monotonic_time.monotonic()
        with patch.object(whatsapp_service, "enviar_mensagem_automatica", new=_envio_lento):
            await whatsapp_service.agendar_envios_em_lote(
                [("5573999992222", "Teste rápido")], aguardar_ate=0.05
            )
            duracao = monotonic_time.monotonic() - inicio
            # Não deve bloquear os 0.35s da API externa.
            self.assertLess(duracao, 0.25)
            await whatsapp_service.aguardar_envios_background(timeout=2.0)

        self.assertTrue(concluido.is_set())

    async def test_05_health_liveness_e_readiness_ok_e_503(self):
        from app import main as app_main

        transport = httpx.ASGITransport(app=app_main.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            r_live = await client.get("/health")
            self.assertEqual(r_live.status_code, 200)
            self.assertEqual(r_live.json()["status"], "healthy")

            with patch.object(app_main, "AsyncSessionLocal", new=self.sessions):
                r_ready = await client.get("/health/ready")
            self.assertEqual(r_ready.status_code, 200)
            self.assertEqual(r_ready.json()["database"], "ok")

            class _BrokenSession:
                async def __aenter__(self):
                    raise RuntimeError("db offline")

                async def __aexit__(self, *args):
                    return False

            with patch.object(app_main, "AsyncSessionLocal", new=lambda: _BrokenSession()):
                r_fail = await client.get("/health/ready")
            self.assertEqual(r_fail.status_code, 503)
            self.assertEqual(r_fail.json()["database"], "error")

    async def test_06_banner_async_com_valor_extremo_e_cache_lru(self):
        from PIL import Image
        from app.services import banner_promocoes_service as bs

        promo_extrema = {
            "titulo": "Promoção Teste Valor Extremo",
            "descricao": "Validação de composite seguro sem coordenada negativa",
            "tipo_desconto": "PRECO_FIXO",
            "valor_beneficio": Decimal("999999999999999.99"),
            "alvos": ["Corte Especial"],
            "barbeiros": ["Thales"],
            "hora_inicio": time(8, 0),
            "hora_fim": time(18, 0),
        }
        png1 = await bs.gerar_banner_promocoes_png_async(
            "Barbearia do Thales", date(2026, 12, 3), [promo_extrema]
        )
        png2 = await bs.gerar_banner_promocoes_png_async(
            "Barbearia do Thales", date(2026, 12, 3), [promo_extrema]
        )
        self.assertEqual(png1, png2)
        with Image.open(io.BytesIO(png1)) as img:
            self.assertEqual(img.size, (1080, 1080))

    async def test_07_alerta_diario_stop_event_e_rodada1_registrada_no_primeiro_envio(self):
        from app.models import Cliente, Configuracao, Servico
        from app.models.alerta_repescagem_promocao import PromocaoAlertaEnviadaDia
        from app.models.alerta_diario_promocao import PromocaoAlertaDiario
        from app.models.promocao import Promocao, promocao_servicos
        from app.services.alerta_diario_promocoes_service import executar_disparo_diario
        from app.services.resultado_whatsapp import EstadoEnvioWhatsApp, ResultadoEnvioWhatsApp

        hoje = date(2026, 12, 3)
        async with self.sessions() as db:
            db.add(Configuracao(nome_fantasia="Barbearia Teste", admin_senha="x"))
            s = Servico(nome="Corte", preco=Decimal("40.00"), duracao_minutos=30)
            db.add(s)
            await db.flush()
            p = Promocao(
                chave="promo-stop-1",
                titulo="Corte Relâmpago",
                tipo_alvo="SERVICO",
                tipo_desconto="PRECO_FIXO",
                valor_beneficio=Decimal("25.00"),
                ativa=True,
                data_inicio=hoje,
                data_fim=hoje,
            )
            db.add(p)
            await db.flush()
            await db.execute(promocao_servicos.insert().values(promocao_id=p.id, servico_id=s.id))
            db.add_all([
                Cliente(nome="C1", telefone="5573999910001", data_nascimento=date(1990, 1, 1)),
                Cliente(nome="C2", telefone="5573999910002", data_nascimento=date(1991, 1, 1)),
                Cliente(nome="C3", telefone="5573999910003", data_nascimento=date(1992, 1, 1)),
            ])
            await db.commit()

        stop_event = asyncio.Event()
        chamadas = []

        async def _enviar_e_parar(tel: str, msg: str):
            chamadas.append(tel)
            stop_event.set()
            return ResultadoEnvioWhatsApp(EstadoEnvioWhatsApp.ACEITO, status_http=201)

        resumo = await executar_disparo_diario(
            self.sessions,
            enviar_fn=_enviar_e_parar,
            relogio=lambda: TZ_SP.localize(datetime(2026, 12, 3, 8, 5)),
            espacamento_segundos=0.0,
            habilitar_repescagem_10h=True,
            stop_event=stop_event,
        )

        self.assertEqual(len(chamadas), 1)
        self.assertEqual(resumo["enviados"], 1)
        self.assertEqual(resumo["motivo"], "interrompido")

        async with self.sessions() as db:
            envios = (await db.execute(select(PromocaoAlertaDiario))).scalars().all()
            self.assertEqual(len(envios), 1)
            self.assertEqual(envios[0].estado, "aceito_api")
            r1 = (await db.execute(select(PromocaoAlertaEnviadaDia))).scalars().all()
            self.assertEqual(len(r1), 1)
            self.assertEqual(r1[0].rodada, 1)

    async def test_08_whatsapp_telefone_none_nao_dispara_typeerror(self):
        from app.services import whatsapp_service
        from app.services.resultado_whatsapp import EstadoEnvioWhatsApp

        r1 = await whatsapp_service.enviar_mensagem_detalhada(None, "teste")
        r2 = await whatsapp_service.enviar_imagem_detalhada(None, b"png", "legenda")
        self.assertEqual(r1.estado, EstadoEnvioWhatsApp.REJEITADO)
        self.assertEqual(r1.codigo_erro, "erro_inesperado")
        self.assertEqual(r2.estado, EstadoEnvioWhatsApp.REJEITADO)
        self.assertEqual(r2.codigo_erro, "erro_inesperado")

    async def test_09_templates_base_cliente_e_admin_renderizam_com_nome_espacos(self):
        env = Environment(loader=FileSystemLoader("app/templates"))
        tpl_cli = env.get_template("cliente/base_cliente.html")
        html_cli = tpl_cli.render(request=_FakeRequest({"cliente_id": 1, "cliente_nome": "   "}))
        self.assertIn("Olá, Cliente", html_cli)
        self.assertIn("data-em-envio", html_cli)
        self.assertIn("pageshow", html_cli)

        tpl_adm = env.get_template("base.html")
        html_adm = tpl_adm.render(request=_FakeRequest({"is_logged": True, "user_role": "admin"}))
        self.assertIn("e.defaultPrevented", html_adm)
        self.assertIn("pageshow", html_adm)

        js_familia = Path("app/static/js/familia_agendamentos.js").read_text(encoding="utf-8")
        self.assertEqual(js_familia.count("let navegando = false;"), 2)
        self.assertEqual(js_familia.count("if (!navegando)"), 2)
        self.assertEqual(js_familia.count("addEventListener('pageshow'"), 2)

    async def test_10_repescagem_10h_stop_event_e_retomada_completa_destinatarios(self):
        from app.models import Cliente, Configuracao, Servico
        from app.models.alerta_diario_promocao import PromocaoAlertaDiario
        from app.models.alerta_repescagem_promocao import (
            PromocaoAlertaEnviadaDia,
            PromocaoAlertaRepescagem,
        )
        from app.models.promocao import Promocao, promocao_servicos
        from app.services.alerta_diario_promocoes_service import executar_disparo_diario
        from app.services.resultado_whatsapp import EstadoEnvioWhatsApp, ResultadoEnvioWhatsApp

        hoje = date(2026, 12, 3)
        async with self.sessions() as db:
            db.add(Configuracao(nome_fantasia="Barbearia Teste", admin_senha="x"))
            s1 = Servico(nome="Corte", preco=Decimal("40.00"), duracao_minutos=30)
            s2 = Servico(nome="Barba", preco=Decimal("30.00"), duracao_minutos=20)
            db.add_all([s1, s2])
            await db.flush()
            p1 = Promocao(
                chave="promo-r1-stop",
                titulo="Corte Manhã",
                tipo_alvo="SERVICO",
                tipo_desconto="PRECO_FIXO",
                valor_beneficio=Decimal("25.00"),
                ativa=True,
                data_inicio=hoje,
                data_fim=hoje,
            )
            p2 = Promocao(
                chave="promo-r2-stop",
                titulo="Barba Relâmpago 09h",
                tipo_alvo="SERVICO",
                tipo_desconto="PRECO_FIXO",
                valor_beneficio=Decimal("18.00"),
                ativa=True,
                data_inicio=hoje,
                data_fim=hoje,
            )
            db.add_all([p1, p2])
            await db.flush()
            await db.execute(promocao_servicos.insert().values(promocao_id=p1.id, servico_id=s1.id))
            await db.execute(promocao_servicos.insert().values(promocao_id=p2.id, servico_id=s2.id))
            db.add_all([
                Cliente(nome="C1", telefone="5573999920001", data_nascimento=date(1990, 1, 1)),
                Cliente(nome="C2", telefone="5573999920002", data_nascimento=date(1991, 1, 1)),
                Cliente(nome="C3", telefone="5573999920003", data_nascimento=date(1992, 1, 1)),
            ])
            # Simula Rodada 1 já concluída para todos os 3 clientes às 08:00 só com p1
            db.add_all([
                PromocaoAlertaDiario(data_envio=hoje, telefone_canonico="5573999920001", estado="aceito_api", qtd_promocoes=1),
                PromocaoAlertaDiario(data_envio=hoje, telefone_canonico="5573999920002", estado="aceito_api", qtd_promocoes=1),
                PromocaoAlertaDiario(data_envio=hoje, telefone_canonico="5573999920003", estado="aceito_api", qtd_promocoes=1),
                PromocaoAlertaEnviadaDia(data_envio=hoje, promocao_id=p1.id, rodada=1),
            ])
            await db.commit()

        # 1ª chamada às 10:00 via executar_disparo_diario (caminho principal com R1 já concluída):
        # interrompe após o 1º destinatário via stop_event.
        stop_event = asyncio.Event()
        enviados_r2 = []

        async def _enviar_r2_interrompe(tel: str, msg: str):
            enviados_r2.append(tel)
            stop_event.set()
            return ResultadoEnvioWhatsApp(EstadoEnvioWhatsApp.ACEITO, status_http=201)

        res1 = await executar_disparo_diario(
            self.sessions,
            enviar_fn=_enviar_r2_interrompe,
            relogio=lambda: TZ_SP.localize(datetime(2026, 12, 3, 10, 0)),
            espacamento_segundos=0.0,
            habilitar_repescagem_10h=True,
            stop_event=stop_event,
        )
        self.assertEqual(res1["repescagem_10h"]["motivo"], "interrompido")
        self.assertEqual(res1["repescagem_10h"]["enviados"], 1)
        self.assertEqual(len(enviados_r2), 1)

        # 2ª chamada às 10:02 (retomada após reinício): deve completar os 2 clientes restantes!
        async def _enviar_r2_normal(tel: str, msg: str):
            enviados_r2.append(tel)
            return ResultadoEnvioWhatsApp(EstadoEnvioWhatsApp.ACEITO, status_http=201)

        res2 = await executar_disparo_diario(
            self.sessions,
            enviar_fn=_enviar_r2_normal,
            relogio=lambda: TZ_SP.localize(datetime(2026, 12, 3, 10, 2)),
            espacamento_segundos=0.0,
            habilitar_repescagem_10h=True,
        )
        self.assertEqual(res2["repescagem_10h"]["motivo"], "concluido")
        self.assertEqual(res2["repescagem_10h"]["enviados"], 2)
        self.assertEqual(len(enviados_r2), 3)
        self.assertEqual(len(set(enviados_r2)), 3)

        # 3ª chamada às 10:05: todos já receberam -> sem_novidades_10h e zero envios extras.
        res3 = await executar_disparo_diario(
            self.sessions,
            enviar_fn=_enviar_r2_normal,
            relogio=lambda: TZ_SP.localize(datetime(2026, 12, 3, 10, 5)),
            espacamento_segundos=0.0,
            habilitar_repescagem_10h=True,
        )
        self.assertEqual(res3["repescagem_10h"]["motivo"], "sem_novidades_10h")
        self.assertEqual(len(enviados_r2), 3)

        async with self.sessions() as db:
            rows = (await db.execute(select(PromocaoAlertaRepescagem))).scalars().all()
            self.assertEqual(len(rows), 3)
            self.assertTrue(all(r.estado == "aceito_api" for r in rows))

    async def test_11_agenda_get_filtra_aniversariantes_com_extract_e_sem_spam(self):
        from app import main as app_main
        from app.core.auth import require_staff_page
        from app.database import get_db
        from app.models import Cliente
        from app.services import whatsapp_service

        hoje = datetime.now(TZ_SP).date()
        outro_dia = hoje + timedelta(days=3)
        async with self.sessions() as db:
            db.add_all([
                Cliente(
                    nome="Aniv Hoje",
                    telefone="5573999930001",
                    data_nascimento=date(1990, hoje.month, hoje.day),
                    parabens_enviado=False,
                ),
                Cliente(
                    nome="Outro Dia",
                    telefone="5573999930002",
                    data_nascimento=date(1990, outro_dia.month, outro_dia.day),
                    parabens_enviado=False,
                ),
            ])
            await db.commit()

        async def _override_db():
            async with self.sessions() as s:
                yield s

        app_main.app.dependency_overrides[get_db] = _override_db
        app_main.app.dependency_overrides[require_staff_page] = lambda: "admin"
        try:
            sender = AsyncMock(return_value=True)
            transport = httpx.ASGITransport(app=app_main.app)
            with patch.object(whatsapp_service, "enviar_mensagem_automatica", new=sender):
                async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                    r1 = await client.get("/agendamentos")
                    r2 = await client.get("/agendamentos")
            self.assertEqual(r1.status_code, 200)
            self.assertEqual(r2.status_code, 200)
            self.assertIn("Aniv Hoje", r1.text)
            self.assertNotIn("Outro Dia", r1.text)
            self.assertEqual(sender.await_count, 0)
        finally:
            app_main.app.dependency_overrides.clear()


if __name__ == "__main__":
    unittest.main()
