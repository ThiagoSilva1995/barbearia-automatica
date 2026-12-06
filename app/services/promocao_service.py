"""Motor puro de promoções. Sem banco, relógio global ou efeitos externos."""
from dataclasses import dataclass
from datetime import date, time
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, ROUND_FLOOR, localcontext
from functools import lru_cache
import json

CENTAVO = Decimal('0.01')
ZERO = Decimal('0.00')
MOTOR_VERSAO = 1
MAX_ITENS = 64
MAX_SERVICOS = 16
MAX_REGRAS = 128


def dinheiro(valor):
    if isinstance(valor, (float, bool)) or not isinstance(valor, (Decimal, str, int)):
        raise ValueError('Use valor decimal exato, sem float.')
    try:
        n = Decimal(valor)
        if not n.is_finite() or n < 0 or n >= Decimal('1e20'):
            raise ValueError('Valor monetário fora da faixa permitida.')
        with localcontext() as ctx:
            ctx.prec = 60
            q = n.quantize(CENTAVO)
        if q != n:
            raise ValueError('Informe no máximo duas casas decimais.')
        return q
    except InvalidOperation:
        raise ValueError('Valor decimal inválido.') from None


def _ids(valores):
    valores = tuple(valores)
    if any(type(i) is not int or not 1 <= i <= 2147483647 for i in valores):
        raise ValueError('IDs devem ser inteiros positivos.')
    if len(set(valores)) != len(valores):
        raise ValueError('IDs repetidos na regra.')
    return tuple(sorted(valores))


@dataclass(frozen=True)
class RegraPromocao:
    id: int
    titulo: str
    tipo_alvo: str
    tipo_desconto: str
    valor_beneficio: Decimal
    versao: int = 1
    chave: str = ''
    ativa: bool = True
    escopo_produtos: str | None = None
    escopo_barbeiros: str = 'TODOS'
    servico_ids: tuple = ()
    produto_ids: tuple = ()
    barbeiro_ids: tuple = ()
    dias_semana: tuple = ()
    data_inicio: date | None = None
    data_fim: date | None = None
    hora_inicio: time | None = None
    hora_fim: time | None = None

    def __post_init__(self):
        _ids((self.id,))
        if type(self.versao) is not int or self.versao < 1:
            raise ValueError('Versão inválida.')
        if not isinstance(self.titulo, str) or not self.titulo.strip() or len(self.titulo) > 100:
            raise ValueError('Informe título de até 100 caracteres.')
        if type(self.ativa) is not bool:
            raise ValueError('Estado ativo inválido.')
        for attr in ('servico_ids', 'produto_ids', 'barbeiro_ids'):
            object.__setattr__(self, attr, _ids(getattr(self, attr)))
        dias = tuple(self.dias_semana)
        if len(set(dias)) != len(dias) or any(type(d) is not int or not 0 <= d <= 6 for d in dias):
            raise ValueError('Dias devem ser únicos, entre 0 e 6.')
        object.__setattr__(self, 'dias_semana', tuple(sorted(dias)))
        object.__setattr__(self, 'valor_beneficio', dinheiro(self.valor_beneficio))
        if self.tipo_alvo not in ('SERVICO', 'COMBO', 'PRODUTO'):
            raise ValueError('Alvo inválido.')
        if self.tipo_desconto not in ('PRECO_FIXO', 'PERCENTUAL', 'VALOR_DESCONTO'):
            raise ValueError('Tipo de desconto inválido.')
        if self.tipo_desconto == 'PERCENTUAL' and not ZERO < self.valor_beneficio <= 100:
            raise ValueError('Percentual deve ser maior que zero e até 100.')
        if self.tipo_desconto == 'VALOR_DESCONTO' and self.valor_beneficio == ZERO:
            raise ValueError('Abatimento deve ser maior que zero.')
        if self.tipo_alvo in ('SERVICO', 'COMBO'):
            if self.produto_ids or self.escopo_produtos is not None:
                raise ValueError('Regra de serviço não recebe produtos.')
            if len(self.servico_ids) != 1 and self.tipo_alvo == 'SERVICO':
                raise ValueError('Selecione exatamente um serviço.')
            if self.tipo_alvo == 'COMBO' and not 2 <= len(self.servico_ids) <= MAX_SERVICOS:
                raise ValueError('Combo exige pelo menos dois serviços distintos.')
        else:
            if self.servico_ids or self.escopo_produtos not in ('TODOS', 'SELECIONADOS'):
                raise ValueError('Escopo de produtos inválido.')
            if bool(self.produto_ids) != (self.escopo_produtos == 'SELECIONADOS'):
                raise ValueError('Selecione produtos somente no escopo selecionados.')
        if self.escopo_barbeiros not in ('TODOS', 'SELECIONADOS'):
            raise ValueError('Escopo de profissionais inválido.')
        if bool(self.barbeiro_ids) != (self.escopo_barbeiros == 'SELECIONADOS'):
            raise ValueError('Confira a seleção de profissionais.')
        for first, last, cls in ((self.data_inicio, self.data_fim, date), (self.hora_inicio, self.hora_fim, time)):
            for value in (first, last):
                if value is not None and (type(value) is not cls or (cls is time and value.tzinfo is not None)):
                    raise ValueError('Data/horário local inválido.')
            if first is not None and last is not None and first > last:
                raise ValueError('O início não pode ser posterior ao fim; não atravessar meia-noite.')

    def elegivel(self, data, hora, barbeiro_id):
        return (self.ativa and (not self.data_inicio or data >= self.data_inicio)
                and (not self.data_fim or data <= self.data_fim)
                and (not self.dias_semana or data.weekday() in self.dias_semana)
                and (self.escopo_barbeiros == 'TODOS' or barbeiro_id in self.barbeiro_ids)
                and (not (self.hora_inicio or self.hora_fim) or hora is not None)
                and (not self.hora_inicio or hora >= self.hora_inicio)
                and (not self.hora_fim or hora <= self.hora_fim))

    def json_snapshot(self):
        return json.dumps({k: (format(v, '.2f') if isinstance(v, Decimal) else v.isoformat()
                              if isinstance(v, (date, time)) else v)
            for k, v in self.__dict__.items()}, ensure_ascii=False, sort_keys=True)


