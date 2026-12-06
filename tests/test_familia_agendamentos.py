"""Testes de Dependentes e Agendamento em Família (SQLite descartável; WhatsApp 100% simulado)."""
from datetime import date, datetime, time, timedelta
import json
import unittest
from unittest.mock import AsyncMock, patch

import httpx
import pytz
from sqlalchemy import event, func, inspect, select, text

import test_auth_access as base

setUpModule = base.setUpModule
TZ_SP = pytz.timezone("America/Sao_Paulo")


def dt_sp(ano: int, mes: int, dia: int, hora: int = 8, minuto: int = 0) -> datetime:
    return TZ_SP.localize(datetime(ano, mes, dia, hora, minuto))


class FamiliaFixtures:
    async def preparar_ambiente_familia(self, key: str, *, instalar_27: bool = True):
        from fastapi import FastAPI
        from starlette.middleware.sessions import SessionMiddleware

        from app.database import get_db
        from app.models import Barbeiro, Cliente, Configuracao, Servico
        from app.routers import agenda, cliente_publico, familia_agendamentos

        if self.engine.dialect.name == "sqlite":
            async with self.engine.connect() as conn:
                await conn.execute(text("PRAGMA foreign_keys=ON"))
                await conn.commit()

        if instalar_27:
            from migrar_alerta_diario_promocoes import aplicar as aplicar_24
            from migrar_familia_agendamentos import aplicar as aplicar_27
            from migrar_promocoes_8003 import aplicar as aplicar_22

            async with self.engine.begin() as conn:
                await aplicar_22(conn, autorizado=True)
                await aplicar_24(conn, autorizado=True)
                await aplicar_27(conn, autorizado=True)

        async with self.sessions() as db:
            cfg = (await db.execute(select(Configuracao).limit(1))).scalars().first()
            if cfg is None:
                cfg = Configuracao(
                    nome_fantasia="Barbearia do Thales",
                    telefone_barbearia="5573999990000",
                    horario_inicio_manha="08:30",
                    horario_fim_manha="12:00",
                    horario_inicio_tarde="14:00",
                    horario_fim_tarde="18:30",
                )
                db.add(cfg)
            else:
                cfg.nome_fantasia = "Barbearia do Thales"
                cfg.telefone_barbearia = "5573999990000"
                cfg.horario_inicio_manha = "08:30"
                cfg.horario_fim_manha = "12:00"
                cfg.horario_inicio_tarde = "14:00"
                cfg.horario_fim_tarde = "18:30"

            # Garante 2 barbeiros distintos para testes em paralelo no mesmo horário
            barbeiros = (await db.execute(select(Barbeiro).order_by(Barbeiro.id))).scalars().all()
            if len(barbeiros) < 2:
                db.add(Barbeiro(id=2, nome="Barbeiro Dois", telefone="5573988880002"))

            # Garante 2 clientes distintos para testes de isolamento
            clientes = (await db.execute(select(Cliente).order_by(Cliente.id))).scalars().all()
            if clientes:
                clientes[0].nome = "Roberto Pai"
                clientes[0].telefone = "5573991110001"
            if len(clientes) < 2:
                db.add(
                    Cliente(
                        id=2,
                        nome="Outro Cliente",
                        telefone="5573991110002",
                        data_nascimento=date(1990, 6, 15),
                    )
                )

            # Garante serviços com duração conhecida (30min e 20min)
            servs = (await db.execute(select(Servico).order_by(Servico.id))).scalars().all()
            if servs:
                servs[0].nome = "Corte Masculino"
                servs[0].duracao_minutos = 30
            if len(servs) >= 2:
                servs[1].nome = "Barba"
                servs[1].duracao_minutos = 20
            await db.commit()

        app = FastAPI()
        app.add_middleware(SessionMiddleware, secret_key=key)
        app.state.familia_agendamentos = True
        app.include_router(cliente_publico.router)
        app.include_router(agenda.router)
        app.include_router(familia_agendamentos.router)

        async def override_get_db():
            async with self.sessions() as session:
                yield session

        app.dependency_overrides[get_db] = override_get_db
        self.fam_app = app
        self.fam_key = key
        self.fam_client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://testserver.local",
            follow_redirects=False,
        )
        self.addAsyncCleanup(self.fam_client.aclose)

    def _cookie(self, payload: dict) -> str:
        import base64
        from itsdangerous import TimestampSigner

        raw = base64.b64encode(json.dumps(payload).encode())
        return TimestampSigner(self.fam_key).sign(raw).decode()

    def logar_cliente(self, cliente_id: int = 1, nome: str = "Roberto Pai"):
        self.fam_client.cookies.clear()
        self.fam_client.cookies.set(
            "session",
            self._cookie(
                {
                    "cliente_id": cliente_id,
                    "cliente_nome": nome,
                    "cliente_autenticado": True,
                }
            ),
            domain="testserver.local",
            path="/",
        )

    def logar_staff(self, role: str = "admin"):
        self.fam_client.cookies.clear()
        self.fam_client.cookies.set(
            "session",
            self._cookie({"is_logged": True, "user_role": role, "user_name": "Equipe Teste"}),
            domain="testserver.local",
            path="/",
        )


