"""Rascunho por conexão explícita, autorizado só em bancos descartáveis.

Não lê .env/URL, não cria engine e não executa migração pelo terminal/import.
Criação/reversão não fazem commit; a transação é do chamador.
Fase3: criação nova inclui bruto/desconto/líquido; não faz upgrade de tabelas existentes.
"""
import re
from sqlalchemy import CheckConstraint, func, inspect, select, text
from sqlalchemy.ext.asyncio import AsyncConnection


def _validar(conn: AsyncConnection, autorizado):
    if autorizado is not True:
        raise PermissionError('Estrutura financeira exige autorização explícita.')
    if conn.dialect.name not in ('sqlite', 'postgresql'):
        raise RuntimeError('Banco não suportado pelo rascunho financeiro.')


async def _proteger_ddl(conn):
    if conn.dialect.name == 'sqlite':
        if await conn.scalar(text('PRAGMA foreign_keys')) != 1:
            raise RuntimeError('A conexão descartável SQLite precisa ter foreign_keys habilitado previamente.')
        active = await conn.run_sync(lambda sync: sync.connection.driver_connection.in_transaction)
        if not active:
            await conn.exec_driver_sql('BEGIN IMMEDIATE')
    else:
        await conn.execute(text('SELECT pg_advisory_xact_lock(184556, 6101)'))


def _tabelas():
    from app.models.pagamento_registrado import PagamentoRegistrado, PagamentoItem
    return (PagamentoRegistrado.__table__, PagamentoItem.__table__)


def _normalizar_check(value):
    value = re.sub(r'::(?:character varying|text)(?:\(\d+\))?', '', value, flags=re.I)
    return re.sub(r'[\s()"]', '', value).lower()


def _conferir_estrutura(sync, tables):
    inspector = inspect(sync)
    for table in tables:
        if not inspector.has_table(table.name):
            raise RuntimeError('Estrutura financeira ausente ou incompleta; reversão recusada.')
        actual = {c['name']: c for c in inspector.get_columns(table.name)}
        if set(actual) != set(table.columns.keys()):
            raise RuntimeError('Colunas financeiras diferentes; reversão recusada.')
        for col in table.columns:
            expected_type = str(col.type.compile(dialect=sync.dialect)).upper().replace(' ', '')
            actual_type = str(actual[col.name]['type'].compile(dialect=sync.dialect)).upper().replace(' ', '')
            if expected_type != actual_type or col.nullable != actual[col.name]['nullable']:
                raise RuntimeError('Tipos financeiros diferentes; reversão recusada.')
        if inspector.get_pk_constraint(table.name)['constrained_columns'] != ['id']:
            raise RuntimeError('Chave financeira diferente; reversão recusada.')
        expected_uniques = {tuple(c.columns.keys()) for c in table.constraints
                            if c.__class__.__name__ == 'UniqueConstraint'}
        if {tuple(c['column_names']) for c in inspector.get_unique_constraints(table.name)} != expected_uniques:
            raise RuntimeError('Unicidade financeira diferente; reversão recusada.')
        expected_checks = {c.name: _normalizar_check(str(c.sqltext)) for c in table.constraints
                           if isinstance(c, CheckConstraint)}
        if {c['name']: _normalizar_check(c['sqltext']) for c in inspector.get_check_constraints(table.name)} != expected_checks:
            raise RuntimeError('Restrições financeiras diferentes; reversão recusada.')
        expected_fks = {(tuple(f.parent.name for f in fk.elements),
                         fk.elements[0].column.table.name,
                         tuple(f.column.name for f in fk.elements), fk.ondelete)
                        for fk in table.foreign_key_constraints}
        actual_fks = {(tuple(fk['constrained_columns']), fk['referred_table'],
                       tuple(fk['referred_columns']), fk.get('options', {}).get('ondelete'))
                      for fk in inspector.get_foreign_keys(table.name)}
        if actual_fks != expected_fks:
            raise RuntimeError('Referências financeiras diferentes; reversão recusada.')
        expected_indexes = {(i.name, tuple(i.columns.keys()), bool(i.unique)) for i in table.indexes}
        if {(i['name'], tuple(i['column_names']), bool(i['unique'])) for i in inspector.get_indexes(table.name) if not i.get('duplicates_constraint')} != expected_indexes:
            raise RuntimeError('Índices financeiros diferentes; reversão recusada.')


async def criar_estrutura_financeira(conn: AsyncConnection, *, autorizado=False):
    _validar(conn, autorizado)
    await _proteger_ddl(conn)
    tables = _tabelas()
    async with conn.begin_nested():
        def check(sync):
            inspector = inspect(sync)
            if any(inspector.has_table(t.name) for t in tables):
                raise RuntimeError('Estrutura financeira já existe; nada foi modificado.')
            if (not inspector.has_table('agendamentos')
                    or inspector.get_pk_constraint('agendamentos')['constrained_columns'] != ['id']):
                raise RuntimeError('Tabela de origem ausente ou incompatível.')
        await conn.run_sync(check)
        for table in tables:
            await conn.run_sync(lambda sync, t=table: t.create(sync))


async def reverter_estrutura_financeira(conn: AsyncConnection, *, autorizado=False):
    _validar(conn, autorizado)
    await _proteger_ddl(conn)
    tables = _tabelas()
    async with conn.begin_nested():
        await conn.run_sync(lambda sync: _conferir_estrutura(sync, tables))
        if conn.dialect.name == 'postgresql':
            await conn.execute(text('LOCK TABLE pagamentos_registrados, pagamento_itens IN ACCESS EXCLUSIVE MODE'))
            await conn.run_sync(lambda sync: _conferir_estrutura(sync, tables))
        for table in tables:
            if await conn.scalar(select(func.count()).select_from(table)):
                raise RuntimeError('Há histórico financeiro; reversão automática recusada.')
        for table in reversed(tables):
            await conn.run_sync(lambda sync, t=table: t.drop(sync))
