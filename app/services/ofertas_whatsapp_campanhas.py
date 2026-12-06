"""Ponte transacional opcional do painel. Nenhum HTTP ou commit próprio."""
from dataclasses import replace
from datetime import date,time,timedelta,datetime,timezone
from decimal import Decimal
import json
import secrets
from uuid import uuid4
from itsdangerous import BadSignature, URLSafeSerializer
from starlette.datastructures import FormData
from sqlalchemy import select,update,func
from app.models import Servico,Barbeiro
from app.models.promocao import Promocao
from app.models.ofertas_whatsapp import CampanhaOferta,DestinatarioOferta,PlanoAvisoOferta
from app.services.ofertas_whatsapp_service import AvisosPromocionais,ErroOfertas
from app.services.ofertas_whatsapp_politica import (mensagem,validade,proxima_janela,FUSO)
from app.services.ofertas_whatsapp_v2 import (
    antes_operacao_v2,
    registrar_operacao_v2,
    cancelar_plano_v2,
    status_v2,
    resumo_lista_v2,
    agenda_do_plano,
    dto_agenda,
    formatar_pontual_local,
)
from app.services.promocao_service import ItemPreco,calcular_promocoes
from app.services.promocao_admin_service import obter_promocao,regra_do_modelo,vinculos_promocoes,_escrita

RASCUNHO='aguardando_primeira_ativacao'
MOTIVOS={'expedicao_desligada':'A expedição está desligada.', 'publico_vazio':'Não há destino com consentimento e posse verificados.',
    'publico_excedido':'O público excede 1000 destinos; nenhum subconjunto foi selecionado.',
    'oferta_vencida':'A oferta já venceu.', 'sem_data_elegivel':'Não há data elegível.',
    'sem_beneficio_efetivo':'A regra não oferece desconto sobre o catálogo atual.',
    'sem_janela_valida':'Não há janela de envio antes da expiração.',
    'tipo_nao_contemplado':'Avisos disponíveis somente para serviços e combos.'}

class PreviaAviso(Exception):
    def __init__(self,previa,*,codigo=None,status=200,form=None):
        self.previa=previa;self.codigo=codigo;self.status=status;self.form=form

