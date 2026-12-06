"""Rascunho sem CLI/engine/env; só atua na conexão explicitamente autorizada."""
from datetime import datetime, timezone
import hashlib
from uuid import uuid4
from sqlalchemy import inspect, select, func, text

async def criar_estrutura_avisos(conn,*,autorizado=False):
    if autorizado is not True:raise PermissionError('Autorize a conexão descartável explicitamente.')
    if conn.dialect.name not in ('sqlite','postgresql'):raise RuntimeError('Banco não suportado.')
    from app.models.ofertas_whatsapp import BaseOfertas, ControleOferta, CampanhaOferta
    if conn.dialect.name=='sqlite':
        if await conn.scalar(text('PRAGMA foreign_keys'))!=1:raise RuntimeError('FKs obrigatórias.')
        active=await conn.run_sync(lambda c:c.connection.driver_connection.in_transaction)
        if not active:await conn.exec_driver_sql('BEGIN IMMEDIATE')
    else:await conn.execute(text('SELECT pg_advisory_xact_lock(184556,7300)'))
    tables=list(BaseOfertas.metadata.sorted_tables)
    async with conn.begin_nested():
        def conferir(sync):
            i=inspect(sync)
            if not i.has_table('clientes') or any(i.has_table(t.name) for t in tables):
                raise RuntimeError('Origem ausente ou estrutura já existente/parcial.')
        await conn.run_sync(conferir)
        for table in tables:await conn.run_sync(lambda c,t=table:t.create(c))
        await conn.execute(ControleOferta.__table__.insert().values(id=1,pausado=False))
        # Legado desconhecido: consumir sem disparar, inclusive promoções pausadas.
        if await conn.run_sync(lambda c:inspect(c).has_table('promocoes')):
            from app.models.promocao import Promocao
            rows=(await conn.execute(select(Promocao.id,Promocao.chave))).all()
            now=datetime.now(timezone.utc)
            for identifier,chave in rows:
                await conn.execute(CampanhaOferta.__table__.insert().values(id=str(uuid4()),
                    promocao_id=identifier,promocao_chave=chave,operacao_digest=hashlib.sha256(('legado:'+chave).encode()).hexdigest(),
                    operador='instalacao_sem_envio',termos_digest='legado',regra_snapshot={},texto_modelo='',
                    elegiveis=0,programados=0,motivo='legado_sem_disparo',criada_em=now,expira_em=now,politica_versao=1))
        await validar_estrutura_avisos(conn)

async def validar_estrutura_avisos(conn):
    from app.models.ofertas_whatsapp import BaseOfertas, ControleOferta
    from migrar_promocoes import _conferir
    await conn.run_sync(lambda c:_conferir(c,list(BaseOfertas.metadata.sorted_tables)))
    if not await conn.scalar(select(ControleOferta.id).where(ControleOferta.id==1)):
        raise RuntimeError('Controle de expedição ausente.')

async def reverter_estrutura_avisos(conn,*,autorizado=False):
    if autorizado is not True:raise PermissionError('Autorização explícita obrigatória.')
    from app.models.ofertas_whatsapp import BaseOfertas, ControleOferta
    await validar_estrutura_avisos(conn)
    for t in BaseOfertas.metadata.sorted_tables:
        if t.name!=ControleOferta.__tablename__ and await conn.scalar(select(func.count()).select_from(t)):
            raise RuntimeError('Há evidência/consentimento/campanha; reversão recusada.')
    for t in reversed(BaseOfertas.metadata.sorted_tables):await conn.run_sync(lambda c,t=t:t.drop(c))
