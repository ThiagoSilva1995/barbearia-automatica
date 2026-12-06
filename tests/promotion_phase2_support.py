"""Fixtures da Fase2: somente banco descartável e WhatsApp simulado."""
from datetime import date,time,datetime,timedelta
from decimal import Decimal
from unittest.mock import patch,AsyncMock
from sqlalchemy import select
from promotion_test_support import criar_estrutura_teste
import test_auth_access as base

class Phase2Fixtures:
    async def preparar_fase2(self,*,enabled=True,estrutura=True):
        from fastapi import FastAPI,Depends
        from starlette.middleware.sessions import SessionMiddleware
        import httpx
        from app.database import get_db
        from app.core.auth import require_staff_page,require_staff_api
        from app.routers import agenda,cliente_publico,api_agendamentos,fila_espera
        from app.routers.promocoes_consulta import router as consulta
        from app.services.promocao_cotacao_service import PromocoesAgendamento
        from app.models.configuracao import Configuracao
        if estrutura:await criar_estrutura_teste(self.engine)
        self.phase_app=FastAPI()
        self.phase_app.add_middleware(SessionMiddleware,secret_key=base.TEST_KEY)
        self.phase_app.include_router(agenda.router,dependencies=[Depends(require_staff_page)])
        self.phase_app.include_router(cliente_publico.router)
        self.phase_app.include_router(api_agendamentos.router,dependencies=[Depends(require_staff_api)])
        self.phase_app.include_router(fila_espera.router)
        self.phase_app.include_router(consulta)
        if enabled:self.phase_app.state.promocoes=PromocoesAgendamento('chave-ficticia-cotacao-isolada-mais-32-caracteres')
        async def banco():
            async with self.sessions() as db:
                try:
                    yield db
                    await db.commit()
                except BaseException:
                    await db.rollback();raise
        self.phase_app.dependency_overrides[get_db]=banco
        self.phase_client=httpx.AsyncClient(transport=httpx.ASGITransport(app=self.phase_app,raise_app_exceptions=False),
            base_url='http://testserver',follow_redirects=False)
        self.addAsyncCleanup(self.phase_client.aclose)
        self.set_role('admin')
        for target in ['app.routers.cliente_publico.enviar_notificacoes_agendamento',
            'app.routers.cliente_publico.enviar_notificacoes_alteracao',
            'app.routers.agenda.registrar_auditoria','app.services.whatsapp_service.enviar_mensagem_automatica',
            'app.routers.fila_espera.enviar_mensagem_automatica',
            'app.routers.agenda.NotificacaoService.criar_notificacao_agendamento']:
            replacement=patch(target,new=AsyncMock());replacement.start();self.addCleanup(replacement.stop)
        self.cascata=AsyncMock(return_value=True)
        replacement=patch('app.routers.fila_espera.FilaInteligenteService.processar_resposta',self.cascata)
        replacement.start();self.addCleanup(replacement.stop)
        async with self.sessions() as db:
            db.add(Configuracao(id=1,nome_fantasia='Testes',telefone_barbearia='5500000000000',
                admin_senha='ficticia',horario_inicio_manha='08:00',horario_fim_manha='12:00',
                horario_inicio_tarde='14:00',horario_fim_tarde='20:00',intervalo_minutos=10))
            await db.commit()
        if estrutura:
            from app.services.promocao_admin_service import salvar_promocao
            from app.services.promocao_service import RegraPromocao
            async with self.sessions() as db:
                self.promo=await salvar_promocao(db,RegraPromocao(1,'Oferta teste','SERVICO','PRECO_FIXO',Decimal('10'),servico_ids=(1,)))
                await db.commit()

    def set_role(self,role):
        self.public=role=='cliente'
        session={'cliente_id':1,'cliente_autenticado':True,'cliente_nome':'Fictício'} if self.public else (
            {'is_logged':True,'user_role':role,'user_name':'Equipe'} if role else {})
        self.phase_client.cookies.clear()
        self.phase_client.cookies.set('session',base.session_cookie(session),domain='testserver.local',path='/')

    async def quote(self,*,hora='10:00',agendamento_id=None,**changes):
        params={'data':'2030-01-02','barbeiro':1,'servico':[1]}
        if hora is not None:params['hora']=hora
        if not self.public:params['cliente']=1
        if agendamento_id is not None:params['agendamento_id']=agendamento_id
        params.update(changes)
        path='/cliente/promocoes-aplicaveis' if self.public else '/api/agendamentos/promocoes/cotacao'
        response=await self.phase_client.get(path,params=params)
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(response.headers.get('cache-control'),'no-store')
        return response.json()

    def accepted(self,q):
        return {'promocoes_cotacao':q['cotacao_token'],'promocoes_aceite':'1'}

    def accepted_headers(self,q):
        return {'X-Promocoes-Cotacao':q['cotacao_token'],'X-Promocoes-Aceite':'1'}

    async def create(self,q=None,*,via='api',hora='10:00',**changes):
        data={'cliente':1,'barbeiro':1,'data':'2030-01-02','hora':hora,'servico':['1']}
        data.update(changes)
        if via=='api':
            payload={'cliente_id':int(data['cliente']),'barbeiro_id':int(data['barbeiro']),
                     'data':data['data'],'hora':data['hora'],'servico_ids':[int(i) for i in data['servico']]}
            return await self.phase_client.post('/api/agendamentos/',json=payload,headers=self.accepted_headers(q) if q else {})
        if q:data.update(self.accepted(q))
        return await self.phase_client.post('/cliente/agendar/confirmar' if via=='cliente' else '/marcar-horario',data=data)

    async def snapshots(self,identifier=None):
        from app.models.promocao import SnapshotPromocoes
        async with self.sessions() as db:
            stmt=select(SnapshotPromocoes).order_by(SnapshotPromocoes.revisao)
            if identifier is not None:stmt=stmt.where(SnapshotPromocoes.agendamento_id==identifier)
            return list((await db.scalars(stmt)).all())

    async def booking(self,identifier=1):
        from app.models import Agendamento
        async with self.sessions() as db:return await db.get(Agendamento,identifier)

    async def preparar_fila(self,*,hora=10):
        from app.models import FilaEspera
        async with self.sessions() as db:
            row=FilaEspera(horario_vago=datetime(2030,1,2,hora),cliente_atual_id=1,proximo_cliente_id=1,
                          status='aguardando',expira_em=datetime.now()+timedelta(minutes=10))
            db.add(row);await db.commit();return row.id
