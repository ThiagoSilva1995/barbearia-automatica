"""Protótipo exclusivo dos testes: NÃO é serviço/model/migração da aplicação.

Fixture pequena materializa a audiência no commit; a proposta real prevê lotes.
Não importa main/whatsapp_service e só aceita transporte injetado.
O pacote app.models configura database indiretamente, sem usar seu engine.
"""
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
import hashlib
import hmac
import json
import re
import secrets
from uuid import uuid4

from itsdangerous import URLSafeSerializer, BadSignature
from sqlalchemy import (MetaData, Table, Column, String, Boolean, Integer, Text,
                        select, insert, update, func)
from app.models.envio_whatsapp import EnvioWhatsApp, BaseEnviosWhatsApp
from app.services.envio_whatsapp_service import registrar_envio, processar_proximo
from app.services.promocao_service import RegraPromocao

NOW = datetime(2030, 1, 2, 12, tzinfo=timezone.utc)
KEY = 'segredo-ficticio-exclusivo-do-prototipo-sem-uso-real'
TIPO = 'promocao_ativacao'
BASE_URL = 'https://barbearia.example'
META = MetaData()
OFERTAS = Table('ofertas_fixture', META,
    Column('chave', String, primary_key=True), Column('ativa', Boolean, nullable=False))
CONTATOS = Table('contatos_fixture', META,
    Column('uuid', String, primary_key=True), Column('telefone', String),
    Column('aceite', Boolean, nullable=False), Column('versao', Integer, nullable=False))
BLOQUEIOS = Table('supressoes_fixture', META, Column('telefone', String, primary_key=True))
TOKENS = Table('tokens_fixture', META, Column('hash', String, primary_key=True),
    Column('telefone', String, nullable=False))
CAMPANHAS = Table('campanhas_fixture', META,
    Column('id', String, primary_key=True), Column('oferta', String, unique=True, nullable=False),
    Column('termos', String, nullable=False), Column('motivo', String),
    Column('planejados', Integer, nullable=False))
DESTINOS = Table('destinos_fixture', META,
    Column('envio', String, primary_key=True), Column('campanha', String, nullable=False),
    Column('telefone', String, nullable=False), Column('consentimento', String, nullable=False))


def digest(value):
    return hmac.new(KEY.encode(), json.dumps(value, sort_keys=True,
        ensure_ascii=False, separators=(',', ':')).encode(), hashlib.sha256).hexdigest()


def telefone(valor):
    if not isinstance(valor, str) or not re.fullmatch(r'[0-9+ ()-]+', valor):
        return None
    n = re.sub(r'[^0-9]', '', valor)
    if len(n) in (10, 11):
        n = '55' + n
    return n if re.fullmatch(r'55[1-9]{2}(?:9[0-9]{8}|[2-5][0-9]{7})', n) else None


def limpo(value):
    return ' '.join(value.split())


def moeda(value):
    return 'R$ ' + format(value, '.2f').replace('.', ',')


def mensagem(regra, servicos, profissionais, link='[link individual de descadastro]'):
    if regra.tipo_alvo not in ('SERVICO', 'COMBO'):
        return ''
    nomes = ' + '.join(limpo(servicos[i]) for i in regra.servico_ids)
    combo = regra.tipo_alvo == 'COMBO'
    alvo = 'combo' if combo else 'serviço'
    if regra.tipo_desconto == 'PRECO_FIXO':
        beneficio = f'{alvo} por {moeda(regra.valor_beneficio)}'
    elif regra.tipo_desconto == 'PERCENTUAL':
        pct = format(regra.valor_beneficio, 'f').rstrip('0').rstrip('.') if '.' in format(regra.valor_beneficio, 'f') else str(regra.valor_beneficio)
        beneficio = f'{pct.replace(".", ",")}% de desconto no {alvo}'
    else:
        beneficio = f'{moeda(regra.valor_beneficio)} de desconto no {alvo}, limitado ao valor bruto'
    inicio, fim = regra.data_inicio, regra.data_fim
    datas = (f'de {inicio:%d/%m/%Y} até {fim:%d/%m/%Y} (inclusive)' if inicio and fim
        else f'a partir de {inicio:%d/%m/%Y} (inclusive)' if inicio
        else f'até {fim:%d/%m/%Y} (inclusive)' if fim else 'sem limite de datas da promoção')
    dias = ('segunda-feira', 'terça-feira', 'quarta-feira', 'quinta-feira', 'sexta-feira', 'sábado', 'domingo')
    dias = ', '.join(dias[i] for i in regra.dias_semana) if regra.dias_semana else 'todos os dias, conforme disponibilidade'
    hi, hf = regra.hora_inicio, regra.hora_fim
    horas = (f'{hi:%H:%M} até {hf:%H:%M}' if hi and hf else f'a partir de {hi:%H:%M}' if hi
        else f'até {hf:%H:%M}' if hf else 'sem restrição da promoção, conforme expediente e disponibilidade')
    profs = ('todos os profissionais, conforme disponibilidade' if regra.escopo_barbeiros == 'TODOS'
        else ', '.join(limpo(profissionais[i]) for i in regra.barbeiro_ids))
    return '\n'.join([
        f'Oferta: {limpo(regra.titulo)}',
        ('Combo: ' + nomes + ' (selecionar todos juntos)') if combo else 'Serviço: ' + nomes,
        'Benefício: ' + beneficio, 'Datas de atendimento: ' + datas, 'Dias: ' + dias,
        'Horários de atendimento: ' + horas + ' (America/Sao_Paulo)', 'Profissionais: ' + profs,
        f'Para aproveitar: acesse {BASE_URL}/cliente e selecione os serviços, data, horário e profissional elegíveis. Confira e confirme a cotação.',
        'Sujeito à disponibilidade. O preço é garantido somente na reserva confirmada.',
        f'Não quer receber ofertas? Acesse {link} e confirme.'])


