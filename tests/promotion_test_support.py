"""Suporte exclusivamente de testes; não há inicializador de produção."""
from datetime import date, time, datetime, timezone
from decimal import Decimal
from fastapi import FastAPI
from starlette.middleware.sessions import SessionMiddleware
from sqlalchemy import text, select
import httpx

async def criar_estrutura_teste(engine):
    from migrar_promocoes import criar_estrutura_promocoes
    if engine.dialect.name == 'sqlite':
        async with engine.connect() as conn:
            await conn.execute(text('PRAGMA foreign_keys=ON'));await conn.commit()
    async with engine.begin() as conn:
        await criar_estrutura_promocoes(conn, autorizado=True)


def app_de_teste(sessions, key):
    from app.database import get_db
    from app.routers.admin_promocoes import router
    app=FastAPI()
    app.add_middleware(SessionMiddleware,secret_key=key)
    app.include_router(router)
    async def banco():
        async with sessions() as db:
            try:
                yield db
                await db.commit()
            except BaseException:
                await db.rollback();raise
    app.dependency_overrides[get_db]=banco
    return app


class PromotionFixtures:
    async def preparar_painel(self, key):
        from itsdangerous import TimestampSigner
        import base64,json
        self.prom_app=app_de_teste(self.sessions,key)
        self.prom_client=httpx.AsyncClient(transport=httpx.ASGITransport(app=self.prom_app),base_url='http://testserver',follow_redirects=False)
        self.addAsyncCleanup(self.prom_client.aclose)
        self.signer=TimestampSigner(key)
        self.role('admin')

    def role(self,role=None):
        import base64,json
        self.prom_client.cookies.clear()
        if role:
            session={'is_logged':True,'user_role':role,'user_name':'Equipe fictícia'}
            cookie=self.signer.sign(base64.b64encode(json.dumps(session).encode())).decode()
            self.prom_client.cookies.set('session',cookie,domain='testserver.local',path='/')

    async def token(self):
        from html.parser import HTMLParser
        class Inputs(HTMLParser):
            token=None
            def handle_starttag(self,tag,attrs):
                attrs=dict(attrs)
                if tag=='input' and attrs.get('name')=='csrf_token':self.token=attrs['value']
        r=await self.prom_client.get('/admin/promocoes')
        if r.status_code!=200:raise AssertionError(r.text)
        parsed=Inputs();parsed.feed(r.text)
        return parsed.token

    async def criar(self,**changes):
        values={'titulo':'Oferta fictícia','tipo_alvo':'SERVICO','tipo_desconto':'PRECO_FIXO',
                'valor_beneficio':'10.00','servico_ids':'1','ativa':'1','escopo_barbeiros':'TODOS',
                'csrf_token':await self.token()}
        values.update(changes)
        return await self.prom_client.post('/admin/promocoes/salvar',data=values)

    async def promocao(self):
        from app.models.promocao import Promocao
        async with self.sessions() as db:
            return await db.scalar(select(Promocao).order_by(Promocao.id))

    async def salvar_snapshot(self,*,dia=date(2030,1,2),hora=time(9),revisao=1):
        from app.services.promocao_service import calcular_promocoes,ItemPreco
        from app.services.promocao_admin_service import regra_do_modelo,vinculos_promocoes,snapshot_do_resultado
        obj=await self.promocao()
        async with self.sessions() as db:
            regra=regra_do_modelo(obj,(await vinculos_promocoes(db,[obj.id]))[obj.id])
            r=calcular_promocoes([ItemPreco('SERVICO',1,'Serviço fictício',Decimal('80'))],[regra],data=dia,hora=hora,barbeiro_id=1)
            snapshot=snapshot_do_resultado(r,agendamento_id=1,revisao=revisao,data=dia,hora=hora,
                barbeiro_id=1,barbeiro_nome='Profissional fictício',garantida_em=datetime(2029,1,1,tzinfo=timezone.utc))
            db.add(snapshot);await db.commit()
            return snapshot.id
