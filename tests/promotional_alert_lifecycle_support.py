"""Prova do contrato, exclusivamente fixtures descartáveis; não monta aplicação."""
import asyncio
from datetime import datetime, time, timedelta, timezone
import hashlib
import hmac
import secrets
from uuid import uuid4
import pytz
from sqlalchemy import (Table, Column, MetaData, String, Integer, DateTime,
                        select, insert, update, delete, text)
from promotional_alert_proposal_support import (PropostaAvisos, CONTATOS, OFERTAS,
    BLOQUEIOS, TOKENS, CAMPANHAS, TIPO, NOW, KEY, digest, telefone)
from app.models.envio_whatsapp import EnvioWhatsApp

META = MetaData()
GATE = Table('ciclo_gate_fixture', META, Column('id', Integer, primary_key=True))
PREFS = Table('ciclo_preferencias_fixture', META,
    Column('telefone', String, primary_key=True), Column('estado', String, nullable=False),
    Column('geracao', Integer, nullable=False), Column('titular', String, nullable=False),
    Column('verificado_em', DateTime(timezone=True)))
DESAFIOS = Table('ciclo_desafios_fixture', META,
    Column('id', String, primary_key=True), Column('telefone', String, nullable=False),
    Column('titular', String, nullable=False), Column('sessao', String, nullable=False),
    Column('geracao', Integer, nullable=False), Column('codigo_hash', String, nullable=False),
    Column('criado_em', DateTime(timezone=True), nullable=False),
    Column('expira_em', DateTime(timezone=True), nullable=False),
    Column('tentativas', Integer, nullable=False), Column('estado', String, nullable=False))
FUSO = pytz.timezone('America/Sao_Paulo')


def utc(value):
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def janela(agora):
    local = utc(agora).astimezone(FUSO)
    return time(9) <= local.time().replace(tzinfo=None) < time(19)


def proxima_janela(agora):
    local = utc(agora).astimezone(FUSO)
    if janela(agora):
        return utc(agora)
    dia = local.date() + timedelta(days=1 if local.hour >= 19 else 0)
    return FUSO.localize(datetime.combine(dia, time(9))).astimezone(timezone.utc)


def validade(regra, ativada_em):
    fim = utc(ativada_em) + timedelta(hours=24)
    if regra.data_fim:
        limite = FUSO.localize(datetime.combine(regra.data_fim,time.max)).astimezone(timezone.utc)
        fim = min(fim,limite)
    return fim


def limites(total_publico, tamanho_lote=25):
    if type(total_publico) is not int or total_publico < 0:
        raise ValueError('Público inválido.')
    if type(tamanho_lote) is not int or not 1 <= tamanho_lote <= 25:
        raise ValueError('Lote deve ter1 a25 tentativas.')
    return total_publico <= 1000


