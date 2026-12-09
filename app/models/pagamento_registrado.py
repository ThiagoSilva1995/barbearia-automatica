"""Estrutura financeira opcional; não registrada na Base/create_all corrente."""
from datetime import date, datetime, time, timezone
from decimal import Decimal, InvalidOperation, localcontext
from uuid import uuid4
from sqlalchemy import (CheckConstraint, Date, DateTime, ForeignKey, Index, Integer,
                        Numeric, String, Time, UniqueConstraint, JSON, event, inspect)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.types import TypeDecorator
from app.models.agendamento import Agendamento


CENTAVO = Decimal('0.01')
LIMITE_MONETARIO = Decimal('1e20')


def valor_monetario(value):
    """Decimal exato, duas casas, até 20 dígitos inteiros; não arredonda float."""
    if isinstance(value, (float, bool)):
        raise ValueError('Valor financeiro exige Decimal, inteiro ou texto decimal exato.')
    try:
        number = Decimal(value)
        if not number.is_finite() or abs(number) >= LIMITE_MONETARIO:
            raise ValueError('Valor financeiro fora do intervalo suportado.')
        with localcontext() as context:
            context.prec = 50
            quantized = number.quantize(CENTAVO)
        if number != quantized:
            raise ValueError('Valor financeiro deve ter precisão de centavos.')
        return Decimal('0.00') if quantized == 0 else quantized
    except (InvalidOperation, TypeError):
        raise ValueError('Valor financeiro inválido.') from None


class ValorMonetario(TypeDecorator):
    """NUMERIC no PostgreSQL; texto decimal canônico exato no SQLite.

    A agregação futura no SQLite deve somar Decimals, sem SUM/conversão para REAL.
    """
    impl = Numeric(22, 2)
    cache_ok = True

    def load_dialect_impl(self, dialect):
        return dialect.type_descriptor(String(24) if dialect.name == 'sqlite' else Numeric(22, 2))

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        number = valor_monetario(value)
        return format(number, '.2f') if dialect.name == 'sqlite' else number

    def process_result_value(self, value, dialect):
        return valor_monetario(value) if value is not None else None


class InstanteUTC(TypeDecorator):
    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
            raise ValueError('Confirmação financeira exige data/hora com fuso.')
        return value.astimezone(timezone.utc)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        return (value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc))


class BaseFinanceira(DeclarativeBase):
    pass


