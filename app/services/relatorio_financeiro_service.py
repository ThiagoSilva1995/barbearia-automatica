"""Leitura financeira: snapshots imutáveis e estimativas legadas, sem escrita."""
from decimal import Decimal, localcontext
from sqlalchemy import and_, or_, select
from app.models import Agendamento, Barbeiro, Servico, Produto
from app.models.servico import agendamento_servico
from app.models.produto import agendamento_produto

ZERO = Decimal('0.00')


def _totais():
    return dict(servicos=ZERO, produtos=ZERO, total=ZERO, atendimentos=0)


async def consultar_relatorio_financeiro(db, *, periodos, historico_habilitado=False, promocoes_habilitadas=False):
    """Períodos inclusivos pela data do atendimento; não pelo instante de pagamento."""
    menor = min(inicio for inicio, fim in periodos.values())
    maior = max(fim for inicio, fim in periodos.values())
    colunas = [Agendamento.id.label('origem_id'), Agendamento.data.label('dia'),
               Agendamento.pago, Agendamento.barbeiro_id.label('profissional_id'),
               Barbeiro.nome.label('profissional_nome')]
    stmt = select(*colunas).outerjoin(Barbeiro, Agendamento.barbeiro_id == Barbeiro.id)
    if historico_habilitado:
        from app.models.pagamento_registrado import PagamentoRegistrado as P
        stmt = stmt.outerjoin(P, P.agendamento_id == Agendamento.id).add_columns(
            P.id.label('registro_id'), P.data_atendimento.label('dia_registrado'),
            P.barbeiro_id.label('profissional_registrado_id'),
            P.barbeiro_nome.label('profissional_registrado_nome'),
            P.total_servicos, P.total_produtos, P.total_geral)
        if promocoes_habilitadas:
            stmt=stmt.add_columns(P.valor_bruto,P.desconto_total)
        stmt = stmt.where(and_(or_(Agendamento.pago == True, P.id.is_not(None)), or_(
            and_(P.id.is_not(None), P.data_atendimento.between(menor, maior)),
            and_(P.id.is_(None), Agendamento.data.between(menor, maior)))))
    else:
        stmt = stmt.where(Agendamento.pago == True, Agendamento.data.between(menor, maior))
    # A classificação origem/snapshot é feita no mesmo SELECT; um pagamento não
    # aparece simultaneamente como registrado e estimado em consultas separadas.
    linhas = (await db.execute(stmt.order_by(Agendamento.id))).mappings().all()
    legados = [r['origem_id'] for r in linhas if not historico_habilitado or r['registro_id'] is None]
    estimativas = {identifier: [ZERO, ZERO] for identifier in legados}
    resultado = {'historico_habilitado': historico_habilitado,
                 **{nome: {'registrado': _totais(), 'estimado': _totais(),
                           'total': ZERO, 'atendimentos': 0} for nome in periodos}}
    if promocoes_habilitadas:
        resultado['promocoes']={nome:{'registrado':{'bruto':ZERO,'desconto':ZERO,'liquido':ZERO},
            'estimado':{'valor_estimado':ZERO,'desconto_conhecido':False}} for nome in periodos}
    profissionais = {}
    def profissional(identifier, nome):
        chave = (identifier, nome)
        if chave not in profissionais:
            profissionais[chave] = {'barbeiro_id': identifier, 'barbeiro_nome': nome,
                **{p: dict(registrado=ZERO, estimado=ZERO, total=ZERO) for p in ('semana', 'mes')}}
        return profissionais[chave]
    # Manter profissionais sem receita na tabela, como no relatório anterior.
    for identifier, nome in (await db.execute(select(Barbeiro.id, Barbeiro.nome).order_by(Barbeiro.id))).all():
        profissional(identifier, nome)
    with localcontext() as contexto:
        contexto.prec = 50
        # Limitar binds para SQLite e somar valores monetários como Decimal.
        for posicao in range(0, len(legados), 500):
            ids = legados[posicao:posicao + 500]
            servicos = await db.execute(select(agendamento_servico.c.agendamento_id, Servico.preco)
                .join(Servico, agendamento_servico.c.servico_id == Servico.id)
                .where(agendamento_servico.c.agendamento_id.in_(ids)))
            for identifier, preco in servicos:
                estimativas[identifier][0] += preco
            produtos = await db.execute(select(agendamento_produto.c.agendamento_id,
                Produto.preco, agendamento_produto.c.quantidade)
                .join(Produto, agendamento_produto.c.produto_id == Produto.id)
                .where(agendamento_produto.c.agendamento_id.in_(ids)))
            for identifier, preco, quantidade in produtos:
                estimativas[identifier][1] += preco * quantidade
        for linha in linhas:
            registrado = historico_habilitado and linha['registro_id'] is not None
            origem = 'registrado' if registrado else 'estimado'
            if registrado:
                if not linha['pago']:
                    raise ValueError('Origem financeira inconsistente.')
                dia = linha['dia_registrado']
                servicos, produtos, total = (linha['total_servicos'], linha['total_produtos'], linha['total_geral'])
                if servicos + produtos != total:
                    raise ValueError('Totais financeiros inconsistentes.')
                identifier, nome = linha['profissional_registrado_id'], linha['profissional_registrado_nome']
            else:
                dia = linha['dia']
                servicos, produtos = estimativas[linha['origem_id']]
                total = servicos + produtos
                identifier, nome = linha['profissional_id'], linha['profissional_nome'] or 'Equipe'
            for periodo, (inicio, fim) in periodos.items():
                if inicio <= dia <= fim:
                    grupo = resultado[periodo]
                    valores = grupo[origem]
                    valores['servicos'] += servicos
                    valores['produtos'] += produtos
                    valores['total'] += total
                    valores['atendimentos'] += 1
                    grupo['total'] += total
                    grupo['atendimentos'] += 1
                    if promocoes_habilitadas:
                        extra=resultado['promocoes'][periodo]
                        if registrado:
                            if linha['valor_bruto']-linha['desconto_total']!=total:raise ValueError('Desconto financeiro inconsistente.')
                            extra['registrado']['bruto']+=linha['valor_bruto']
                            extra['registrado']['desconto']+=linha['desconto_total']
                            extra['registrado']['liquido']+=total
                        else:
                            extra['estimado']['valor_estimado']+=total
                    if periodo in ('semana', 'mes'):
                        desempenho = profissional(identifier, nome)[periodo]
                        desempenho[origem] += servicos
                        desempenho['total'] += servicos
    resultado['barbeiros'] = sorted(profissionais.values(),
        key=lambda p: (-p['semana']['total'], p['barbeiro_id'], p['barbeiro_nome']))
    return resultado
