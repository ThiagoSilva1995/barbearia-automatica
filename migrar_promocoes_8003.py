"""Candidata aditiva: conexão explícita; nunca migra por import ou startup."""
from sqlalchemy import inspect

BASE_TABLES = ("agendamento_produto","agendamento_servico","agendamentos","auditoria_agendamentos","barbeiros",
               "bloqueios_horarios","clientes","configuracoes","fila_espera","notificacoes","produtos","servicos")


def _optional():
    from migrar_promocoes import _tabelas
    from migrar_historico_financeiro import _tabelas as financial
    return _tabelas(), financial()


async def estado_estrutura(conn):
    """Somente metadados; estado parcial/antigo recusa sem DDL ou backfill."""
    promotions, financial = _optional()
    def check(connection):
        inspector=inspect(connection)
        names=set(inspector.get_table_names())
        if not set(BASE_TABLES).issubset(names):
            raise RuntimeError("Esquema base diferente do inspecionado para a8003.")
        expected={t.name for t in (*promotions,*financial)}
        present=expected & names
        if not present:return "ausente"
        if present!=expected:
            raise RuntimeError("Estrutura opcional parcial/anterior; exige migração específica, sem alteração automática.")
        from migrar_promocoes import _conferir
        from migrar_historico_financeiro import _conferir_estrutura
        _conferir(connection,promotions)
        _conferir_estrutura(connection,financial)
        return "completo"
    return await conn.run_sync(check)


async def validar_instalacao(conn):
    if await estado_estrutura(conn)!="completo":
        raise RuntimeError("Promoções e financeiro não instalados; ativação recusada sem executar migração.")


async def aplicar(conn, *, autorizado=False):
    if autorizado is not True:
        raise PermissionError("Aplicação exige autorização específica para esta conexão.")
    if conn.dialect.name not in ("postgresql","sqlite"):
        raise RuntimeError("Banco não suportado pela candidata.")
    if await estado_estrutura(conn)!="ausente":
        raise RuntimeError("Estrutura já instalada; criação não será repetida.")
    if conn.dialect.name=="sqlite":
        from migrar_historico_financeiro import _proteger_ddl
        await _proteger_ddl(conn)  # BEGIN real antes do savepoint externo.
    from migrar_promocoes import criar_estrutura_promocoes
    from migrar_historico_financeiro import criar_estrutura_financeira
    async with conn.begin_nested():
        await criar_estrutura_promocoes(conn,autorizado=True)
        await criar_estrutura_financeira(conn,autorizado=True)
        await validar_instalacao(conn)
    # Commit é exclusivamente do chamador. Nenhum registro legado é reescrito.


async def _cli():
    import argparse
    parser=argparse.ArgumentParser(description="Migração candidata da8003; não executar sem autorização.")
    parser.add_argument("--aplicar-autorizado",action="store_true",required=True)
    args=parser.parse_args()
    from app.database import engine
    if engine.dialect.name!="postgresql":raise RuntimeError("CLI persistente exige PostgreSQL.")
    async with engine.begin() as conn:await aplicar(conn,autorizado=args.aplicar_autorizado)
    await engine.dispose()
    print("Migração aditiva concluída; dados legados preservados.")

if __name__=="__main__":
    import asyncio
    asyncio.run(_cli())
