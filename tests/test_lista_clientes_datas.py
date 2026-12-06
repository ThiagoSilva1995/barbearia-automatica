"""Testes de última visita e próximo agendamento na Lista de Clientes (/lista-clientes)."""
from datetime import date, datetime, time, timezone
import unittest
from unittest.mock import patch
import pytz

import test_auth_access as base

setUpModule = base.setUpModule

TZ_SP = pytz.timezone("America/Sao_Paulo")
AGORA_PADRAO = TZ_SP.localize(datetime(2030, 5, 15, 14, 0, 0))
HOJE_PADRAO = date(2030, 5, 15)


class ListaClientesDatasTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await base.PaymentRollbackTests.asyncSetUp(self)
        from app.routers import cadastros
        from app.services import admin_service

        self.router = cadastros
        self.service = admin_service

    async def _criar_cliente(self, cliente_id: int, nome: str, telefone: str):
        from app.models import Cliente

        async with self.sessions() as db:
            db.add(
                Cliente(
                    id=cliente_id,
                    nome=nome,
                    telefone=telefone,
                    data_nascimento=date(1995, 4, 10),
                )
            )
            await db.commit()

    async def _criar_agendamento(
        self,
        *,
        cliente_id: int,
        barbeiro_id: int = 1,
        data: date,
        hora: time,
        pago: bool = False,
        is_confirmed: bool = False,
    ):
        from app.models import Agendamento

        async with self.sessions() as db:
            db.add(
                Agendamento(
                    cliente_id=cliente_id,
                    barbeiro_id=barbeiro_id,
                    data=data,
                    hora=hora,
                    duracao_minutos=30,
                    pago=pago,
                    is_confirmed=is_confirmed,
                )
            )
            await db.commit()

    async def _consultar_por_id(self, *, q: str = "", pagina: int = 1, agora: datetime = AGORA_PADRAO):
        async with self.sessions() as db:
            contexto = await self.service.get_pagina_clientes_com_visitas(
                db, q=q, pagina=pagina, agora=agora
            )
        return contexto, {item["cliente"].id: item for item in contexto["clientes"]}

    async def test_01_cliente_sem_agendamento_retorna_none_em_ambas_datas(self):
        await self._criar_cliente(10, "Bruno Sem Visitas", "5511900000010")
        _, mapa = await self._consultar_por_id(q="Bruno")
        item = mapa[10]
        self.assertIsNone(item["ultima_visita"])
        self.assertIsNone(item["proximo_agendamento"])
        self.assertEqual(item["visitas_total"], 0)
        self.assertEqual(item["visitas_ultima_semana"], 0)

    async def test_02_multiplos_agendamentos_passados_retorna_mais_recente(self):
        await self._criar_cliente(11, "Carlos Historico", "5511900000011")
        await self._criar_agendamento(cliente_id=11, data=date(2030, 1, 10), hora=time(10, 0), pago=True)
        await self._criar_agendamento(cliente_id=11, data=date(2030, 5, 12), hora=time(16, 30), pago=False)
        await self._criar_agendamento(cliente_id=11, data=date(2030, 4, 20), hora=time(11, 0), pago=True)

        _, mapa = await self._consultar_por_id(q="Carlos")
        item = mapa[11]
        self.assertIsInstance(item["ultima_visita"], date)
        self.assertEqual(item["ultima_visita"], date(2030, 5, 12))
        self.assertIsNone(item["proximo_agendamento"])

    async def test_03_hoje_passado_ou_pago_vs_hoje_futuro_nao_pago(self):
        # Cliente A: hoje exatamente na hora atual (<= entra em ultima_visita) + hoje mais tarde não pago
        await self._criar_cliente(12, "Daniel Hoje", "5511900000012")
        await self._criar_agendamento(cliente_id=12, data=HOJE_PADRAO, hora=time(14, 0), pago=False)
        await self._criar_agendamento(cliente_id=12, data=HOJE_PADRAO, hora=time(17, 30), pago=False)

        # Cliente B: hoje mais tarde JÁ PAGO (entra em ultima_visita, não em proximo_agendamento)
        # + hoje ainda mais tarde NÃO pago (entra em proximo_agendamento)
        await self._criar_cliente(13, "Eduardo Pago Hoje", "5511900000013")
        await self._criar_agendamento(cliente_id=13, data=HOJE_PADRAO, hora=time(15, 0), pago=True)
        await self._criar_agendamento(cliente_id=13, data=HOJE_PADRAO, hora=time(18, 0), pago=False)

        # Cliente C: só agendamento futuro hoje não pago -> ultima_visita is None
        await self._criar_cliente(14, "Fabio So Futuro", "5511900000014")
        await self._criar_agendamento(cliente_id=14, data=HOJE_PADRAO, hora=time(16, 0), pago=False)

        _, mapa = await self._consultar_por_id()

        item_a = mapa[12]
        self.assertEqual(item_a["ultima_visita"], HOJE_PADRAO)
        self.assertIsInstance(item_a["ultima_visita"], date)
        self.assertEqual(item_a["proximo_agendamento"], {"data": HOJE_PADRAO, "hora": time(17, 30)})
        self.assertIsInstance(item_a["proximo_agendamento"]["data"], date)
        self.assertIsInstance(item_a["proximo_agendamento"]["hora"], time)

        item_b = mapa[13]
        self.assertEqual(item_b["ultima_visita"], HOJE_PADRAO)
        self.assertEqual(item_b["proximo_agendamento"], {"data": HOJE_PADRAO, "hora": time(18, 0)})

        item_c = mapa[14]
        self.assertIsNone(item_c["ultima_visita"])
        self.assertEqual(item_c["proximo_agendamento"], {"data": HOJE_PADRAO, "hora": time(16, 0)})

    async def test_04_multiplos_futuros_escolhe_mais_proximo_e_ignora_futuro_pago(self):
        await self._criar_cliente(15, "Gabriel Futuros", "5511900000015")
        # Futuro mais próximo, mas marcado como pago -> conta em ultima_visita e é ignorado em proximo_agendamento
        await self._criar_agendamento(cliente_id=15, data=date(2030, 5, 16), hora=time(9, 0), pago=True)
        # Futuros não pagos em ordem embaralhada (datas e horários no mesmo dia)
        await self._criar_agendamento(cliente_id=15, data=date(2030, 5, 20), hora=time(10, 0), pago=False)
        await self._criar_agendamento(cliente_id=15, data=date(2030, 5, 17), hora=time(15, 0), pago=False)
        await self._criar_agendamento(cliente_id=15, data=date(2030, 5, 17), hora=time(10, 30), pago=False)

        _, mapa = await self._consultar_por_id(q="Gabriel")
        item = mapa[15]
        self.assertEqual(item["ultima_visita"], date(2030, 5, 16))
        self.assertEqual(
            item["proximo_agendamento"],
            {"data": date(2030, 5, 17), "hora": time(10, 30)},
        )

    async def test_05_fuso_utc_converte_para_sao_paulo(self):
        await self._criar_cliente(16, "Henrique Fuso", "5511900000016")
        # 17:00 UTC em 2030-05-15 corresponde a 14:00 America/Sao_Paulo (-03:00)
        agora_utc = datetime(2030, 5, 15, 17, 0, 0, tzinfo=timezone.utc)
        await self._criar_agendamento(cliente_id=16, data=HOJE_PADRAO, hora=time(13, 30), pago=False)
        await self._criar_agendamento(cliente_id=16, data=HOJE_PADRAO, hora=time(14, 30), pago=False)

        _, mapa = await self._consultar_por_id(q="Henrique", agora=agora_utc)
        item = mapa[16]
        self.assertEqual(item["ultima_visita"], HOJE_PADRAO)
        self.assertEqual(item["proximo_agendamento"], {"data": HOJE_PADRAO, "hora": time(14, 30)})

    async def test_06_rota_asgi_busca_paginacao_e_sem_n_mais_1(self):
        from sqlalchemy import event

        # Cria 30 clientes para exercitar 2 páginas (25 + 5), alguns com passado e futuro
        for i in range(30):
            cid = 200 + i
            await self._criar_cliente(cid, f"Lote Datas {i:02}", f"551191111{i:04}")
            if i % 2 == 0:
                await self._criar_agendamento(
                    cliente_id=cid, data=date(2030, 5, 10), hora=time(9, i), pago=True
                )
            if i % 3 == 0:
                await self._criar_agendamento(
                    cliente_id=cid, data=date(2030, 5, 25), hora=time(10, i), pago=False
                )

        statements = []

        def capture(conn, cursor, statement, parameters, context, executemany):
            statements.append(statement.strip().split()[0].upper())

        event.listen(self.engine.sync_engine, "before_cursor_execute", capture)
        try:
            with patch.object(self.service, "datetime") as mock_dt:
                mock_dt.now.return_value = AGORA_PADRAO
                with patch.object(
                    self.router.templates,
                    "TemplateResponse",
                    wraps=self.router.templates.TemplateResponse,
                ) as render:
                    for pagina, esperado_qtd in ((1, 25), (2, 5)):
                        statements.clear()
                        resp = await self.client.get(
                            "/lista-clientes", params={"q": "Lote Datas", "pagina": pagina}
                        )
                        self.assertEqual(resp.status_code, 200, resp.text)
                        # Garante exatamente 3 SELECTs (count, pagina, agregacao unica) sem N+1
                        self.assertEqual(statements, ["SELECT", "SELECT", "SELECT"])
                        # Valida HTML renderizado (contrato Backend <-> Frontend)
                        self.assertIn("Última visita", resp.text)
                        self.assertIn("Próximo agendamento", resp.text)
                        self.assertIn("data-cliente-ultima-visita", resp.text)
                        self.assertIn("data-cliente-proximo-agendamento", resp.text)
                        self.assertIn("10/05/2030", resp.text)
                        self.assertIn("Nenhuma visita registrada", resp.text)
                        self.assertIn("Nenhum próximo agendamento", resp.text)
                        if pagina == 1:
                            self.assertIn("25/05/2030 às 10:00", resp.text)
                        else:
                            self.assertIn("25/05/2030 às 10:27", resp.text)
                        ctx = render.call_args.args[1]
                        self.assertEqual(len(ctx["clientes"]), esperado_qtd)
                        self.assertEqual(ctx["total_clientes"], 30)
                        self.assertEqual(ctx["total_paginas"], 2)
                        for item in ctx["clientes"]:
                            idx = item["cliente"].id - 200
                            self.assertIn("ultima_visita", item)
                            self.assertIn("proximo_agendamento", item)
                            if idx % 2 == 0:
                                self.assertEqual(item["ultima_visita"], date(2030, 5, 10))
                            else:
                                self.assertIsNone(item["ultima_visita"])
                            if idx % 3 == 0:
                                self.assertEqual(
                                    item["proximo_agendamento"],
                                    {"data": date(2030, 5, 25), "hora": time(10, idx)},
                                )
                            else:
                                self.assertIsNone(item["proximo_agendamento"])
        finally:
            event.remove(self.engine.sync_engine, "before_cursor_execute", capture)


if __name__ == "__main__":
    unittest.main()
