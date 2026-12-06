"""Prova contratual V2; tabelas exclusivas de testes, fora de qualquer migração."""
from datetime import timedelta
import hashlib
import json
from uuid import uuid4
from sqlalchemy import (MetaData,Table,Column,String,Integer,Boolean,JSON,UniqueConstraint,
    ForeignKey,select,insert,update,text)
from app.models.envio_whatsapp import EnvioWhatsApp,BaseEnviosWhatsApp
from app.models.pagamento_registrado import InstanteUTC
from app.services.ofertas_whatsapp_politica import telefone_canonico
from app.services.ofertas_whatsapp_ocorrencias import (AgendaAvisos,devido_agendado,proximo_agendado,
    alvo_ativacao,expira_ocorrencia,janela_v2)
from app.services.envio_whatsapp_service import (registrar_envio,reservar_proximo,marcar_envio_iniciado,
    finalizar_envio,recuperar_reservas)
from app.services.resultado_whatsapp import ResultadoEnvioWhatsApp,EstadoEnvioWhatsApp as E

META=MetaData()
PLAN=Table('recorrencia_plano_fixture',META,Column('id',String,primary_key=True),
    Column('ativo',Boolean,nullable=False),Column('epoca',Integer,nullable=False))
SLOT=Table('recorrencia_slot_fixture',META,Column('id',String,primary_key=True),
    Column('plano',String,ForeignKey(PLAN.c.id),nullable=False),Column('aviso_em',InstanteUTC(),nullable=False),
    UniqueConstraint('plano','aviso_em'))
OCC=Table('recorrencia_ocorrencia_fixture',META,Column('id',String,primary_key=True),
    Column('slot',String,ForeignKey(SLOT.c.id),nullable=False),Column('epoca',Integer,nullable=False),
    Column('origens',JSON,nullable=False),Column('expira_em',InstanteUTC(),nullable=False),
    UniqueConstraint('slot','epoca'))
LINK=Table('recorrencia_envio_fixture',META,
    Column('envio',String,ForeignKey(EnvioWhatsApp.__table__.c.id),primary_key=True),
    Column('plano',String,ForeignKey(PLAN.c.id),nullable=False),Column('slot',String,ForeignKey(SLOT.c.id),nullable=False),
    Column('ocorrencia',String,ForeignKey(OCC.c.id),nullable=False),Column('epoca',Integer,nullable=False),
    Column('telefone_digest',String,nullable=False))
CONSUMO=Table('recorrencia_consumo_fixture',META,Column('slot',String,ForeignKey(SLOT.c.id),primary_key=True),
    Column('telefone_digest',String,primary_key=True),Column('envio',String,ForeignKey(EnvioWhatsApp.__table__.c.id),nullable=False),
    Column('estado',String,nullable=False),Column('tentativas',Integer,nullable=False))
RECIBOS=Table('recorrencia_recibos_fixture',META,Column('operacao',String,primary_key=True),Column('epoca',Integer,nullable=False))
TIPO='promocao_ocorrencia'

