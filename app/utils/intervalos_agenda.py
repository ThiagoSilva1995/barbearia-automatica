"""Consulta ocupações de qualquer data capazes de atingir um intervalo da agenda."""
from datetime import datetime, timedelta
from typing import Optional
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.agendamento import Agendamento


async def buscar_ocupacoes_intervalo(
    db: AsyncSession, inicio: datetime, fim: datetime,
    barbeiro_id: Optional[int] = None, exclude_id: Optional[int] = None,
    buffer: int = 0, *, incluir_id: bool = False,
):
    criterios = []
    if barbeiro_id is not None:
        criterios.append(Agendamento.barbeiro_id == barbeiro_id)
    if exclude_id is not None:
        criterios.append(Agendamento.id != exclude_id)
    maior_duracao = await db.scalar(
        select(func.max(Agendamento.duracao_minutos)).where(*criterios))
    margem = timedelta(minutes=max(0, buffer))
    primeira_data = (inicio - timedelta(minutes=max(30, maior_duracao or 30)) - margem).date()
    ultima_data = (fim + margem).date()
    colunas = (
        (Agendamento.id, Agendamento.data, Agendamento.hora, Agendamento.duracao_minutos)
        if incluir_id
        else (Agendamento.data, Agendamento.hora, Agendamento.duracao_minutos)
    )
    stmt = select(*colunas).where(
        *criterios, Agendamento.data >= primeira_data, Agendamento.data <= ultima_data)
    return (await db.execute(stmt)).all()
