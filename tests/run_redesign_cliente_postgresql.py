r"""Validação do Redesign da Área do Cliente em PostgreSQL 15 descartável (tmpfs/loopback).

Executar da raiz:
    .\.venv\compat311\Scripts\python.exe -X utf8 -B tests/run_redesign_cliente_postgresql.py

Reaproveita integralmente o isolamento de `tests/run_postgresql_validation.py`:
- Container descartável `postgres:15-alpine` com `--pull=never` e `--tmpfs`;
- Porta publicada apenas em `127.0.0.1` e limpeza garantida pelo label exclusivo;
- WhatsApp simulado, HTTP externo bloqueado e nenhum banco persistente em uso.
"""

import datetime as dt
from decimal import Decimal
import importlib
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import patch
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import run_postgresql_validation as infra  # noqa: E402

OriginalCase = infra.PostgreSQLValidationTests


class RedesignClientePostgreSQLTests(unittest.IsolatedAsyncioTestCase):
    remove_schema = OriginalCase.remove_schema

    async def asyncSetUp(self):
        await OriginalCase.asyncSetUp(self)
        from app.models.configuracao import Configuracao

        async with self.sessions() as db:
            db.add(Configuracao(admin_senha="senha-admin-ficticia-pg"))
            await db.commit()

    async def _novo_cliente_http(self):
        import httpx

        client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=infra.STATE["app"]),
            base_url="http://testserver",
            follow_redirects=False,
        )
        self.addAsyncCleanup(client.aclose)
        return client

    async def _autenticar_cliente(self, client, telefone: str, ano_nascimento: str):
        resp = await client.post(
            "/cliente/acessar",
            data={"telefone": telefone, "data_nascimento": ano_nascimento},
        )
        self.assertEqual(resp.status_code, 303)
        self.assertEqual(resp.headers["location"], "/cliente/meus-agendamentos")

    async def test_migracao_servicos_midia_preserva_registros_e_e_idempotente(self):
        from sqlalchemy import select, text
        from sqlalchemy.ext.asyncio import async_sessionmaker
        from app.models.servico import Servico

        migrar_mod = importlib.import_module("migrar_servicos_midia")

        legacy_schema = "agenda_teste_" + uuid.uuid4().hex

        async def _drop_legacy_schema():
            async with self.bootstrap.begin() as conn:
                await conn.execute(text(f'DROP SCHEMA IF EXISTS "{legacy_schema}" CASCADE'))

        async with self.bootstrap.begin() as conn:
            await conn.execute(text(f'CREATE SCHEMA "{legacy_schema}"'))
        self.addAsyncCleanup(_drop_legacy_schema)

        legacy_engine = infra.engine(legacy_schema)
        self.addAsyncCleanup(legacy_engine.dispose)
        self.assertEqual(legacy_engine.dialect.name, "postgresql")

        # Cria tabela `servicos` no formato anterior à Fase 2 (sem categoria e imagem_url)
        async with legacy_engine.begin() as conn:
            await conn.execute(
                text(
                    """
                    CREATE TABLE servicos (
                        id SERIAL PRIMARY KEY,
                        nome VARCHAR(100) NOT NULL,
                        descricao VARCHAR,
                        preco NUMERIC(10, 2) NOT NULL,
                        ativo BOOLEAN DEFAULT TRUE,
                        duracao_minutos INTEGER NOT NULL DEFAULT 10
                    )
                    """
                )
            )
            await conn.execute(
                text(
                    """
                    INSERT INTO servicos (nome, descricao, preco, ativo, duracao_minutos)
                    VALUES
                        ('Corte Legado', 'Registro antigo 1', 35.00, TRUE, 30),
                        ('Barba Legado', 'Registro antigo 2', 25.50, TRUE, 20)
                    """
                )
            )

        async def _ler_colunas():
            async with legacy_engine.connect() as conn:
                res = await conn.execute(
                    text(
                        """
                        SELECT column_name, data_type, character_maximum_length, is_nullable
                        FROM information_schema.columns
                        WHERE table_schema = :schema AND table_name = 'servicos'
                        """
                    ),
                    {"schema": legacy_schema},
                )
                return {row[0]: (row[1], row[2], row[3]) for row in res.fetchall()}

        colunas_antes = await _ler_colunas()
        self.assertNotIn("categoria", colunas_antes)
        self.assertNotIn("imagem_url", colunas_antes)

        # Primeira execução da migração aditiva no PostgreSQL 15
        with patch.object(migrar_mod, "engine", legacy_engine):
            await migrar_mod.migrar()

        colunas_depois = await _ler_colunas()
        self.assertEqual(colunas_depois["categoria"], ("character varying", 50, "YES"))
        self.assertEqual(colunas_depois["imagem_url"], ("character varying", 500, "YES"))

        legacy_sessions = async_sessionmaker(legacy_engine, expire_on_commit=False)
        async with legacy_sessions() as db:
            servicos = (await db.execute(select(Servico).order_by(Servico.id))).scalars().all()
            self.assertEqual(len(servicos), 2)
            self.assertEqual(servicos[0].nome, "Corte Legado")
            self.assertEqual(servicos[0].preco, Decimal("35.00"))
            self.assertEqual(servicos[0].duracao_minutos, 30)
            self.assertIsNone(servicos[0].categoria)
            self.assertIsNone(servicos[0].imagem_url)
            self.assertEqual(servicos[1].nome, "Barba Legado")
            self.assertEqual(servicos[1].preco, Decimal("25.50"))
            self.assertIsNone(servicos[1].categoria)
            self.assertIsNone(servicos[1].imagem_url)

            # Popula um registro após a migração para garantir que a 2ª execução não zera dados
            servicos[0].categoria = "Cortes"
            servicos[0].imagem_url = "/static/img/corte-legado.jpg"
            await db.commit()

        # Segunda execução (idempotência)
        with patch.object(migrar_mod, "engine", legacy_engine):
            await migrar_mod.migrar()

        colunas_idempotente = await _ler_colunas()
        self.assertEqual(colunas_idempotente, colunas_depois)

        async with legacy_sessions() as db:
            servicos_pos = (await db.execute(select(Servico).order_by(Servico.id))).scalars().all()
            self.assertEqual(len(servicos_pos), 2)
            self.assertEqual(servicos_pos[0].categoria, "Cortes")
            self.assertEqual(servicos_pos[0].imagem_url, "/static/img/corte-legado.jpg")
            self.assertIsNone(servicos_pos[1].categoria)
            self.assertIsNone(servicos_pos[1].imagem_url)

    async def test_cadastro_e_edicao_servico_com_categoria_e_imagem_validos(self):
        from sqlalchemy import select
        from app.models.servico import Servico

        resp_static = await self.client.post(
            "/servicos",
            data={
                "nome": "Degrade Navalhado Pg",
                "preco": "45.00",
                "duracao_minutos": "40",
                "categoria": "Cortes",
                "imagem_url": "/static/img/degrade.jpg",
            },
        )
        self.assertEqual(resp_static.status_code, 303)
        self.assertIn("msg=", resp_static.headers["location"])

        resp_https = await self.client.post(
            "/servicos",
            data={
                "nome": "Barba Modelada Pg",
                "preco": "30.00",
                "duracao_minutos": "25",
                "categoria": "  barba ",
                "imagem_url": "https://cdn.exemplo.invalid/cortes/barba.png",
            },
        )
        self.assertEqual(resp_https.status_code, 303)
        self.assertIn("msg=", resp_https.headers["location"])

        async with self.sessions() as db:
            s_static = (
                await db.execute(select(Servico).where(Servico.nome == "Degrade Navalhado Pg"))
            ).scalars().first()
            s_https = (
                await db.execute(select(Servico).where(Servico.nome == "Barba Modelada Pg"))
            ).scalars().first()

        self.assertIsNotNone(s_static)
        self.assertEqual(s_static.categoria, "Cortes")
        self.assertEqual(s_static.imagem_url, "/static/img/degrade.jpg")
        self.assertEqual(s_static.preco, Decimal("45.00"))
        self.assertEqual(s_static.duracao_minutos, 40)

        self.assertIsNotNone(s_https)
        self.assertEqual(s_https.categoria, "Barba")
        self.assertEqual(s_https.imagem_url, "https://cdn.exemplo.invalid/cortes/barba.png")

        # Edição preservando/atualizando categoria e imagem_url
        resp_edit = await self.client.post(
            "/servicos",
            data={
                "servico_id": str(s_static.id),
                "nome": "Degrade Navalhado Pg",
                "preco": "50.00",
                "duracao_minutos": "45",
                "categoria": "Combos",
                "imagem_url": "http://cdn.exemplo.invalid/cortes/combo.webp",
            },
        )
        self.assertEqual(resp_edit.status_code, 303)
        self.assertIn("msg=", resp_edit.headers["location"])

        async with self.sessions() as db:
            s_atualizado = (
                await db.execute(select(Servico).where(Servico.id == s_static.id))
            ).scalars().first()
        self.assertEqual(s_atualizado.categoria, "Combos")
        self.assertEqual(s_atualizado.imagem_url, "http://cdn.exemplo.invalid/cortes/combo.webp")
        self.assertEqual(s_atualizado.preco, Decimal("50.00"))

        page = await self.client.get("/servicos")
        self.assertEqual(page.status_code, 200)
        self.assertIn("Degrade Navalhado Pg", page.text)
        self.assertIn("Barba Modelada Pg", page.text)

    async def test_cadastro_servico_rejeita_esquemas_inseguros_e_url_longa(self):
        from sqlalchemy import func, select
        from app.models.servico import Servico

        async with self.sessions() as db:
            total_antes = await db.scalar(select(func.count(Servico.id)))

        casos_invalidos = [
            ("Corte Xss Javascript", "Cortes", "javascript:alert(1)"),
            ("Corte Xss Data", "Cortes", "data:image/svg+xml,<svg onload=alert(1)>"),
            ("Corte Esquema Ftp", "Cortes", "ftp://arquivos.invalid/foto.png"),
            ("Corte Traversal Static", "Cortes", "/static/../segredo"),
            ("Corte Traversal Encoded", "Cortes", "/static/%2e%2e/segredo"),
            ("Corte Backslash Static", "Cortes", "/static/img\\degrade.jpg"),
            ("Corte Https Sem Host", "Cortes", "https://"),
            ("Corte Https Sem Host Path", "Cortes", "https:///barba.png"),
            ("Corte Url Longa", "Cortes", "/static/" + ("a" * 500)),
            ("Corte Categoria Invalida", "CategoriaDesconhecida", "/static/img/ok.jpg"),
        ]

        for nome, categoria, imagem_url in casos_invalidos:
            with self.subTest(nome=nome, categoria=categoria, imagem_url=imagem_url[:40]):
                resp = await self.client.post(
                    "/servicos",
                    data={
                        "nome": nome,
                        "preco": "35.00",
                        "duracao_minutos": "30",
                        "categoria": categoria,
                        "imagem_url": imagem_url,
                    },
                )
                self.assertEqual(resp.status_code, 303)
                self.assertIn("erro=", resp.headers["location"])

        async with self.sessions() as db:
            total_depois = await db.scalar(select(func.count(Servico.id)))
            nomes_inseridos = (
                await db.execute(
                    select(Servico.nome).where(
                        Servico.nome.in_([c[0] for c in casos_invalidos])
                    )
                )
            ).scalars().all()

        self.assertEqual(total_depois, total_antes)
        self.assertEqual(nomes_inseridos, [])

    async def test_repetir_ultimo_exibe_atalho_com_historico_pago_mais_recente(self):
        from app.models.agendamento import Agendamento
        from app.models.barbeiro import Barbeiro
        from app.models.cliente import Cliente
        from app.models.servico import Servico

        async with self.sessions() as db:
            cliente = Cliente(
                nome="Cliente Repetir Pg",
                telefone="73999990022",
                data_nascimento=dt.date(1995, 5, 10),
            )
            barb_antigo = Barbeiro(nome="Barbeiro Antigo Pg", telefone="73988880021")
            barb_recente = Barbeiro(nome="Barbeiro Recente Pg", telefone="73988880022")
            serv_corte = Servico(
                nome="Corte Social Pg",
                preco=Decimal("35.00"),
                duracao_minutos=30,
                categoria="Cortes",
                imagem_url="/static/img/social.jpg",
            )
            serv_barba = Servico(
                nome="Barba Completa Pg",
                preco=Decimal("25.00"),
                duracao_minutos=20,
                categoria="Barba",
                imagem_url="https://cdn.exemplo.invalid/barba.jpg",
            )
            serv_futuro = Servico(
                nome="Combo Futuro Pg",
                preco=Decimal("70.00"),
                duracao_minutos=50,
                categoria="Combos",
            )
            db.add_all([cliente, barb_antigo, barb_recente, serv_corte, serv_barba, serv_futuro])
            await db.flush()

            # 1) Passado e pago mais antigo (não deve vencer)
            ag_antigo = Agendamento(
                cliente_id=cliente.id,
                barbeiro_id=barb_antigo.id,
                data=dt.date(2024, 6, 10),
                hora=dt.time(9, 0),
                duracao_minutos=30,
                pago=True,
                is_confirmed=True,
            )
            ag_antigo.servicos.append(serv_corte)

            # 2) Passado e pago mais recente (deve ser selecionado)
            ag_elegivel = Agendamento(
                cliente_id=cliente.id,
                barbeiro_id=barb_recente.id,
                data=dt.date(2025, 2, 15),
                hora=dt.time(14, 0),
                duracao_minutos=50,
                pago=True,
                is_confirmed=True,
            )
            ag_elegivel.servicos.extend([serv_corte, serv_barba])

            # 3) Passado NÃO pago ainda mais recente (deve ser ignorado)
            ag_nao_pago = Agendamento(
                cliente_id=cliente.id,
                barbeiro_id=barb_antigo.id,
                data=dt.date(2025, 3, 1),
                hora=dt.time(15, 0),
                duracao_minutos=50,
                pago=False,
                is_confirmed=True,
            )
            ag_nao_pago.servicos.append(serv_futuro)

            # 4) Futuro pago (deve ser ignorado por data > hoje)
            ag_futuro = Agendamento(
                cliente_id=cliente.id,
                barbeiro_id=barb_antigo.id,
                data=dt.date(2035, 1, 10),
                hora=dt.time(10, 0),
                duracao_minutos=50,
                pago=True,
                is_confirmed=True,
            )
            ag_futuro.servicos.append(serv_futuro)

            db.add_all([ag_antigo, ag_elegivel, ag_nao_pago, ag_futuro])
            await db.commit()
            expected_barbeiro_id = str(barb_recente.id)
            expected_servicos_ids = {str(serv_corte.id), str(serv_barba.id)}

        client = await self._novo_cliente_http()
        await self._autenticar_cliente(client, "73999990022", "1995")

        page = await client.get("/cliente/agendar")
        self.assertEqual(page.status_code, 200)
        self.assertIn('id="btn-repetir-ultimo"', page.text)
        self.assertIn(f'data-barbeiro="{expected_barbeiro_id}"', page.text)

        m_serv = re.search(
            r'id="btn-repetir-ultimo"[^>]*data-servicos="([^"]+)"',
            page.text,
            flags=re.S,
        )
        self.assertIsNotNone(m_serv, "Atributo data-servicos ausente no botão Repetir último")
        self.assertEqual(set(m_serv.group(1).split(",")), expected_servicos_ids)
        self.assertIn("Corte Social Pg", page.text)
        self.assertIn("Barba Completa Pg", page.text)
        self.assertIn("/static/img/social.jpg", page.text)
        self.assertIn('data-categoria="Cortes"', page.text)
        self.assertIn('data-categoria="Barba"', page.text)

    async def test_repetir_ultimo_oculto_sem_historico_elegivel(self):
        from app.models.agendamento import Agendamento
        from app.models.barbeiro import Barbeiro
        from app.models.cliente import Cliente
        from app.models.servico import Servico

        async with self.sessions() as db:
            cliente_sem_hist = Cliente(
                nome="Cliente Sem Historico Pg",
                telefone="73999990033",
                data_nascimento=dt.date(1992, 3, 20),
            )
            cliente_nao_elegivel = Cliente(
                nome="Cliente Nao Elegivel Pg",
                telefone="73999990044",
                data_nascimento=dt.date(1993, 4, 21),
            )
            barbeiro = Barbeiro(nome="Barbeiro Elegibilidade Pg", telefone="73988880033")
            servico = Servico(
                nome="Corte Basico Pg",
                preco=Decimal("30.00"),
                duracao_minutos=30,
                categoria="Cortes",
            )
            db.add_all([cliente_sem_hist, cliente_nao_elegivel, barbeiro, servico])
            await db.flush()

            # Apenas agendamento passado NÃO pago e futuro pago (nenhum elegível)
            ag_passado_nao_pago = Agendamento(
                cliente_id=cliente_nao_elegivel.id,
                barbeiro_id=barbeiro.id,
                data=dt.date(2025, 1, 5),
                hora=dt.time(11, 0),
                duracao_minutos=30,
                pago=False,
                is_confirmed=True,
            )
            ag_passado_nao_pago.servicos.append(servico)

            ag_futuro_pago = Agendamento(
                cliente_id=cliente_nao_elegivel.id,
                barbeiro_id=barbeiro.id,
                data=dt.date(2035, 5, 10),
                hora=dt.time(11, 0),
                duracao_minutos=30,
                pago=True,
                is_confirmed=True,
            )
            ag_futuro_pago.servicos.append(servico)

            db.add_all([ag_passado_nao_pago, ag_futuro_pago])
            await db.commit()

        for telefone, ano in [("73999990033", "1992"), ("73999990044", "1993")]:
            with self.subTest(telefone=telefone):
                client = await self._novo_cliente_http()
                await self._autenticar_cliente(client, telefone, ano)
                page = await client.get("/cliente/agendar")
                self.assertEqual(page.status_code, 200)
                self.assertNotIn("btn-repetir-ultimo", page.text)

    async def test_repetir_ultimo_ignora_hoje_futuro_pago_e_grupo_familia(self):
        from app.models.agendamento import Agendamento
        from app.models.barbeiro import Barbeiro
        from app.models.cliente import Cliente
        from app.models.familia_agendamento import (
            AgendamentoGrupo,
            AgendamentoGrupoItem,
            BaseFamilia,
            ClienteDependente,
        )
        from app.models.servico import Servico

        async with self.engine.begin() as conn:
            await conn.run_sync(BaseFamilia.metadata.create_all)

        class _FixedDateTime(dt.datetime):
            @classmethod
            def now(cls, tz=None):
                base = cls(2026, 12, 7, 12, 0, 0)
                return tz.localize(base) if tz is not None else base

        async with self.sessions() as db:
            cliente_misto = Cliente(
                nome="Cliente Misto Pg",
                telefone="73999990066",
                data_nascimento=dt.date(1994, 4, 15),
            )
            cliente_so_fam = Cliente(
                nome="Cliente So Familia Pg",
                telefone="73999990067",
                data_nascimento=dt.date(1991, 2, 10),
            )
            barbeiro = Barbeiro(nome="Barbeiro Familia Pg", telefone="73988880066")
            serv_indiv = Servico(
                nome="Corte Individual Pg",
                preco=Decimal("35.00"),
                duracao_minutos=30,
                categoria="Cortes",
            )
            serv_hoje_futuro = Servico(
                nome="Corte Hoje Futuro Pg",
                preco=Decimal("40.00"),
                duracao_minutos=30,
                categoria="Cortes",
            )
            serv_fam = Servico(
                nome="Corte Dependente Pg",
                preco=Decimal("30.00"),
                duracao_minutos=30,
                categoria="Cortes",
            )
            db.add_all(
                [cliente_misto, cliente_so_fam, barbeiro, serv_indiv, serv_hoje_futuro, serv_fam]
            )
            await db.flush()

            # 1) Hoje mais cedo (10:00 <= 12:00), pago, individual -> ELEGÍVEL
            ag_elegivel = Agendamento(
                cliente_id=cliente_misto.id,
                barbeiro_id=barbeiro.id,
                data=dt.date(2026, 12, 7),
                hora=dt.time(10, 0),
                duracao_minutos=30,
                pago=True,
                is_confirmed=True,
            )
            ag_elegivel.servicos.append(serv_indiv)

            # 2) Hoje mais tarde (15:00 > 12:00), pago -> DEVE SER IGNORADO
            ag_hoje_futuro = Agendamento(
                cliente_id=cliente_misto.id,
                barbeiro_id=barbeiro.id,
                data=dt.date(2026, 12, 7),
                hora=dt.time(15, 0),
                duracao_minutos=30,
                pago=True,
                is_confirmed=True,
            )
            ag_hoje_futuro.servicos.append(serv_hoje_futuro)

            # 3) Hoje mais recente que o individual (11:00 <= 12:00), pago, grupo Família -> IGNORADO
            ag_familia = Agendamento(
                cliente_id=cliente_misto.id,
                barbeiro_id=barbeiro.id,
                data=dt.date(2026, 12, 7),
                hora=dt.time(11, 0),
                duracao_minutos=30,
                pago=True,
                is_confirmed=True,
            )
            ag_familia.servicos.append(serv_fam)

            # 4) Cliente cujo único atendimento pago/passado é em grupo Família -> botão oculto
            ag_so_fam = Agendamento(
                cliente_id=cliente_so_fam.id,
                barbeiro_id=barbeiro.id,
                data=dt.date(2026, 12, 6),
                hora=dt.time(10, 0),
                duracao_minutos=30,
                pago=True,
                is_confirmed=True,
            )
            ag_so_fam.servicos.append(serv_fam)

            db.add_all([ag_elegivel, ag_hoje_futuro, ag_familia, ag_so_fam])
            await db.flush()

            dep = ClienteDependente(cliente_id=cliente_misto.id, nome="Filho Pg")
            grupo_misto = AgendamentoGrupo(cliente_id=cliente_misto.id)
            grupo_so_fam = AgendamentoGrupo(cliente_id=cliente_so_fam.id)
            db.add_all([dep, grupo_misto, grupo_so_fam])
            await db.flush()

            db.add_all(
                [
                    AgendamentoGrupoItem(
                        agendamento_id=ag_familia.id,
                        grupo_id=grupo_misto.id,
                        dependente_id=dep.id,
                        nome_atendido="Filho Pg",
                        ordem=1,
                    ),
                    AgendamentoGrupoItem(
                        agendamento_id=ag_so_fam.id,
                        grupo_id=grupo_so_fam.id,
                        dependente_id=None,
                        nome_atendido="Cliente So Familia Pg",
                        ordem=1,
                    ),
                ]
            )
            await db.commit()
            expected_serv_id = str(serv_indiv.id)

        with patch("app.routers.cliente_publico.datetime", _FixedDateTime):
            client_misto = await self._novo_cliente_http()
            await self._autenticar_cliente(client_misto, "73999990066", "1994")
            page = await client_misto.get("/cliente/agendar")
            self.assertEqual(page.status_code, 200)
            self.assertIn('id="btn-repetir-ultimo"', page.text)
            m_serv = re.search(
                r'id="btn-repetir-ultimo"[^>]*data-servicos="([^"]+)"',
                page.text,
                flags=re.S,
            )
            self.assertIsNotNone(m_serv)
            self.assertEqual(m_serv.group(1), expected_serv_id)

            client_so_fam = await self._novo_cliente_http()
            await self._autenticar_cliente(client_so_fam, "73999990067", "1991")
            page_so_fam = await client_so_fam.get("/cliente/agendar")
            self.assertEqual(page_so_fam.status_code, 200)
            self.assertNotIn("btn-repetir-ultimo", page_so_fam.text)

    async def test_meus_agendamentos_paginacao_15_registros_e_limites(self):
        from app.models.agendamento import Agendamento
        from app.models.barbeiro import Barbeiro
        from app.models.cliente import Cliente
        from app.models.servico import Servico

        async with self.sessions() as db:
            cliente = Cliente(
                nome="Cliente Paginacao Pg",
                telefone="11999990055",
                data_nascimento=dt.date(1990, 5, 10),
            )
            barbeiro = Barbeiro(nome="Barbeiro Paginacao Pg", telefone="11988887755")
            servico = Servico(
                nome="Corte Paginacao Pg",
                preco=Decimal("40.00"),
                duracao_minutos=30,
                categoria="Cortes",
            )
            db.add_all([cliente, barbeiro, servico])
            await db.flush()

            base_data = dt.date(2026, 12, 1)
            for i in range(15):
                agd = Agendamento(
                    cliente_id=cliente.id,
                    barbeiro_id=barbeiro.id,
                    data=base_data + dt.timedelta(days=i),
                    hora=dt.time(10, 0),
                    duracao_minutos=30,
                    pago=False,
                    is_confirmed=True,
                )
                agd.servicos.append(servico)
                db.add(agd)
            await db.commit()

        client = await self._novo_cliente_http()
        await self._autenticar_cliente(client, "11999990055", "1990")

        def _contar_cards(html: str) -> int:
            return len(re.findall(r"Corte Paginacao Pg", html))

        # Página 1 (padrão): 10 registros mais recentes (15/12 até 06/12)
        resp_p1 = await client.get("/cliente/meus-agendamentos")
        self.assertEqual(resp_p1.status_code, 200)
        self.assertEqual(_contar_cards(resp_p1.text), 10)
        self.assertIn("Página 1 de 2", resp_p1.text)
        self.assertIn("(15 no total)", resp_p1.text)
        self.assertIn("/cliente/meus-agendamentos?pagina=2", resp_p1.text)
        self.assertIn("15/12", resp_p1.text)
        self.assertNotIn("01/12", resp_p1.text)

        # Página 2: 5 registros mais antigos (05/12 até 01/12)
        resp_p2 = await client.get("/cliente/meus-agendamentos?pagina=2")
        self.assertEqual(resp_p2.status_code, 200)
        self.assertEqual(_contar_cards(resp_p2.text), 5)
        self.assertIn("Página 2 de 2", resp_p2.text)
        self.assertIn("/cliente/meus-agendamentos?pagina=1", resp_p2.text)
        self.assertIn("01/12", resp_p2.text)
        self.assertNotIn("15/12", resp_p2.text)

        # Página acima do total ajusta para a última página
        resp_acima = await client.get("/cliente/meus-agendamentos?pagina=99")
        self.assertEqual(resp_acima.status_code, 200)
        self.assertEqual(_contar_cards(resp_acima.text), 5)
        self.assertIn("Página 2 de 2", resp_acima.text)

        # Limites inválidos de paginação (FastAPI Query ge=1 -> HTTP 422)
        resp_zero = await client.get("/cliente/meus-agendamentos?pagina=0")
        self.assertEqual(resp_zero.status_code, 422)

        resp_neg = await client.get("/cliente/meus-agendamentos?pagina=-1")
        self.assertEqual(resp_neg.status_code, 422)


if __name__ == "__main__":
    infra.PostgreSQLValidationTests = RedesignClientePostgreSQLTests
    raise SystemExit(infra.main())
