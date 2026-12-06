"""Estrutura opcional de Alerta Diário de Promoções; isolada de Base e de app/main.py."""
from datetime import date, datetime, timezone
from sqlalchemy import (
    Boolean,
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


ESTADOS_ALERTA_DIARIO = ('enviando', 'aceito_api', 'falha', 'incerto')


class BaseAlertaDiario(DeclarativeBase):
    pass


class PromocaoAlertaConfig(BaseAlertaDiario):
    __tablename__ = 'promocao_alerta_config'

    promocao_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey(Promocao.__table__.c.id, ondelete='CASCADE'),
        primary_key=True,
    )
    notificar_whatsapp: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )
    atualizado_em: Mapped[datetime] = mapped_column(
        InstanteUTC(),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class PromocaoAlertaDiario(BaseAlertaDiario):
    __tablename__ = 'promocao_alertas_diarios'
    __table_args__ = (
        UniqueConstraint(
            'data_envio',
            'telefone_canonico',
            name='uq_alerta_diario_data_telefone',
        ),
        CheckConstraint(
            "estado = 'enviando' OR estado = 'aceito_api' OR estado = 'falha' OR estado = 'incerto'",
            name='ck_alerta_diario_estado',
        ),
        CheckConstraint(
            'qtd_promocoes > 0',
            name='ck_alerta_diario_qtd_promocoes',
        ),
        Index('ix_promocao_alertas_diarios_data_envio', 'data_envio'),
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