@dataclass(frozen=True)
class ItemPreco:
    tipo: str
    referencia_id: int
    nome: str
    preco_unitario: Decimal
    quantidade: int = 1

    def __post_init__(self):
        _ids((self.referencia_id,))
        if self.tipo not in ('SERVICO', 'PRODUTO') or not isinstance(self.nome, str) or not self.nome or len(self.nome) > 100:
            raise ValueError('Item inválido.')
        if type(self.quantidade) is not int or not 1 <= self.quantidade <= 2147483647:
            raise ValueError('Quantidade inválida.')
        if self.tipo == 'SERVICO' and self.quantidade != 1:
            raise ValueError('Serviço não admite quantidade duplicada.')
        object.__setattr__(self, 'preco_unitario', dinheiro(self.preco_unitario))

    @property
    def chave(self):
        return self.tipo, self.referencia_id


@dataclass(frozen=True)
class GarantiaPromocao:
    id: int
    titulo: str
    servico_ids: tuple
    preco_final: Decimal
    data: date
    hora: time
    barbeiro_id: int
    versao: int = 1
    chave: str = ''

    def __post_init__(self):
        _ids((self.id,))
        _ids((self.barbeiro_id,))
        object.__setattr__(self, 'servico_ids', _ids(self.servico_ids))
        object.__setattr__(self, 'preco_final', dinheiro(self.preco_final))
        if not self.servico_ids or type(self.data) is not date or type(self.hora) is not time or self.hora.tzinfo is not None:
            raise ValueError('Contexto da garantia inválido.')
        if not self.titulo or len(self.titulo) > 100 or type(self.versao) is not int or self.versao < 1:
            raise ValueError('Identidade da garantia inválida.')


