"""Cotação opcional e snapshot atômico; sem commit, engine ou ativação global."""
from dataclasses import dataclass
from datetime import date, time, datetime, timezone, timedelta
from decimal import Decimal
import hashlib
import json
import secrets
from uuid import uuid4
from itsdangerous import URLSafeTimedSerializer, BadData
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from app.models import Agendamento, Barbeiro, Cliente, Servico
from app.models.servico import agendamento_servico
from app.models.promocao import Promocao, SnapshotPromocoes
from app.services.promocao_admin_service import _escrita, vinculos_promocoes, regra_do_modelo, snapshot_do_resultado
from app.services.promocao_service import ItemPreco, calcular_promocoes
from app.services.promocao_integracao import CotacaoPendente


def canon(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False)


@dataclass(frozen=True)
class Selecao:
    cliente_id: int
    barbeiro_id: int
    data: date
    hora: time | None
    servico_ids: tuple

    def __post_init__(self):
        ids=tuple(sorted(set(self.servico_ids)))
        if any(type(i) is not int or not 1 <= i <= 2147483647 for i in (self.cliente_id,self.barbeiro_id,*ids)):
            raise ValueError('Referência inválida.')
        if not ids or len(ids)>16 or type(self.data) is not date or (self.hora is not None and (type(self.hora) is not time or self.hora.tzinfo is not None)):
            raise ValueError('Seleção de serviços, data ou hora inválida.')
        object.__setattr__(self,'servico_ids',ids)

    def json(self):
        return {'cliente':self.cliente_id,'barbeiro':self.barbeiro_id,'data':self.data.isoformat(),
                'hora':self.hora.isoformat() if self.hora else None,'servico':list(self.servico_ids)}


async def selecao_original(db, agendamento):
    ids=tuple((await db.scalars(select(agendamento_servico.c.servico_id).where(
        agendamento_servico.c.agendamento_id==agendamento.id).order_by(agendamento_servico.c.servico_id))).all())
    return Selecao(agendamento.cliente_id,agendamento.barbeiro_id,agendamento.data,agendamento.hora,ids)


async def snapshot_atual(db, identifier):
    return await db.scalar(select(SnapshotPromocoes).where(SnapshotPromocoes.agendamento_id==identifier,
        SnapshotPromocoes.vigente==True).options(selectinload(SnapshotPromocoes.itens),
        selectinload(SnapshotPromocoes.aplicacoes)).execution_options(populate_existing=True))


def resultado_json(result):
    return {'bruto':format(result.bruto,'.2f'),'desconto':format(result.desconto,'.2f'),
        'liquido':format(result.liquido,'.2f'),
        'itens':[{'tipo':l.item.tipo,'id':l.item.referencia_id,'nome':l.item.nome,'quantidade':l.item.quantidade,
                  'preco_unitario':format(l.item.preco_unitario,'.2f'),'bruto':format(l.bruto,'.2f'),
                  'desconto':format(l.desconto,'.2f'),'liquido':format(l.liquido,'.2f')} for l in result.itens],
        'aplicacoes':[{'id':a.id,'chave':a.chave,'versao':a.versao,'titulo':a.titulo,'tipo_alvo':a.tipo_alvo,
                      'origem':a.origem,'itens':[list(i) for i in a.itens],
                      'bruto':format(a.bruto,'.2f'),'desconto':format(a.desconto,'.2f'),
                      'liquido':format(a.liquido,'.2f')} for a in result.aplicacoes]}


def snapshot_json(root):
    return {'bruto':format(root.valor_bruto,'.2f'),'desconto':format(root.desconto_total,'.2f'),
        'liquido':format(root.valor_liquido,'.2f'),
        'itens':[{'tipo':i.tipo,'id':i.referencia_id,'nome':i.nome_snapshot,'quantidade':i.quantidade,
                  'preco_unitario':format(i.preco_unitario_snapshot,'.2f'),'bruto':format(i.valor_bruto,'.2f'),
                  'desconto':format(i.desconto,'.2f'),'liquido':format(i.valor_liquido,'.2f')} for i in root.itens],
        'aplicacoes':[{'id':a.promocao_id_snapshot,'chave':a.chave_snapshot,'versao':a.versao_snapshot,
                      'titulo':a.titulo_snapshot,'tipo_alvo':a.tipo_alvo,'origem':'GARANTIDA',
                      'itens':a.itens_referencia,'bruto':format(a.valor_bruto,'.2f'),
                      'desconto':format(a.desconto,'.2f'),'liquido':format(a.valor_liquido,'.2f')} for a in root.aplicacoes]}