class ConflitoPrevia(ValueError):
    pass


class PropostaAvisos:
    def __init__(self, sessions):
        self.sessions = sessions
        self.regra = RegraPromocao(id=1, chave=str(uuid4()), titulo='Oferta fictícia',
            tipo_alvo='SERVICO', tipo_desconto='PRECO_FIXO', valor_beneficio=Decimal('40.00'),
            servico_ids=(1,))
        self.servicos = {1: 'Corte fictício', 2: 'Barba fictícia'}
        self.profissionais = {1: 'Profissional A', 2: 'Profissional B'}
        self.expedicao = True
        self.signer = URLSafeSerializer(KEY, salt='proposta-alertas-v1')

    async def preparar(self, engine):
        async with engine.begin() as conn:
            await conn.run_sync(META.create_all)
            await conn.run_sync(BaseEnviosWhatsApp.metadata.create_all)
            await conn.execute(insert(OFERTAS).values(chave=self.regra.chave, ativa=False))

    async def contato(self, numero, *, aceita=True):
        async with self.sessions.begin() as db:
            await db.execute(insert(CONTATOS).values(uuid=str(uuid4()), telefone=telefone(numero),
                aceite=aceita, versao=1))

    async def publico(self, db):
        bloqueados = set((await db.scalars(select(BLOQUEIOS.c.telefone))).all())
        conjunto = {}
        for r in (await db.execute(select(CONTATOS))).mappings():
            n = r['telefone']
            if r['aceite'] and n and n not in bloqueados:
                conjunto.setdefault(n, []).append((r['uuid'], r['versao']))
        return {n: digest(sorted(v)) for n, v in sorted(conjunto.items())}

    def termos(self):
        return digest([self.regra.json_snapshot(), mensagem(self.regra, self.servicos, self.profissionais)])

    async def previa(self, *, ator='admin:sessao-ficticia', agora=NOW, db=None):
        if db is None:
            async with self.sessions() as session:
                return await self.previa(ator=ator, agora=agora, db=session)
        publico = await self.publico(db)
        primeira = await db.scalar(select(CAMPANHAS.c.id).where(CAMPANHAS.c.oferta == self.regra.chave)) is None
        ativa = await db.scalar(select(OFERTAS.c.ativa).where(OFERTAS.c.chave == self.regra.chave))
        motivo = ('ativacao_ja_registrada' if not primeira else 'tipo_nao_contemplado'
            if self.regra.tipo_alvo == 'PRODUTO' else 'oferta_vencida'
            if self.regra.data_fim and self.regra.data_fim < agora.date() else 'expedicao_desligada'
            if not self.expedicao else 'publico_vazio' if not publico else None)
        assinatura = digest([self.termos(), publico, self.expedicao, primeira, ativa])
        token = self.signer.dumps({'hash': assinatura, 'ator': ator, 'oferta': self.regra.chave,
            'expira': int((agora + timedelta(seconds=600)).timestamp())})
        return dict(titulo=self.regra.titulo, texto=mensagem(self.regra,self.servicos,self.profissionais),
            total_elegiveis=len(publico), vai_enviar=motivo is None, codigo_motivo=motivo,
            token=token, assinatura=assinatura)

    async def ativar(self, token, *, ator='admin:sessao-ficticia', aceite=True, agora=NOW):
        async with self.sessions.begin() as db:
            # Somente SQLite da prova. Serializa duas confirmações antes da leitura.
            await db.execute(update(OFERTAS).where(OFERTAS.c.chave == self.regra.chave).values(chave=OFERTAS.c.chave))
            try:
                recebido = self.signer.loads(token)
            except BadSignature:
                raise PermissionError('Prévia inválida.') from None
            if not aceite or recebido['ator'] != ator or recebido['oferta'] != self.regra.chave:
                raise PermissionError('Aceite/sessão inválidos.')
            if recebido['expira'] <= agora.timestamp():
                raise ConflitoPrevia('previa_expirada')
            existente = await db.scalar(select(CAMPANHAS.c.id).where(CAMPANHAS.c.oferta == self.regra.chave))
            if existente:
                await db.execute(update(OFERTAS).where(OFERTAS.c.chave == self.regra.chave).values(ativa=True))
                return existente
            previa = await self.previa(ator=ator, agora=agora, db=db)
            if recebido['hash'] != previa['assinatura']:
                raise ConflitoPrevia('previa_desatualizada')
            campanha = str(uuid4())
            publico = await self.publico(db) if previa['vai_enviar'] else {}
            await db.execute(update(OFERTAS).where(OFERTAS.c.chave == self.regra.chave).values(ativa=True))
            await db.execute(insert(CAMPANHAS).values(id=campanha, oferta=self.regra.chave,
                termos=self.termos(), motivo=previa['codigo_motivo'], planejados=len(publico)))
            for numero, testemunho in publico.items():
                token_saida = secrets.token_urlsafe(32)
                await db.execute(insert(TOKENS).values(hash=hashlib.sha256(token_saida.encode()).hexdigest(), telefone=numero))
                texto = mensagem(self.regra, self.servicos, self.profissionais,
                    BASE_URL + '/ofertas/descadastro/' + token_saida)
                envio = await registrar_envio(db, origem_uuid=campanha, tipo=TIPO,
                    referencia=digest(numero), destinatario=numero, mensagem=texto, agora=agora,
                    expira_em=agora+timedelta(hours=24))
                await db.execute(insert(DESTINOS).values(envio=envio.id, campanha=campanha,
                    telefone=numero, consentimento=testemunho))
            return campanha

    async def pausar(self):
        async with self.sessions.begin() as db:
            await db.execute(update(OFERTAS).where(OFERTAS.c.chave==self.regra.chave).values(ativa=False))
            campanha = await db.scalar(select(CAMPANHAS.c.id).where(CAMPANHAS.c.oferta==self.regra.chave))
            if campanha:
                await db.execute(update(EnvioWhatsApp).where(EnvioWhatsApp.origem_uuid==campanha,
                    EnvioWhatsApp.tipo==TIPO, EnvioWhatsApp.estado.in_(('pendente','reservado')))
                    .values(estado='cancelado', ultimo_erro='promocao_pausada', finalizado_em=NOW,
                        reserva_token=None, reservado_ate=None))

    async def validar(self, db, reserva, *, agora=None):
        row = (await db.execute(select(DESTINOS, CAMPANHAS.c.termos).join(CAMPANHAS,
            DESTINOS.c.campanha==CAMPANHAS.c.id).where(DESTINOS.c.envio==reserva.id))).mappings().one()
        ativa = await db.scalar(select(OFERTAS.c.ativa).where(OFERTAS.c.chave==self.regra.chave))
        return bool(ativa and row['termos']==self.termos()
            and (await self.publico(db)).get(row['telefone'])==row['consentimento'])

    async def processar(self, transporte, *, agora=NOW):
        if not self.expedicao:
            return None
        return await processar_proximo(self.sessions, transporte, agora=agora,
            validar=self.validar, tipos=(TIPO,))

    async def descadastrar(self, token, *, confirmar=False):
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        async with self.sessions.begin() as db:
            numero = await db.scalar(select(TOKENS.c.telefone).where(TOKENS.c.hash==token_hash))
            if not numero or not confirmar:
                return bool(numero)
            if await db.scalar(select(BLOQUEIOS.c.telefone).where(BLOQUEIOS.c.telefone==numero)) is None:
                await db.execute(insert(BLOQUEIOS).values(telefone=numero))
            await db.execute(update(CONTATOS).where(CONTATOS.c.telefone==numero)
                .values(aceite=False, versao=CONTATOS.c.versao+1))
            await db.execute(update(EnvioWhatsApp).where(EnvioWhatsApp.destinatario==numero,
                EnvioWhatsApp.tipo==TIPO, EnvioWhatsApp.estado.in_(('pendente','reservado')))
                .values(estado='cancelado', ultimo_erro='descadastro', finalizado_em=NOW,
                    reserva_token=None, reservado_ate=None))
            return True

    async def estado(self):
        async with self.sessions() as db:
            rows = (await db.scalars(select(EnvioWhatsApp).order_by(EnvioWhatsApp.destinatario))).all()
            return dict(ativa=await db.scalar(select(OFERTAS.c.ativa).where(OFERTAS.c.chave==self.regra.chave)),
                campanhas=await db.scalar(select(func.count()).select_from(CAMPANHAS)), envios=rows)

    async def status(self):
        rows=(await self.estado())['envios']
        nomes={'pendente':'pendentes','reservado':'reservados','enviando':'enviando',
            'aceito_api':'aceitos_api','rejeitado':'rejeitados','incerto':'incertos','cancelado':'cancelados'}
        q={k:0 for k in nomes.values()}
        for row in rows:
            if row.tipo==TIPO:
                q[nomes[row.estado]]+=1
        q['planejados']=sum(q.values())
        estado=('sem_aviso' if not q['planejados'] else 'em_fila'
            if q['pendentes']+q['reservados']+q['enviando'] else 'concluida'
            if q['aceitos_api']==q['planejados'] else 'concluida_com_ocorrencias')
        return {'estado':estado,'quantidades':q}
