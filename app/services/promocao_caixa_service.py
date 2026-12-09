"""Caixa opcional: preço garantido, cotação e financeiro na transação do pagamento."""
from dataclasses import dataclass,fields
from datetime import datetime,timezone
from decimal import Decimal,localcontext
import hashlib,json
from itsdangerous import URLSafeTimedSerializer,BadData
from sqlalchemy import select
from app.models import Agendamento
from app.models.promocao import Promocao
from app.models.pagamento_registrado import PagamentoRegistrado,PagamentoItem,valor_monetario
from app.services.registro_financeiro_service import RegistroFinanceiro,PreparacaoFinanceira,ItemCobrado
from app.services.promocao_service import ItemPreco,GarantiaPromocao,calcular_promocoes
from app.services.promocao_admin_service import _escrita,vinculos_promocoes,regra_do_modelo
from app.services.promocao_cotacao_service import PromocoesAgendamento,snapshot_atual,resultado_json,canon
from app.services.promocao_integracao import CotacaoCaixaPendente,RetiradaGarantiaNegada


@dataclass(frozen=True)
class ItemComDesconto(ItemCobrado):
    desconto: Decimal
    valor_liquido: Decimal


@dataclass(frozen=True)
class PreparacaoCaixa(PreparacaoFinanceira):
    total_servicos: Decimal
    total_produtos: Decimal
    total_geral: Decimal
    valor_bruto: Decimal
    desconto_total: Decimal
    detalhes: dict
    publico: dict


class CaixaPromocoes:
    def __init__(self,chave_assinatura):
        self.identificador=PromocoesAgendamento(chave_assinatura)
        self.signer=URLSafeTimedSerializer(chave_assinatura,salt='promocoes-caixa-v1')
        self.validade=600

    def vincular(self,request,form=None,*,exigir_aceite=True):
        perfil=request.session.get('user_role')
        nome=request.session.get('user_name')
        if request.session.get('is_logged') is not True or perfil not in ('admin','super_admin','recepcao'):
            raise RetiradaGarantiaNegada('Sessão administrativa inválida.')
        if not isinstance(nome,str) or not nome.strip() or len(nome)>100:
            raise ValueError('Operador não identificado na sessão.')
        def valor(campo,header):
            return form.get(campo) if form is not None else request.headers.get(header)
        flag=valor('retirada_garantia','X-Promocoes-Retirada-Garantia') or '0'
        if flag not in ('0','1'):raise ValueError('Opção de retirada inválida.')
        motivo=valor('motivo_retirada','X-Promocoes-Motivo-Retirada') or ''
        if not isinstance(motivo,str) or len(motivo)>6000:raise ValueError('Motivo deve ter até500 caracteres.')
        if form is None:
            from urllib.parse import unquote
            motivo=unquote(motivo,errors='strict')
        motivo=motivo.strip()
        if len(motivo)>500:raise ValueError('Motivo deve ter até500 caracteres.')
        if flag=='1':
            if perfil not in ('admin','super_admin'):
                raise RetiradaGarantiaNegada('Somente administração pode retirar uma garantia.')
            if not motivo:raise ValueError('Informe o motivo para retirar a garantia.')
        ator,nonce=self.identificador.identidade(request)
        return EscritorCaixa(self,ator,nonce,nome.strip(),perfil,flag=='1',motivo,
            valor('caixa_cotacao','X-Promocoes-Caixa-Cotacao'),valor('caixa_aceite','X-Promocoes-Caixa-Aceite')=='1',exigir_aceite)