class PromocoesAgendamento:
    def __init__(self, chave_assinatura):
        if not isinstance(chave_assinatura,str) or len(chave_assinatura)<32:
            raise ValueError('Use chave de assinatura própria do ambiente isolado.')
        self.signer=URLSafeTimedSerializer(chave_assinatura,salt='promocoes-cotacao-v1')
        self.validade=600

    def identidade(self, request):
        from app.core.cliente_auth import obter_cliente_autenticado
        from app.core.auth import STAFF_ROLES
        role=request.session.get('user_role')
        if request.url.path.startswith('/cliente/') or request.url.path.startswith('/fila-espera/'):
            cliente=obter_cliente_autenticado(request)
            if not cliente:raise ValueError('Sessão de cliente inválida.')
            ator='cliente:'+str(cliente)
        elif request.session.get('is_logged') is True and role in STAFF_ROLES:
            ator='equipe:'+role+':'+str(request.session.get('user_name',''))
        else:
            raise ValueError('Sessão inválida.')
        nonce=request.session.get('promocoes_sessao')
        if not isinstance(nonce,str) or len(nonce)!=43:
            nonce=secrets.token_urlsafe(32);request.session['promocoes_sessao']=nonce
        return ator,nonce

    def aceite(self,request,form=None):
        ator,nonce=self.identidade(request)
        token=form.get('promocoes_cotacao') if form is not None else request.headers.get('X-Promocoes-Cotacao')
        aceito=form.get('promocoes_aceite') if form is not None else request.headers.get('X-Promocoes-Aceite')
        return Aceite(self,ator,nonce,token,aceito=='1')

    async def cotar(self,db,selecao,ator,nonce,*,original=None,fila=None):
        # A mesma ordem do CRUD: mutex antes de catálogo/reserva/profissional.
        await _escrita(db)
        anterior=await snapshot_atual(db,original.id) if original is not None else None
        origem=None
        igual=False
        if original is not None:
            if original.pago:raise ValueError('Agendamento pago não pode ser alterado.')
            atual=await selecao_original(db,original)
            igual=atual==selecao
            origem={'id':original.id,'selecao':atual.json(),'duracao':original.duracao_minutos,
                    'snapshot':anterior.id if anterior else None}
        oferta=None if fila is None else {'id':fila.id,'cliente':fila.proximo_cliente_id,'origem':fila.cliente_atual_id,
            'horario':fila.horario_vago.isoformat(),'expira':fila.expira_em.isoformat() if fila.expira_em else None,
            'status':fila.status,'tentativa':fila.tentativa}
        if igual and anterior is not None:
            termos=snapshot_json(anterior);resultado=None;catalogo=[];regras=[];profissional=None
        else:
            cliente=await db.scalar(select(Cliente.id).where(Cliente.id==selecao.cliente_id))
            if cliente is None:raise ValueError('Cliente não encontrado.')
            stmt=select(Barbeiro).where(Barbeiro.id==selecao.barbeiro_id).execution_options(populate_existing=True)
            if db.get_bind().dialect.name=='postgresql':stmt=stmt.with_for_update(read=True)
            profissional=await db.scalar(stmt)
            if profissional is None:raise ValueError('Profissional não encontrado.')
            stmt=select(Servico).where(Servico.id.in_(selecao.servico_ids)).order_by(Servico.id).execution_options(populate_existing=True)
            if db.get_bind().dialect.name=='postgresql':stmt=stmt.with_for_update(read=True)
            servicos=list((await db.scalars(stmt)).all())
            if tuple(s.id for s in servicos)!=selecao.servico_ids:raise ValueError('Um ou mais serviços não existem.')
            rows=list((await db.scalars(select(Promocao).where(Promocao.tipo_alvo!='PRODUTO',Promocao.ativa==True).order_by(Promocao.id)
                        .execution_options(populate_existing=True))).all())
            links=await vinculos_promocoes(db,[p.id for p in rows])
            # Mesmo domínio do motor, antes do limite e do fingerprint. Não truncar
            # concorrentes nem descartar uma oferta só porque não ganhou o cálculo.
            regras=[]
            servicos_cotados=set(selecao.servico_ids)
            for p in rows:
                if p.requer_revisao:
                    continue
                regra=regra_do_modelo(p,links[p.id])
                if (set(regra.servico_ids).issubset(servicos_cotados)
                        and regra.elegivel(selecao.data,selecao.hora,selecao.barbeiro_id)):
                    regras.append(regra)
            itens=[ItemPreco('SERVICO',s.id,s.nome,s.preco) for s in servicos]
            resultado=calcular_promocoes(itens,regras,data=selecao.data,hora=selecao.hora,barbeiro_id=selecao.barbeiro_id)
            termos=resultado_json(resultado)
            catalogo=[{'id':s.id,'nome':s.nome,'preco':format(s.preco,'.2f'),'duracao':s.duracao_minutos} for s in servicos]
            catalogo.append({'profissional':profissional.id,'nome':profissional.nome})
        base={'versao':1,'selecao':selecao.json(),'origem':origem,'fila':oferta,'termos':termos,
              'catalogo':catalogo,'regras':[r.json_snapshot() for r in regras]}
        digest=hashlib.sha256(canon(base).encode()).hexdigest()
        identifier=str(uuid4())
        payload={'id':identifier,'hash':digest,'ator':ator,'sessao':nonce}
        token=self.signer.dumps(payload) if selecao.hora is not None else None
        publico={'moeda':'BRL','estimativa':selecao.hora is None,'selecao':selecao.json(),
                 'agendamento_id':original.id if original is not None else None,
                 'fila_id':fila.id if fila is not None else None,
                 'garantia_preservada':bool(igual and anterior is not None),
                 'cotacao_id':identifier if token else None,'cotacao_token':token,
                 'expira_em':(datetime.now(timezone.utc)+timedelta(seconds=self.validade)).isoformat() if token else None,
                 **termos}
        return Termos(publico,digest,resultado,anterior,igual,profissional)


