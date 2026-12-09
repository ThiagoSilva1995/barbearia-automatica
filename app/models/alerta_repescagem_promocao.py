"""Estrutura opcional de Repescagem às 10:00 para promoções novas; isolada de Base e de app/main.py."""
from datetime import date, datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.models.pagamento_registrado import InstanteUTC
from app.models.promocao import Promocao


class BaseRepescagemPromocao(DeclarativeBase):
    pass


class PromocaoAlertaEnviadaDia(BaseRepescagemPromocao):
    __tablename__ = "promocao_alertas_enviadas_dia"
    __table_args__ = (
        CheckConstraint(
            "rodada = 1 OR rodada = 2",
            name="ck_alerta_enviada_rodada",
        ),
    )

    data_envio: Mapped[date] = mapped_column(Date, primary_key=True)
    promocao_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey(Promocao.__table__.c.id, ondelete="CASCADE"),
        primary_key=True,
    )
    rodada: Mapped[int] = mapped_column(Integer, nullable=False)
    criado_em: Mapped[datetime] = mapped_column(
        InstanteUTC(),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class PromocaoAlertaRepescagem(BaseRepescagemPromocao):
    __tablename__ = "promocao_alertas_repescagem"
    __table_args__ = (
        UniqueConstraint(
            "data_envio",
            "telefone_canonico",
            name="uq_alerta_repescagem_data_telefone",
        ),
        CheckConstraint(
            "estado = 'enviando' OR estado = 'aceito_api' OR estado = 'falha' OR estado = 'incerto'",
            name="ck_alerta_repescagem_estado",
        ),
        CheckConstraint(
            "qtd_promocoes > 0",
            name="ck_alerta_repescagem_qtd",
        ),
        Index("ix_promocao_alertas_repescagem_data_envio", "data_envio"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    data_envio: Mapped[date] = mapped_column(Date, nullable=False)
    telefone_canonico: Mapped[str] = mapped_column(String(20), nullable=False)
    estado: Mapped[str] = mapped_column(String(20), nullable=False)
    qtd_promocoes: Mapped[int] = mapped_column(Integer, nullable=False)
    criado_em: Mapped[datetime] = mapped_column(
        InstanteUTC(),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    atualizado_em: Mapped[datetime] = mapped_column(
        InstanteUTC(),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
