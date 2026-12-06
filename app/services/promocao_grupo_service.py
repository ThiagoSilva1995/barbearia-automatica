"""Cotação/aceite do grupo; snapshots individuais, sem commit ou transporte."""
import hashlib
from decimal import Decimal
from uuid import UUID
from itsdangerous import BadData
from sqlalchemy import select
from app.models import Cliente
from app.models.familia_agendamento import ClienteDependente
from app.services.familia_agendamento_service import _normalizar_participantes
from app.services.promocao_cotacao_service import Aceite, Selecao, canon
from app.services.promocao_integracao import CotacaoPendente


class AceiteGrupo:
    def __init__(self, modulo, ator, nonce, token=None, confirmado=False):
        self.modulo, self.ator, self.nonce = modulo, ator, nonce
        self.token, self.confirmado = token, confirmado
        self.aceites = []
        self.cotacao = None

    async def bloquear(self, db):
        from app.services.promocao_admin_service import _escrita
        await _escrita(db)

    async def cotar(self, db, cliente_id, participantes):
        await self.bloquear(db)
        itens = _normalizar_participantes(participantes)
        cliente = await db.get(Cliente, cliente_id)
        if cliente is None:
            raise ValueError("Cliente não encontrado.")
        ids = [i['dependente_id'] for i in itens if i['dependente_id'] is not None]
        dependentes = {d.id: d for d in (await db.scalars(select(ClienteDependente).where(
            ClienteDependente.id.in_(ids), ClienteDependente.cliente_id == cliente_id,
            ClienteDependente.ativo.is_(True)))).all()} if ids else {}
        if set(ids) != set(dependentes):
            raise ValueError("Um ou mais dependentes não pertencem a este cliente ou estão inativos.")
        termos, selecoes, exibicao = [], [], []
        for item in itens:
            selecao = Selecao(cliente_id, item['barbeiro_id'], item['data'], item['hora'], tuple(item['servico_ids']))
            termo = await self.modulo.cotar(db, selecao, self.ator, self.nonce)
            termos.append(termo); selecoes.append(selecao)
            nome = (dependentes[item['dependente_id']].nome if item['dependente_id'] is not None
                    else item['nome_avulso'] or cliente.nome)
            publico = {k: v for k, v in termo.publico.items() if k not in ('cotacao_token', 'cotacao_id', 'expira_em')}
            exibicao.append(dict(ordem=item['ordem'], dependente_id=item['dependente_id'], nome_atendido=nome, **publico))
        identidade = [{**i, 'servico_ids': sorted(i['servico_ids']),
                       'data': i['data'].isoformat(), 'hora': i['hora'].isoformat()} for i in itens]
        digest = hashlib.sha256(canon([cliente_id, identidade, [t.digest for t in termos]]).encode()).hexdigest()
        payload = dict(grupo_versao=1, ator=self.ator, sessao=self.nonce, hash=digest,
                       ids=[t.publico['cotacao_id'] for t in termos])
        total = {campo: format(sum((Decimal(t.publico[campo]) for t in termos), Decimal('0.00')), '.2f')
                 for campo in ('bruto', 'desconto', 'liquido')}
        self.cotacao = dict(grupo=True, moeda='BRL', estimativa=False, cliente_id=cliente_id,
                           itens=exibicao, **total, cotacao_token=self.modulo.signer.dumps(payload),
                           expira_em=termos[0].publico['expira_em'])
        return self.cotacao, digest, termos, selecoes

    async def preparar(self, db, cliente_id, participantes):
        cotacao, digest, termos, selecoes = await self.cotar(db, cliente_id, participantes)
        try:
            if not self.confirmado or not isinstance(self.token, str) or len(self.token) > 8192:
                raise BadData('Aceite ausente')
            payload = self.modulo.signer.loads(self.token, max_age=self.modulo.validade)
            if (payload.get('grupo_versao') != 1 or payload.get('ator') != self.ator
                    or payload.get('sessao') != self.nonce or payload.get('hash') != digest
                    or len(payload['ids']) != len(termos)):
                raise BadData('Termos alterados')
            identifiers = [str(UUID(i)) for i in payload['ids']]
            if len(set(identifiers)) != len(identifiers):
                raise BadData('Identidades repetidas')
        except (BadData, ValueError, TypeError, KeyError, AttributeError):
            raise CotacaoPendente(cotacao) from None
        self.aceites = []
        for termo, selecao, identifier in zip(termos, selecoes, identifiers):
            aceite = Aceite(self.modulo, self.ator, self.nonce, None, True)
            aceite.termos, aceite.selecao, aceite.identifier = termo, selecao, identifier
            self.aceites.append(aceite)

    async def gravar(self, db, agendamento, ordem):
        await self.aceites[ordem - 1].gravar(db, agendamento)


def aceite_grupo(request, body):
    modulo = getattr(request.app.state, 'promocoes', None)
    if modulo is None:
        return None
    ator, nonce = modulo.identidade(request)
    return AceiteGrupo(modulo, ator, nonce, body.get('promocoes_cotacao'), body.get('promocoes_aceite') == '1')