class EscritorCaixa(RegistroFinanceiro):
    def __init__(self,modulo,ator,nonce,nome,perfil,retirar,motivo,token,aceito,exigir):
        super().__init__()
        self.modulo,self.ator,self.nonce=modulo,ator,nonce
        self.nome,self.perfil,self.retirar,self.motivo=nome,perfil,retirar,motivo
        self.token,self.aceito,self.exigir=token,aceito,exigir

    async def bloquear(self,db):
        await _escrita(db)

    async def preparar(self,db,agendamento,servico_ids,produtos_qtd):
        await self.bloquear(db)
        for key,value in produtos_qtd.items():
            if type(key) is not int or type(value) is not int or not 1<=key<=2147483647 or not 0<=value<=2147483647:
                raise ValueError('Produtos e quantidades devem ser inteiros válidos.')
        base=await super().preparar(db,agendamento,servico_ids,produtos_qtd)
        for key,qtd in produtos_qtd.items():
            if qtd>0 and base.produtos[key].estoque<qtd:raise ValueError('Estoque insuficiente para os produtos selecionados.')
        root=await snapshot_atual(db,agendamento.id)
        garantias=[]
        garantia=None
        if root is not None:
            ids=tuple(sorted(i.referencia_id for i in root.itens if i.tipo=='SERVICO'))
            if not ids or any(i.tipo!='SERVICO' for i in root.itens):raise ValueError('Garantia de reserva incompatível com o caixa.')
            garantia={'snapshot_id':root.id,'revisao':root.revisao,'bruto_reservado':format(root.valor_bruto,'.2f'),
                'desconto_reservado':format(root.desconto_total,'.2f'),'liquido_reservado':format(root.valor_liquido,'.2f'),
                'servico_ids':list(ids),'data':root.data_atendimento.isoformat(),'hora':root.hora_atendimento.isoformat(),
                'barbeiro':root.barbeiro_id_snapshot}
            contexto=(root.data_atendimento,root.hora_atendimento,root.barbeiro_id_snapshot)
            if not self.retirar:
                if contexto!=(agendamento.data,agendamento.hora,agendamento.barbeiro_id):
                    raise ValueError('Garantia não corresponde à reserva. Revise o agendamento antes de pagar.')
                if not set(ids).issubset(set(servico_ids)):
                    raise ValueError('Remover serviços reservados exige retirada autorizada da garantia.')
                garantias=[GarantiaPromocao(agendamento.id,'Preço garantido na reserva',ids,root.valor_liquido,
                    agendamento.data,agendamento.hora,agendamento.barbeiro_id,versao=root.revisao,chave=root.id)]
        elif self.retirar:
            raise ValueError('Este agendamento não possui garantia para retirar.')
        itens=[ItemPreco(i.tipo.upper(),i.referencia_id,i.nome,i.preco_unitario,i.quantidade) for i in base.itens]
        service_ids={s.id for s in base.servicos}
        product_ids={i.referencia_id for i in itens if i.tipo=='PRODUTO'}
        rows=list((await db.scalars(select(Promocao).where(Promocao.ativa==True,Promocao.requer_revisao==False)
            .order_by(Promocao.id).execution_options(populate_existing=True))).all())
        links=await vinculos_promocoes(db,[r.id for r in rows]);regras=[]
        for obj in rows:
            regra=regra_do_modelo(obj,links[obj.id])
            if not regra.elegivel(agendamento.data,agendamento.hora,agendamento.barbeiro_id):continue
            if regra.tipo_alvo=='PRODUTO':
                if not product_ids or (regra.escopo_produtos=='SELECIONADOS' and not product_ids.intersection(regra.produto_ids)):continue
            elif not set(regra.servico_ids).issubset(service_ids):continue
            regras.append(regra)
        result=calcular_promocoes(itens,regras,data=agendamento.data,hora=agendamento.hora,
            barbeiro_id=agendamento.barbeiro_id,garantias=garantias)
        publico=resultado_json(result)
        retirada=({'operador':self.nome,'perfil':self.perfil,'motivo':self.motivo} if self.retirar else None)
        detalhes={'motor_versao':result.motor_versao,'garantia':garantia,'retirada':retirada,
            'operador':self.nome,'perfil':self.perfil,'aplicacoes':[
                {**a,'regra':json.loads(original.regra_json)} for a,original in zip(publico['aplicacoes'],result.aplicacoes)]}
        with localcontext() as ctx:
            ctx.prec=60
            totais={tipo:sum((i.liquido for i in result.itens if i.item.tipo==tipo),Decimal('0.00')) for tipo in ('SERVICO','PRODUTO')}
        congelados=tuple(ItemComDesconto(i.item.tipo.lower(),i.item.referencia_id,i.item.nome,i.item.quantidade,
            i.item.preco_unitario,i.bruto,i.desconto,i.liquido) for i in result.itens)
        fonte={'agendamento':agendamento.id,'data':agendamento.data.isoformat(),'hora':agendamento.hora.isoformat(),
            'barbeiro':agendamento.barbeiro_id,'cliente':agendamento.cliente_id,'duracao_minutos':base.duracao_minutos,
            'garantia':garantia,'retirada':retirada,
            'catalogo':[(i.tipo,i.referencia_id,i.nome,i.quantidade,format(i.preco_unitario,'.2f')) for i in base.itens],
            'estoques':[(k,p.estoque) for k,p in sorted(base.produtos.items()) if produtos_qtd.get(k,0)>0],
            'regras':[r.json_snapshot() for r in regras],'valores':publico}
        digest=hashlib.sha256(canon(fonte).encode()).hexdigest()
        payload={'hash':digest,'ator':self.ator,'sessao':self.nonce}
        token=self.modulo.signer.dumps(payload)
        publico.update(moeda='BRL',agendamento_id=agendamento.id,data=agendamento.data.isoformat(),hora=agendamento.hora.isoformat(),
            barbeiro=agendamento.barbeiro_id,garantia=garantia,retirada_garantia=self.retirar,
            pode_retirar_garantia=self.perfil in ('admin','super_admin'),caixa_cotacao=token,validade_segundos=self.modulo.validade,
            total_servicos=format(totais['SERVICO'],'.2f'),total_produtos=format(totais['PRODUTO'],'.2f'))
        if self.exigir:
            try:
                if not self.aceito or not isinstance(self.token,str) or len(self.token)>4096:raise BadData('Aceite ausente')
                recebido=self.modulo.signer.loads(self.token,max_age=self.modulo.validade)
                if recebido!=payload:raise BadData('Termos do caixa alterados')
            except (BadData,TypeError,ValueError):
                raise CotacaoCaixaPendente(publico) from None
        data={f.name:getattr(base,f.name) for f in fields(base)};data['itens']=congelados
        return PreparacaoCaixa(**data,total_servicos=totais['SERVICO'],total_produtos=totais['PRODUTO'],
            total_geral=result.liquido,valor_bruto=result.bruto,desconto_total=result.desconto,detalhes=detalhes,publico=publico)

    def totais(self,preparacao):
        return preparacao.total_servicos,preparacao.total_produtos,preparacao.total_geral

    async def registrar(self,db,agendamento,preparacao,total_servicos,total_produtos,total_geral):
        if (not agendamento.pago or not agendamento.is_confirmed or
            (agendamento.id,agendamento.data,agendamento.hora,agendamento.barbeiro_id)!=(preparacao.agendamento_id,
             preparacao.data_atendimento,preparacao.hora_atendimento,preparacao.barbeiro_id)):
            raise ValueError('Origem financeira mudou durante a confirmação.')
        registro=PagamentoRegistrado(agendamento_id=agendamento.id,confirmado_em=self.relogio(),
            data_atendimento=preparacao.data_atendimento,hora_atendimento=preparacao.hora_atendimento,
            barbeiro_id=preparacao.barbeiro_id,barbeiro_nome=preparacao.barbeiro_nome,
            total_servicos=valor_monetario(total_servicos),total_produtos=valor_monetario(total_produtos),
            total_geral=valor_monetario(total_geral),valor_bruto=preparacao.valor_bruto,
            desconto_total=preparacao.desconto_total,promocoes_detalhes=preparacao.detalhes,
            itens=[PagamentoItem(posicao=pos,tipo=i.tipo,referencia_id=i.referencia_id,nome=i.nome,quantidade=i.quantidade,
                preco_unitario=i.preco_unitario,subtotal=i.subtotal,desconto=i.desconto,valor_liquido=i.valor_liquido)
                for pos,i in enumerate(preparacao.itens,1)])
        db.add(registro);await db.flush();return registro


def ler_produtos_json(value):
    if value is None or value=='':return {}
    def pares(values):
        result={}
        for k,v in values:
            if k in result:raise ValueError('Produto repetido no JSON.')
            result[k]=v
        return result
    raw=json.loads(value,object_pairs_hook=pares)
    if not isinstance(raw,dict):raise ValueError('Produtos devem ser objeto JSON.')
    result={}
    for k,v in raw.items():
        if not isinstance(k,str) or not k.isascii() or not k.isdigit() or not 1<=int(k)<=2147483647:
            raise ValueError('Referência de produto inválida.')
        if type(v) is not int or not 0<=v<=2147483647:raise ValueError('Quantidade de produto inválida.')
        if int(k) in result:raise ValueError('Produto repetido no JSON.')
        result[int(k)]=v
    return result
