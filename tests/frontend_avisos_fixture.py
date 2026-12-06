"""Montagem descartável para o Frontend: rotas reais, dados sintéticos, zero Evolution.

Uso: python -X utf8 -B tests/frontend_avisos_fixture.py [--porta 0] [--verificar]
Não aceita DATABASE_URL, credenciais, banco, Compose ou endereço de integração.
"""
import argparse
from contextlib import asynccontextmanager,ExitStack
from datetime import datetime,date,timedelta,timezone
from decimal import Decimal
import asyncio
import html
import hmac
import inspect
import json
import os
from pathlib import Path
import re
import secrets
import socket
import sys
import tempfile
from unittest.mock import patch
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
PERFIS=('admin','super_admin','recepcao','cliente_1','cliente_2','anonimo')
CSP=("default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
     "img-src 'self' data:; font-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'")

@asynccontextmanager
async def ambiente_avisos_frontend(*,base_url='http://testserver',politica_versao=1,agora_inicial=None):
    if politica_versao not in (1,2):raise ValueError('Política de avisos inválida (use 1 ou 2).')
    if agora_inicial is not None and (not isinstance(agora_inicial,datetime) or agora_inicial.tzinfo is None or agora_inicial.utcoffset() is None):
        raise ValueError('agora_inicial precisa ser datetime com fuso explícito.')
    if Path.cwd().resolve()!=ROOT:raise RuntimeError('Execute a fixture a partir da raiz do checkout.')
    origem=urlsplit(base_url)
    if origem.scheme!='http' or origem.hostname not in ('127.0.0.1','localhost','testserver') or origem.path or origem.query or origem.fragment or origem.username:
        raise ValueError('A fixture aceita somente origem HTTP de loopback/testserver.')
    if origem.port in (8003,8081,5432):raise ValueError('Porta reservada a serviços em uso.')
    allowed_port=origem.port or 80
    original_connect=socket.socket.connect;original_dns=socket.getaddrinfo
    def conectar(sock,address):
        caller=inspect.currentframe().f_back.f_code
        if caller.co_filename==socket.__file__ and caller.co_name=='_fallback_socketpair':return original_connect(sock,address)
        if address in (('127.0.0.1',allowed_port),('::1',allowed_port,0,0)):return original_connect(sock,address)
        raise AssertionError('Saída de rede bloqueada pela fixture descartável.')
    def dns(host,port,*args,**kwargs):
        if host not in ('127.0.0.1','::1','localhost'):raise AssertionError('DNS externo bloqueado.')
        return original_dns(host,port,*args,**kwargs)
    with ExitStack() as isolation:
        isolation.enter_context(patch.dict(os.environ,{'DATABASE_URL':'sqlite+aiosqlite:///:memory:',
            'SECRET_KEY':secrets.token_urlsafe(48),'EVOLUTION_API_URL':'http://whatsapp.invalid',
            'EVOLUTION_API_KEY':'ficticia-sem-uso-real','EVOLUTION_INSTANCE_NAME':'fixture-inativa',
            'INSTANCE_NAME':'fixture-inativa'}))
        isolation.enter_context(patch.object(socket.socket,'connect',conectar))
        isolation.enter_context(patch.object(socket,'getaddrinfo',dns))
        from fastapi import FastAPI,Request,HTTPException
        from fastapi.responses import HTMLResponse,JSONResponse,RedirectResponse
        from fastapi.staticfiles import StaticFiles
        from starlette.middleware.sessions import SessionMiddleware
        from sqlalchemy import event,select
        from sqlalchemy.ext.asyncio import create_async_engine,async_sessionmaker
        from cryptography.fernet import Fernet
        from app.database import Base,get_db
        from app.models import Cliente,Barbeiro,Servico
        import app.models.notificacao  # Necessário ao relacionamento, não inicia serviços.
        import app.models.auditoria
        from app.routers.admin_promocoes import router as painel
        from app.routers.ofertas_whatsapp import montar_ofertas
        from app.models.ofertas_whatsapp import CampanhaOferta,PlanoAvisoOferta
        from app.services.ofertas_whatsapp_campanhas import CentralAvisos
        from app.services.ofertas_whatsapp_worker import ExpedidorOfertas
        from app.services.resultado_whatsapp import ResultadoEnvioWhatsApp as R,EstadoEnvioWhatsApp as E
        from migrar_promocoes import criar_estrutura_promocoes
        from migrar_avisos_promocionais import criar_estrutura_avisos

        class CaixaSimulada:
            def __init__(self):self.mensagens=[];self.modo='aceito_api'
            async def codigo(self,telefone,mensagem):
                self.mensagens.append(dict(tipo='codigo',telefone=telefone,mensagem=mensagem,
                    codigo=re.search(r'\b([0-9]{6})\b',mensagem).group(1),sintetico=True))
                return R(E.ACEITO,status_http=201)
            async def oferta(self,telefone,mensagem):
                self.mensagens.append(dict(tipo='oferta',telefone=telefone,mensagem=mensagem,resultado_simulado=self.modo,sintetico=True))
                return {'aceito_api':R(E.ACEITO,status_http=201),'rejeitado':R(E.REJEITADO,'resposta_http',400),
                    'incerto':R(E.INCERTO,'transporte_incerto'),
                    'nao_enviado':R(E.NAO_ENVIADO,'connect_timeout',retentativa_segura=True)}[self.modo]

        class Ambiente:
            def dto(self):
                return dict(sintetico=True,politica_versao=self.politica_versao,agora=self.agora.isoformat(),
                    modo=self.caixa.modo,ponte_habilitada=self.app.state.promocoes_avisos is not None,
                    expedicao_real_habilitada=self.adapter.expedicao_real_habilitada,
                    mensagens=self.caixa.mensagens,ultimo_ciclo=self.ultimo_ciclo)

        temp=tempfile.TemporaryDirectory(prefix='frontend-avisos-')
        owned=Path(temp.name).resolve();db_path=owned/'fixture.db'
        if owned.parent!=Path(tempfile.gettempdir()).resolve() or not owned.name.startswith('frontend-avisos-'):
            raise RuntimeError('Diretório temporário fora do destino previsto.')
        engine=create_async_engine('sqlite+aiosqlite:///'+db_path.as_posix(),connect_args={'timeout':10})
        def ativar_fk(conn,record):
            cursor=conn.cursor();cursor.execute('PRAGMA foreign_keys=ON');cursor.close()
        event.listen(engine.sync_engine,'connect',ativar_fk)
        ambiente=Ambiente();ambiente.engine=engine;ambiente.db_path=db_path;ambiente.politica_versao=politica_versao
        ambiente.sessions=async_sessionmaker(engine,expire_on_commit=False)
        ambiente.agora=(agora_inicial.astimezone(timezone.utc) if agora_inicial is not None
            else datetime(2030,1,2,12,tzinfo=timezone.utc))
        ambiente.caixa=CaixaSimulada();ambiente.ultimo_ciclo=None
        try:
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
                await criar_estrutura_promocoes(conn,autorizado=True)
                await criar_estrutura_avisos(conn,autorizado=True)
            async with ambiente.sessions.begin() as db:
                db.add_all([Cliente(id=i,nome=f'Cliente fictício {i}',telefone=f'551190000000{i}',data_nascimento=date(2000,1,i)) for i in (1,2)])
                db.add_all([Barbeiro(id=i,nome=f'Profissional fictício {i}',telefone='5500000000000') for i in (1,2)])
                db.add_all([Servico(id=1,nome='Corte fictício',preco=Decimal('80.00'),duracao_minutos=30),
                    Servico(id=2,nome='Barba fictícia',preco=Decimal('40.00'),duracao_minutos=20)])
            ambiente.adapter=CentralAvisos(chaves_indices={'fixture':secrets.token_bytes(32)},versao_indice='fixture',
                chave_cifra=Fernet.generate_key(),chave_otp=secrets.token_bytes(32),chave_assinatura=secrets.token_bytes(32),
                base_url=base_url,simulacao=True,enviar_codigo=ambiente.caixa.codigo,enviar_oferta=ambiente.caixa.oferta,
                relogio=lambda:ambiente.agora,politica_versao=politica_versao)
            async def aguardar(segundos):ambiente.agora+=timedelta(seconds=segundos)
            ambiente.worker=ExpedidorOfertas(ambiente.sessions,ambiente.adapter,aguardar=aguardar)
            app=FastAPI();ambiente.app=app
            app.add_middleware(SessionMiddleware,secret_key=secrets.token_urlsafe(48))
            @app.middleware('http')
            async def so_local(request,call_next):
                if request.client and request.client.host not in ('127.0.0.1','::1','testclient'):
                    return JSONResponse({'codigo':'fixture_somente_loopback'},403)
                if request.url.hostname not in ('127.0.0.1','localhost','testserver'):
                    return JSONResponse({'codigo':'host_fixture_invalido'},403)
                response=await call_next(request)
                response.headers.setdefault('Cache-Control','no-store')
                response.headers.setdefault('Content-Security-Policy',CSP)
                return response
            app.include_router(painel);montar_ofertas(app,ambiente.adapter)
            app.mount('/static',StaticFiles(directory=str(ROOT/'app/static')),name='static')
            async def banco():
                async with ambiente.sessions() as db:
                    try:yield db;await db.commit()
                    except BaseException:await db.rollback();raise
            app.dependency_overrides[get_db]=banco

            def csrf_fixture(request):
                value=request.session.get('fixture_csrf')
                if not isinstance(value,str):value=secrets.token_urlsafe(32);request.session['fixture_csrf']=value
                return value
            def conferir_csrf(request,form):
                expected=request.session.get('fixture_csrf');value=form.get('fixture_csrf')
                if not isinstance(expected,str) or not isinstance(value,str) or not value.isascii() or not hmac.compare_digest(expected,value):
                    raise HTTPException(403,'Controle de fixture inválido.')

            @app.get('/__fixture')
            async def controles(request:Request):
                csrf=csrf_fixture(request)
                data=dict(ambiente.dto(),fixture_csrf=csrf,perfil=request.session.get('user_role') or
                    ('cliente_'+str(request.session['cliente_id']) if request.session.get('cliente_id') else 'anonimo'))
                async with ambiente.sessions() as db:
                    campanhas=(await db.scalars(select(CampanhaOferta).order_by(CampanhaOferta.criada_em,CampanhaOferta.id))).all()
                    status_campanhas=[await ambiente.adapter.status(db,c.id) for c in campanhas]
                    planos_status=[]
                    if politica_versao==2:
                        planos=(await db.scalars(select(PlanoAvisoOferta).order_by(PlanoAvisoOferta.criado_em,PlanoAvisoOferta.id))).all()
                        planos_status=[await ambiente.adapter.status(db,p.id) for p in planos]
                    data['planos']=planos_status
                    data['campanhas']=status_campanhas+planos_status if politica_versao==2 else status_campanhas
                if 'application/json' in request.headers.get('accept',''):return JSONResponse(data)
                esc=lambda s:html.escape(str(s),quote=True)
                hidden='<input type="hidden" name="fixture_csrf" value="'+esc(csrf)+'">'
                options=''.join('<option>'+p+'</option>' for p in PERFIS)
                acao_options=''.join('<option>'+p+'</option>' for p in ('catalogo','publico','avancar','definir_agora','programar','materializar','ciclo','manter','modo','ponte'))
                caixa=esc(json.dumps(data,ensure_ascii=False,indent=2))
                return HTMLResponse('<!doctype html><html lang="pt-BR"><meta charset="utf-8"><title>Fixture de avisos</title>'
                    '<h1>Fixture descartável de avisos — dados fictícios</h1><p>Sem Evolution ou expedição real. Atualize esta página para ver o código/mensagem simulados.</p>'
                    '<form method="post" action="/__fixture/perfil">'+hidden+'<label>Perfil<select name="perfil">'+options+'</select></label><button>Selecionar perfil</button></form>'
                    '<p><a href="/admin/promocoes">Painel real</a> · <a href="/cliente/preferencias/ofertas">Preferências reais</a> · <a href="/__fixture">Atualizar caixa</a></p>'
                    '<form method="post" action="/__fixture/controle">'+hidden+'<label>Ação<select name="acao">'+acao_options+'</select></label>'
                    '<label>Valor<input name="valor" value="1"></label><button>Executar na fixture</button></form>'
                    '<p>catalogo: novo preço do corte; publico: cliente1/2 a revogar; avancar: segundos (até 604800); definir_agora: ISO 8601 com fuso; programar: cron V2 simulado; ciclo: limite1–25; modo:aceito_api/rejeitado/incerto/nao_enviado; ponte:0/1.</p>'
                    '<pre id="fixture-caixa">'+caixa+'</pre></html>')

            @app.post('/__fixture/perfil')
            async def perfil(request:Request):
                form=await request.form();conferir_csrf(request,form);p=form.get('perfil')
                if p not in PERFIS:raise HTTPException(400,'Perfil fictício inválido.')
                old=request.session['fixture_csrf'];request.session.clear();request.session['fixture_csrf']=old
                if p.startswith('cliente_'):
                    identifier=int(p[-1]);request.session.update(cliente_id=identifier,cliente_autenticado=True,cliente_nome=f'Cliente fictício {identifier}')
                elif p!='anonimo':request.session.update(is_logged=True,user_role=p,user_name='Operador fictício')
                return RedirectResponse('/__fixture',303)

            @app.post('/__fixture/controle')
            async def controle(request:Request):
                form=await request.form();conferir_csrf(request,form);acao=form.get('acao');valor=form.get('valor','1')
                try:
                    if acao=='avancar':
                        seconds=int(valor)
                        if not 0<=seconds<=604800:raise ValueError()
                        ambiente.agora+=timedelta(seconds=seconds)
                    elif acao=='definir_agora':
                        iso=valor.strip()
                        if iso.endswith(('Z','z')):iso=iso[:-1]+'+00:00'
                        dt=datetime.fromisoformat(iso)
                        if dt.tzinfo is None or dt.utcoffset() is None:raise ValueError()
                        ambiente.agora=dt.astimezone(timezone.utc)
                    elif acao=='programar':
                        ambiente.ultimo_ciclo=dict(ocorrencias_programadas=await ambiente.worker.programar_ocorrencias_devidas())
                    elif acao=='catalogo':
                        preco=Decimal(valor)
                        if not preco.is_finite() or not Decimal('0.01')<=preco<=Decimal('1000') or preco!=preco.quantize(Decimal('.01')):raise ValueError()
                        async with ambiente.sessions.begin() as db:(await db.get(Servico,1)).preco=preco
                    elif acao=='publico':
                        identifier=int(valor)
                        if identifier not in (1,2):raise ValueError()
                        async with ambiente.sessions.begin() as db:await ambiente.adapter.revogar_cliente(db,identifier)
                    elif acao=='modo':
                        if valor not in ('aceito_api','rejeitado','incerto','nao_enviado'):raise ValueError()
                        ambiente.caixa.modo=valor
                    elif acao=='ciclo':ambiente.ultimo_ciclo=await ambiente.worker.executar_ciclo_simulado(limite=int(valor))
                    elif acao=='materializar':ambiente.ultimo_ciclo=dict(materializados=await ambiente.worker.materializar())
                    elif acao=='manter':await ambiente.worker.manter()
                    elif acao=='ponte':
                        if valor not in ('0','1'):raise ValueError()
                        enabled=valor=='1';app.state.promocoes_avisos=ambiente.adapter if enabled else None;ambiente.adapter.simulacao=enabled
                    else:raise ValueError()
                except (ValueError,ArithmeticError):raise HTTPException(400,'Ação/valor de fixture inválidos.') from None
                return RedirectResponse('/__fixture',303)

            @app.get('/notificacoes/api/notificacoes/nao-lidas')
            async def contador_simulado():return {'count':0}
            @app.get('/notificacoes/api/notificacoes')
            async def notificacoes_simuladas():return {'notificacoes':[]}
            @app.get('/')
            @app.get('/login')
            async def inicio_fixture():return RedirectResponse('/__fixture',303)
            @app.get('/cliente')
            async def area_cliente_fixture():return RedirectResponse('/cliente/preferencias/ofertas',303)
            yield ambiente
        finally:
            await engine.dispose()
            if owned.resolve()!=Path(temp.name).resolve() or owned.parent!=Path(tempfile.gettempdir()).resolve():
                raise RuntimeError('Limpeza recusada: diretório temporário mudou.')
            temp.cleanup()

