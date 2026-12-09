"""Rascunho explícito: sem .env, engine, CLI automática ou commit próprio."""
import re
from sqlalchemy import CheckConstraint, UniqueConstraint, inspect, select, func, text


def _tabelas():
    from app.models.promocao import BasePromocoes
    return list(BasePromocoes.metadata.sorted_tables)


async def _validar(conn, autorizado):
    if autorizado is not True:
        raise PermissionError('Estrutura de promoções exige autorização explícita.')
    if conn.dialect.name not in ('sqlite', 'postgresql'):
        raise RuntimeError('Banco não suportado.')
    if conn.dialect.name == 'sqlite':
        if await conn.scalar(text('PRAGMA foreign_keys')) != 1:
            raise RuntimeError('Habilite FKs previamente na conexão descartável.')
        active = await conn.run_sync(lambda c: c.connection.driver_connection.in_transaction)
        if not active:
            await conn.exec_driver_sql('BEGIN IMMEDIATE')
    else:
        await conn.execute(text('SELECT pg_advisory_xact_lock(184556, 7201)'))


def _normalizar(s):
    s = re.sub(r'::(?:character varying|text|boolean)(?:\(\d+\))?', '', str(s), flags=re.I)
    return re.sub(r'[\s()"]', '', s).lower()


def _conferir(sync, tables):
    inspector = inspect(sync)
    for table in tables:
        if not inspector.has_table(table.name):
            raise RuntimeError('Estrutura de promoções incompleta.')
        cols = {c['name']: c for c in inspector.get_columns(table.name)}
        if set(cols) != set(table.c.keys()):
            raise RuntimeError('Colunas de promoções divergentes.')
        for col in table.c:
            if (str(cols[col.name]['type'].compile(dialect=sync.dialect)).replace(' ', '').upper()
                    != str(col.type.compile(dialect=sync.dialect)).replace(' ', '').upper()
                    or cols[col.name]['nullable'] != col.nullable):
                raise RuntimeError('Tipos/nulabilidade divergentes.')
        if inspector.get_pk_constraint(table.name)['constrained_columns'] != list(table.primary_key.columns.keys()):
            raise RuntimeError('PK divergente.')
        expected = {tuple(c.columns.keys()) for c in table.constraints if isinstance(c, UniqueConstraint)}
        if {tuple(c['column_names']) for c in inspector.get_unique_constraints(table.name)} != expected:
            raise RuntimeError('Unicidade divergente.')
        checks = {c.name: _normalizar(c.sqltext) for c in table.constraints if isinstance(c, CheckConstraint)}
        if {c['name']: _normalizar(c['sqltext']) for c in inspector.get_check_constraints(table.name)} != checks:
            raise RuntimeError('Checks divergentes.')
        fks = {(tuple(e.parent.name for e in fk.elements), fk.elements[0].column.table.name,
                tuple(e.column.name for e in fk.elements), fk.ondelete) for fk in table.foreign_key_constraints}
        actual = {(tuple(fk['constrained_columns']), fk['referred_table'], tuple(fk['referred_columns']),
                   fk.get('options', {}).get('ondelete')) for fk in inspector.get_foreign_keys(table.name)}
        if actual != fks:
            raise RuntimeError('FK divergente.')
        indices = {(i.name, tuple(i.columns.keys()), bool(i.unique)) for i in table.indexes}
        actual_indices = [i for i in inspector.get_indexes(table.name) if not i.get('duplicates_constraint')]
        if {(i['name'], tuple(i['column_names']), bool(i['unique'])) for i in actual_indices} != indices:
            raise RuntimeError('Índice divergente.')
        for i in actual_indices:
            if i['name'] == 'uq_snapshot_promocoes_vigente':
                options = i.get('dialect_options', {})
                predicate = options.get(sync.dialect.name + '_where', '')
                if _normalizar(predicate) not in ('vigente=1', 'vigente=true'):
                    raise RuntimeError('Predicado de revisão vigente divergente.')


async def criar_estrutura_promocoes(conn, *, autorizado=False):
    await _validar(conn, autorizado)
    tables = _tabelas()
    async with conn.begin_nested():
        def conferir_origens(sync):
            i = inspect(sync)
            if any(i.has_table(t.name) for t in tables):
                raise RuntimeError('Estrutura já existe; criação recusada.')
            for name in ('agendamentos', 'servicos', 'produtos', 'barbeiros'):
                if not i.has_table(name) or i.get_pk_constraint(name)['constrained_columns'] != ['id']:
                    raise RuntimeError('Origem ausente ou incompatível.')
        await conn.run_sync(conferir_origens)
        for table in tables:
            await conn.run_sync(lambda sync, t=table: t.create(sync))
        await conn.run_sync(lambda sync: _conferir(sync, tables))


async def reverter_estrutura_promocoes(conn, *, autorizado=False):
    await _validar(conn, autorizado)
    tables = _tabelas()
    async with conn.begin_nested():
        await conn.run_sync(lambda sync: _conferir(sync, tables))
        if conn.dialect.name == 'postgresql':
            await conn.execute(text('LOCK TABLE ' + ', '.join(t.name for t in tables) + ' IN ACCESS EXCLUSIVE MODE'))
            await conn.run_sync(lambda sync: _conferir(sync, tables))
        for table in tables:
            if await conn.scalar(select(func.count()).select_from(table)):
                raise RuntimeError('Há promoções/snapshots; reversão automática recusada.')
        for table in reversed(tables):
            await conn.run_sync(lambda sync, t=table: t.drop(sync))