class ProvaRecorrencia:
    def __init__(self,sessions,regra,agora,agenda=None):
        self.sessions=sessions;self.regra=regra;self.agora=agora;self.agenda=agenda or AgendaAvisos()
        self.plano=str(uuid4());self.apos_lock=None;self.pids={}
        self.contatos=[('11900000001',True),('+5511900000001',True),('123',True),('11900000002',False)]
        self.descadastrados=set()

    async def criar(self,engine,*,ativo=True):
        async with engine.begin() as conn:
            await conn.run_sync(BaseEnviosWhatsApp.metadata.create_all)
            await conn.run_sync(META.create_all)
            await conn.execute(insert(PLAN).values(id=self.plano,ativo=ativo,epoca=1 if ativo else 0))

    async def lock(self,db,acao):
        if db.get_bind().dialect.name=='postgresql':
            self.pids[acao]=await db.scalar(text('SELECT pg_backend_pid()'))
            await db.execute(text('SELECT pg_advisory_xact_lock(184556,7301)'))
        else:await db.execute(update(PLAN).where(PLAN.c.id==self.plano).values(id=PLAN.c.id))
        if self.apos_lock:await self.apos_lock(acao,db)

    def publico(self):
        return sorted({n for bruto,aceito in self.contatos if (n:=telefone_canonico(bruto)) and aceito and n not in self.descadastrados})

    async def registrar(self,db,alvo,epoca):
        slot=(await db.execute(select(SLOT).where(SLOT.c.plano==self.plano,SLOT.c.aviso_em==alvo.aviso_em))).mappings().one_or_none()
        if slot is None:
            slot=dict(id=str(uuid4()),plano=self.plano,aviso_em=alvo.aviso_em);await db.execute(insert(SLOT).values(**slot))
        occ=(await db.execute(select(OCC).where(OCC.c.slot==slot['id'],OCC.c.epoca==epoca))).mappings().one_or_none()
        if occ:
            await db.execute(update(OCC).where(OCC.c.id==occ['id']).values(origens=sorted(set(occ['origens'])|set(alvo.origens))))
            return occ['id']
        identifier=str(uuid4());expira=expira_ocorrencia(self.regra,alvo.aviso_em)
        await db.execute(insert(OCC).values(id=identifier,slot=slot['id'],epoca=epoca,origens=sorted(alvo.origens),expira_em=expira))
        for numero in self.publico():
            digest=hashlib.sha256(numero.encode()).hexdigest()
            consumo=(await db.execute(select(CONSUMO).where(CONSUMO.c.slot==slot['id'],CONSUMO.c.telefone_digest==digest))).mappings().one_or_none()
            if consumo and (consumo['estado']!='repeticao_segura' or consumo['tentativas']>=3):continue
            mensagem='Oferta fictícia; aviso='+alvo.aviso_em.isoformat()+'; desconto='+self.regra.json_snapshot()
            envio=await registrar_envio(db,origem_uuid=slot['id'],tipo=TIPO,referencia=str(epoca)+':'+digest,
                destinatario=numero,mensagem=mensagem,agora=self.agora,disponivel_em=max(self.agora,alvo.aviso_em),expira_em=expira)
            await db.execute(insert(LINK).values(envio=envio.id,plano=self.plano,slot=slot['id'],ocorrencia=identifier,
                epoca=epoca,telefone_digest=digest))
        return identifier

    async def cron(self):
        async with self.sessions.begin() as db:
            await self.lock(db,'cron')
            p=(await db.execute(select(PLAN).where(PLAN.c.id==self.plano))).mappings().one()
            alvo=devido_agendado(self.regra,self.agenda,self.agora,ativa=p['ativo'])
            return await self.registrar(db,alvo,p['epoca']) if alvo else None

    async def pausar(self):
        async with self.sessions.begin() as db:
            await self.lock(db,'pausar')
            await db.execute(update(PLAN).where(PLAN.c.id==self.plano).values(ativo=False))
            ids=select(LINK.c.envio).where(LINK.c.plano==self.plano)
            await db.execute(update(EnvioWhatsApp).where(EnvioWhatsApp.id.in_(ids),
                EnvioWhatsApp.estado.in_(('pendente','reservado'))).values(estado='cancelado',ultimo_erro='promocao_pausada',
                    finalizado_em=self.agora,reserva_token=None,reservado_ate=None))

    async def ativar(self,operacao):
        async with self.sessions.begin() as db:
            await self.lock(db,'reativar')
            recibo=await db.scalar(select(RECIBOS.c.epoca).where(RECIBOS.c.operacao==operacao))
            if recibo is not None:return
            p=(await db.execute(select(PLAN).where(PLAN.c.id==self.plano))).mappings().one()
            if p['ativo']:return
            epoca=p['epoca']+1
            await db.execute(update(PLAN).where(PLAN.c.id==self.plano).values(ativo=True,epoca=epoca))
            await db.execute(insert(RECIBOS).values(operacao=operacao,epoca=epoca))
            alvo=alvo_ativacao(self.regra,self.agenda,self.agora,reativacao=p['epoca']>0)
            if alvo:await self.registrar(db,alvo,epoca)

    async def proximo(self):
        async with self.sessions() as db:
            ativo=await db.scalar(select(PLAN.c.ativo).where(PLAN.c.id==self.plano))
            return proximo_agendado(self.regra,self.agenda,self.agora,ativa=ativo)

    async def iniciar(self):
        async with self.sessions.begin() as db:
            await self.lock(db,'enviar');await recuperar_reservas(db,agora=self.agora)
            p=(await db.execute(select(PLAN).where(PLAN.c.id==self.plano))).mappings().one()
            if not p['ativo'] or not janela_v2(self.agora):return None
            r=await reservar_proximo(db,agora=self.agora,tipos=(TIPO,))
            if r is None:return None
            link=(await db.execute(select(LINK).where(LINK.c.envio==r.id))).mappings().one()
            cond=(CONSUMO.c.slot==link['slot'],CONSUMO.c.telefone_digest==link['telefone_digest'])
            c=(await db.execute(select(CONSUMO).where(*cond))).mappings().one_or_none()
            repeticao=c and c['estado']=='repeticao_segura' and c['tentativas']<3
            if link['epoca']!=p['epoca'] or r.destinatario not in self.publico() or c and not repeticao:
                await db.execute(update(EnvioWhatsApp).where(EnvioWhatsApp.id==r.id).values(estado='cancelado',ultimo_erro='ocorrencia_consumida',reserva_token=None,reservado_ate=None))
                return None
            if not await marcar_envio_iniciado(db,r,agora=self.agora):return None
            tentativas=(c['tentativas'] if c else 0)+1
            if c:await db.execute(update(CONSUMO).where(*cond).values(envio=r.id,estado='enviando',tentativas=tentativas))
            else:await db.execute(insert(CONSUMO).values(slot=link['slot'],telefone_digest=link['telefone_digest'],envio=r.id,estado='enviando',tentativas=tentativas))
            await db.execute(update(EnvioWhatsApp).where(EnvioWhatsApp.id==r.id).values(tentativas=tentativas))
            return r

    async def processar(self,enviar):
        r=await self.iniciar()
        if r is None:return None
        try:resultado=await enviar(r.destinatario,r.mensagem)
        except Exception:resultado=ResultadoEnvioWhatsApp(E.INCERTO,'transporte_incerto')
        async with self.sessions.begin() as db:
            await self.lock(db,'resultado')
            c=(await db.execute(select(CONSUMO).where(CONSUMO.c.envio==r.id))).mappings().one()
            if resultado.retentativa_segura and c['tentativas']>=3:
                resultado=ResultadoEnvioWhatsApp(E.NAO_ENVIADO,resultado.codigo_erro,retentativa_segura=False)
            aplicado=await finalizar_envio(db,r,resultado,agora=self.agora)
            if aplicado:
                estado='repeticao_segura' if resultado.retentativa_segura else resultado.estado.value
                await db.execute(update(CONSUMO).where(CONSUMO.c.envio==r.id).values(estado=estado))
        return r.id

    async def estado(self):
        async with self.sessions() as db:
            return dict(envios=(await db.scalars(select(EnvioWhatsApp).order_by(EnvioWhatsApp.criado_em,EnvioWhatsApp.id))).all(),
                slots=(await db.execute(select(SLOT))).mappings().all(),
                ocorrencias=(await db.execute(select(OCC))).mappings().all(),
                consumos=(await db.execute(select(CONSUMO))).mappings().all())