@dataclass(frozen=True)
class ItemCalculado:
    item: ItemPreco
    bruto: Decimal
    desconto: Decimal
    liquido: Decimal


@dataclass(frozen=True)
class AplicacaoPromocao:
    id: int
    chave: str
    versao: int
    titulo: str
    origem: str
    tipo_alvo: str
    itens: tuple
    bruto: Decimal
    desconto: Decimal
    liquido: Decimal
    regra_json: str


@dataclass(frozen=True)
class ResultadoPromocoes:
    bruto: Decimal
    desconto: Decimal
    liquido: Decimal
    itens: tuple
    aplicacoes: tuple
    motor_versao: int = MOTOR_VERSAO


@dataclass(frozen=True)
class _Candidato:
    indices: tuple
    desconto: Decimal
    identidade: tuple
    dados: tuple
    regra_json: str


def ratear_desconto(valor, brutos, chaves):
    """Maiores restos, sem fração de centavo e com desempate pela chave do item."""
    with localcontext() as ctx:
        ctx.prec = 60
        valor = dinheiro(valor)
        total = sum(brutos, ZERO)
        if not ZERO <= valor <= total:
            raise ValueError('Rateio fora do valor bruto.')
        if not total:
            return tuple(ZERO for _ in brutos)
        centavos = int(valor * 100)
        ideais = [Decimal(centavos) * bruto / total for bruto in brutos]
        partes = [int(n.to_integral_value(rounding=ROUND_FLOOR)) for n in ideais]
        resto = centavos - sum(partes)
        ordem = sorted(range(len(brutos)), key=lambda i: (-(ideais[i] - partes[i]), chaves[i]))
        for i in ordem[:resto]:
            partes[i] += 1
        return tuple(Decimal(n) / 100 for n in partes)


