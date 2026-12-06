"""Validação de Dependentes e Agendamento em Família em PostgreSQL 15.18 descartável (tmpfs/loopback)."""
import asyncio
from datetime import date, time
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import run_postgresql_validation as infra
from test_familia_agendamentos import FamiliaCases, FamiliaFixtures

OriginalCase = infra.PostgreSQLValidationTests


class FamiliaPostgreSQLTests(FamiliaCases, FamiliaFixtures, unittest.IsolatedAsyncioTestCase):
    remove_schema = OriginalCase.remove_schema

    async def asyncSetUp(self):
        await OriginalCase.asyncSetUp(self)
        await self.preparar_ambiente_familia(infra.KEY, instalar_27=True)

    async def test_09_concorrencia_real_postgresql_dois_grupos_mesmo_bloco_sequencial(self):
        """Duas requisições concorrentes disputam exatamente o mesmo bloco sequencial: 1 vence, 1 falha sem reserva parcial."""
        from sqlalchemy import func, select

        from app.models import Agendamento
        from app.models.familia_agendamento import AgendamentoGrupo, AgendamentoGrupoItem
        from app.services.familia_agendamento_service import (
            criar_agendamento_grupo,
            criar_dependente,
        )

        data_alvo = date(2030, 1, 24)
        async with self.sessions() as db:
            f1 = await criar_dependente(db, 1, "Filho Corrida 1")
            f2 = await criar_dependente(db, 2, "Filho Corrida 2")
            antes_agds = await db.scalar(select(func.count()).select_from(Agendamento))

        async def tentar_grupo(cliente_id: int, dep_id: int):
            async with self.sessions() as db:
                try:
                    res = await criar_agendamento_grupo(
                        db,
                        cliente_id,
                        [
                            {
                                "dependente_id": None,
                                "barbeiro_id": 1,
                                "data": data_alvo,
                                "hora": time(9, 0),
                                "servico_ids": [1],
                            },
                            {
                                "dependente_id": dep_id,
                                "barbeiro_id": 1,
                                "data": data_alvo,
                                "hora": time(9, 30),
                                "servico_ids": [1],
                            },
                        ],
                        ignorar_regras_horario=False,
                    )
                    return ("ok", res["grupo_id"])
                except ValueError as exc:
                    return ("erro", str(exc))

        resultados = await asyncio.gather(
            tentar_grupo(1, f1.id),
            tentar_grupo(2, f2.id),
        )
        sucessos = [r for r in resultados if r[0] == "ok"]
        falhas = [r for r in resultados if r[0] == "erro"]
        self.assertEqual(len(sucessos), 1, resultados)
        self.assertEqual(len(falhas), 1, resultados)

        async with self.sessions() as db:
            depois_agds = await db.scalar(select(func.count()).select_from(Agendamento))
            qtd_grupos = await db.scalar(select(func.count()).select_from(AgendamentoGrupo))
            qtd_itens = await db.scalar(select(func.count()).select_from(AgendamentoGrupoItem))
            # Exatamente 2 agendamentos gravados (o vencedor completo; zero parcial do perdedor!)
            self.assertEqual(depois_agds - antes_agds, 2)
            self.assertEqual(qtd_grupos, 1)
            self.assertEqual(qtd_itens, 2)


if __name__ == "__main__":
    infra.PostgreSQLValidationTests = FamiliaPostgreSQLTests
    raise SystemExit(infra.main())
