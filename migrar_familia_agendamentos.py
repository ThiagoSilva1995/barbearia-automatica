"""Migração aditiva de Dependentes e Agendamento em Família sobre as 24 tabelas (24 -> 27 tabelas).

Nunca executa DDL em import ou startup; exige conexão explicitamente autorizada.
"""
from sqlalchemy import func, inspect, select, text


def _tabelas_familia():
    from app.models.familia_agendamento import BaseFamilia

    return list(BaseFamilia.metadata.sorted_tables)


async def _preparar_conexao(conn, autorizado):
    if autorizado is not True:
        raise PermissionError("Operação exige autorização específica para esta conexão.")
    if conn.dialect.name not in ("postgresql", "sqlite"):
        raise RuntimeError("Banco não suportado pela migração de agendamento em família.")
    if conn.dialect.name == "sqlite":
        if await conn.scalar(text("PRAGMA foreign_keys")) != 1:
            raise RuntimeError("Habilite PRAGMA foreign_keys antes de migrar agendamento em família.")
        from migrar_historico_financeiro import _proteger_ddl

        await _proteger_ddl(conn)
    else:
        await conn.execute(text("SELECT pg_advisory_xact_lock(184556, 7500)"))


async def validar_estrutura_familia(conn):
    """Confere apenas as 3 tabelas de BaseFamilia (colunas, tipos, PK, UK, checks, FK, índices)."""
    from migrar_promocoes import _conferir

    tabelas = _tabelas_familia()
    await conn.run_sync(lambda sync: _conferir(sync, tabelas))


async def criar_estrutura_familia(conn, *, autorizado=False):
    """Cria e valida somente as 3 tabelas de BaseFamilia sobre um esquema com `clientes` e `agendamentos`."""
    await _preparar_conexao(conn, autorizado)
    tabelas = _tabelas_familia()
    async with conn.begin_nested():
        def conferir_origens(sync):
            inspector = inspect(sync)
            for origem in ("clientes", "agendamentos"):
                if (
                    not inspector.has_table(origem)
                    or inspector.get_pk_constraint(origem)["constrained_columns"] != ["id"]
                ):
                    raise RuntimeError(f"Tabela origem '{origem}' ausente ou incompatível.")
            if any(inspector.has_table(t.name) for t in tabelas):
                raise RuntimeError(
                    "Estrutura de agendamento em família já existe ou está parcial; criação recusada."
                )

        await conn.run_sync(conferir_origens)
        for table in tabelas:
            await conn.run_sync(lambda sync, t=table: t.create(sync))
        await validar_estrutura_familia(conn)


async def estado_estrutura_familia(conn):
    """Confere as 24 tabelas existentes e o estado das 3 tabelas de BaseFamilia."""
    from migrar_alerta_diario_promocoes import validar_instalacao_alerta_diario

    await validar_instalacao_alerta_diario(conn)
    tabelas = _tabelas_familia()

    def check(connection):
        inspector = inspect(connection)
        names = set(inspector.get_table_names())
        expected = {t.name for t in tabelas}
        present = expected & names
        if not present:
            return "ausente"
        if present != expected:
            raise RuntimeError(
                "Estrutura de agendamento em família parcial ou divergente; recusada sem alteração automática."
            )
        return "presente"

    estado = await conn.run_sync(check)
    if estado == "ausente":
        return "ausente"
    await validar_estrutura_familia(conn)
    return "completo"


async def validar_instalacao_familia(conn):
    """Valida a instalação completa (24 tabelas anteriores + 3 tabelas de família = 27)."""
    if await estado_estrutura_familia(conn) != "completo":
        raise RuntimeError(
            "Estrutura de agendamento em família não instalada; ativação recusada sem executar migração."
        )


async def aplicar(conn, *, autorizado=False):
    """Aplica migração aditiva das 3 tabelas de BaseFamilia sobre as 24 tabelas validadas."""
    await _preparar_conexao(conn, autorizado)
    if await estado_estrutura_familia(conn) != "ausente":
        raise RuntimeError(
            "Estrutura de agendamento em família já instalada; criação não será repetida."
        )
    tabelas = _tabelas_familia()
    async with conn.begin_nested():
        for table in tabelas:
            await conn.run_sync(lambda sync, t=table: t.create(sync))
        await validar_instalacao_familia(conn)
    # Commit é exclusivamente do chamador. Nenhum registro das 24 tabelas anteriores é alterado.


async def reverter(conn, *, autorizado=False, ignorar_registros=False):
    """Remove as 3 tabelas aditivas de BaseFamilia preservando integralmente as 24 tabelas anteriores."""
    await _preparar_conexao(conn, autorizado)
    await validar_instalacao_familia(conn)
    tabelas = _tabelas_familia()
    async with conn.begin_nested():
        if conn.dialect.name == "postgresql":
            await conn.execute(
                text(
                    "LOCK TABLE "
                    + ", ".join(t.name for t in tabelas)
                    + " IN ACCESS EXCLUSIVE MODE"
                )
            )
            await validar_estrutura_familia(conn)
        if not ignorar_registros:
            for table in tabelas:
                if await conn.scalar(select(func.count()).select_from(table)):
                    raise RuntimeError(
                        f"Há registros em '{table.name}'; reversão automática recusada sem confirmação."
                    )
        for table in reversed(tabelas):
            await conn.run_sync(lambda sync, t=table: t.drop(sync))


async def _cli():
    import argparse

    parser = argparse.ArgumentParser(
        description="Migração aditiva de Agendamento em Família (24 -> 27 tabelas); não executar sem autorização."
    )
    parser.add_argument("--aplicar-autorizado", action="store_true", required=True)
    args = parser.parse_args()

    from app.database import engine

    if engine.dialect.name != "postgresql":
        raise RuntimeError("CLI persistente exige PostgreSQL.")
    async with engine.begin() as conn:
        await aplicar(conn, autorizado=args.aplicar_autorizado)
    await engine.dispose()
    print(
        "Migração aditiva de Agendamento em Família concluída (27 tabelas); 24 tabelas anteriores preservadas."
    )


if __name__ == "__main__":
    import asyncio

    asyncio.run(_cli())
