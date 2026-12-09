"""Migração aditiva de Alerta Diário de Promoções sobre as 22 tabelas da 8003 (22 -> 24 tabelas).

Nunca executa DDL em import ou startup; exige conexão explicitamente autorizada.
"""
from sqlalchemy import func, inspect, select, text


def _tabelas_alerta_diario():
    from app.models.alerta_diario_promocao import BaseAlertaDiario
    return list(BaseAlertaDiario.metadata.sorted_tables)


async def _preparar_conexao(conn, autorizado):
    if autorizado is not True:
        raise PermissionError("Operação exige autorização específica para esta conexão.")
    if conn.dialect.name not in ("postgresql", "sqlite"):
        raise RuntimeError("Banco não suportado pela migração de alerta diário.")
    if conn.dialect.name == "sqlite":
        if await conn.scalar(text("PRAGMA foreign_keys")) != 1:
            raise RuntimeError("Habilite PRAGMA foreign_keys antes de migrar alerta diário.")
        from migrar_historico_financeiro import _proteger_ddl
        await _proteger_ddl(conn)
    else:
        await conn.execute(text("SELECT pg_advisory_xact_lock(184556, 7400)"))


async def validar_estrutura_alerta_diario(conn):
    """Confere apenas as 2 tabelas de BaseAlertaDiario (colunas, tipos, PK, UK, checks, FK, índices)."""
    from migrar_promocoes import _conferir

    tabelas = _tabelas_alerta_diario()
    await conn.run_sync(lambda sync: _conferir(sync, tabelas))


async def criar_estrutura_alerta_diario(conn, *, autorizado=False):
    """Cria e valida somente as 2 tabelas de BaseAlertaDiario sobre um esquema que já contém `promocoes`."""
    await _preparar_conexao(conn, autorizado)
    tabelas = _tabelas_alerta_diario()
    async with conn.begin_nested():
        def conferir_origem(sync):
            inspector = inspect(sync)
            if not inspector.has_table("promocoes") or inspector.get_pk_constraint("promocoes")["constrained_columns"] != ["id"]:
                raise RuntimeError("Tabela origem 'promocoes' ausente ou incompatível.")
            if any(inspector.has_table(t.name) for t in tabelas):
                raise RuntimeError("Estrutura de alerta diário já existe ou está parcial; criação recusada.")

        await conn.run_sync(conferir_origem)
        for table in tabelas:
            await conn.run_sync(lambda sync, t=table: t.create(sync))
        await validar_estrutura_alerta_diario(conn)


async def estado_estrutura_alerta_diario(conn):
    """Confere as 22 tabelas existentes na 8003 e o estado das 2 tabelas de BaseAlertaDiario."""
    from migrar_promocoes_8003 import validar_instalacao

    await validar_instalacao(conn)
    tabelas = _tabelas_alerta_diario()

    def check(connection):
        inspector = inspect(connection)
        names = set(inspector.get_table_names())
        expected = {t.name for t in tabelas}
        present = expected & names
        if not present:
            return "ausente"
        if present != expected:
            raise RuntimeError(
                "Estrutura de alerta diário parcial ou divergente; recusada sem alteração automática."
            )
        return "presente"

    estado = await conn.run_sync(check)
    if estado == "ausente":
        return "ausente"
    await validar_estrutura_alerta_diario(conn)
    return "completo"


async def validar_instalacao_alerta_diario(conn):
    """Valida a instalação completa (22 tabelas base+promoções+financeiro + 2 tabelas alerta diário = 24)."""
    if await estado_estrutura_alerta_diario(conn) != "completo":
        raise RuntimeError(
            "Estrutura de alerta diário de promoções não instalada; ativação recusada sem executar migração."
        )


async def aplicar(conn, *, autorizado=False):
    """Aplica migração aditiva das 2 tabelas de BaseAlertaDiario sobre as 22 tabelas validadas."""
    await _preparar_conexao(conn, autorizado)
    if await estado_estrutura_alerta_diario(conn) != "ausente":
        raise RuntimeError("Estrutura de alerta diário já instalada; criação não será repetida.")
    tabelas = _tabelas_alerta_diario()
    async with conn.begin_nested():
        for table in tabelas:
            await conn.run_sync(lambda sync, t=table: t.create(sync))
        await validar_instalacao_alerta_diario(conn)
    # Commit é exclusivamente do chamador. Nenhum registro das 22 tabelas anteriores é alterado.


async def reverter(conn, *, autorizado=False, ignorar_registros=False):
    """Remove as 2 tabelas aditivas de BaseAlertaDiario preservando integralmente as 22 tabelas anteriores."""
    await _preparar_conexao(conn, autorizado)
    await validar_instalacao_alerta_diario(conn)
    tabelas = _tabelas_alerta_diario()
    async with conn.begin_nested():
        if conn.dialect.name == "postgresql":
            await conn.execute(
                text("LOCK TABLE " + ", ".join(t.name for t in tabelas) + " IN ACCESS EXCLUSIVE MODE")
            )
            await validar_estrutura_alerta_diario(conn)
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
        description="Migração aditiva de Alerta Diário de Promoções (22 -> 24 tabelas); não executar sem autorização."
    )
    parser.add_argument("--aplicar-autorizado", action="store_true", required=True)
    args = parser.parse_args()

    from app.database import engine

    if engine.dialect.name != "postgresql":
        raise RuntimeError("CLI persistente exige PostgreSQL.")
    async with engine.begin() as conn:
        await aplicar(conn, autorizado=args.aplicar_autorizado)
    await engine.dispose()
    print("Migração aditiva de Alerta Diário concluída (24 tabelas); 22 tabelas anteriores preservadas.")


if __name__ == "__main__":
    import asyncio

    asyncio.run(_cli())