def calcular_promocoes(itens, promocoes, *, data, hora, barbeiro_id, garantias=()):
    if type(data) is not date or (hora is not None and (type(hora) is not time or hora.tzinfo is not None)):
        raise ValueError('Informe data e horário locais válidos.')
    _ids((barbeiro_id,))
    itens, regras, garantias = tuple(itens), tuple(promocoes), tuple(garantias)
    if len(itens) > MAX_ITENS or len(regras) + len(garantias) > MAX_REGRAS:
        raise ValueError('Limite de cálculo excedido; nenhuma oferta foi truncada.')
    if any(not isinstance(i, ItemPreco) for i in itens) or any(not isinstance(p, RegraPromocao) for p in regras):
        raise ValueError('Itens/regras inválidos.')
    itens = tuple(sorted(itens, key=lambda i: i.chave))
    if len({i.chave for i in itens}) != len(itens):
        raise ValueError('Agrupe cada item em uma única linha.')
    servicos = [n for n, i in enumerate(itens) if i.tipo == 'SERVICO']
    if len(servicos) > MAX_SERVICOS:
        raise ValueError('Limite de serviços para busca exata excedido.')
    with localcontext() as ctx:
        ctx.prec = 60
        brutos = [dinheiro(i.preco_unitario * i.quantidade) for i in itens]
        candidatos = []
        def adicionar(indices, liquido, dados, regra_json):
            indices = tuple(sorted(indices))
            bruto = sum((brutos[i] for i in indices), ZERO)
            desconto = dinheiro(max(ZERO, bruto - liquido))
            if desconto:
                identifier, chave, versao, titulo, origem, alvo = dados
                identidade = (identifier, origem != 'GARANTIDA', versao, chave, indices)
                candidatos.append(_Candidato(indices, desconto, identidade, dados, regra_json))
        for regra in regras:
            if not regra.elegivel(data, hora, barbeiro_id):
                continue
            if regra.tipo_alvo == 'PRODUTO':
                grupos = [(n,) for n, item in enumerate(itens) if item.tipo == 'PRODUTO'
                          and (regra.escopo_produtos == 'TODOS' or item.referencia_id in regra.produto_ids)]
            else:
                indices = tuple(n for n in servicos if itens[n].referencia_id in regra.servico_ids)
                grupos = [indices] if len(indices) == len(regra.servico_ids) else []
            for indices in grupos:
                bruto = sum((brutos[i] for i in indices), ZERO)
                qtd = itens[indices[0]].quantidade if regra.tipo_alvo == 'PRODUTO' else 1
                if regra.tipo_desconto == 'PRECO_FIXO':
                    liquido = min(bruto, regra.valor_beneficio * qtd)
                elif regra.tipo_desconto == 'VALOR_DESCONTO':
                    liquido = max(ZERO, bruto - regra.valor_beneficio * qtd)
                else:
                    desconto = (bruto * regra.valor_beneficio / 100).quantize(CENTAVO, rounding=ROUND_HALF_UP)
                    liquido = bruto - desconto
                adicionar(indices, liquido, (regra.id, regra.chave, regra.versao, regra.titulo,
                          'VIGENTE', regra.tipo_alvo), regra.json_snapshot())
        for garantia in garantias:
            if not isinstance(garantia, GarantiaPromocao):
                raise ValueError('Garantia inválida.')
            if (garantia.data, garantia.hora, garantia.barbeiro_id) != (data, hora, barbeiro_id):
                continue
            indices = tuple(n for n in servicos if itens[n].referencia_id in garantia.servico_ids)
            if len(indices) == len(garantia.servico_ids):
                adicionar(indices, garantia.preco_final, (garantia.id, garantia.chave, garantia.versao,
                    garantia.titulo, 'GARANTIDA', 'SERVICO' if len(indices) == 1 else 'COMBO'), '{}')
        candidatos.sort(key=lambda c: c.identidade)
        bit = {indice: 1 << n for n, indice in enumerate(servicos)}
        masks = [sum(bit[i] for i in c.indices) if itens[c.indices[0]].tipo == 'SERVICO' else 0 for c in candidatos]
        @lru_cache(None)
        def resolver(restantes):
            if not restantes:
                return ZERO, (), ()
            primeiro = restantes & -restantes
            melhor = resolver(restantes ^ primeiro)
            for n, mask in enumerate(masks):
                if mask & primeiro and mask & restantes == mask:
                    desconto, identidades, plano = resolver(restantes ^ mask)
                    novo = (desconto + candidatos[n].desconto,
                            tuple(sorted(identidades + (candidatos[n].identidade,))), plano + (n,))
                    if novo[0] > melhor[0] or (novo[0] == melhor[0] and novo[1] < melhor[1]):
                        melhor = novo
            return melhor
        escolhidos = list(resolver((1 << len(servicos)) - 1)[2])
        for i, item in enumerate(itens):
            if item.tipo == 'PRODUTO':
                opcoes = [n for n, c in enumerate(candidatos) if c.indices == (i,)]
                if opcoes:
                    escolhidos.append(min(opcoes, key=lambda n: (-candidatos[n].desconto, candidatos[n].identidade)))
        descontos = [ZERO] * len(itens)
        aplicacoes = []
        for n in sorted(escolhidos, key=lambda n: candidatos[n].identidade):
            c = candidatos[n]
            partes = ratear_desconto(c.desconto, [brutos[i] for i in c.indices], [itens[i].chave for i in c.indices])
            for i, parte in zip(c.indices, partes):
                descontos[i] = parte
            bruto = sum((brutos[i] for i in c.indices), ZERO)
            aplicacoes.append(AplicacaoPromocao(*c.dados, tuple(itens[i].chave for i in c.indices), bruto,
                                               c.desconto, bruto - c.desconto, c.regra_json))
        calculados = tuple(ItemCalculado(item, bruto, dinheiro(desc), dinheiro(bruto - desc))
                           for item, bruto, desc in zip(itens, brutos, descontos))
        bruto, desconto = dinheiro(sum(brutos, ZERO)), dinheiro(sum(descontos, ZERO))
        return ResultadoPromocoes(bruto, desconto, dinheiro(bruto - desconto), calculados, tuple(aplicacoes))