@dataclass
class Termos:
    publico: dict
    digest: str
    resultado: object
    anterior: object
    igual: bool
    profissional: object


class Aceite:
    def __init__(self,modulo,ator,nonce,token,confirmado):
        self.modulo,self.ator,self.nonce,self.token,self.confirmado=modulo,ator,nonce,token,confirmado
        self.termos=None;self.identifier=None;self.selecao=None

    async def bloquear(self,db):
        await _escrita(db)

    async def preparar(self,db,selecao,*,original=None,fila=None):
        self.selecao=selecao
        termos=await self.modulo.cotar(db,selecao,self.ator,self.nonce,original=original,fila=fila)
        if termos.igual and self.token is None and fila is None:
            # Não reprificar atualização sem efeito na garantia, inclusive legado sem snapshot.
            self.termos=None;return
        try:
            if not self.confirmado or not isinstance(self.token,str) or len(self.token)>4096:raise BadData('Aceite ausente')
            payload=self.modulo.signer.loads(self.token,max_age=self.modulo.validade)
            if (payload.get('ator')!=self.ator or payload.get('sessao')!=self.nonce
                    or payload.get('hash')!=termos.digest):raise BadData('Termos alterados')
            self.identifier=str(__import__('uuid').UUID(payload['id']))
        except (BadData,ValueError,TypeError,KeyError,AttributeError):
            raise CotacaoPendente(termos.publico) from None
        self.termos=None if termos.igual else termos

    async def gravar(self,db,agendamento):
        if self.termos is None:return
        await db.flush()
        anterior=self.termos.anterior
        if anterior is not None:
            anterior.vigente=False;await db.flush()
        revisao=1 if anterior is None else anterior.revisao+1
        root=snapshot_do_resultado(self.termos.resultado,agendamento_id=agendamento.id,revisao=revisao,
             data=self.selecao.data,hora=self.selecao.hora,barbeiro_id=self.selecao.barbeiro_id,
             barbeiro_nome=self.termos.profissional.nome,garantida_em=datetime.now(timezone.utc))
        root.id=self.identifier
        db.add(root);await db.flush()
