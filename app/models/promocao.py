"""Estrutura opcional de promoções; nunca adicionada à Base/create_all principal."""
from datetime import date, datetime, time, timezone
from decimal import Decimal, localcontext
from uuid import uuid4
from sqlalchemy import (Boolean, CheckConstraint, Date, ForeignKey, Index, Integer, JSON,
                        String, Table, Column, Time, UniqueConstraint, event, inspect)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from app.models import Agendamento, Servico, Produto, Barbeiro
from app.models.pagamento_registrado import ValorMonetario, InstanteUTC
from app.services.promocao_service import dinheiro

class DinheiroPromocao(ValorMonetario):
    cache_ok = True
    def process_bind_param(self, value, dialect):
        return super().process_bind_param(dinheiro(value), dialect) if value is not None else None
    def process_result_value(self, value, dialect):
        return dinheiro(super().process_result_value(value, dialect)) if value is not None else None

class BasePromocoes(DeclarativeBase):
    pass

class Promocao(BasePromocoes):
    __tablename__ = 'promocoes'
    __table_args__ = (
        CheckConstraint('versao > 0', name='ck_promocao_versao'),
        CheckConstraint("tipo_alvo = 'SERVICO' OR tipo_alvo = 'COMBO' OR tipo_alvo = 'PRODUTO'", name='ck_promocao_alvo'),
        CheckConstraint("tipo_desconto = 'PRECO_FIXO' OR tipo_desconto = 'PERCENTUAL' OR tipo_desconto = 'VALOR_DESCONTO'", name='ck_promocao_desconto'),
        CheckConstraint("escopo_barbeiros = 'TODOS' OR escopo_barbeiros = 'SELECIONADOS'", name='ck_promocao_profissionais'),
        CheckConstraint("(tipo_alvo = 'PRODUTO' AND (escopo_produtos = 'TODOS' OR escopo_produtos = 'SELECIONADOS')) OR (tipo_alvo <> 'PRODUTO' AND escopo_produtos IS NULL)", name='ck_promocao_escopo'),
        CheckConstraint('data_inicio IS NULL OR data_fim IS NULL OR data_inicio <= data_fim', name='ck_promocao_datas'),
        CheckConstraint('hora_inicio IS NULL OR hora_fim IS NULL OR hora_inicio <= hora_fim', name='ck_promocao_horas'),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    chave: Mapped[str] = mapped_column(String(36), unique=True, default=lambda: str(uuid4()))
    versao: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    titulo: Mapped[str] = mapped_column(String(100), nullable=False)
    descricao: Mapped[str | None] = mapped_column(String(2000))
    ativa: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    requer_revisao: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    tipo_alvo: Mapped[str] = mapped_column(String(10), nullable=False)
    tipo_desconto: Mapped[str] = mapped_column(String(20), nullable=False)
    valor_beneficio: Mapped[Decimal] = mapped_column(DinheiroPromocao(), nullable=False)
    escopo_produtos: Mapped[str | None] = mapped_column(String(15))
    escopo_barbeiros: Mapped[str] = mapped_column(String(15), default='TODOS', nullable=False)
    data_inicio: Mapped[date | None] = mapped_column(Date)
    data_fim: Mapped[date | None] = mapped_column(Date)
    hora_inicio: Mapped[time | None] = mapped_column(Time)
    hora_fim: Mapped[time | None] = mapped_column(Time)
    criada_em: Mapped[datetime] = mapped_column(InstanteUTC(), default=lambda: datetime.now(timezone.utc), nullable=False)
    atualizada_em: Mapped[datetime] = mapped_column(InstanteUTC(), default=lambda: datetime.now(timezone.utc), nullable=False)

promocao_servicos = Table('promocao_servicos', BasePromocoes.metadata,
    Column('promocao_id', ForeignKey('promocoes.id', ondelete='CASCADE'), primary_key=True),
    Column('servico_id', ForeignKey(Servico.__table__.c.id, ondelete='RESTRICT'), primary_key=True))
promocao_produtos = Table('promocao_produtos', BasePromocoes.metadata,
    Column('promocao_id', ForeignKey('promocoes.id', ondelete='CASCADE'), primary_key=True),
    Column('produto_id', ForeignKey(Produto.__table__.c.id, ondelete='RESTRICT'), primary_key=True))
promocao_barbeiros = Table('promocao_barbeiros', BasePromocoes.metadata,
    Column('promocao_id', ForeignKey('promocoes.id', ondelete='CASCADE'), primary_key=True),
    Column('barbeiro_id', ForeignKey(Barbeiro.__table__.c.id, ondelete='RESTRICT'), primary_key=True))
promocao_dias_semana = Table('promocao_dias_semana', BasePromocoes.metadata,
    Column('promocao_id', ForeignKey('promocoes.id', ondelete='CASCADE'), primary_key=True),
    Column('dia', Integer, primary_key=True), CheckConstraint('dia >= 0 AND dia <= 6', name='ck_promocao_dia'))

class SnapshotPromocoes(BasePromocoes):
    __tablename__ = 'agendamento_promocoes_snapshot'
    __table_args__ = (
        UniqueConstraint('agendamento_id', 'revisao', name='uq_snapshot_promocoes_revisao'),
        CheckConstraint('revisao > 0 AND motor_versao > 0', name='ck_snapshot_promocoes_versao'),
        CheckConstraint("moeda = 'BRL'", name='ck_snapshot_promocoes_moeda'),
        Index('uq_snapshot_promocoes_vigente', 'agendamento_id', unique=True,
              sqlite_where=Column('vigente', Boolean) == True, postgresql_where=Column('vigente', Boolean) == True),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    agendamento_id: Mapped[int] = mapped_column(ForeignKey(Agendamento.__table__.c.id, ondelete='CASCADE'), nullable=False)
    revisao: Mapped[int] = mapped_column(Integer, nullable=False)
    motor_versao: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    vigente: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    moeda: Mapped[str] = mapped_column(String(3), default='BRL', nullable=False)
    data_atendimento: Mapped[date] = mapped_column(Date, nullable=False)
    hora_atendimento: Mapped[time] = mapped_column(Time, nullable=False)
    barbeiro_id_snapshot: Mapped[int] = mapped_column(Integer, nullable=False)
    barbeiro_nome_snapshot: Mapped[str] = mapped_column(String(100), nullable=False)
    garantida_em: Mapped[datetime] = mapped_column(InstanteUTC(), nullable=False)
    valor_bruto: Mapped[Decimal] = mapped_column(DinheiroPromocao(), nullable=False)
    desconto_total: Mapped[Decimal] = mapped_column(DinheiroPromocao(), nullable=False)
    valor_liquido: Mapped[Decimal] = mapped_column(DinheiroPromocao(), nullable=False)
    itens: Mapped[list['SnapshotPromocaoItem']] = relationship(cascade='save-update, merge', passive_deletes='all', lazy='raise')
    aplicacoes: Mapped[list['SnapshotPromocaoAplicacao']] = relationship(cascade='save-update, merge', passive_deletes='all', lazy='raise')

class SnapshotPromocaoItem(BasePromocoes):
    __tablename__ = 'agendamento_promocao_itens'
    __table_args__ = (
        UniqueConstraint('snapshot_id', 'tipo', 'referencia_id', name='uq_snapshot_promocao_item'),
        CheckConstraint("tipo = 'SERVICO' OR tipo = 'PRODUTO'", name='ck_snapshot_promocao_tipo'),
        CheckConstraint("quantidade > 0 AND (tipo <> 'SERVICO' OR quantidade = 1)", name='ck_snapshot_promocao_quantidade'),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    snapshot_id: Mapped[str] = mapped_column(ForeignKey('agendamento_promocoes_snapshot.id', ondelete='CASCADE'), nullable=False)
    tipo: Mapped[str] = mapped_column(String(10), nullable=False)
    referencia_id: Mapped[int] = mapped_column(Integer, nullable=False)
    nome_snapshot: Mapped[str] = mapped_column(String(100), nullable=False)
    quantidade: Mapped[int] = mapped_column(Integer, nullable=False)
    preco_unitario_snapshot: Mapped[Decimal] = mapped_column(DinheiroPromocao(), nullable=False)
    valor_bruto: Mapped[Decimal] = mapped_column(DinheiroPromocao(), nullable=False)
    desconto: Mapped[Decimal] = mapped_column(DinheiroPromocao(), nullable=False)
    valor_liquido: Mapped[Decimal] = mapped_column(DinheiroPromocao(), nullable=False)

class SnapshotPromocaoAplicacao(BasePromocoes):
    __tablename__ = 'agendamento_promocao_aplicacoes'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    snapshot_id: Mapped[str] = mapped_column(ForeignKey('agendamento_promocoes_snapshot.id', ondelete='CASCADE'), nullable=False)
    promocao_id: Mapped[int | None] = mapped_column(ForeignKey('promocoes.id', ondelete='SET NULL'))
    promocao_id_snapshot: Mapped[int] = mapped_column(Integer, nullable=False)
    chave_snapshot: Mapped[str] = mapped_column(String(36), nullable=False)
    versao_snapshot: Mapped[int] = mapped_column(Integer, nullable=False)
    titulo_snapshot: Mapped[str] = mapped_column(String(100), nullable=False)
    origem: Mapped[str] = mapped_column(String(10), nullable=False)
    tipo_alvo: Mapped[str] = mapped_column(String(10), nullable=False)
    itens_referencia: Mapped[list] = mapped_column(JSON, nullable=False)
    regra_snapshot: Mapped[dict] = mapped_column(JSON, nullable=False)
    valor_bruto: Mapped[Decimal] = mapped_column(DinheiroPromocao(), nullable=False)
    desconto: Mapped[Decimal] = mapped_column(DinheiroPromocao(), nullable=False)
    valor_liquido: Mapped[Decimal] = mapped_column(DinheiroPromocao(), nullable=False)


def _valores(obj, desconto_attr):
    bruto = dinheiro(obj.valor_bruto)
    desconto = dinheiro(getattr(obj, desconto_attr))
    liquido = dinheiro(obj.valor_liquido)
    if desconto > bruto or bruto - desconto != liquido:
        raise ValueError('Bruto, desconto e líquido inconsistentes.')
    return bruto, desconto, liquido


@event.listens_for(SnapshotPromocoes, 'before_insert')
def _validar_snapshot(mapper, connection, obj):
    with localcontext() as ctx:
        ctx.prec = 60
        bruto, desconto, liquido = _valores(obj, 'desconto_total')
        refs = {}
        for item in obj.itens:
            valores = _valores(item, 'desconto')
            if item.quantidade < 1 or (item.tipo == 'SERVICO' and item.quantidade != 1):
                raise ValueError('Quantidade de snapshot inválida.')
            if dinheiro(item.preco_unitario_snapshot * item.quantidade) != valores[0]:
                raise ValueError('Preço e quantidade do snapshot inconsistentes.')
            chave = item.tipo, item.referencia_id
            if chave in refs:
                raise ValueError('Item repetido no snapshot.')
            refs[chave] = valores
        if tuple(sum((v[n] for v in refs.values()), Decimal('0.00')) for n in range(3)) != (bruto, desconto, liquido):
            raise ValueError('Totais do snapshot não correspondem aos itens.')
        usados = set()
        for aplicacao in obj.aplicacoes:
            valores = _valores(aplicacao, 'desconto')
            chaves = [tuple(v) for v in aplicacao.itens_referencia]
            if not chaves or len(set(chaves)) != len(chaves) or usados.intersection(chaves) or any(c not in refs for c in chaves):
                raise ValueError('Aplicações sobrepostas ou sem item válido.')
            if tuple(sum((refs[c][n] for c in chaves), Decimal('0.00')) for n in range(3)) != valores:
                raise ValueError('Aplicação não corresponde aos itens.')
            usados.update(chaves)
        if sum((a.desconto for a in obj.aplicacoes), Decimal('0.00')) != desconto:
            raise ValueError('Desconto do snapshot não corresponde às aplicações.')


@event.listens_for(SnapshotPromocoes, 'before_update')
def _snapshot_imutavel(mapper, connection, target):
    changes = {attr.key for attr in inspect(target).attrs if attr.history.has_changes()}
    if changes - {'vigente'} or (changes and target.vigente is not False):
        raise ValueError('Snapshot é imutável; crie nova revisão.')


@event.listens_for(SnapshotPromocaoItem, 'before_update')
@event.listens_for(SnapshotPromocaoAplicacao, 'before_update')
def _item_imutavel(mapper, connection, target):
    if any(attr.history.has_changes() for attr in inspect(target).attrs):
        raise ValueError('Termos garantidos são imutáveis.')
