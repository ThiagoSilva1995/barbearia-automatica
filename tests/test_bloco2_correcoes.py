"""Testes automatizados do Bloco 2 — Cadastros, Config, Auditoria, Fuso, WhatsApp, Família Gap 0 e Frontend."""
from __future__ import annotations
from exclusoes_test_support import excluir_com_csrf

from datetime import date, datetime, time, timedelta
from decimal import Decimal
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

import httpx
import pytz
from sqlalchemy import select
from sqlalchemy.pool import NullPool
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

TZ_SP = pytz.timezone("America/Sao_Paulo")


class Bloco2CorrecoesTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self._tmpdir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.db_path = os.path.join(self._tmpdir.name, "bloco2.db")
        self.engine = create_async_engine(
            f"sqlite+aiosqlite:///{self.db_path}", echo=False, poolclass=NullPool
        )
        self.sessions = async_sessionmaker(self.engine, class_=AsyncSession, expire_on_commit=False)

        from app.database import Base
        import app.models  # noqa: F401
        from app.models.notificacao import Notificacao  # noqa: F401
        from app.models.auditoria import AuditoriaAgendamento  # noqa: F401
        from app.models.bloqueio import BloqueioHorario  # noqa: F401
        from app.models.fila_espera import FilaEspera  # noqa: F401
        from app.models.familia_agendamento import BaseFamilia

        # Habilita FK no SQLite para reproduzir IntegrityError real do PostgreSQL ao remover barbeiro.
        from sqlalchemy import event

        @event.listens_for(self.engine.sync_engine, "connect")
        def _fk_on(dbapi_conn, _):
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()

        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            await conn.run_sync(BaseFamilia.metadata.create_all)

        from app import main as app_main
        from app.database import get_db

        self.app = app_main.app

        async def _override_db():
            async with self.sessions() as s:
                try:
                    yield s
                    await s.commit()
                except Exception:
                    await s.rollback()
                    raise

        self.app.dependency_overrides[get_db] = _override_db

    async def asyncTearDown(self):
        self.app.dependency_overrides.clear()
        if hasattr(self.app.state, "familia_agendamentos"):
            delattr(self.app.state, "familia_agendamentos")
        await self.engine.dispose()
        self._tmpdir.cleanup()

    def _cookie_sessao(self, dados: dict) -> str:
        from itsdangerous import TimestampSigner
        import base64
        import json

        chave = os.getenv("SECRET_KEY", "sua_chave_secreta_forte_123")
        payload = base64.b64encode(json.dumps(dados).encode("utf-8"))
        return TimestampSigner(chave).sign(payload).decode("utf-8")

    async def _client(self, session_data: dict | None = None) -> httpx.AsyncClient:
        transport = httpx.ASGITransport(app=self.app)
        cookies = {"session": self._cookie_sessao(session_data)} if session_data else None
        return httpx.AsyncClient(transport=transport, base_url="http://test", cookies=cookies)

    async def test_01_remover_barbeiro_com_agendamento_passado_retorna_303_sem_500(self):
        from app.models import Agendamento, Barbeiro, Cliente

        async with self.sessions() as db:
            b = Barbeiro(nome="Thales", telefone="73999990000")
            c = Cliente(nome="Joao", telefone="5573999990001", data_nascimento=date(1990, 1, 1))
            db.add_all([b, c])
            await db.flush()
            db.add(Agendamento(
                cliente_id=c.id, barbeiro_id=b.id,
                data=date(2025, 1, 10), hora=time(10, 0), pago=True, duracao_minutos=30,
            ))
            await db.commit()
            barbeiro_id = b.id

        async with await self._client({"is_logged": True, "user_role": "admin"}) as client:
            r = await excluir_com_csrf(client,f"/remover-barbeiro/{barbeiro_id}")

        self.assertEqual(r.status_code, 303)
        self.assertIn("/cadastrar-barbeiro?erro=", r.headers["location"])
        async with self.sessions() as db:
            self.assertIsNotNone(await db.get(Barbeiro, barbeiro_id))

    async def test_02_cadastros_validacoes_servico_produto_barbeiro_e_editar_invalido(self):
        async with await self._client({"is_logged": True, "user_role": "admin"}) as client:
            r_abc = await client.get("/servicos?editar=abc")
            self.assertEqual(r_abc.status_code, 200)

            r_serv_neg = await client.post(
                "/servicos", data={"nome": "Corte", "preco": "-10", "duracao_minutos": "30"}
            )
            self.assertEqual(r_serv_neg.status_code, 303)
            self.assertIn("erro=", r_serv_neg.headers["location"])

            r_serv_dur_neg = await client.post(
                "/servicos", data={"nome": "Corte Neg", "preco": "30", "duracao_minutos": "-10"}
            )
            self.assertEqual(r_serv_dur_neg.status_code, 303)
            self.assertIn("erro=", r_serv_dur_neg.headers["location"])

            r_serv_nan = await client.post(
                "/servicos", data={"nome": "Corte NaN", "preco": "NaN", "duracao_minutos": "30"}
            )
            self.assertEqual(r_serv_nan.status_code, 303)
            self.assertIn("erro=", r_serv_nan.headers["location"])

            r_prod_neg = await client.post(
                "/produtos", data={"nome": "Pomada", "preco": "20", "estoque": "-5"}
            )
            self.assertEqual(r_prod_neg.status_code, 303)
            self.assertIn("erro=", r_prod_neg.headers["location"])

            r_prod_get = await client.get("/produtos?erro=Erro+visivel")
            self.assertEqual(r_prod_get.status_code, 200)
            self.assertIn("Erro visivel", r_prod_get.text)

            r_barb_vazio = await client.post(
                "/cadastrar-barbeiro/salvar", data={"nome": "   ", "telefone": ""}
            )
            self.assertEqual(r_barb_vazio.status_code, 303)
            self.assertIn("erro=", r_barb_vazio.headers["location"])

    async def test_03_admin_config_rejeita_senha_vazia_preserva_intervalo_e_sem_none(self):
        from app.models.configuracao import Configuracao

        async with self.sessions() as db:
            db.add(Configuracao(
                nome_fantasia="Barbearia Teste",
                telefone_barbearia=None,
                endereco=None,
                intervalo_minutos=45,
                admin_senha="senha_segura_atual",
            ))
            await db.commit()

        async with await self._client({"is_logged": True, "user_role": "admin"}) as client:
            r_get = await client.get("/admin/configuracoes")
            self.assertEqual(r_get.status_code, 200)
            self.assertNotIn('value="None"', r_get.text)

            r_save = await client.post(
                "/admin/configuracoes/salvar",
                data={"nome_fantasia": "Barbearia Nova", "telefone_barbearia": "73999990000"},
            )
            self.assertEqual(r_save.status_code, 303)

            r_pwd = await client.post(
                "/admin/perfil/trocar_senha",
                data={
                    "senha_atual": "senha_segura_atual",
                    "nova_senha": "   ",
                    "confirmar_senha": "   ",
                },
            )
            self.assertEqual(r_pwd.status_code, 303)
            self.assertIn("erro=", r_pwd.headers["location"])

        async with self.sessions() as db:
            cfg = (await db.execute(select(Configuracao).limit(1))).scalars().first()
            self.assertEqual(cfg.intervalo_minutos, 45)
            self.assertEqual(cfg.admin_senha, "senha_segura_atual")

    async def test_04_auditoria_bloqueia_path_traversal_e_grava_snapshot_na_remocao(self):
        from app.models import Agendamento, Barbeiro, Cliente, Servico
        from app.models.auditoria import AuditoriaAgendamento

        async with self.sessions() as db:
            b = Barbeiro(nome="Thales", telefone="73999990000")
            c = Cliente(nome="Maria", telefone="5573999990002", data_nascimento=date(1992, 2, 2))
            s = Servico(nome="Corte", preco=Decimal("40.00"), duracao_minutos=30)
            db.add_all([b, c, s])
            await db.flush()
            a = Agendamento(
                cliente_id=c.id, barbeiro_id=b.id,
                data=date(2030, 5, 10), hora=time(10, 0), pago=False, duracao_minutos=30,
            )
            a.servicos = [s]
            db.add(a)
            await db.commit()
            agd_id = a.id

        async with await self._client({"is_logged": True, "user_role": "admin"}) as client:
            r_bad = await client.get("/auditoria/download/..%2Fmain")
            self.assertIn(r_bad.status_code, (400, 404))
            r_dot = await client.get("/auditoria/download/..app")
            self.assertEqual(r_dot.status_code, 400)
            r_other = await client.get("/auditoria/download/secrets")
            self.assertEqual(r_other.status_code, 400)

            r_rem = await excluir_com_csrf(client,f"/remover-agendamento/{agd_id}")
            self.assertEqual(r_rem.status_code, 303)
            self.assertIn("msg=removido", r_rem.headers["location"])

        async with self.sessions() as db:
            auds = (await db.execute(
                select(AuditoriaAgendamento).where(AuditoriaAgendamento.acao == "removido")
            )).scalars().all()
            self.assertEqual(len(auds), 1)
            self.assertEqual(auds[0].agendamento_id, agd_id)
            self.assertEqual(auds[0].cliente_nome, "Maria")
            self.assertEqual(auds[0].barbeiro_nome, "Thales")
            self.assertEqual(auds[0].servicos[0]["nome"], "Corte")

    async def test_05_whatsapp_normalizacao_ddd55_0055_e_contrato_preservado(self):
        from app.services.whatsapp_service import _normalizar_telefone_envio

        self.assertEqual(_normalizar_telefone_envio("55999998888"), "5555999998888")
        self.assertEqual(_normalizar_telefone_envio("(55) 99999-8888"), "5555999998888")
        self.assertEqual(_normalizar_telefone_envio("005573999998888"), "5573999998888")
        self.assertEqual(_normalizar_telefone_envio("073999998888"), "5573999998888")
        self.assertEqual(_normalizar_telefone_envio("5500000000001"), "5500000000001")

    async def test_06_api_agendamentos_hoje_usa_fuso_sao_paulo(self):
        from app.models import Agendamento, Barbeiro, Cliente
        from app.routers import api_agendamentos

        hoje_sp = datetime.now(TZ_SP).date()
        async with self.sessions() as db:
            b = Barbeiro(nome="Thales", telefone="73999990000")
            c = Cliente(nome="Carlos", telefone="5573999990003", data_nascimento=date(1993, 3, 3))
            db.add_all([b, c])
            await db.flush()
            db.add(Agendamento(
                cliente_id=c.id, barbeiro_id=b.id, data=hoje_sp,
                hora=time(15, 0), pago=False, duracao_minutos=30,
            ))
            await db.commit()

        self.assertEqual(str(api_agendamentos.tz_br), "America/Sao_Paulo")
        async with await self._client({"is_logged": True, "user_role": "admin"}) as client:
            r = await client.get("/api/agendamentos/hoje")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.json()), 1)

    async def test_07_edicao_cliente_agendamento_em_familia_gap_zero_permitida(self):
        from app.models import Agendamento, Barbeiro, Cliente, Configuracao, Servico
        from app.models.familia_agendamento import AgendamentoGrupo, AgendamentoGrupoItem
        from app.routers import cliente_publico

        # Data futura (segunda-feira)
        data_futura = date(2030, 1, 7)
        async with self.sessions() as db:
            db.add(Configuracao(
                nome_fantasia="Barbearia",
                horario_inicio_manha="08:00",
                horario_fim_manha="12:00",
                horario_inicio_tarde="14:00",
                horario_fim_tarde="18:00",
            ))
            b = Barbeiro(nome="Thales", telefone="73999990000")
            s1 = Servico(nome="Corte", preco=Decimal("40.00"), duracao_minutos=30)
            s2 = Servico(nome="Corte Rapido", preco=Decimal("35.00"), duracao_minutos=20)
            c_pai = Cliente(nome="Pai", telefone="5573999990010", data_nascimento=date(1985, 4, 1))
            c_outro = Cliente(nome="Terceiro", telefone="5573999990011", data_nascimento=date(1986, 4, 1))
            db.add_all([b, s1, s2, c_pai, c_outro])
            await db.flush()

            # Grupo familiar em sequência: Pai 09:00-09:30 + Filho 09:30-10:00 (gap 0)
            a_pai = Agendamento(
                cliente_id=c_pai.id, barbeiro_id=b.id, data=data_futura,
                hora=time(9, 0), pago=False, duracao_minutos=30,
            )
            a_pai.servicos = [s1]
            a_filho = Agendamento(
                cliente_id=c_pai.id, barbeiro_id=b.id, data=data_futura,
                hora=time(9, 30), pago=False, duracao_minutos=30,
            )
            a_filho.servicos = [s1]
            # Outro cliente às 10:10-10:40
            a_outro = Agendamento(
                cliente_id=c_outro.id, barbeiro_id=b.id, data=data_futura,
                hora=time(10, 10), pago=False, duracao_minutos=30,
            )
            a_outro.servicos = [s1]
            db.add_all([a_pai, a_filho, a_outro])
            await db.flush()

            grupo = AgendamentoGrupo(cliente_id=c_pai.id)
            db.add(grupo)
            await db.flush()
            db.add_all([
                AgendamentoGrupoItem(grupo_id=grupo.id, agendamento_id=a_pai.id, nome_atendido="Pai", ordem=1),
                AgendamentoGrupoItem(grupo_id=grupo.id, agendamento_id=a_filho.id, nome_atendido="Filho", ordem=2),
            ])
            await db.commit()
            pai_id, b_id, s2_id, c_pai_id = a_pai.id, b.id, s2.id, c_pai.id

        self.app.state.familia_agendamentos = True
        sessao_cli = {"cliente_id": c_pai_id, "cliente_nome": "Pai", "cliente_autenticado": True}
        with patch.object(cliente_publico, "enviar_notificacoes_alteracao", new=AsyncMock()):
            async with await self._client(sessao_cli) as client:
                # 1) Consulta dinâmica deve incluir 09:00 mesmo com Filho colado às 09:30!
                r_disp = await client.get(
                    f"/cliente/editar/{pai_id}/horarios-disponiveis",
                    params={"data": data_futura.isoformat(), "barbeiro": str(b_id), "servico": str(s2_id)},
                )
                self.assertEqual(r_disp.status_code, 200, r_disp.text)
                self.assertIn("09:00", r_disp.json()["horarios_disponiveis"])

                # 2) Editar Pai mantendo 09:00 (trocando para serviço de 20min) deve passar!
                r_ok = await client.post(
                    f"/cliente/editar/{pai_id}",
                    data={
                        "data": data_futura.isoformat(),
                        "hora": "09:00",
                        "barbeiro": str(b_id),
                        "servico": str(s2_id),
                    },
                )
                self.assertEqual(r_ok.status_code, 303)
                self.assertIn("msg=", r_ok.headers["location"])

                # 3) Tentar sobrepor o Filho às 09:20 (09:20-09:40 sobrepõe 09:30-10:00) deve bloquear!
                r_conflito = await client.post(
                    f"/cliente/editar/{pai_id}",
                    data={
                        "data": data_futura.isoformat(),
                        "hora": "09:20",
                        "barbeiro": str(b_id),
                        "servico": str(s2_id),
                    },
                )
                self.assertEqual(r_conflito.status_code, 303)
                self.assertIn("erro=", r_conflito.headers["location"])

    async def test_08_familia_duracoes_extremas_422_e_nome_espacos_sem_indexerror(self):
        from app.services.familia_agendamento_service import (
            formatar_confirmacao_grupo_cliente,
            formatar_lembrete_grupo_cliente,
        )
        from app.routers import familia_agendamentos
        from app.models import Barbeiro, Cliente

        itens = [{
            "nome_atendido": "Filho",
            "data": date(2030, 1, 7),
            "hora": time(9, 0),
            "barbeiro_nome": "Thales",
            "servicos_nomes": ["Corte"],
        }]
        msg1 = formatar_confirmacao_grupo_cliente("   ", itens, "Barbearia")
        msg2 = formatar_lembrete_grupo_cliente("   ", "24h", itens)
        self.assertIn("Olá, *Cliente*", msg1)
        self.assertIn("Olá, *Cliente*", msg2)

        async with self.sessions() as db:
            b = Barbeiro(nome="Thales", telefone="73999990000")
            c = Cliente(nome="Cliente", telefone="5573999990099", data_nascimento=date(1990, 1, 1))
            db.add_all([b, c])
            await db.commit()
            b_id, c_id = b.id, c.id

        # Registra temporariamente router de família se não estiver montado
        if not any(getattr(r, "path", "") == "/cliente/agendar/horarios-grupo" for r in self.app.routes):
            self.app.include_router(familia_agendamentos.router)

        sessao_cli = {"cliente_id": c_id, "cliente_nome": "Cliente", "cliente_autenticado": True}
        async with await self._client(sessao_cli) as client:
            r = await client.get(
                "/cliente/agendar/horarios-grupo",
                params={"data": "2030-01-07", "barbeiro_id": str(b_id), "duracoes": "1500000000"},
            )
        self.assertEqual(r.status_code, 422)

    async def test_09_frontend_destaque_mobile_e_sessao_expirada(self):
        html_agenda = Path("app/templates/agendamentos/agendamentos.html").read_text(encoding="utf-8")
        self.assertIn("agendamento-card-", html_agenda)
        self.assertIn("offsetParent !== null", html_agenda)

        js_fam = Path("app/static/js/familia_agendamentos.js").read_text(encoding="utf-8")
        self.assertIn("sessaoExpiradaResposta", js_fam)

        js_not = Path("app/static/js/notificacoes.js").read_text(encoding="utf-8")
        self.assertIn("visibilityState", js_not)
        self.assertIn("sessionStorage", js_not)
        self.assertIn("Number.isNaN(data.getTime())", js_not)


if __name__ == "__main__":
    unittest.main()