class PagamentoRegistrado(BaseFinanceira):
    __tablename__ = 'pagamentos_registrados'
    __table_args__ = (
        UniqueConstraint('agendamento_id', name='uq_pagamento_agendamento'),
        Index('ix_pagamento_data_atendimento', 'data_atendimento'),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    agendamento_id: Mapped[int] = mapped_column(ForeignKey(Agendamento.__table__.c.id,
        name='fk_pagamento_agendamento', ondelete='RESTRICT'), nullable=False)
    confirmado_em: Mapped[datetime] = mapped_column(InstanteUTC(), nullable=False)
    data_atendimento: Mapped[date] = mapped_column(Date, nullable=False)
    hora_atendimento: Mapped[time] = mapped_column(Time, nullable=False)
    barbeiro_id: Mapped[int] = mapped_column(Integer, nullable=False)
    barbeiro_nome: Mapped[str] = mapped_column(String(100), nullable=False)
    total_servicos: Mapped[Decimal] = mapped_column(ValorMonetario(), nullable=False)
    total_produtos: Mapped[Decimal] = mapped_column(ValorMonetario(), nullable=False)
    total_geral: Mapped[Decimal] = mapped_column(ValorMonetario(), nullable=False)
    valor_bruto: Mapped[Decimal] = mapped_column(ValorMonetario(), nullable=False)
    desconto_total: Mapped[Decimal] = mapped_column(ValorMonetario(), default=Decimal('0.00'), nullable=False)
    promocoes_detalhes: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    itens: Mapped[list['PagamentoItem']] = relationship(back_populates='pagamento',
        cascade='save-update, merge', passive_deletes='all', lazy='raise')


class PagamentoItem(BaseFinanceira):
    __tablename__ = 'pagamento_itens'
    __table_args__ = (
        UniqueConstraint('pagamento_id', 'posicao', name='uq_pagamento_item_posicao'),
        CheckConstraint('posicao > 0', name='ck_pagamento_item_posicao'),
        CheckConstraint('quantidade > 0', name='ck_pagamento_item_quantidade'),
        CheckConstraint("tipo = 'servico' OR tipo = 'produto'", name='ck_pagamento_item_tipo'),
        CheckConstraint("tipo <> 'servico' OR quantidade = 1", name='ck_pagamento_item_servico'),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    pagamento_id: Mapped[str] = mapped_column(ForeignKey('pagamentos_registrados.id',
        name='fk_item_pagamento', ondelete='RESTRICT'), nullable=False)
    posicao: Mapped[int] = mapped_column(Integer, nullable=False)
    tipo: Mapped[str] = mapped_column(String(10), nullable=False)
    referencia_id: Mapped[int] = mapped_column(Integer, nullable=False)
    nome: Mapped[str] = mapped_column(String(100), nullable=False)
    quantidade: Mapped[int] = mapped_column(Integer, nullable=False)
    preco_unitario: Mapped[Decimal] = mapped_column(ValorMonetario(), nullable=False)
    subtotal: Mapped[Decimal] = mapped_column(ValorMonetario(), nullable=False)
    desconto: Mapped[Decimal] = mapped_column(ValorMonetario(), default=Decimal('0.00'), nullable=False)
    valor_liquido: Mapped[Decimal] = mapped_column(ValorMonetario(), nullable=False)
    pagamento: Mapped[PagamentoRegistrado] = relationship(back_populates='itens', lazy='raise')


def _validar_item(target):
    if target.tipo not in ('servico', 'produto'):
        raise ValueError('Tipo de item financeiro inválido.')
    if type(target.posicao) is not int or target.posicao < 1:
        raise ValueError('Posição de item financeiro inválida.')
    if type(target.quantidade) is not int or target.quantidade < 1:
        raise ValueError('Quantidade de item financeiro inválida.')
    if target.tipo == 'servico' and target.quantidade != 1:
        raise ValueError('Serviço financeiro deve ter quantidade um.')
    target.preco_unitario = valor_monetario(target.preco_unitario)
    target.subtotal = valor_monetario(target.subtotal)
    with localcontext() as context:
        context.prec = 50
        expected = valor_monetario(target.preco_unitario * target.quantidade)
    if target.subtotal != expected:
        raise ValueError('Subtotal financeiro não corresponde ao preço e quantidade.')
    target.desconto = valor_monetario(target.desconto if target.desconto is not None else Decimal('0.00'))
    if target.desconto < 0 or target.desconto > max(target.subtotal, Decimal('0.00')):
        raise ValueError('Desconto financeiro inválido.')
    esperado_liquido = valor_monetario(target.subtotal - target.desconto)
    if target.valor_liquido is None:
        target.valor_liquido = esperado_liquido
    if valor_monetario(target.valor_liquido) != esperado_liquido:
        raise ValueError('Líquido financeiro não corresponde ao bruto e desconto.')


@event.listens_for(PagamentoItem, 'before_insert')
def _antes_item(mapper, connection, target):
    _validar_item(target)


@event.listens_for(PagamentoRegistrado, 'before_insert')
def _antes_pagamento(mapper, connection, target):
    totals = {'servico': Decimal('0.00'), 'produto': Decimal('0.00')}
    bruto = desconto = Decimal('0.00')
    with localcontext() as context:
        context.prec = 50
        for item in target.itens:
            _validar_item(item)
            totals[item.tipo] += item.valor_liquido
            bruto += item.subtotal
            desconto += item.desconto
        expected = valor_monetario(totals['servico'] + totals['produto'])
    target.valor_bruto = valor_monetario(bruto if target.valor_bruto is None else target.valor_bruto)
    target.desconto_total = valor_monetario(desconto if target.desconto_total is None else target.desconto_total)
    target.total_servicos = valor_monetario(target.total_servicos)
    target.total_produtos = valor_monetario(target.total_produtos)
    target.total_geral = valor_monetario(target.total_geral)
    if (target.total_servicos != totals['servico'] or target.total_produtos != totals['produto']
            or target.total_geral != expected or target.valor_bruto != bruto
            or target.desconto_total != desconto or bruto - desconto != expected):
        raise ValueError('Totais financeiros não correspondem aos itens.')


@event.listens_for(PagamentoRegistrado, 'before_update')
@event.listens_for(PagamentoItem, 'before_update')
def _recusar_alteracao(mapper, connection, target):
    if any(attribute.history.has_changes() for attribute in inspect(target).attrs):
        raise ValueError('Registro financeiro não pode ser alterado.')


@event.listens_for(PagamentoRegistrado, 'before_delete')
@event.listens_for(PagamentoItem, 'before_delete')
def _recusar_exclusao(mapper, connection, target):
    raise ValueError('Registro financeiro não pode ser excluído.')