class FamiliaCases:
    async def test_01_migracao_aditiva_24_para_27_e_reverter_preserva_dados(self):
        from migrar_alerta_diario_promocoes import validar_instalacao_alerta_diario
        from migrar_familia_agendamentos import (
            aplicar,
            estado_estrutura_familia,
            reverter,
            validar_instalacao_familia,
        )
        from app.models import Cliente
        from app.services.familia_agendamento_service import criar_dependente

        async with self.engine.connect() as conn:
            await validar_instalacao_familia(conn)
            tabelas_27 = await conn.run_sync(lambda c: set(inspect(c).get_table_names()))
            self.assertTrue(
                {"cliente_dependentes", "agendamento_grupos", "agendamento_grupo_itens"} <= tabelas_27
            )
            self.assertEqual(len(tabelas_27), 27)

        # Sem autorização explícita deve recusar
        with self.assertRaises(PermissionError):
            async with self.engine.begin() as conn:
                await reverter(conn, autorizado=False)

        # Com registro presente, reverter sem ignorar_registros deve recusar
        async with self.sessions() as db:
            await criar_dependente(db, 1, "Lucas Filho", parentesco="Filho")

        with self.assertRaises(RuntimeError):
            async with self.engine.begin() as conn:
                await reverter(conn, autorizado=True, ignorar_registros=False)

        # Reverter com ignorar_registros=True restaura exatamente 24 tabelas preservando dados anteriores
        async with self.engine.begin() as conn:
            await reverter(conn, autorizado=True, ignorar_registros=True)
            await validar_instalacao_alerta_diario(conn)
            self.assertEqual(await estado_estrutura_familia(conn), "ausente")
            tabelas_24 = await conn.run_sync(lambda c: set(inspect(c).get_table_names()))
            self.assertEqual(len(tabelas_24), 24)

        async with self.sessions() as db:
            pai = await db.get(Cliente, 1)
            self.assertIsNotNone(pai)
            self.assertEqual(pai.nome, "Roberto Pai")

        # Reaplicar restaura 27 tabelas sem erro
        async with self.engine.begin() as conn:
            await aplicar(conn, autorizado=True)
            await validar_instalacao_familia(conn)

    async def test_02_crud_dependentes_limite_e_isolamento_entre_clientes(self):
        from app.services.familia_agendamento_service import (
            MAX_DEPENDENTES_ATIVOS,
            criar_dependente,
            listar_dependentes,
        )

        # Sem login: recusa JSON com 401 e form com 303
        self.fam_client.cookies.clear()
        resp_unauth = await self.fam_client.post(
            "/cliente/dependentes",
            json={"nome": "Sem Sessao"},
        )
        self.assertEqual(resp_unauth.status_code, 401)
        resp_unauth_html = await self.fam_client.post(
            "/cliente/dependentes",
            data={"nome": "Sem Sessao"},
        )
        self.assertEqual(resp_unauth_html.status_code, 303)
        self.assertEqual(resp_unauth_html.headers["location"], "/cliente")

        # Cliente 1 cria 3 dependentes via JSON e form
        self.logar_cliente(1, "Roberto Pai")
        r1 = await self.fam_client.post(
            "/cliente/dependentes",
            json={"nome": "lucas silva", "parentesco": "filho", "data_nascimento": "2018-03-10"},
        )
        self.assertEqual(r1.status_code, 201, r1.text)
        dep1 = r1.json()["dependente"]
        self.assertEqual(dep1["nome"], "Lucas Silva")
        self.assertEqual(dep1["parentesco"], "Filho")

        r2 = await self.fam_client.post(
            "/cliente/dependentes",
            data={"nome": "pedro silva", "parentesco": "filho"},
        )
        self.assertEqual(r2.status_code, 303)
        self.assertIn("msg=", r2.headers["location"])

        # Cliente 2 NÃO pode remover dependente do Cliente 1
        self.logar_cliente(2, "Outro Cliente")
        r_invasao = await self.fam_client.post(
            f"/cliente/dependentes/{dep1['id']}/remover",
            headers={"Accept": "application/json"},
        )
        self.assertEqual(r_invasao.status_code, 404)

        # Cliente 1 pode remover o próprio dependente
        self.logar_cliente(1, "Roberto Pai")
        r_rem = await self.fam_client.post(
            f"/cliente/dependentes/{dep1['id']}/remover",
            headers={"Accept": "application/json"},
        )
        self.assertEqual(r_rem.status_code, 200)
        self.assertTrue(r_rem.json()["ok"])

        # Verifica limite máximo de 10 dependentes ativos
        async with self.sessions() as db:
            ativos_atuais = await listar_dependentes(db, 1)
            self.assertEqual(len(ativos_atuais), 1)  # Pedro Silva
            for idx in range(MAX_DEPENDENTES_ATIVOS - 1):
                await criar_dependente(db, 1, f"Filho Extra {idx}")
            with self.assertRaises(ValueError):
                await criar_dependente(db, 1, "Filho Onze")

        # Staff consulta e cria dependente para cliente 2 via /admin/clientes/{id}/dependentes
        self.logar_staff("admin")
        r_admin_post = await self.fam_client.post(
            "/admin/clientes/2/dependentes",
            json={"nome": "miguel neto", "parentesco": "filho"},
        )
        self.assertEqual(r_admin_post.status_code, 201, r_admin_post.text)
        r_admin_get = await self.fam_client.get("/admin/clientes/2/dependentes")
        self.assertEqual(r_admin_get.status_code, 200)
        self.assertEqual(len(r_admin_get.json()["dependentes"]), 1)
        self.assertEqual(r_admin_get.json()["dependentes"][0]["nome"], "Miguel Neto")

    async def test_03_cenario_1_pai_e_3_filhos_mesmo_barbeiro_em_sequencia(self):
        from app.models import Agendamento
        from app.models.familia_agendamento import AgendamentoGrupo, AgendamentoGrupoItem
        from app.services.familia_agendamento_service import criar_dependente

        # Quarta-feira futura 16/01/2030
        data_alvo = date(2030, 1, 16)
        async with self.sessions() as db:
            f1 = await criar_dependente(db, 1, "Arthur Filho", parentesco="Filho")
            f2 = await criar_dependente(db, 1, "Bernardo Filho", parentesco="Filho")
            f3 = await criar_dependente(db, 1, "Caio Filho", parentesco="Filho")
            # Ocupação externa às 11:30 (30min) no Barbeiro 1:
            # 09:00 + 120min = 11:00 (+10min buffer = 11:10 <= 11:30 -> CABE!)
            # 09:30 + 120min = 11:30 (+10min buffer = 11:40 > 11:30 -> NÃO CABE!)
            db.add(
                Agendamento(
                    cliente_id=2,
                    barbeiro_id=1,
                    data=data_alvo,
                    hora=time(11, 30),
                    duracao_minutos=30,
                    pago=False,
                    is_confirmed=False,
                )
            )
            await db.commit()

        self.logar_cliente(1, "Roberto Pai")
        r_horarios = await self.fam_client.get(
            "/cliente/agendar/horarios-grupo",
            params=[
                ("data", data_alvo.isoformat()),
                ("barbeiro_id", "1"),
                ("modo", "mesmo_barbeiro"),
                ("servico_ids", "1"),
                ("servico_ids", "1"),
                ("servico_ids", "1"),
                ("servico_ids", "1"),
            ],
        )
        self.assertEqual(r_horarios.status_code, 200, r_horarios.text)
        payload = r_horarios.json()
        self.assertEqual(payload["duracao_total"], 120)
        inicios = {h["hora_inicio"]: h["horarios"] for h in payload["horarios"]}
        self.assertIn("09:00", inicios)
        self.assertEqual(inicios["09:00"], ["09:00", "09:30", "10:00", "10:30"])
        self.assertNotIn("09:30", inicios)  # Bloqueado pelo buffer de 10min com o externo das 11:30
        self.assertNotIn("11:00", inicios)  # Ultrapassa fechamento da manhã (12:00)

        # Confirma os 4 agendamentos consecutivos com WhatsApp 100% simulado
        participantes = [
            {"dependente_id": None, "barbeiro_id": 1, "data": data_alvo.isoformat(), "hora": "09:00", "servico_ids": [1]},
            {"dependente_id": f1.id, "barbeiro_id": 1, "data": data_alvo.isoformat(), "hora": "09:30", "servico_ids": [1]},
            {"dependente_id": f2.id, "barbeiro_id": 1, "data": data_alvo.isoformat(), "hora": "10:00", "servico_ids": [1]},
            {"dependente_id": f3.id, "barbeiro_id": 1, "data": data_alvo.isoformat(), "hora": "10:30", "servico_ids": [1]},
        ]
        with patch(
            "app.services.whatsapp_service.enviar_mensagem_automatica",
            new=AsyncMock(return_value=True),
        ) as mock_wa:
            r_conf = await self.fam_client.post(
                "/cliente/agendar/grupo/confirmar",
                json={"participantes": participantes},
            )

        self.assertEqual(r_conf.status_code, 201, r_conf.text)
        body = r_conf.json()
        self.assertTrue(body["ok"])
        self.assertEqual(len(body["itens"]), 4)
        self.assertEqual(
            [i["hora"] for i in body["itens"]],
            ["09:00", "09:30", "10:00", "10:30"],
        )
        self.assertEqual(
            [i["nome_atendido"] for i in body["itens"]],
            ["Roberto Pai", "Arthur Filho", "Bernardo Filho", "Caio Filho"],
        )

        # 1 única mensagem consolidada para o pai + 1 única para a barbearia (não 4 + 4!)
        self.assertEqual(mock_wa.await_count, 2)
        envios_por_tel = {c.args[0]: c.args[1] for c in mock_wa.await_args_list}
        self.assertIn("5573991110001", envios_por_tel)
        self.assertIn("5573999990000", envios_por_tel)
        for nome in ("Roberto Pai", "Arthur Filho", "Bernardo Filho", "Caio Filho"):
            self.assertIn(nome, envios_por_tel["5573991110001"])
            self.assertIn(nome, envios_por_tel["5573999990000"])

        async with self.sessions() as db:
            qtd_grupos = await db.scalar(select(func.count()).select_from(AgendamentoGrupo))
            qtd_itens = await db.scalar(select(func.count()).select_from(AgendamentoGrupoItem))
            self.assertEqual(qtd_grupos, 1)
            self.assertEqual(qtd_itens, 4)

    async def test_04_cenario_2_barbeiros_diferentes_no_mesmo_horario(self):
        from app.services.familia_agendamento_service import (
            criar_agendamento_grupo,
            criar_dependente,
        )

        data_alvo = date(2030, 1, 17)
        async with self.sessions() as db:
            f1 = await criar_dependente(db, 1, "Filho Um", parentesco="Filho")
            f2 = await criar_dependente(db, 1, "Filho Dois", parentesco="Filho")

            # Modo individual no endpoint de horários-grupo
            self.logar_cliente(1, "Roberto Pai")
            r_ind = await self.fam_client.get(
                "/cliente/agendar/horarios-grupo",
                params={"data": data_alvo.isoformat(), "barbeiro_id": 2, "modo": "individual", "duracoes": 30},
            )
            self.assertEqual(r_ind.status_code, 200)
            self.assertIn("09:00", r_ind.json()["horarios"])

            # Pai com Barbeiro 1 às 09:00 + Filho 1 com Barbeiro 2 às 09:00 + Filho 2 com Barbeiro 2 às 09:30
            resultado = await criar_agendamento_grupo(
                db,
                1,
                [
                    {"dependente_id": None, "barbeiro_id": 1, "data": data_alvo, "hora": time(9, 0), "servico_ids": [1]},
                    {"dependente_id": f1.id, "barbeiro_id": 2, "data": data_alvo, "hora": time(9, 0), "servico_ids": [1]},
                    {"dependente_id": f2.id, "barbeiro_id": 2, "data": data_alvo, "hora": time(9, 30), "servico_ids": [1]},
                ],
                ignorar_regras_horario=False,
            )
            self.assertEqual(len(resultado["itens"]), 3)
            self.assertEqual(resultado["itens"][0]["barbeiro_id"], 1)
            self.assertEqual(resultado["itens"][0]["hora"], time(9, 0))
            self.assertEqual(resultado["itens"][1]["barbeiro_id"], 2)
            self.assertEqual(resultado["itens"][1]["hora"], time(9, 0))
            self.assertEqual(resultado["itens"][2]["barbeiro_id"], 2)
            self.assertEqual(resultado["itens"][2]["hora"], time(9, 30))

            # Conflito interno no MESMO barbeiro é rejeitado atomicamente
            with self.assertRaises(ValueError):
                await criar_agendamento_grupo(
                    db,
                    1,
                    [
                        {"dependente_id": None, "barbeiro_id": 1, "data": date(2030, 1, 18), "hora": time(10, 0), "servico_ids": [1]},
                        {"dependente_id": f1.id, "barbeiro_id": 1, "data": date(2030, 1, 18), "hora": time(10, 15), "servico_ids": [1]},
                    ],
                )

    async def test_05_cenario_3_atomicidade_rollback_tudo_ou_nada(self):
        from app.models import Agendamento
        from app.models.familia_agendamento import AgendamentoGrupo, AgendamentoGrupoItem
        from app.services.familia_agendamento_service import criar_dependente

        data_alvo = date(2030, 1, 21)
        async with self.sessions() as db:
            f1 = await criar_dependente(db, 1, "Filho A")
            f2 = await criar_dependente(db, 1, "Filho B")
            f3 = await criar_dependente(db, 1, "Filho C")
            # 3º filho conflitará com este agendamento já existente às 10:00
            db.add(
                Agendamento(
                    cliente_id=2,
                    barbeiro_id=1,
                    data=data_alvo,
                    hora=time(10, 0),
                    duracao_minutos=30,
                    pago=False,
                    is_confirmed=False,
                )
            )
            await db.commit()
            antes_agds = await db.scalar(select(func.count()).select_from(Agendamento))

        self.logar_cliente(1, "Roberto Pai")
        r_fail = await self.fam_client.post(
            "/cliente/agendar/grupo/confirmar",
            json={
                "participantes": [
                    {"dependente_id": None, "barbeiro_id": 1, "data": data_alvo.isoformat(), "hora": "09:00", "servico_ids": [1]},
                    {"dependente_id": f1.id, "barbeiro_id": 1, "data": data_alvo.isoformat(), "hora": "09:30", "servico_ids": [1]},
                    {"dependente_id": f2.id, "barbeiro_id": 1, "data": data_alvo.isoformat(), "hora": "10:00", "servico_ids": [1]},
                    {"dependente_id": f3.id, "barbeiro_id": 1, "data": data_alvo.isoformat(), "hora": "10:30", "servico_ids": [1]},
                ]
            },
        )
        self.assertEqual(r_fail.status_code, 400)
        self.assertFalse(r_fail.json()["ok"])

        async with self.sessions() as db:
            depois_agds = await db.scalar(select(func.count()).select_from(Agendamento))
            qtd_grupos = await db.scalar(select(func.count()).select_from(AgendamentoGrupo))
            qtd_itens = await db.scalar(select(func.count()).select_from(AgendamentoGrupoItem))
            self.assertEqual(depois_agds, antes_agds)
            self.assertEqual(qtd_grupos, 0)
            self.assertEqual(qtd_itens, 0)

    async def test_06_cenario_4_cancelamento_individual_preserva_demais_integrantes(self):
        from app.models import Agendamento
        from app.services.agendamento_service import remover_agendamento
        from app.services.familia_agendamento_service import (
            criar_agendamento_grupo,
            criar_dependente,
            obter_mapa_grupo_por_agendamentos,
        )

        data_alvo = date(2030, 1, 22)
        async with self.sessions() as db:
            f1 = await criar_dependente(db, 1, "Filho Um")
            f2 = await criar_dependente(db, 1, "Filho Dois")
            f3 = await criar_dependente(db, 1, "Filho Tres")
            res = await criar_agendamento_grupo(
                db,
                1,
                [
                    {"dependente_id": None, "barbeiro_id": 1, "data": data_alvo, "hora": time(9, 0), "servico_ids": [1]},
                    {"dependente_id": f1.id, "barbeiro_id": 1, "data": data_alvo, "hora": time(9, 30), "servico_ids": [1]},
                    {"dependente_id": f2.id, "barbeiro_id": 1, "data": data_alvo, "hora": time(10, 0), "servico_ids": [1]},
                    {"dependente_id": f3.id, "barbeiro_id": 1, "data": data_alvo, "hora": time(10, 30), "servico_ids": [1]},
                ],
            )
            ids = [i["agendamento_id"] for i in res["itens"]]

            # Cancela somente o Filho Um (ids[1])
            ok = await remover_agendamento(db, ids[1])
            self.assertTrue(ok)

            # Pai e os outros 2 filhos permanecem intactos
            self.assertIsNone(await db.get(Agendamento, ids[1]))
            restantes = [ids[0], ids[2], ids[3]]
            for aid in restantes:
                self.assertIsNotNone(await db.get(Agendamento, aid))

            mapa = await obter_mapa_grupo_por_agendamentos(db, ids)
            self.assertNotIn(ids[1], mapa)
            self.assertEqual(set(mapa.keys()), set(restantes))
            for aid in restantes:
                self.assertEqual(mapa[aid]["total_grupo"], 3)

    async def test_07_cenario_5_lembrete_24h_consolidado_e_fallback_sem_tabela(self):
        from app.models import Agendamento
        from app.services import reminder_service
        from app.services.familia_agendamento_service import (
            criar_agendamento_grupo,
            criar_dependente,
        )

        dia_corte = date(2030, 1, 23)

        async with self.sessions() as db:
            f1 = await criar_dependente(db, 1, "Filho 1")
            f2 = await criar_dependente(db, 1, "Filho 2")
            f3 = await criar_dependente(db, 1, "Filho 3")
            res = await criar_agendamento_grupo(
                db,
                1,
                [
                    {"dependente_id": None, "barbeiro_id": 1, "data": dia_corte, "hora": time(9, 0), "servico_ids": [1]},
                    {"dependente_id": f1.id, "barbeiro_id": 1, "data": dia_corte, "hora": time(9, 30), "servico_ids": [1]},
                    {"dependente_id": f2.id, "barbeiro_id": 1, "data": dia_corte, "hora": time(10, 0), "servico_ids": [1]},
                    {"dependente_id": f3.id, "barbeiro_id": 1, "data": dia_corte, "hora": time(10, 30), "servico_ids": [1]},
                ],
                ignorar_regras_horario=True,
            )
            ids_grupo = [i["agendamento_id"] for i in res["itens"]]

            # Também cria 1 agendamento avulso (sem grupo) do cliente 2 às 09:00
            agd_avulso = Agendamento(
                cliente_id=2,
                barbeiro_id=2,
                data=dia_corte,
                hora=time(9, 0),
                duracao_minutos=30,
                pago=False,
                is_confirmed=False,
            )
            db.add(agd_avulso)
            await db.commit()
            id_avulso = agd_avulso.id

        with patch.object(reminder_service, "datetime") as mock_dt, patch.object(
            reminder_service, "enviar_mensagem_automatica", new=AsyncMock(return_value=True)
        ) as mock_wa:
            mock_dt.combine = datetime.combine

            # 1) Borda exata das 08:00 do dia anterior (24h):
            # Apenas o 1º horário (09:00 = 1500min) entrou na janela 24h; 09:30..10:30 ainda estão fora!
            # Ainda assim deve consolidar todos os 4 do grupo em 1 única mensagem.
            mock_dt.now.return_value = dt_sp(2030, 1, 22, 8, 0)
            async with self.sessions() as db:
                await reminder_service.verificar_e_enviar_lembretes_agendamento(
                    db, usar_grupos_familia=True
                )

            self.assertEqual(mock_wa.await_count, 2)  # 1 consolidado (grupo) + 1 individual (avulso)
            envios_24h = {c.args[0]: c.args[1] for c in mock_wa.await_args_list}
            msg_pai_24h = envios_24h["5573991110001"]
            for esperado in ("Roberto Pai", "Filho 1", "Filho 2", "Filho 3", "09:00", "09:30", "10:00", "10:30"):
                self.assertIn(esperado, msg_pai_24h)
            self.assertIn("5573991110002", envios_24h)

            async with self.sessions() as db:
                for aid in (*ids_grupo, id_avulso):
                    agd = await db.get(Agendamento, aid)
                    self.assertTrue(agd.lembrete_24h_enviado)

            # Nova execução às 08:30 (quando 09:30 entraria na janela 24h) envia ZERO mensagens
            mock_wa.reset_mock()
            mock_dt.now.return_value = dt_sp(2030, 1, 22, 8, 30)
            async with self.sessions() as db:
                await reminder_service.verificar_e_enviar_lembretes_agendamento(
                    db, usar_grupos_familia=True
                )
            mock_wa.assert_not_awaited()

            # 2) Janela de 1h às 08:00 do dia do corte (09:00 = 60min; 09:30..10:30 ainda fora da janela 50..70min)
            mock_wa.reset_mock()
            mock_dt.now.return_value = dt_sp(2030, 1, 23, 8, 0)
            async with self.sessions() as db:
                await reminder_service.verificar_e_enviar_lembretes_agendamento(
                    db, usar_grupos_familia=True
                )

            self.assertEqual(mock_wa.await_count, 2)  # 1 consolidado (grupo) + 1 individual (avulso)
            envios_1h = {c.args[0]: c.args[1] for c in mock_wa.await_args_list}
            msg_pai_1h = envios_1h["5573991110001"]
            self.assertIn("~1 hora", msg_pai_1h)
            for esperado in ("Roberto Pai", "Filho 1", "Filho 2", "Filho 3", "09:00", "09:30", "10:00", "10:30"):
                self.assertIn(esperado, msg_pai_1h)

            async with self.sessions() as db:
                for aid in (*ids_grupo, id_avulso):
                    agd = await db.get(Agendamento, aid)
                    self.assertTrue(agd.lembrete_1h_enviado)

            # 3) Janela de 30min às 08:30 do dia do corte (09:00 = 30min; 09:30 = 60min mas já tem 1h marcada!)
            mock_wa.reset_mock()
            mock_dt.now.return_value = dt_sp(2030, 1, 23, 8, 30)
            async with self.sessions() as db:
                await reminder_service.verificar_e_enviar_lembretes_agendamento(
                    db, usar_grupos_familia=True
                )

            self.assertEqual(mock_wa.await_count, 2)  # 1 consolidado 30min (grupo) + 1 individual 30min (avulso)
            envios_30m = {c.args[0]: c.args[1] for c in mock_wa.await_args_list}
            msg_pai_30m = envios_30m["5573991110001"]
            self.assertIn("~30 minutos", msg_pai_30m)
            for esperado in ("Roberto Pai", "Filho 1", "Filho 2", "Filho 3", "09:00", "09:30", "10:00", "10:30"):
                self.assertIn(esperado, msg_pai_30m)

            async with self.sessions() as db:
                for aid in (*ids_grupo, id_avulso):
                    agd = await db.get(Agendamento, aid)
                    self.assertTrue(agd.lembrete_30min_enviado)

            # Às 09:00 (quando 09:30 ficaria a 30min), nenhum lembrete adicional é enviado
            mock_wa.reset_mock()
            mock_dt.now.return_value = dt_sp(2030, 1, 23, 9, 0)
            async with self.sessions() as db:
                await reminder_service.verificar_e_enviar_lembretes_agendamento(
                    db, usar_grupos_familia=True
                )
            mock_wa.assert_not_awaited()

    async def test_08_cenario_6_admin_marcar_grupo_e_hooks_ligado_vs_desligado(self):
        from app.routers import agenda, cliente_publico
        from app.services.familia_agendamento_service import criar_dependente

        # Domingo 20/01/2030 às 20:00 (fora do expediente e domingo) -> admin DEVE conseguir!
        domingo = date(2030, 1, 20)
        async with self.sessions() as db:
            f1 = await criar_dependente(db, 1, "Filho Domingo")

        self.logar_staff("admin")
        r_admin = await self.fam_client.post(
            "/marcar-horario-grupo",
            json={
                "cliente_id": 1,
                "participantes": [
                    {"dependente_id": None, "barbeiro_id": 1, "data": domingo.isoformat(), "hora": "20:00", "servico_ids": [1]},
                    {"dependente_id": f1.id, "barbeiro_id": 1, "data": domingo.isoformat(), "hora": "20:30", "servico_ids": [1]},
                ],
            },
        )
        self.assertEqual(r_admin.status_code, 201, r_admin.text)
        ids_criados = [i["agendamento_id"] for i in r_admin.json()["itens"]]
        self.assertEqual(len(ids_criados), 2)

        # Hooks com app.state.familia_agendamentos = True
        with patch.object(agenda.templates, "TemplateResponse", wraps=agenda.templates.TemplateResponse) as render_ag:
            r_ag = await self.fam_client.get("/agendamentos", params={"data": domingo.isoformat()})
            self.assertEqual(r_ag.status_code, 200)
            ctx_ag = render_ag.call_args.args[1]
            self.assertTrue(ctx_ag["exibir_familia"])
            self.assertEqual(set(ctx_ag["grupos_mapa"].keys()), set(ids_criados))
            self.assertEqual(ctx_ag["grupos_mapa"][ids_criados[1]]["nome_atendido"], "Filho Domingo")
            self.assertTrue(ctx_ag["grupos_mapa"][ids_criados[1]]["eh_dependente"])

            r_mh = await self.fam_client.get("/marcar-horario")
            self.assertEqual(r_mh.status_code, 200)
            self.assertTrue(render_ag.call_args.args[1]["exibir_familia"])

        self.logar_cliente(1, "Roberto Pai")
        with patch.object(
            cliente_publico.templates, "TemplateResponse", wraps=cliente_publico.templates.TemplateResponse
        ) as render_cli:
            r_cag = await self.fam_client.get("/cliente/agendar")
            self.assertEqual(r_cag.status_code, 200)
            ctx_cag = render_cli.call_args.args[1]
            self.assertTrue(ctx_cag["exibir_familia"])
            self.assertEqual([d.nome for d in ctx_cag["dependentes_cliente"]], ["Filho Domingo"])

            r_meus = await self.fam_client.get("/cliente/meus-agendamentos")
            self.assertEqual(r_meus.status_code, 200)
            ctx_meus = render_cli.call_args.args[1]
            self.assertTrue(ctx_meus["exibir_familia"])
            self.assertEqual(set(ctx_meus["grupos_mapa"].keys()), set(ids_criados))

        # Modo desligado: app.state.familia_agendamentos = False -> ZERO query nas 3 tabelas novas!
        self.fam_app.state.familia_agendamentos = False
        sqls = []

        def capturar_sql(conn, cursor, statement, parameters, context, executemany):
            sqls.append(statement.lower())

        event.listen(self.engine.sync_engine, "before_cursor_execute", capturar_sql)
        try:
            self.logar_cliente(1, "Roberto Pai")
            with patch.object(
                cliente_publico.templates, "TemplateResponse", wraps=cliente_publico.templates.TemplateResponse
            ) as render_cli_off:
                self.assertEqual((await self.fam_client.get("/cliente/agendar")).status_code, 200)
                self.assertFalse(render_cli_off.call_args.args[1]["exibir_familia"])
                self.assertEqual(render_cli_off.call_args.args[1]["dependentes_cliente"], [])
                self.assertEqual((await self.fam_client.get("/cliente/meus-agendamentos")).status_code, 200)
                self.assertFalse(render_cli_off.call_args.args[1]["exibir_familia"])
                self.assertEqual(render_cli_off.call_args.args[1]["grupos_mapa"], {})

            self.logar_staff("admin")
            with patch.object(
                agenda.templates, "TemplateResponse", wraps=agenda.templates.TemplateResponse
            ) as render_ag_off:
                self.assertEqual(
                    (await self.fam_client.get("/agendamentos", params={"data": domingo.isoformat()})).status_code, 200
                )
                self.assertFalse(render_ag_off.call_args.args[1]["exibir_familia"])
                self.assertEqual(render_ag_off.call_args.args[1]["grupos_mapa"], {})
                self.assertEqual((await self.fam_client.get("/marcar-horario")).status_code, 200)
                self.assertFalse(render_ag_off.call_args.args[1]["exibir_familia"])
        finally:
            event.remove(self.engine.sync_engine, "before_cursor_execute", capturar_sql)

        for tabela in ("cliente_dependentes", "agendamento_grupos", "agendamento_grupo_itens"):
            self.assertFalse(
                any(tabela in q for q in sqls),
                f"Tabela aditiva '{tabela}' não deveria ser consultada com familia_agendamentos=False",
            )


class FamiliaSQLiteTests(FamiliaCases, FamiliaFixtures, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await base.PaymentRollbackTests.asyncSetUp(self)
        await self.preparar_ambiente_familia(base.TEST_KEY, instalar_27=True)


if __name__ == "__main__":
    unittest.main()
