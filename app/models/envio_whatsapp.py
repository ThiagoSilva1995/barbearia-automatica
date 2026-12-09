"""Estrutura preparada, sem registro na Base/create_all da aplicação atual."""
from datetime import datetime
from sqlalchemy import CheckConstraint, DateTime, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class BaseEnviosWhatsApp(DeclarativeBase):
    pass


class EnvioWhatsApp(BaseEnviosWhatsApp):
    __tablename__ = 'envios_whatsapp'
    __table_args__ = (
        UniqueConstraint('chave_evento', name='uq_envios_whatsapp_chave_evento'),
        CheckConstraint("estado IN ('pendente','reservado','enviando','aceito_api','rejeitado','incerto','cancelado')",
                        name='ck_envios_whatsapp_estado'),
        CheckConstraint('tentativas >= 0', name='ck_envios_whatsapp_tentativas'),
        Index('ix_envios_whatsapp_disponibilidade', 'estado', 'disponivel_em'),
        Index('ix_envios_whatsapp_reserva', 'estado', 'reservado_ate'),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    chave_evento: Mapped[str] = mapped_column(String(64), nullable=False)
    origem_uuid: Mapped[str] = mapped_column(String(36), nullable=False)
    tipo: Mapped[str] = mapped_column(String(40), nullable=False)
    referencia: Mapped[str] = mapped_column(String(80), nullable=False)
    destino: Mapped[str] = mapped_column(String(24), nullable=False)
    # Snapshots informativos, sem FK/cascata e sem usar IDs reutilizáveis na chave.
    agendamento_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cliente_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    destinatario: Mapped[str] = mapped_column(String(20), nullable=False)
    mensagem: Mapped[str] = mapped_column(Text, nullable=False)
    estado: Mapped[str] = mapped_column(String(24), nullable=False, default='pendente')
    tentativas: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    disponivel_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expira_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reserva_token: Mapped[str | None] = mapped_column(String(36), nullable=True)
    reservado_ate: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    iniciado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finalizado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ultimo_erro: Mapped[str | None] = mapped_column(String(40), nullable=True)
    status_http: Mapped[int | None] = mapped_column(Integer, nullable=True)