class CicloAvisos(PropostaAvisos):
    def __init__(self,sessions):
        super().__init__(sessions)
        self.expedicao=False
        self.https_validado=False  # Só fixtures podem simular a aprovação; zero rede.
        self.entrou={name:asyncio.Event() for name in ('enviar','pausar','revogar','consentir')}
        self.pids={}
        self.apos_lock=None

    async def preparar(self,engine):
        await super().preparar(engine)
        async with engine.begin() as conn:
            await conn.run_sync(META.create_all)
            await conn.execute(insert(GATE).values(id=1))

    async def lock(self,db,acao):
        if db.get_bind().dialect.name=='postgresql':
            self.pids[acao]=await db.scalar(text('SELECT pg_backend_pid()'))
        self.entrou[acao].set()
        if db.get_bind().dialect.name=='postgresql':
            await db.execute(text('SELECT pg_advisory_xact_lock(184556,7301)'))
        else:
            await db.execute(update(GATE).where(GATE.c.id==1).values(id=GATE.c.id))
        if self.apos_lock:
            await self.apos_lock(acao,db)

    async def contato(self,numero,*,aceita=True,verificado=True):
        # Seed fictício explícito: não é captura real de consentimento/posse.
        await super().contato(numero,aceita=aceita)
        n=telefone(numero)
        if not n:return
        async with self.sessions.begin() as db:
            if await db.scalar(select(PREFS.c.telefone).where(PREFS.c.telefone==n)) is None:
                await db.execute(insert(PREFS).values(telefone=n,estado='ativo' if aceita and verificado else 'nao_autorizado',
                    geracao=1,titular='titular-ficticio',verificado_em=NOW if verificado and aceita else None))

    async def publico(self,db):
        base=await super().publico(db)
        prefs=(await db.execute(select(PREFS).where(PREFS.c.estado=='ativo',PREFS.c.verificado_em.is_not(None)))).mappings()
        return {r['telefone']:digest([base[r['telefone']],r['geracao']]) for r in prefs if r['telefone'] in base}

    async def solicitar_codigo(self,numero,*,aceite,titular='titular-ficticio',sessao='sessao-cliente',agora=NOW):
        n=telefone(numero)
        if aceite is not True or not n:
            raise ValueError('Aceite explícito e telefone válido são obrigatórios.')
        async with self.sessions.begin() as db:
            await self.lock(db,'consentir')
            pref=(await db.execute(select(PREFS).where(PREFS.c.telefone==n))).mappings().one()
            if pref['titular']!=titular:raise PermissionError('Titular divergente.')
            anteriores=(await db.execute(select(DESAFIOS).where(DESAFIOS.c.telefone==n,
                DESAFIOS.c.criado_em>agora-timedelta(hours=1)).order_by(DESAFIOS.c.criado_em.desc()))).mappings().all()
            if len(anteriores)>=3 or (anteriores and utc(anteriores[0]['criado_em'])+timedelta(seconds=60)>agora):
                raise ValueError('Limite de solicitações.')
            await db.execute(update(DESAFIOS).where(DESAFIOS.c.telefone==n,DESAFIOS.c.estado=='pendente').values(estado='substituido'))
            if pref['estado']!='ativo':
                await db.execute(update(PREFS).where(PREFS.c.telefone==n).values(estado='pendente_verificacao'))
            nonce=str(uuid4());codigo=f'{secrets.randbelow(1000000):06d}'
            await db.execute(insert(DESAFIOS).values(id=nonce,telefone=n,titular=titular,sessao=digest(sessao),
                geracao=pref['geracao'],codigo_hash=digest([nonce,codigo]),criado_em=agora,
                expira_em=agora+timedelta(minutes=5),tentativas=0,estado='pendente'))
        # Exclusivo da prova. Código só é devolvido ao chamador de testes, nunca DTO HTTP.
        return nonce,codigo

    async def confirmar_codigo(self,nonce,codigo,*,titular='titular-ficticio',sessao='sessao-cliente',agora=NOW):
        async with self.sessions.begin() as db:
            await self.lock(db,'consentir')
            d=(await db.execute(select(DESAFIOS).where(DESAFIOS.c.id==nonce))).mappings().one_or_none()
            if not d or d['titular']!=titular or d['sessao']!=digest(sessao):return 'invalido'
            p=(await db.execute(select(PREFS).where(PREFS.c.telefone==d['telefone']))).mappings().one()
            if d['estado']=='confirmado':
                return 'confirmado' if p['estado']=='ativo' and p['geracao']==d['geracao']+1 else 'invalidado'
            if d['estado']!='pendente' or p['geracao']!=d['geracao']:return 'invalidado'
            if utc(d['expira_em'])<=agora:return 'expirado'
            if not isinstance(codigo,str) or not hmac.compare_digest(d['codigo_hash'],digest([nonce,codigo])):
                tentativas=d['tentativas']+1
                await db.execute(update(DESAFIOS).where(DESAFIOS.c.id==nonce).values(
                    tentativas=tentativas,estado='bloqueado' if tentativas>=5 else 'pendente'))
                return 'bloqueado' if tentativas>=5 else 'codigo_invalido'
            await db.execute(update(PREFS).where(PREFS.c.telefone==d['telefone']).values(
                estado='ativo',geracao=p['geracao']+1,verificado_em=agora))
            await db.execute(delete(BLOQUEIOS).where(BLOQUEIOS.c.telefone==d['telefone']))
            await db.execute(update(CONTATOS).where(CONTATOS.c.telefone==d['telefone']).values(
                aceite=True,versao=CONTATOS.c.versao+1))
            await db.execute(update(DESAFIOS).where(DESAFIOS.c.id==nonce).values(estado='confirmado'))
            return 'confirmado'

    async def cancelar_destino(self,db,numero,agora):
        pref=(await db.execute(select(PREFS).where(PREFS.c.telefone==numero))).mappings().one()
        if pref['estado']!='revogado':
            await db.execute(update(PREFS).where(PREFS.c.telefone==numero).values(
                estado='revogado',geracao=PREFS.c.geracao+1,verificado_em=None))
        if await db.scalar(select(BLOQUEIOS.c.telefone).where(BLOQUEIOS.c.telefone==numero)) is None:
            await db.execute(insert(BLOQUEIOS).values(telefone=numero))
        await db.execute(update(CONTATOS).where(CONTATOS.c.telefone==numero).values(aceite=False))
        await db.execute(update(EnvioWhatsApp).where(EnvioWhatsApp.destinatario==numero,
            EnvioWhatsApp.tipo==TIPO,EnvioWhatsApp.estado.in_(('pendente','reservado'))).values(
            estado='cancelado',ultimo_erro='descadastro',finalizado_em=agora,reserva_token=None,reservado_ate=None))

    async def revogar(self,numero,*,agora=NOW):
        async with self.sessions.begin() as db:
            await self.lock(db,'revogar')
            await self.cancelar_destino(db,telefone(numero),agora)

    async def descadastrar(self,token,*,confirmar=False):
        async with self.sessions.begin() as db:
            numero=await db.scalar(select(TOKENS.c.telefone).where(TOKENS.c.hash==hashlib.sha256(token.encode()).hexdigest()))
            if not numero or not confirmar:return bool(numero)
            await self.lock(db,'revogar')
            await self.cancelar_destino(db,numero,NOW)
            return True

    async def pausar(self):
        async with self.sessions.begin() as db:
            await self.lock(db,'pausar')
            await db.execute(update(OFERTAS).where(OFERTAS.c.chave==self.regra.chave).values(ativa=False))
            campanha=await db.scalar(select(CAMPANHAS.c.id).where(CAMPANHAS.c.oferta==self.regra.chave))
            await db.execute(update(EnvioWhatsApp).where(EnvioWhatsApp.origem_uuid==campanha,
                EnvioWhatsApp.tipo==TIPO,EnvioWhatsApp.estado.in_(('pendente','reservado'))).values(
                estado='cancelado',ultimo_erro='promocao_pausada',finalizado_em=NOW,reserva_token=None,reservado_ate=None))

    async def validar(self,db,reserva,*,agora=None):
        await self.lock(db,'enviar')
        return self.expedicao and self.https_validado and janela(agora or NOW) and await super().validar(db,reserva,agora=agora)

    async def processar(self,transporte,*,agora=NOW):
        if not self.https_validado or not self.expedicao or not janela(agora):return None
        return await super().processar(transporte,agora=agora)
