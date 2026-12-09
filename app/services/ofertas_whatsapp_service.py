"""Consentimento opcional: sem env, inicialização automática ou transporte real."""
from datetime import datetime, timedelta, timezone
import hashlib
import calendar
import hmac
import json
import re
import secrets
from uuid import uuid4
from urllib.parse import urlsplit
from cryptography.fernet import Fernet
from itsdangerous import URLSafeSerializer
from sqlalchemy import select, update, delete, func, text, exists
from app.models import Cliente
from app.models.ofertas_whatsapp import (TitularOferta,DestinoOferta,IndiceDestinoOferta,
    PreferenciaOferta,DesafioOferta,TokenDescadastroOferta,DestinatarioOferta,ControleOferta,EvidenciaOferta,
    IntencaoEnvioOferta)
from app.services.ofertas_whatsapp_politica import (TEXTO_VERSAO,TEXTO_ACEITE,telefone_canonico,utc)
from app.services.resultado_whatsapp import ResultadoEnvioWhatsApp,EstadoEnvioWhatsApp

class ErroOfertas(ValueError):
    def __init__(self,codigo,mensagem,status=400,*,detail=None):
        super().__init__(mensagem);self.codigo=codigo;self.status=status;self.detail=detail

class AvisosPromocionais:
    def __init__(self,*,chaves_indices,versao_indice,chave_cifra,chave_otp,chave_assinatura,
                 base_url,simulacao=False,enviar_codigo=None,enviar_oferta=None,relogio=None):
        if not chaves_indices or versao_indice not in chaves_indices:
            raise ValueError('Índices versionados obrigatórios.')
        valores=[*chaves_indices.values(),chave_otp,chave_assinatura]
        if any(not isinstance(v,bytes) or len(v)<32 for v in valores) or len(set(valores))!=len(valores):
            raise ValueError('Use chaves separadas de pelo menos32 bytes.')
        if any(not re.fullmatch(r'[a-zA-Z0-9_-]{1,40}',v) for v in chaves_indices):raise ValueError('Versão inválida.')
        u=urlsplit(base_url)
        if u.scheme not in ('https','http') or not u.hostname or u.username or u.password or u.query or u.fragment or u.path not in ('','/'):
            raise ValueError('Origem pública confiável inválida.')
        self.indices=dict(chaves_indices);self.versao_indice=versao_indice
        self.cifra=Fernet(chave_cifra);self.otp_key=chave_otp;self.sign_key=chave_assinatura
        self.signer=URLSafeSerializer(chave_assinatura,salt='avisos-primeira-ativacao-v1')
        self.base_url=base_url.rstrip('/');self.simulacao=simulacao is True
        self.enviar_codigo=enviar_codigo;self.enviar_oferta=enviar_oferta
        self.relogio=relogio or (lambda:datetime.now(timezone.utc))
        self.apos_lock=None  # Instrumentação injetável, não registra tarefas.

    @property
    def expedicao_real_habilitada(self):return False
    @property
    def expedicao_habilitada(self):return self.simulacao and self.enviar_oferta is not None
    @property
    def codigo_habilitado(self):return self.simulacao and self.enviar_codigo is not None
    def agora(self):return utc(self.relogio())
    def digest(self,value,key=None):
        return hmac.new(key or self.sign_key,json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode(),hashlib.sha256).hexdigest()
    def cifrar(self,value):return self.cifra.encrypt(json.dumps(value,ensure_ascii=False).encode()).decode()
    def abrir(self,value):return json.loads(self.cifra.decrypt(value.encode()))

    async def lock(self,db,acao='mutacao'):
        if db.get_bind().dialect.name=='postgresql':
            await db.execute(text('SELECT pg_advisory_xact_lock(184556,7301)'))
        elif db.get_bind().dialect.name=='sqlite':
            if await db.scalar(text('PRAGMA foreign_keys'))!=1:raise RuntimeError('FKs obrigatórias.')
            await db.execute(update(ControleOferta).where(ControleOferta.id==1).values(id=ControleOferta.id))
        else:raise RuntimeError('Banco não suportado.')
        if self.apos_lock:await self.apos_lock(acao,db)

    async def destino(self,db,numero,*,criar=False):
        ids=set()
        for versao,key in self.indices.items():
            identifier=await db.scalar(select(IndiceDestinoOferta.destino_id).where(
                IndiceDestinoOferta.versao==versao,IndiceDestinoOferta.digest==self.digest(numero,key)))
            if identifier:ids.add(identifier)
        if len(ids)>1:raise RuntimeError('Índices de supressão inconsistentes.')
        if not ids:
            # Não aceitar configuração que perdeu índices antigos não migrados.
            conhecidos=select(IndiceDestinoOferta.destino_id).where(IndiceDestinoOferta.versao.in_(self.indices))
            if await db.scalar(select(DestinoOferta.id).where(~DestinoOferta.id.in_(conhecidos)).limit(1)):
                raise RuntimeError('Rotação incompleta; mantenha chaves anteriores.')
            if not criar:return None
            d=DestinoOferta(telefone_cifrado=self.cifrar(numero),geracao=1,suprimido=False)
            db.add(d);await db.flush()
        else:d=await db.get(DestinoOferta,next(iter(ids)),populate_existing=True)
        if self.abrir(d.telefone_cifrado)!=numero:raise RuntimeError('Destino inconsistente.')
        if criar:
            for versao,key in self.indices.items():
                if not await db.get(IndiceDestinoOferta,(versao,self.digest(numero,key))):
                    db.add(IndiceDestinoOferta(versao=versao,digest=self.digest(numero,key),destino_id=d.id))
            await db.flush()
        return d

    async def cliente(self,db,identifier):
        c=await db.get(Cliente,identifier,populate_existing=True)
        if c is None:raise ErroOfertas('cliente_ausente','Acesse novamente a área do cliente.',401)
        numero=telefone_canonico(c.telefone)
        if not numero:raise ErroOfertas('telefone_invalido','Atualize o telefone antes de aderir a ofertas.')
        return c,numero

    async def preferencia(self,db,identifier,*,criar=False,sessao=''):
        c,numero=await self.cliente(db,identifier)
        t=await db.scalar(select(TitularOferta).where(TitularOferta.cliente_id==c.id))
        if not t and criar:
            t=TitularOferta(cliente_id=c.id);db.add(t);await db.flush()
        d=await self.destino(db,numero,criar=criar)
        if not t or not d:return None,d,numero
        p=await db.scalar(select(PreferenciaOferta).where(PreferenciaOferta.titular_id==t.id,
            PreferenciaOferta.destino_id==d.id).execution_options(populate_existing=True))
        if not p and criar:
            # Nova preferência não transfere a autorização de telefone anterior.
            antigas=(await db.scalars(select(PreferenciaOferta).where(PreferenciaOferta.titular_id==t.id,
                PreferenciaOferta.destino_id!=d.id,PreferenciaOferta.estado!='revogado'))).all()
            for antiga in antigas:await self.revogar_destino(db,await db.get(DestinoOferta,antiga.destino_id))
            p=PreferenciaOferta(titular_id=t.id,destino_id=d.id,estado='pendente_verificacao',versao=1,
                texto_versao=TEXTO_VERSAO,texto_aceito=TEXTO_ACEITE,aceite_em=self.agora(),
                sessao_digest=self.digest(sessao),origem='area_cliente')
            db.add(p);await db.flush()
        return p,d,numero

    async def contexto(self,db,identifier):
        p,d,numero=await self.preferencia(db,identifier)
        return dict(estado=('revogado' if d and d.suprimido else p.estado if p else 'nao_autorizado'),
            telefone_mascarado='••••'+numero[-4:],texto_aceite=TEXTO_ACEITE,texto_versao=TEXTO_VERSAO,
            verificacao_disponivel=self.codigo_habilitado)

    async def solicitar_codigo(self,db,identifier,*,sessao,origem,aceite,texto_versao):
        if not self.codigo_habilitado:return {'codigo':'verificacao_desativada','mensagem':'Verificação temporariamente indisponível.'},503,None
        if aceite!='1' or texto_versao!=TEXTO_VERSAO:raise ErroOfertas('aceite_ausente','Leia e aceite a opção de ofertas.')
        await self.lock(db,'solicitar_codigo')
        p,d,numero=await self.preferencia(db,identifier,criar=True,sessao=sessao)
        agora=self.agora();limite=agora-timedelta(hours=1);ip=self.digest(['origem',origem],self.otp_key)
        rows=(await db.scalars(select(DesafioOferta).where(DesafioOferta.criado_em>limite))).all()
        por_dest=[r for r in rows if r.destino_id==d.id]
        if (len(por_dest)>=3 or sum(r.titular_id==p.titular_id for r in rows)>=3
                or sum(r.origem_digest==ip for r in rows)>=6
                or any(r.criado_em+timedelta(seconds=60)>agora for r in por_dest)):
            return {'codigo':'limite_verificacao','mensagem':'Aguarde para solicitar outro código.','retry_after':60},429,None
        await db.execute(update(DesafioOferta).where(DesafioOferta.destino_id==d.id,DesafioOferta.estado=='pendente').values(estado='substituido'))
        if p.estado!='ativo':p.estado='pendente_verificacao'
        p.texto_versao=TEXTO_VERSAO;p.texto_aceito=TEXTO_ACEITE;p.aceite_em=agora;p.sessao_digest=self.digest(sessao);p.origem='area_cliente'
        nonce=str(uuid4());codigo=f'{secrets.randbelow(1000000):06d}'
        desafio=DesafioOferta(id=nonce,preferencia_id=p.id,destino_id=d.id,titular_id=p.titular_id,
            geracao=d.geracao,sessao_digest=self.digest(sessao),origem_digest=ip,
            codigo_digest=self.digest([nonce,codigo],self.otp_key),estado='pendente',tentativas=0,
            criado_em=agora,expira_em=agora+timedelta(minutes=5))
        db.add(desafio);await db.flush()
        await self.evidencia(db,p,'adesao_solicitada')
        return dict(estado='pendente_verificacao',desafio_id=nonce,expira_em=desafio.expira_em.isoformat(),
            reenvio_em=(agora+timedelta(seconds=60)).isoformat()),202,(nonce,numero,codigo)

    async def confirmar_codigo(self,db,identifier,*,sessao,nonce,codigo):
        await self.lock(db,'confirmar_codigo')
        p,d,_=await self.preferencia(db,identifier)
        r=await db.get(DesafioOferta,nonce) if isinstance(nonce,str) and len(nonce)==36 else None
        erro={'codigo':'codigo_invalido','mensagem':'Código inválido ou expirado. Solicite outro.'}
        if not p or not r or r.preferencia_id!=p.id or r.sessao_digest!=self.digest(sessao):return erro,400
        if r.estado=='confirmado':
            return (dict(estado='ativo'),200) if p.estado=='ativo' and not d.suprimido and d.geracao==r.geracao else (erro,409)
        if d.geracao!=r.geracao or r.estado not in ('pendente',):return erro,409
        if r.expira_em<=self.agora():r.estado='expirado';return erro,400
        if not isinstance(codigo,str) or not re.fullmatch('[0-9]{6}',codigo) or not hmac.compare_digest(r.codigo_digest or '',self.digest([nonce,codigo],self.otp_key)):
            r.tentativas+=1
            if r.tentativas>=5:r.estado='bloqueado'
            return erro,400
        d.suprimido=False;p.estado='ativo';p.verificado_em=self.agora();p.revogado_em=None;p.versao+=1;r.estado='confirmado'
        await self.evidencia(db,p,'posse_confirmada')
        await db.flush()
        return dict(estado='ativo'),200

    async def revogar_destino(self,db,d):
        anteriores=(await db.scalars(select(PreferenciaOferta).where(PreferenciaOferta.destino_id==d.id,PreferenciaOferta.estado!='revogado'))).all()
        if not d.suprimido:d.geracao+=1
        d.suprimido=True
        agora=self.agora()
        await db.execute(update(PreferenciaOferta).where(PreferenciaOferta.destino_id==d.id,
            PreferenciaOferta.estado!='revogado').values(estado='revogado',versao=PreferenciaOferta.versao+1,
                revogado_em=agora,verificado_em=None))
        await db.execute(update(DesafioOferta).where(DesafioOferta.destino_id==d.id,
            DesafioOferta.estado=='pendente').values(estado='invalidado'))
        await db.execute(update(DestinatarioOferta).where(DestinatarioOferta.destino_id==d.id,
            DestinatarioOferta.estado.in_(('pendente','reservado'))).values(estado='cancelado',
                ultimo_erro='descadastro',finalizado_em=agora,reserva_token=None,reservado_ate=None))
        await db.execute(update(IntencaoEnvioOferta).where(IntencaoEnvioOferta.destino_id==d.id,
            IntencaoEnvioOferta.estado.in_(('pendente','reservado'))).values(estado='cancelado',
                ultimo_erro='descadastro',finalizado_em=agora,reserva_token=None,reservado_ate=None))
        for p in anteriores:await self.evidencia(db,p,'revogacao')
        await db.flush()

    async def revogar_cliente(self,db,identifier):
        await self.lock(db,'revogar')
        anterior,_,_=await self.preferencia(db,identifier)
        p,d,_=await self.preferencia(db,identifier,criar=True)
        if anterior is None:
            p.texto_aceito='';p.texto_versao='sem_adesao';p.origem='revogacao_sem_adesao'
        await self.revogar_destino(db,d)

    async def novo_token_descadastro(self,db,destino_id):
        token=secrets.token_urlsafe(32)
        db.add(TokenDescadastroOferta(digest=hashlib.sha256(token.encode()).hexdigest(),
            destino_id=destino_id,criado_em=self.agora()))
        await db.flush();return token

    async def descadastrar(self,db,token):
        await self.lock(db,'descadastrar')
        if not isinstance(token,str) or not re.fullmatch(r'[A-Za-z0-9_-]{43}',token):return
        r=await db.get(TokenDescadastroOferta,hashlib.sha256(token.encode()).hexdigest())
        if r:await self.revogar_destino(db,await db.get(DestinoOferta,r.destino_id))

    async def calcular_publico(self,db,*,bloquear=False):
        """Base integral de Cliente; nunca segmenta por agenda/catálogo/profissional.

        Retorna destinos privados e contagens agregadas. Não cria consentimento,
        identidade ou índice, nem corrige/exclui cadastros durante a consulta.
        """
        def leitura(stmt):
            if bloquear and db.get_bind().dialect.name=='postgresql':stmt=stmt.with_for_update(read=True)
            return stmt.execution_options(populate_existing=True)
        clientes=(await db.scalars(leitura(select(Cliente).order_by(Cliente.id)))).all()
        grupos={};invalidos=0
        for c in clientes:
            numero=telefone_canonico(c.telefone)
            if numero is None:invalidos+=1;continue
            grupos.setdefault(numero,set()).add(c.id)
        contagens=dict(total_clientes=len(clientes),cadastros_telefone_invalido=invalidos,
            cadastros_telefone_valido=len(clientes)-invalidos,telefones_unicos_validos=len(grupos),
            cadastros_duplicados=len(clientes)-invalidos-len(grupos),destinos_descadastrados=0,
            destinos_sem_autorizacao=0,destinos_elegiveis=0)
        if not grupos:return dict(destinatarios=[],contagens=contagens)
        conhecidos=select(IndiceDestinoOferta.destino_id).where(IndiceDestinoOferta.versao.in_(self.indices))
        if await db.scalar(select(DestinoOferta.id).where(~DestinoOferta.id.in_(conhecidos)).limit(1)):
            raise RuntimeError('Rotação incompleta; mantenha chaves anteriores.')
        numeros=sorted(grupos);indices={n:set() for n in numeros}
        # Lotes evitam exceder parâmetros SQLite sem truncar a base.
        for versao,key in self.indices.items():
            for offset in range(0,len(numeros),400):
                digests={self.digest(n,key):n for n in numeros[offset:offset+400]}
                stmt=select(IndiceDestinoOferta).where(IndiceDestinoOferta.versao==versao,
                    IndiceDestinoOferta.digest.in_(digests)).order_by(IndiceDestinoOferta.digest)
                for row in (await db.scalars(leitura(stmt))).all():indices[digests[row.digest]].add(row.destino_id)
        if any(len(ids)>1 for ids in indices.values()):raise RuntimeError('Índices de supressão inconsistentes.')
        ids=sorted({identifier for valores in indices.values() for identifier in valores})
        destinos={};preferencias={}
        for offset in range(0,len(ids),400):
            lote=ids[offset:offset+400]
            for d in (await db.scalars(leitura(select(DestinoOferta).where(DestinoOferta.id.in_(lote)).order_by(DestinoOferta.id)))).all():
                destinos[d.id]=d
            stmt=(select(PreferenciaOferta,TitularOferta)
                .join(TitularOferta,PreferenciaOferta.titular_id==TitularOferta.id)
                .where(PreferenciaOferta.destino_id.in_(lote),PreferenciaOferta.estado=='ativo',
                    PreferenciaOferta.verificado_em.is_not(None)).order_by(PreferenciaOferta.id))
            for pref,titular in (await db.execute(leitura(stmt))).all():
                preferencias.setdefault(pref.destino_id,[]).append((pref,titular.cliente_id))
        resultado=[]
        for numero in numeros:
            identificadores=indices[numero]
            d=destinos.get(next(iter(identificadores))) if identificadores else None
            if d is not None and self.abrir(d.telefone_cifrado)!=numero:
                raise RuntimeError('Destino inconsistente.')
            if d is not None and d.suprimido:
                contagens['destinos_descadastrados']+=1;continue
            candidatas=[p for p,cliente_id in preferencias.get(d.id if d else None,[]) if cliente_id in grupos[numero]]
            if not candidatas:
                contagens['destinos_sem_autorizacao']+=1;continue
            p=min(candidatas,key=lambda p:p.id)
            resultado.append(dict(destino_id=d.id,preferencia_id=p.id,versao=p.versao,geracao=d.geracao))
        contagens['destinos_elegiveis']=len(resultado)
        return dict(destinatarios=sorted(resultado,key=lambda p:p['destino_id']),contagens=contagens)

    async def publico(self,db,*,bloquear=False):
        # Contrato anterior preservado para consumidores que esperam a lista.
        return (await self.calcular_publico(db,bloquear=bloquear))['destinatarios']

    async def reindexar(self,db):
        await self.lock(db,'rotacao')
        for d in (await db.scalars(select(DestinoOferta))).all():
            await self.destino(db,self.abrir(d.telefone_cifrado),criar=True)

    def prazo_evidencia(self):
        agora=self.agora();ano=agora.year+2
        return agora.replace(year=ano,day=min(agora.day,calendar.monthrange(ano,agora.month)[1]))

    async def evidencia(self,db,p,tipo):
        if tipo in ('posse_confirmada','revogacao'):
            await db.execute(update(EvidenciaOferta).where(EvidenciaOferta.preferencia_id==p.id,
                EvidenciaOferta.preservar_ate.is_(None)).values(preservar_ate=self.prazo_evidencia()))
        snapshot=dict(texto_versao=p.texto_versao,texto_aceito=p.texto_aceito,versao=p.versao,
            aceite_em=p.aceite_em.isoformat(),verificado_em=p.verificado_em.isoformat() if p.verificado_em else None,
            sessao_digest=p.sessao_digest,origem=p.origem,estado=p.estado)
        db.add(EvidenciaOferta(preferencia_id=p.id,tipo=tipo,snapshot_cifrado=self.cifrar(snapshot),
            criado_em=self.agora(),preservar_ate=self.prazo_evidencia() if tipo!='posse_confirmada' else None))
        await db.flush()
