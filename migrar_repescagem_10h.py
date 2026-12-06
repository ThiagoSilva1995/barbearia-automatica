"""Migração aditiva de Repescagem 10h de Promoções sobre as 27 tabelas (27 -> 29 tabelas).

Nunca executa DDL em import ou startup; exige conexão explicitamente autorizada.
"""
from sqlalchemy import func, inspect, select, text


def _tabelas_repescagem():
    from app.models.alerta_repescagem_promocao import BaseRepescagemPromocao

    return list(BaseRepescagemPromocao.metadata.sorted_tables)


async def _preparar_conexao(conn, autorizado):
    if autorizado is not True:
        raise PermissionError("Operação exige autorização específica para esta conexão.")
    if conn.dialect.name not in ("postgresql", "sqlite"):
        raise RuntimeError("Banco não suportado pela migração de repescagem 10h.")
    if conn.dialect.name == "sqlite":
        if await conn.scalar(text("PRAGMA foreign_keys")) != 1:
            raise RuntimeError("Habilite PRAGMA foreign_keys antes de migrar repescagem 10h.")
        from migrar_historico_financeiro import _proteger_ddl

        await _proteger_ddl(conn)
    else:
        await conn.execute(text("SELECT pg_advisory_xact_lock(184556, 7600)"))


async def validar_estrutura_repescagem(conn):
    """Confere apenas as 2 tabelas de BaseRepescagemPromocao (colunas, tipos, PK, UK, checks, FK, índices)."""
    from migrar_promocoes import _conferir

    tabelas = _tabelas_repescagem()
    await conn.run_sync(lambda sync: _conferir(sync, tabelas))


async def criar_estrutura_repescagem(conn, *, autorizado=False):
    """Cria e valida somente as 2 tabelas de BaseRepescagemPromocao sobre esquema com `promocoes`."""
    await _preparar_conexao(conn, autorizado)
    tabelas = _tabelas_repescagem()
    async with conn.begin_nested():
        def conferir_origem(sync):
            inspector = inspect(sync)
            if (
                not inspector.has_table("promocoes")
                or inspector.get_pk_constraint("promocoes")["constrained_columns"] != ["id"]
            ):
                raise RuntimeError("Tabela origem 'promocoes' ausente ou incompatível.")
            if any(inspector.has_table(t.name) for t in tabelas):
                raise RuntimeError(
                    "Estrutura de repescagem 10h já existe ou está parcial; criação recusada."
                )

        await conn.run_sync(conferir_origem)
        for table in tabelas:
            await conn.run_sync(lambda sync, t=table: t.create(sync))
        await validar_estrutura_repescagem(conn)


async def estado_estrutura_repescagem(conn):
    """Confere as 27 tabelas existentes e o estado das 2 tabelas de BaseRepescagemPromocao."""
    from migrar_familia_agendamentos import validar_instalacao_familia

    await validar_instalacao_familia(conn)
    tabelas = _tabelas_repescagem()

    def check(connection):
        inspector = inspect(connection)
        names = set(inspector.get_table_names())
        expected = {t.name for t in tabelas}
        present = expected & names
        if not present:
            return "ausente"
        if present != expected:
            raise RuntimeError(
                "Estrutura de repescagem 10h parcial ou divergente; recusada sem alteração automática."
            )
        return "presente"

    estado = await conn.run_sync(check)
    if estado == "ausente":
        return "ausente"
    await validar_estrutura_repescagem(conn)
    return "completo"


async def validar_instalacao_repescagem(conn):
    """Valida a instalação completa (27 tabelas anteriores + 2 tabelas repescagem = 29)."""
    if await estado_estrutura_repescagem(conn) != "completo":
        raise RuntimeError(
            "Estrutura de repescagem 10h não instalada; ativação recusada sem executar migração."
        )


async def aplicar(conn, *, autorizado=False):
    """Aplica migração aditiva das 2 tabelas de BaseRepescagemPromocao sobre as 27 tabelas validadas."""
    await _preparar_conexao(conn, autorizado)
    if await estado_estrutura_repescagem(conn) != "ausente":
        raise RuntimeError(
            "Estrutura de repescagem 10h já instalada; criação não será repetida."
        )
    tabelas = _tabelas_repescagem()
    async with conn.begin_nested():
        for table in tabelas:
            await conn.run_sync(lambda sync, t=table: t.create(sync))
        await validar_instalacao_repescagem(conn)
    # Commit é exclusivamente do chamador. Nenhum registro das 27 tabelas anteriores é alterado.


async def reverter(conn, *, autorizado=False, ignorar_registros=False):
    """Remove as 2 tabelas aditivas de BaseRepescagemPromocao preservando integralmente as 27 tabelas anteriores."""
    await _preparar_conexao(conn, autorizado)
    await validar_instalacao_repescagem(conn)
    tabelas = _tabelas_repescagem()
    async with conn.begin_nested():
        if conn.dialect.name == "postgresql":
            await conn.execute(
                text(
                    "LOCK TABLE "
                    + ", ".join(t.name for t in tabelas)
                    + " IN ACCESS EXCLUSIVE MODE"
                )
            )
            await validar_estrutura_repescagem(conn)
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
        description="Migração aditiva de Repescagem 10h de Promoções (27 -> 29 tabelas); não executar sem autorização."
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
        "Migração aditiva de Repescagem 10h concluída (29 tabelas); 27 tabelas anteriores preservadas."
    )


if __name__ == "__main__":
    import asyncio

    asyncio.run(_cli())
