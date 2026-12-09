"""Estrutura opcional de Dependentes e Agendamento em Família; isolada de Base e de app/main.py."""
from datetime import date, datetime, timezone
from typing import Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    String,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.models.agendamento import Agendamento
from app.models.cliente import Cliente
from app.models.pagamento_registrado import InstanteUTC


class BaseFamilia(DeclarativeBase):
    pass


class ClienteDependente(BaseFamilia):
    __tablename__ = "cliente_dependentes"
    __table_args__ = (
        Index("ix_cliente_dependentes_cliente_id", "cliente_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cliente_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey(Cliente.__table__.c.id, ondelete="CASCADE"),
        nullable=False,
    )
    nome: Mapped[str] = mapped_column(String(100), nullable=False)
    parentesco: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    data_nascimento: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    criado_em: Mapped[datetime] = mapped_column(
        InstanteUTC(),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class AgendamentoGrupo(BaseFamilia):
    __tablename__ = "agendamento_grupos"
    __table_args__ = (
        Index("ix_agendamento_grupos_cliente_id", "cliente_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cliente_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey(Cliente.__table__.c.id, ondelete="CASCADE"),
        nullable=False,
    )
    criado_em: Mapped[datetime] = mapped_column(
        InstanteUTC(),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class AgendamentoGrupoItem(BaseFamilia):
    __tablename__ = "agendamento_grupo_itens"
    __table_args__ = (
        CheckConstraint("ordem > 0", name="ck_agendamento_grupo_itens_ordem"),
        Index("ix_agendamento_grupo_itens_grupo_id", "grupo_id"),
    )

    agendamento_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey(Agendamento.__table__.c.id, ondelete="CASCADE"),
        primary_key=True,
    )
    grupo_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("agendamento_grupos.id", ondelete="CASCADE"),
        nullable=False,
    )
    dependente_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("cliente_dependentes.id", ondelete="SET NULL"),
        nullable=True,
    )
    nome_atendido: Mapped[str] = mapped_column(String(100), nullable=False)
    ordem: Mapped[int] = mapped_column(Integer, nullable=False)
