"""Rascunho explícito: não descobre conexão nem executa migração pelo terminal.

Nesta etapa, funções autorizadas somente em conexões de bancos descartáveis.
Não descobre URL, não lê .env nem inicia lifespan; usa a conexão fornecida.
O import autorizado do model passa pelo pacote existente de models, mas o
engine declarado nesse pacote não é usado para executar esta migração.
"""
from sqlalchemy import func, inspect, select
from sqlalchemy.ext.asyncio import AsyncConnection


def _validar_conexao(conn: AsyncConnection, autorizado: bool):
    if autorizado is not True:
        raise PermissionError('A alteração de estrutura exige autorização explícita.')
    if conn.dialect.name not in ('sqlite', 'postgresql'):
        raise RuntimeError('Banco não suportado pela migração revisada.')


async def criar_estrutura_envios(conn: AsyncConnection, *, autorizado: bool = False):
    _validar_conexao(conn, autorizado)
    from app.models.envio_whatsapp import EnvioWhatsApp
    exists = await conn.run_sync(lambda sync: inspect(sync).has_table('envios_whatsapp'))
    if exists:
        raise RuntimeError('Tabela de envios já existe; não foi modificada.')
    await conn.run_sync(lambda sync: EnvioWhatsApp.__table__.create(sync))


async def reverter_estrutura_envios(conn: AsyncConnection, *, autorizado: bool = False):
    _validar_conexao(conn, autorizado)
    from app.models.envio_whatsapp import EnvioWhatsApp
    def check(sync):
        inspector = inspect(sync)
        if not inspector.has_table('envios_whatsapp'):
            raise RuntimeError('Tabela de envios ausente; nada foi removido.')
        expected = set(EnvioWhatsApp.__table__.columns.keys())
        actual = {item['name'] for item in inspector.get_columns('envios_whatsapp')}
        uniques = inspector.get_unique_constraints('envios_whatsapp')
        if (actual != expected or inspector.get_foreign_keys('envios_whatsapp')
                or not any(item['column_names'] == ['chave_evento'] for item in uniques)):
            raise RuntimeError('Estrutura diferente do rascunho; reversão recusada.')
    await conn.run_sync(check)
    count = await conn.scalar(select(func.count()).select_from(EnvioWhatsApp.__table__))
    if count:
        raise RuntimeError('Tabela contém envios; reversão exige backup e revisão próprios.')
    await conn.run_sync(lambda sync: EnvioWhatsApp.__table__.drop(sync))


async def _transacao_identidades(conn):
    if conn.dialect.name == 'sqlite':
        # O driver SQLite pode executar DDL sem BEGIN real; garantir atomicidade.
        active = await conn.run_sync(lambda sync: sync.connection.driver_connection.in_transaction)
        if not active:
            await conn.exec_driver_sql('BEGIN IMMEDIATE')
    else:
        await conn.exec_driver_sql('LOCK TABLE clientes, agendamentos IN ACCESS EXCLUSIVE MODE')


async def criar_identidades_envios(conn: AsyncConnection, *, autorizado: bool = False):
    """Acrescenta apenas UUIDs nullable e índices, sem mapear/renomear campos atuais."""
    _validar_conexao(conn, autorizado)
    await _transacao_identidades(conn)
    def check(sync):
        inspector = inspect(sync)
        for name in ('clientes', 'agendamentos'):
            if not inspector.has_table(name):
                raise RuntimeError('Tabela de origem ausente; nenhuma coluna foi acrescentada.')
            columns = {item['name'] for item in inspector.get_columns(name)}
            if 'id' not in columns or 'whatsapp_origem_uuid' in columns:
                raise RuntimeError('Estrutura de origem já preparada ou incompatível.')
    await conn.run_sync(check)
    for name in ('clientes', 'agendamentos'):
        await conn.exec_driver_sql(f'ALTER TABLE "{name}" ADD COLUMN whatsapp_origem_uuid VARCHAR(36) NULL')
        await conn.exec_driver_sql(f'CREATE UNIQUE INDEX "uq_{name}_whatsapp_origem_uuid" ON "{name}" (whatsapp_origem_uuid)')


async def reverter_identidades_envios(conn: AsyncConnection, *, autorizado: bool = False):
    _validar_conexao(conn, autorizado)
    await _transacao_identidades(conn)
    def check(sync):
        inspector = inspect(sync)
        for name in ('clientes', 'agendamentos'):
            columns = {item['name'] for item in inspector.get_columns(name)}
            indexes = inspector.get_indexes(name)
            if ('whatsapp_origem_uuid' not in columns or not any(
                    item['name'] == f'uq_{name}_whatsapp_origem_uuid' and item.get('unique')
                    and item['column_names'] == ['whatsapp_origem_uuid'] for item in indexes)):
                raise RuntimeError('Identidade ausente ou estrutura incompatível; reversão recusada.')
    await conn.run_sync(check)
    if conn.dialect.name == 'sqlite':
        version = await conn.exec_driver_sql('SELECT sqlite_version()')
        if tuple(map(int, version.scalar_one().split('.')[:3])) < (3, 35, 0):
            raise RuntimeError('SQLite sem suporte à reversão direcionada de coluna.')
    for name in ('clientes', 'agendamentos'):
        count = await conn.exec_driver_sql(f'SELECT COUNT(*) FROM "{name}" WHERE whatsapp_origem_uuid IS NOT NULL')
        if count.scalar_one():
            raise RuntimeError('Identidades já utilizadas; reversão exige backup e revisão próprios.')
    exists = await conn.run_sync(lambda sync: inspect(sync).has_table('envios_whatsapp'))
    if exists and (await conn.exec_driver_sql('SELECT COUNT(*) FROM envios_whatsapp')).scalar_one():
        raise RuntimeError('Há histórico de envios; reversão de identidade recusada.')
    for name in ('clientes', 'agendamentos'):
        await conn.exec_driver_sql(f'DROP INDEX "uq_{name}_whatsapp_origem_uuid"')
        await conn.exec_driver_sql(f'ALTER TABLE "{name}" DROP COLUMN whatsapp_origem_uuid')


if __name__ == '__main__':
    raise SystemExit('Rascunho sem execução automática. Exige conexão e autorização explícitas; não aplicar em banco existente nesta etapa.')