async def servir(porta,*,verificar=False,politica_versao=1,agora_inicial=None):
    import uvicorn
    import httpx
    sock=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
    try:
        sock.bind(('127.0.0.1',porta));sock.listen(64)
        selecionada=sock.getsockname()[1]
        if selecionada in (8003,8081,5432):raise RuntimeError('Porta reservada recusada.')
        origem=f'http://127.0.0.1:{selecionada}'
        async with ambiente_avisos_frontend(base_url=origem,politica_versao=politica_versao,agora_inicial=agora_inicial) as ambiente:
            config=uvicorn.Config(ambiente.app,host='127.0.0.1',port=selecionada,lifespan='off',access_log=False,log_level='warning')
            server=uvicorn.Server(config)
            print('Fixture descartável: '+origem+'/__fixture',flush=True)
            print(f'Política V{politica_versao}; SQLite novo temporário; WhatsApp somente em memória; Ctrl+C para encerrar e limpar.',flush=True)
            if not verificar:await server.serve(sockets=[sock]);return
            task=asyncio.create_task(server.serve(sockets=[sock]))
            try:
                for _ in range(100):
                    if server.started:break
                    if task.done():await task
                    await asyncio.sleep(.05)
                else:raise RuntimeError('Servidor da fixture não iniciou.')
                async with httpx.AsyncClient(base_url=origem,trust_env=False,follow_redirects=False) as client:
                    r=await client.get('/__fixture',headers={'Accept':'application/json'});r.raise_for_status()
                    assert r.json()['politica_versao']==politica_versao
                    csrf=r.json()['fixture_csrf']
                    r=await client.post('/__fixture/perfil',data={'fixture_csrf':csrf,'perfil':'admin'})
                    assert r.status_code==303
                    assert (await client.get('/admin/promocoes')).status_code==200
                    r=await client.post('/__fixture/perfil',data={'fixture_csrf':csrf,'perfil':'cliente_1'})
                    assert r.status_code==303
                    r=await client.get('/cliente/preferencias/ofertas',headers={'Accept':'application/json'})
                    assert r.status_code==200 and r.json()['estado']=='nao_autorizado'
                    assert (await client.get('/ofertas/descadastro/token-ficticio')).status_code==200
                print(f'Smoke HTTP loopback (V{politica_versao}): controles/painel/preferências/descadastro OK; nenhum envio.',flush=True)
            finally:
                server.should_exit=True;await asyncio.wait_for(task,10)
        print('Fixture encerrada; banco e diretório temporários removidos.',flush=True)
    finally:sock.close()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--porta',type=int,default=0);parser.add_argument('--verificar',action='store_true')
    parser.add_argument('--politica',type=int,choices=(1,2),default=1)
    parser.add_argument('--agora',type=str,default=None,help='ISO 8601 com fuso explícito para o relógio inicial.')
    args=parser.parse_args()
    if args.porta!=0 and (not 1024<=args.porta<=65535 or args.porta in (8003,8081,5432)):
        parser.error('Use 0 (porta livre) ou porta de loopback não reservada.')
    agora_inicial=None
    if args.agora:
        iso=args.agora.strip()
        if iso.endswith(('Z','z')):iso=iso[:-1]+'+00:00'
        agora_inicial=datetime.fromisoformat(iso)
        if agora_inicial.tzinfo is None or agora_inicial.utcoffset() is None:
            parser.error('--agora exige fuso explícito (ex.: 2030-01-07T08:00:00-03:00).')
    os.chdir(ROOT)
    try:asyncio.run(servir(args.porta,verificar=args.verificar,politica_versao=args.politica,agora_inicial=agora_inicial))
    except KeyboardInterrupt:pass

if __name__=='__main__':main()
