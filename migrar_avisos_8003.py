"""Migração aditiva candidata de Avisos V2 sobre as 22 tabelas da 8003.

Nunca executa DDL em import ou startup; exige conexão explicitamente autorizada.
"""
from sqlalchemy import inspect


def _tabelas_avisos():
    from app.models.ofertas_whatsapp import BaseOfertas
    return list(BaseOfertas.metadata.sorted_tables)


async def estado_estrutura_avisos(conn):
    """Confere 22 tabelas base+promoções+financeiro e estado das tabelas BaseOfertas."""
    from migrar_promocoes_8003 import validar_instalacao
    from migrar_avisos_promocionais import validar_estrutura_avisos

    await validar_instalacao(conn)
    tabelas = _tabelas_avisos()

    def check(connection):
        inspector = inspect(connection)
        names = set(inspector.get_table_names())
        expected = {t.name for t in tabelas}
        present = expected & names
        if not present:
            return "ausente"
        if present != expected:
            raise RuntimeError(
                "Estrutura de avisos promocionais parcial ou divergente; "
                "recusada sem alteração automática."
            )
        return "presente"

    estado = await conn.run_sync(check)
    if estado == "ausente":
        return "ausente"
    await validar_estrutura_avisos(conn)
    return "completo"


async def validar_instalacao_avisos(conn):
    if await estado_estrutura_avisos(conn) != "completo":
        raise RuntimeError(
            "Estrutura de avisos promocionais não instalada; "
            "ativação V2 recusada sem executar migração."
        )


async def aplicar_avisos(conn, *, autorizado=False):
    if autorizado is not True:
        raise PermissionError("Aplicação exige autorização específica para esta conexão.")
    if conn.dialect.name not in ("postgresql", "sqlite"):
        raise RuntimeError("Banco não suportado pela candidata.")
    if await estado_estrutura_avisos(conn) != "ausente":
        raise RuntimeError("Estrutura de avisos já instalada; criação não será repetida.")
    if conn.dialect.name == "sqlite":
        from migrar_historico_financeiro import _proteger_ddl
        await _proteger_ddl(conn)
    from migrar_avisos_promocionais import criar_estrutura_avisos

    async with conn.begin_nested():
        await criar_estrutura_avisos(conn, autorizado=True)
        await validar_instalacao_avisos(conn)
    # Commit é exclusivamente do chamador. Nenhum registro das 22 tabelas existentes é reescrito.


async def _cli():
    import argparse

    parser = argparse.ArgumentParser(
        description="Migração aditiva de avisos V2 sobre a 8003; não executar sem autorização."
    )
    parser.add_argument("--aplicar-autorizado", action="store_true", required=True)
    args = parser.parse_args()
    from app.database import engine

    if engine.dialect.name != "postgresql":
        raise RuntimeError("CLI persistente exige PostgreSQL.")
    async with engine.begin() as conn:
        await aplicar_avisos(conn, autorizado=args.aplicar_autorizado)
    await engine.dispose()
    print("Migração aditiva de avisos V2 concluída; 22 tabelas anteriores preservadas.")


if __name__ == "__main__":
    import asyncio

    asyncio.run(_cli())