class CentralAvisos(AvisosPromocionais):
    def __init__(self,*args,politica_versao=1,**kwargs):
        if politica_versao not in (1,2):
            raise ValueError('Versão de política de avisos inválida.')
        super().__init__(*args,**kwargs)
        self.politica_versao=politica_versao
        self.signer_v2=URLSafeSerializer(self.sign_key,salt='avisos-recorrencia-v2')
    def ator(self,request):
        nonce=request.session.get('ofertas_sessao_nonce')
        if not isinstance(nonce,str) or len(nonce)<32:
            nonce=secrets.token_urlsafe(32);request.session['ofertas_sessao_nonce']=nonce
        return self.digest([nonce,request.session.get('user_role'),request.session.get('user_name')])

    def campos_digest(self,form):
        return self.digest(sorted((k,v) for k,v in form.multi_items() if k not in
            ('csrf_token','alerta_acao','alerta_token','alerta_confirmacao')))

    async def termos(self,db,regra,*,bloquear=False):
        ss=select(Servico).where(Servico.id.in_(regra.servico_ids)).order_by(Servico.id)
        ps=select(Barbeiro).order_by(Barbeiro.id)
        if bloquear and db.get_bind().dialect.name=='postgresql':
            ss=ss.with_for_update(read=True);ps=ps.with_for_update(read=True)
        servicos=(await db.scalars(ss.execution_options(populate_existing=True))).all()
        profissionais=(await db.scalars(ps.execution_options(populate_existing=True))).all()
        if set(s.id for s in servicos)!=set(regra.servico_ids) or not set(regra.barbeiro_ids)<=set(p.id for p in profissionais):
            raise ErroOfertas('catalogo_invalido','Há serviços ou profissionais inexistentes.')
        texto=mensagem(regra,{s.id:s.nome for s in servicos},{p.id:p.nome for p in profissionais},self.base_url)
        dados=json.loads(regra.json_snapshot())
        for k in ('id','chave','versao','ativa'):dados.pop(k,None)
        catalogo=[(s.id,s.nome,str(s.preco),s.duracao_minutos) for s in servicos]
        profs=[(p.id,p.nome) for p in profissionais if regra.escopo_barbeiros=='TODOS' or p.id in regra.barbeiro_ids]
        digest=self.digest([dados,catalogo,profs,texto])
        motivo=None
        if regra.tipo_alvo not in ('SERVICO','COMBO'):return texto,digest,'tipo_nao_contemplado'
        dia=max(self.agora().astimezone(FUSO).date(),regra.data_inicio or date.min)
        if regra.data_fim and regra.data_fim<dia:return texto,digest,'oferta_vencida'
        candidato=None
        for offset in range(7):
            data=dia+timedelta(days=offset)
            if regra.data_fim and data>regra.data_fim:break
            if not regra.dias_semana or data.weekday() in regra.dias_semana:candidato=data;break
        if candidato is None:return texto,digest,'sem_data_elegivel'
        if not profs:return texto,digest,'sem_data_elegivel'
        hora=regra.hora_inicio or regra.hora_fim or time(12)
        itens=[ItemPreco('SERVICO',s.id,s.nome,Decimal(str(s.preco))) for s in servicos]
        resultado=calcular_promocoes(itens,[replace(regra,ativa=True)],data=candidato,hora=hora,barbeiro_id=profs[0][0])
        if resultado.desconto<=0:motivo='sem_beneficio_efetivo'
        return texto,digest,motivo

    async def _previa(self,request,db,regra,form,acao,op,referencia,*,bloquear=False):
        texto,termos,motivo=await self.termos(db,regra,bloquear=bloquear)
        base=await self.calcular_publico(db,bloquear=bloquear)
        publico=base['destinatarios'];contagens=base['contagens'];expira=validade(regra,referencia)
        exclusoes=dict(telefone_invalido=contagens.get('cadastros_telefone_invalido',0),
            duplicidade=contagens.get('cadastros_duplicados',0),
            sem_autorizacao=contagens.get('destinos_sem_autorizacao',0),
            descadastro=contagens.get('destinos_descadastrados',0))
        if not motivo:
            motivo=('sem_janela_valida' if proxima_janela(self.agora())>=expira else
                'publico_excedido' if len(publico)>1000 else 'publico_vazio' if not publico else
                'expedicao_desligada' if not self.expedicao_habilitada else None)
        programados=len(publico) if motivo is None else 0
        signature=self.digest([termos,publico,contagens,self.expedicao_habilitada,motivo,expira.isoformat(),1,
            self.campos_digest(form),op['identidade']])
        token=self.signer.dumps(dict(ator=self.ator(request),op=op['operacao_digest'],
            nonce=op['nonce'],identidade=op['identidade'],campos=self.campos_digest(form),
            digest=signature,referencia=referencia.isoformat(),expira_token=int((self.agora()+timedelta(seconds=600)).timestamp())))
        motivo_texto=MOTIVOS.get(motivo)
        aviso='Avisos pendentes podem expirar antes do envio. A programação não garante recebimento e o prazo não será prorrogado.'
        detalhe=((motivo_texto or '')+' '+f'{len(publico)} destinos elegíveis; {programados} avisos programados. '+aviso).strip()
        previa=dict(titulo=regra.titulo,texto=texto,
            total_clientes_cadastrados=contagens.get('total_clientes',len(publico)),
            total_elegiveis=len(publico),total_programados=programados,
            vai_enviar=programados>0,motivo=detalhe,motivo_sem_envio=motivo_texto,codigo_motivo=motivo,token=token,
            descadastro_personalizado=True,texto_observacao='Somente o link de descadastro será individual.',
            validade_segundos=600,acao=acao,retorno='/admin/promocoes'+(f'?editar={regra.id}' if form.get('id') else ''),
            politica_versao=1,expira_em=expira.isoformat(),janela_envio=dict(inicio='09:00',fim_exclusivo='19:00',fuso='America/Sao_Paulo'),
            limite_publico=1000,aviso_expiracao=aviso,base_clientes=contagens,exclusoes=exclusoes)
        return previa,dict(publico=publico if programados else [],texto=texto,termos=termos,
            motivo=motivo,elegiveis=len(publico),expira=expira,digest=signature)

    async def antes_operacao(self,request,db,regra,form,acao,*,identifier=None):
        if self.politica_versao==2:
            return await antes_operacao_v2(self,request,db,regra,form,acao,identifier=identifier)
        recebida=None
        if form.get('alerta_acao')=='confirmar':
            value=form.get('alerta_token')
            try:
                if not isinstance(value,str) or len(value)>8192:raise BadSignature('Inválido')
                recebida=self.signer.loads(value)
                if recebida['ator']!=self.ator(request) or form.get('alerta_confirmacao')!='1':raise BadSignature('Inválido')
            except (BadSignature,KeyError,TypeError):raise ErroOfertas('aceite_invalido','Confirmação inválida.',403) from None
        nonce=recebida['nonce'] if recebida else request.session.get('ofertas_nova_nonce') or str(uuid4())
        if identifier is None:request.session['ofertas_nova_nonce']=nonce
        identidade=[acao,identifier,form.get('chave'),form.get('versao')]
        operacao=self.digest([self.ator(request),nonce,identidade])
        op=dict(nonce=nonce,identidade=identidade,operacao_digest=operacao,nova=identifier is None,primeira=False)
        if recebida:
            if recebida['op']!=operacao:raise ErroOfertas('aceite_invalido','Operação divergente.',403)
            await self.lock(db,'confirmacao')
            await _escrita(db)
            anterior=await db.scalar(select(CampanhaOferta).where(CampanhaOferta.operacao_digest==operacao))
            if anterior and anterior.motivo!=RASCUNHO:
                if recebida['campos']!=self.campos_digest(form):raise ErroOfertas('aceite_invalido','Operação divergente.',403)
                op['repetida']=anterior;return op
        obj=await obter_promocao(db,identifier) if identifier else None
        campanha=await db.scalar(select(CampanhaOferta).where(CampanhaOferta.promocao_chave==obj.chave)) if obj else None
        primeira=regra.ativa and (not obj or campanha and campanha.motivo==RASCUNHO) and regra.tipo_alvo in ('SERVICO','COMBO')
        if not primeira:
            await self.lock(db,'cadastro');await _escrita(db);return op
        if recebida and obj and str(obj.versao)!=form.get('versao') and obj.chave==form.get('chave'):
            form=FormData([(k,str(obj.versao) if k=='versao' else v) for k,v in form.multi_items()])
            op['identidade']=[acao,identifier,form.get('chave'),form.get('versao')]
            op['operacao_digest']=self.digest([self.ator(request),nonce,op['identidade']])
            previa,_=await self._previa(request,db,regra,form,acao,op,self.agora(),bloquear=True)
            raise PreviaAviso(previa,codigo='previa_desatualizada',status=409,form=form)
        referencia=datetime.fromisoformat(recebida['referencia']) if recebida else self.agora()
        previa,conteudo=await self._previa(request,db,regra,form,acao,op,referencia,bloquear=recebida is not None)
        codigo=None
        if recebida:
            if recebida['expira_token']<=self.agora().timestamp():codigo='previa_expirada'
            elif recebida['digest']!=conteudo['digest']:codigo='previa_desatualizada'
        if not recebida or codigo:
            if codigo:
                previa,conteudo=await self._previa(request,db,regra,form,acao,op,self.agora())
            raise PreviaAviso(previa,codigo=codigo,status=409 if codigo else 200)
        op.update(conteudo);op['primeira']=True
        return op

    async def cancelar_promocao(self,db,chave,*,motivo='promocao_alterada'):
        ids=select(CampanhaOferta.id).where(CampanhaOferta.promocao_chave==chave)
        await db.execute(update(DestinatarioOferta).where(DestinatarioOferta.campanha_id.in_(ids),
            DestinatarioOferta.estado.in_(('pendente','reservado'))).values(estado='cancelado',
                ultimo_erro=motivo,finalizado_em=self.agora(),reserva_token=None,reservado_ate=None))
        if self.politica_versao==2:
            await cancelar_plano_v2(db,chave,self.agora(),motivo=motivo,pausar_plano=(motivo=='promocao_removida'))

    async def registrar_operacao(self,request,db,obj,regra,op):
        if self.politica_versao==2:
            return await registrar_operacao_v2(self,request,db,obj,regra,op)
        c=await db.scalar(select(CampanhaOferta).where(CampanhaOferta.promocao_chave==obj.chave))
        if not op['primeira']:
            if c and c.motivo!=RASCUNHO:
                _,atual,_=await self.termos(db,regra)
                if not obj.ativa or atual!=c.termos_digest:await self.cancelar_promocao(db,obj.chave)
                return c
            if c:return None
            # Rascunho criado nesta ponte é conhecido; registros anteriores são conservadores.
            motivo=RASCUNHO if op['nova'] and not obj.ativa else 'ativacao_ja_registrada'
            c=CampanhaOferta(promocao_chave=obj.chave,promocao_id=obj.id,operacao_digest=self.digest(['registro',obj.chave]),
                operador=str(request.session.get('user_name','equipe'))[:100],termos_digest='',regra_snapshot={},texto_modelo='',
                elegiveis=0,programados=0,motivo=motivo,criada_em=self.agora(),expira_em=self.agora(),politica_versao=1)
            db.add(c);await db.flush();return None
        if not c:c=CampanhaOferta(promocao_chave=obj.chave);db.add(c)
        c.promocao_id=obj.id;c.operacao_digest=op['operacao_digest'];c.operador=str(request.session.get('user_name','equipe'))[:100]
        c.termos_digest=op['termos'];c.regra_snapshot=json.loads(replace(regra,id=obj.id,chave=obj.chave,versao=obj.versao).json_snapshot())
        c.texto_modelo=op['texto'];c.elegiveis=op['elegiveis'];c.programados=len(op['publico']);c.motivo=op['motivo']
        c.criada_em=self.agora();c.expira_em=op['expira'];c.politica_versao=1
        await db.flush()
        for p in op['publico']:
            db.add(DestinatarioOferta(campanha_id=c.id,destino_id=p['destino_id'],preferencia_id=p['preferencia_id'],
                preferencia_versao=p['versao'],geracao=p['geracao'],estado='pendente',tentativas=0,
                disponivel_em=proxima_janela(self.agora()),expira_em=c.expira_em,conteudo_removido=False))
        await db.flush();request.session.pop('ofertas_nova_nonce',None)
        return c

    async def status(self,db,identifier):
        if self.politica_versao==2:
            dados_v2=await status_v2(self,db,identifier)
            if dados_v2 is not None:return dados_v2
        c=await db.get(CampanhaOferta,identifier)
        if not c:raise ErroOfertas('campanha_ausente','Resultado não encontrado.',404)
        nomes={'pendente':'pendentes','reservado':'reservados','enviando':'enviando','aceito_api':'aceitos_api',
            'rejeitado':'rejeitados','incerto':'incertos','cancelado':'cancelados'}
        q={k:0 for k in nomes.values()}
        for estado,total in (await db.execute(select(DestinatarioOferta.estado,func.count()).where(
            DestinatarioOferta.campanha_id==c.id).group_by(DestinatarioOferta.estado))).all():q[nomes[estado]]=total
        q['planejados']=sum(q.values())
        estado=('sem_aviso' if not q['planejados'] else 'em_fila' if q['pendentes']+q['reservados']+q['enviando'] else
            'concluida' if q['aceitos_api']==q['planejados'] else 'concluida_com_ocorrencias')
        return dict(campanha_id=c.id,estado=estado,codigo_motivo=c.motivo,titulo='Resultado dos avisos promocionais',
            detalhe=f'{c.elegiveis} destinos elegíveis; {c.programados} avisos programados. Pendentes podem expirar antes do envio.',
            total_elegiveis=c.elegiveis,total_programados=c.programados,quantidades=q,
            status_url=f'/admin/promocoes/avisos/{c.id}/status',expira_em=c.expira_em.isoformat())

    async def resumos_promocoes(self,db,promocoes,vinculos):
        if self.politica_versao!=2:return {}
        return await resumo_lista_v2(self,db,promocoes,vinculos)

    async def valores_agenda_edicao(self,db,promocao):
        if self.politica_versao!=2 or promocao is None:return {},None
        plano=await db.scalar(select(PlanoAvisoOferta).where(PlanoAvisoOferta.promocao_chave==promocao.chave))
        agenda=agenda_do_plano(plano)
        local_str=formatar_pontual_local(agenda.pontual_em)
        valores={
            'avisos_agenda.modalidade':agenda.modalidade,
            'avisos_agenda.pontual_em':local_str,
            'avisos_modalidade':agenda.modalidade,
            'avisos_pontual_em':local_str,
        }
        return valores,dto_agenda(agenda)
