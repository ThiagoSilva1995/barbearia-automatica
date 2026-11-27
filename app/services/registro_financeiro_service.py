"""Escritor opcional: prepara preços sob lock e registra sem commit próprio."""
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, localcontext
from sqlalchemy import select, text
from app.models import Servico, Produto
from app.models.produto import agendamento_produto
from app.models.pagamento_registrado import PagamentoRegistrado, PagamentoItem, valor_monetario


@dataclass(frozen=True)
class ItemCobrado:
    tipo: str
    referencia_id: int
    nome: str
    quantidade: int
    preco_unitario: Decimal
    subtotal: Decimal


@dataclass(frozen=True)
class PreparacaoFinanceira:
    agendamento_id: int
    data_atendimento: object
    hora_atendimento: object
    barbeiro_id: int
    barbeiro_nome: str
    servicos: tuple
    produtos: dict
    itens: tuple
    duracao_minutos: int


class RegistroFinanceiro:
    def __init__(self, *, relogio=None):
        self.relogio = relogio or (lambda: datetime.now(timezone.utc))

    async def preparar(self, db, agendamento, servico_ids, produtos_qtd):
        if agendamento.pago:
            raise ValueError('Este agendamento já foi pago.')
        dialect = db.get_bind().dialect.name
        if dialect not in ('sqlite', 'postgresql'):
            raise RuntimeError('Banco sem suporte ao registro financeiro.')
        if dialect == 'sqlite' and await db.scalar(text('PRAGMA foreign_keys')) != 1:
            raise RuntimeError('Registro financeiro exige FKs habilitadas na conexão.')
        if await db.scalar(select(PagamentoRegistrado.id).where(
                PagamentoRegistrado.agendamento_id == agendamento.id)) is not None:
            raise ValueError('Já existe registro financeiro para este agendamento.')
        ids = sorted(set(servico_ids))
        stmt = (select(Servico).where(Servico.id.in_(ids)).order_by(Servico.id)
                .execution_options(populate_existing=True))
        if dialect == 'postgresql':
            # FOR SHARE bloqueia edição/remoção, sem serializar leitores entre si.
            stmt = stmt.with_for_update(read=True)
        servicos = tuple((await db.execute(stmt)).scalars().all())
        if {s.id for s in servicos} != set(ids):
            raise ValueError('Um ou mais serviços não foram encontrados.')
        antigos = set((await db.execute(select(agendamento_produto.c.produto_id).where(
            agendamento_produto.c.agendamento_id == agendamento.id))).scalars())
        cobrados = {pid: qtd for pid, qtd in produtos_qtd.items() if qtd > 0}
        produtos = {}
        for identifier in sorted(antigos | set(cobrados)):
            stmt = (select(Produto).where(Produto.id == identifier)
                    .execution_options(populate_existing=True))
            if dialect == 'postgresql':
                stmt = stmt.with_for_update()
            produto = (await db.execute(stmt)).scalar_one_or_none()
            if produto is None:
                if identifier in cobrados:
                    raise ValueError(f'Produto ID {identifier} não encontrado.')
                continue
            produtos[identifier] = produto
        itens = []
        with localcontext() as context:
            context.prec = 50
            for servico in servicos:
                preco = valor_monetario(servico.preco)
                itens.append(ItemCobrado('servico', servico.id, servico.nome, 1, preco, preco))
            for identifier, quantidade in sorted(cobrados.items()):
                produto = produtos[identifier]
                preco = valor_monetario(produto.preco)
                itens.append(ItemCobrado('produto', produto.id, produto.nome, quantidade,
                                         preco, valor_monetario(preco * quantidade)))
        duracao = sum(s.duracao_minutos for s in servicos if s.duracao_minutos)
        return PreparacaoFinanceira(agendamento.id, agendamento.data, agendamento.hora,
            agendamento.barbeiro_id, agendamento.barbeiro.nome if agendamento.barbeiro else 'Equipe',
            servicos, produtos, tuple(itens), duracao if duracao > 0 else 30)

    async def registrar(self, db, agendamento, preparacao, total_servicos, total_produtos, total_geral):
        if (not agendamento.pago or not agendamento.is_confirmed
                or (agendamento.id, agendamento.data, agendamento.hora, agendamento.barbeiro_id) != (
                    preparacao.agendamento_id, preparacao.data_atendimento,
                    preparacao.hora_atendimento, preparacao.barbeiro_id)):
            raise ValueError('Origem financeira mudou durante a confirmação.')
        registro = PagamentoRegistrado(agendamento_id=agendamento.id, confirmado_em=self.relogio(),
            data_atendimento=preparacao.data_atendimento, hora_atendimento=preparacao.hora_atendimento,
            barbeiro_id=preparacao.barbeiro_id, barbeiro_nome=preparacao.barbeiro_nome,
            total_servicos=valor_monetario(total_servicos), total_produtos=valor_monetario(total_produtos),
            total_geral=valor_monetario(total_geral), itens=[
                PagamentoItem(posicao=i, tipo=item.tipo, referencia_id=item.referencia_id, nome=item.nome,
                    quantidade=item.quantidade, preco_unitario=item.preco_unitario, subtotal=item.subtotal)
                for i, item in enumerate(preparacao.itens, 1)])
        db.add(registro)
        # Valida o conjunto e detecta erro de escrita antes do commit do chamador.
        await db.flush()
        return registro
