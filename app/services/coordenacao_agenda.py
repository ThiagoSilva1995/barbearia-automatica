"""Coordena gravações da agenda com a exclusão de clientes, sem mudar o esquema."""
from typing import Optional
from sqlalchemy import BigInteger, func, literal, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.cliente import Cliente

# Chave da aplicação para o bloqueio transacional PostgreSQL ("BARBER").
_CLIENTE_EXCLUSAO_LOCK = 0x424152424552


async def proteger_gravacao_agenda(db: AsyncSession) -> None:
    """Deve preceder os bloqueios de reserva/profissional em todas as gravações.

    No PostgreSQL, gravações compartilham a chave e exclusões de clientes a
    reservam exclusivamente. Em SQLite, os bloqueios de escrita já existentes
    na agenda fazem a coordenação com a exclusão.
    """
    dialect = db.get_bind().dialect.name
    if dialect == "postgresql":
        await db.execute(select(func.pg_advisory_xact_lock_shared(
            literal(_CLIENTE_EXCLUSAO_LOCK, type_=BigInteger))))
    elif dialect != "sqlite":
        raise RuntimeError("Banco sem suporte à coordenação da agenda.")


async def bloquear_exclusao_cliente(db: AsyncSession, cliente_id: int) -> Optional[Cliente]:
    """Aguarda as gravações em andamento antes de conferir e apagar a cascata.

    A chave deve ser obtida antes de bloquear cliente ou reservas para manter a
    mesma ordem das demais operações. Commit e rollback liberam a proteção.
    """
    dialect = db.get_bind().dialect.name
    if dialect == "postgresql":
        await db.execute(select(func.pg_advisory_xact_lock(
            literal(_CLIENTE_EXCLUSAO_LOCK, type_=BigInteger))))
    elif dialect == "sqlite":
        await db.execute(update(Cliente).where(Cliente.id == cliente_id).values(id=Cliente.id)
                         .execution_options(synchronize_session=False))
    else:
        raise RuntimeError("Banco sem suporte à exclusão protegida de clientes.")
    stmt = select(Cliente).where(Cliente.id == cliente_id).execution_options(populate_existing=True)
    if dialect == "postgresql":
        stmt = stmt.with_for_update()
    return (await db.execute(stmt)).scalars().first()
