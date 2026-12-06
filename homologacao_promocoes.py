"""Homologação das três fases: somente Docker próprio e dados fictícios."""
import argparse
import asyncio
from contextlib import asynccontextmanager
from datetime import date, datetime, time, timedelta
from decimal import Decimal
import html
import importlib
import json
import logging
import os
from pathlib import Path
import secrets
import socket
import sys
import tempfile

PURPOSE = "promocoes-docker-homologacao-v1"
COOKIE = "sessao_homologacao_promocoes"
PROFILES = {"admin": "promo-admin-teste", "recepcao": "promo-recepcao-teste", "super_admin": "promo-super-teste"}
ROOT = Path(__file__).resolve().parent


def isolate(state_dir, port):
    if os.getenv("FLY_APP_NAME") or os.getenv("FLY_MACHINE_ID"):
        raise RuntimeError("Homologação recusada no Fly.io.")
    if os.getenv("HOMOLOGACAO_PROMOCOES") != "1" or not Path("/.dockerenv").is_file():
        raise RuntimeError("Use somente o controlador Docker exclusivo desta homologação.")
    if "app.database" in sys.modules or "app.main" in sys.modules:
        raise RuntimeError("O bootstrap exige um processo novo.")
    state_dir = Path(state_dir).resolve()
    if state_dir != Path("/dados") and not (state_dir.parent == Path("/tmp") and state_dir.name.startswith("promocoes-check-")):
        raise RuntimeError("Diretório não pertence à homologação.")
    if state_dir.is_symlink():
        raise RuntimeError("Diretório de homologação não pode ser link.")
    state_dir.mkdir(parents=True, exist_ok=True)
    os.chdir(ROOT)
    os.environ.clear()
    os.environ.update({
        "PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": "/tmp", "LANG": "C.UTF-8", "TZ": "America/Bahia",
        "PYTHONDONTWRITEBYTECODE": "1", "PYTHON_DOTENV_DISABLED": "1",
        "DATABASE_URL": "sqlite+aiosqlite:///" + (state_dir / "promocoes-homologacao.sqlite3").as_posix(),
        "SECRET_KEY": secrets.token_urlsafe(48), "ADMIN_PASSWORD": PROFILES["admin"],
        "RECEPCAO_PASSWORD": PROFILES["recepcao"], "SUPER_ADMIN_PASSWORD": PROFILES["super_admin"],
        "EVOLUTION_API_URL": "http://whatsapp.invalid", "EVOLUTION_API_KEY": "chave-ficticia-sem-envio",
        "EVOLUTION_INSTANCE_NAME": "homologacao-simulada", "INSTANCE_NAME": "homologacao-simulada",
        "BASE_URL": "http://127.0.0.1:" + str(port),
    })
    import dotenv
    dotenv.load_dotenv = lambda *args, **kwargs: False
    dotenv.find_dotenv = lambda *args, **kwargs: ""
    def denied(*args, **kwargs):
        raise RuntimeError("Conexões externas bloqueadas na homologação.")
    async def denied_async(*args, **kwargs):
        denied()
    original_connect = socket.socket.connect
    def connect(sock, address):
        if sock.family in (socket.AF_INET, socket.AF_INET6):
            denied()
        return original_connect(sock, address)
    socket.socket.connect = connect
    socket.socket.connect_ex = lambda *args, **kwargs: denied()
    socket.create_connection = denied
    import httpx
    httpx.HTTPTransport.handle_request = denied
    httpx.AsyncHTTPTransport.handle_async_request = denied_async
    def record(phone, message):
        with (state_dir / "whatsapp-simulado.jsonl").open("a", encoding="utf-8") as output:
            output.write(json.dumps({"simulado": True, "telefone": str(phone), "mensagem": message}, ensure_ascii=False) + "\n")
    async def send(phone, message):
        record(phone, message)
        return True
    async def detailed(phone, message):
        from app.services.resultado_whatsapp import EstadoEnvioWhatsApp, ResultadoEnvioWhatsApp
        record(phone, message)
        return ResultadoEnvioWhatsApp(EstadoEnvioWhatsApp.ACEITO, status_http=200)
    def link(phone, message):
        record(phone, message)
        return "/homologacao/promocoes?whatsapp=simulado"
    whatsapp = importlib.import_module("app.services.whatsapp_service")
    whatsapp.enviar_mensagem_automatica, whatsapp.enviar_mensagem_detalhada = send, detailed
    whatsapp.gerar_link_whatsapp = link
    importlib.import_module("app.services.whatsapp_auto").enviar_mensagem_whatsapp = send
    importlib.import_module("app.core.logging_config").setup_logging = lambda: logging.basicConfig(level=logging.INFO)
    return state_dir


def create_app(state_dir, *, port=8010):
    state_dir = isolate(state_dir, port)
    marker = state_dir / "ambiente.json"
    db_file = state_dir / "promocoes-homologacao.sqlite3"
    if marker.is_symlink() or db_file.is_symlink():
        raise RuntimeError("Arquivos de homologação não podem ser links.")
    if db_file.exists() != marker.exists():
        raise RuntimeError("Banco sem identificação completa; não será adotado, apagado ou migrado.")
    existing = json.loads(marker.read_text(encoding="utf-8")) if marker.exists() else None
    if existing and existing.get("ambiente") != PURPOSE:
        raise RuntimeError("Banco não identificado como homologação de Promoções.")
    from sqlalchemy import event, inspect
    from app import database
    @event.listens_for(database.engine.sync_engine, "connect")
    def foreign_keys(connection, record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()
    main = importlib.import_module("app.main")
    from starlette.middleware.sessions import SessionMiddleware
    for middleware in main.app.user_middleware:
        if middleware.cls is SessionMiddleware:
            middleware.kwargs["session_cookie"] = COOKIE
    from app.routers import admin_promocoes, promocoes_consulta, promocoes_caixa
    from app.services.promocao_cotacao_service import PromocoesAgendamento
    from app.services.promocao_caixa_service import CaixaPromocoes
    from app.services.registro_financeiro_service import RegistroFinanceiro
    key = secrets.token_urlsafe(48)
    main.app.state.promocoes = PromocoesAgendamento(key)
    main.app.state.promocoes_caixa = CaixaPromocoes(key)
    main.app.state.registro_financeiro = RegistroFinanceiro()
    main.app.include_router(admin_promocoes.router)
    main.app.include_router(promocoes_consulta.router)
    main.app.include_router(promocoes_caixa.router)
    @asynccontextmanager
    async def lifespan(app):
        try:
            if existing is None:
                from migrar_promocoes import criar_estrutura_promocoes
                from migrar_historico_financeiro import criar_estrutura_financeira
                async with database.engine.begin() as conn:
                    await conn.run_sync(database.Base.metadata.create_all)
                    await criar_estrutura_promocoes(conn, autorizado=True)
                    await criar_estrutura_financeira(conn, autorizado=True)
                metadata = await seed(app, database.AsyncSessionLocal)
                marker.write_text(json.dumps({"ambiente": PURPOSE, **metadata}), encoding="utf-8")
            else:
                from app.models.promocao import BasePromocoes
                from app.models.pagamento_registrado import BaseFinanceira
                def validate(connection):
                    inspector = inspect(connection)
                    for table in (*BasePromocoes.metadata.tables.values(), *BaseFinanceira.metadata.tables.values()):
                        if not inspector.has_table(table.name) or not set(table.columns.keys()).issubset(
                                {c["name"] for c in inspector.get_columns(table.name)}):
                            raise RuntimeError("Schema de homologação incompatível; upgrade automático recusado.")
                async with database.engine.connect() as conn:
                    await conn.run_sync(validate)
                metadata = existing
            app.state.homologacao = metadata
            print("HOMOLOGAÇÃO: três fases ativas; SQLite exclusivo; WhatsApp simulado; robôs desativados.", flush=True)
            yield
        finally:
            await database.engine.dispose()
    main.app.router.lifespan_context = lifespan
    @main.app.middleware("http")
    async def identify(request, call_next):
        response = await call_next(request)
        response.headers["X-Ambiente"] = PURPOSE
        return response
    from fastapi.responses import HTMLResponse
    @main.app.get("/homologacao/promocoes", response_class=HTMLResponse, include_in_schema=False)
    async def guide():
        data = main.app.state.homologacao["data_manual"]
        rows = "".join("<tr><td>" + role + "</td><td><code>" + password + "</code></td></tr>" for role, password in PROFILES.items())
        return """<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Homologação de Promoções</title><style>body{font:18px system-ui;max-width:850px;margin:2rem auto;padding:1rem;line-height:1.5}td{padding:.5rem;border:1px solid #ddd}a{display:inline-block;margin:.4rem}code{background:#eee}strong{color:#8a1e00}</style>
<h1>Homologação isolada — Promoções</h1><p><strong>Use apenas dados fictícios. WhatsApp simulado; nenhum envio real. Este ambiente é separado da porta8003.</strong></p>
<p><a href="/login">Entrar na equipe</a><a href="/cliente">Área do cliente</a><a href="/admin/promocoes">Promoções</a><a href="/marcar-horario">Marcar horário</a><a href="/produtos">Estoque</a></p>
<table><tr><th>Perfil fictício</th><th>Senha exclusiva de teste</th></tr>""" + rows + "</table>" + (
            '<p>Cliente fictício: telefone <code>00000000101</code>, ano <code>1995</code> (nome Maria Fictícia). '
            'Faça logout ao trocar perfil; a área do cliente usa sessão própria.</p>'
            '<h2>Roteiro pronto</h2><p>Dia dos testes: <strong>' + html.escape(data) + '</strong>. '
            'Corte80; oferta Corte40; Pomada25 com10% de desconto; estoque inicial10. '
            'Reserva1, Maria/Alfa09:00, já possui preço40 garantido. Reserva2, João/Beta10:00, não tem garantia para o teste de apenas produtos.</p>'
            '<ol><li>Cadastre uma promoção de Barba ou combo no painel, evitando competir com o Corte40.</li>'
            '<li>Crie outro agendamento com Corte e aceite os40.</li><li>Pause a oferta Corte40 no painel.</li>'
            '<li>Abra a reserva1 ou a recém-criada no caixa: serviço continua40. Com2 Pomadas, bruto130, desconto45, líquido85.</li>'
            '<li>Após aceitar e pagar, estoque10→8 na primeira venda e histórico líquido85.</li>'
            '<li>Confira o relatório pelo intervalo do dia de atendimento. O pagamento legado de ontem aparece separado como estimativa.</li></ol>'
            '<p><a href="/agendamentos?data=' + data + '">Agenda do teste</a>'
            '<a href="/confirmar-pagamento/1?retorno_data=' + data + '&retorno_barbeiro=1">Caixa da reserva1</a>'
            '<a href="/estatisticas?inicio=' + data + '&fim=' + data + '">Relatório do dia do teste</a></p>'
            '<p>Para novas reservas públicas, escolher dia/horário disponível. Cadastros, pagamentos, pausas e estoque permanecem no volume exclusivo ao parar/iniciar esta instância. Nada é restaurado automaticamente.</p></html>')
    return main.app


async def seed(app, sessions):
    from sqlalchemy import select
    from app.models import Cliente, Barbeiro, Servico, Produto, Configuracao, Agendamento
    from app.services.promocao_admin_service import salvar_promocao
    from app.services.promocao_service import RegraPromocao
    from app.services.promocao_cotacao_service import Aceite, Selecao
    from app.services.agendamento_service import criar_agendamento
    from app.schemas.agendamento import AgendamentoCreate
    import pytz
    today = datetime.now(pytz.timezone("America/Sao_Paulo")).date()
    day = today + timedelta(days=1)
    while day.weekday() >= 5:
        day += timedelta(days=1)
    async with sessions() as db:
        customers = [Cliente(id=i, nome=name, telefone="550000000010" + str(i), data_nascimento=date(year, 5, 16))
                     for i, name, year in ((1,"Maria Fictícia",1995),(2,"João Fictício",1990),(3,"Ana Fictícia",2000))]
        barbers = [Barbeiro(id=1,nome="Alfa Fictício",telefone="5500000000201"),Barbeiro(id=2,nome="Beta Fictício",telefone="5500000000202")]
        services = [Servico(id=1,nome="Corte Homologação",preco=Decimal("80"),duracao_minutos=30),
                    Servico(id=2,nome="Barba Homologação",preco=Decimal("40"),duracao_minutos=20)]
        db.add_all([*customers,*barbers,*services,
            Produto(id=1,nome="Pomada Homologação",preco=Decimal("25"),estoque=10),
            Produto(id=2,nome="Shampoo Homologação",preco=Decimal("20"),estoque=8),
            Configuracao(id=1,nome_fantasia="HOMOLOGAÇÃO — DADOS FICTÍCIOS",telefone_barbearia="5500000000000",
                endereco="Endereço fictício de homologação",admin_nome="Administrador Homologação",admin_login="admin",
                admin_senha=PROFILES["admin"],horario_inicio_manha="08:00",horario_fim_manha="12:00",
                horario_inicio_tarde="14:00",horario_fim_tarde="19:00",intervalo_minutos=30)])
        await db.flush()
        await salvar_promocao(db,RegraPromocao(1,"Homologação — Corte por40","SERVICO","PRECO_FIXO",Decimal("40"),servico_ids=(1,)))
        await salvar_promocao(db,RegraPromocao(2,"Homologação — Pomada10%","PRODUTO","PERCENTUAL",Decimal("10"),
            escopo_produtos="SELECIONADOS",produto_ids=(1,)))
        await db.commit()
    modulo = app.state.promocoes
    async with sessions() as db:
        actor, nonce = "equipe:admin:Administrador Homologação", "h" * 43
        quote = await modulo.cotar(db,Selecao(1,1,day,time(9),(1,)),actor,nonce)
        accepted = Aceite(modulo,actor,nonce,quote.publico["cotacao_token"],True)
        await criar_agendamento(db,AgendamentoCreate(cliente_id=1,barbeiro_id=1,data=day,hora=time(9),servico_ids=[1]),
                               ignorar_regras_horario=True,cotacao=accepted)
    async with sessions() as db:
        service = await db.get(Servico,1)
        db.add_all([Agendamento(id=2,cliente_id=2,barbeiro_id=2,data=day,hora=time(10),duracao_minutos=30,
                               pago=False,is_confirmed=False,servicos=[service]),
                    Agendamento(id=3,cliente_id=3,barbeiro_id=2,data=today-timedelta(days=1),hora=time(11),duracao_minutos=30,
                               pago=True,is_confirmed=True,servicos=[service])])
        await db.commit()
    return {"data_manual": day.isoformat(), "data_legado": (today-timedelta(days=1)).isoformat(), "schema": "fases1-2-3-v1"}


async def verify():
    import httpx
    from html.parser import HTMLParser
    with tempfile.TemporaryDirectory(prefix="promocoes-check-",dir="/tmp") as temporary:
        app = create_app(temporary,port=8010)
        from sqlalchemy import select, func
        from app.database import AsyncSessionLocal
        from app.models import Agendamento, Produto
        from app.models.promocao import Promocao, SnapshotPromocoes
        from app.models.pagamento_registrado import PagamentoRegistrado
        async with app.router.lifespan_context(app):
            day = app.state.homologacao["data_manual"]
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://homologacao",follow_redirects=False) as client:
                for path in ("/health","/login","/cliente","/homologacao/promocoes"):
                    r=await client.get(path);assert r.status_code==200,(path,r.status_code)
                for role,password in PROFILES.items():
                    client.cookies.clear();r=await client.post("/login",data={"senha":password});assert r.status_code==303,(role,r.status_code)
                    assert COOKIE in client.cookies
                    assert (await client.get("/agendamentos",params={"data":day})).status_code==200
                    assert (await client.get("/admin/promocoes")).status_code==(403 if role=="recepcao" else 200)
                client.cookies.clear();r=await client.post("/cliente/acessar",data={"telefone":"00000000101","data_nascimento":"1995"})
                assert r.status_code==303,r.status_code
                assert (await client.get("/cliente/agendar")).status_code==200
                r=await client.get("/cliente/promocoes-aplicaveis",params={"data":day,"hora":"11:00","barbeiro":1,"servico":1})
                assert r.status_code==200 and r.json()["liquido"]=="40.00",r.text
                client.cookies.clear();await client.post("/login",data={"senha":PROFILES["admin"]})
                class Inputs(HTMLParser):
                    token=None
                    def handle_starttag(self,tag,attrs):
                        attrs=dict(attrs)
                        if tag=="input" and attrs.get("name")=="csrf_token":self.token=attrs["value"]
                page=await client.get("/admin/promocoes");parser=Inputs();parser.feed(page.text);assert parser.token
                r=await client.post("/admin/promocoes/salvar",data={"csrf_token":parser.token,"titulo":"Verificação — Barba30",
                    "tipo_alvo":"SERVICO","tipo_desconto":"PRECO_FIXO","valor_beneficio":"30","servico_ids":"2","ativa":"1","escopo_barbeiros":"TODOS"})
                assert r.status_code==303,r.text
                r=await client.get("/api/agendamentos/promocoes/cotacao",params={"cliente":2,"barbeiro":2,"data":day,"hora":"14:00","servico":1})
                assert r.status_code==200,r.text
                q=r.json();assert q["liquido"]=="40.00",q
                r=await client.post("/marcar-horario",data={"cliente":"2","barbeiro":"2","data":day,"hora":"14:00","servico":"1",
                    "promocoes_cotacao":q["cotacao_token"],"promocoes_aceite":"1"},headers={"X-Promocoes-Resposta":"destino-v1"})
                assert r.status_code==200 and r.json()["codigo"]=="navegar",r.text
                async with AsyncSessionLocal() as db:
                    agd=await db.scalar(select(Agendamento).where(Agendamento.hora==time(14)))
                    assert agd is not None
                    identifier=agd.id
                    root=await db.scalar(select(SnapshotPromocoes).where(SnapshotPromocoes.agendamento_id==identifier,SnapshotPromocoes.vigente==True))
                    assert root.valor_liquido==Decimal("40")
                    promo=await db.get(Promocao,1)
                r=await client.post("/admin/promocoes/1/alternar",data={"csrf_token":parser.token,"chave":promo.chave,"versao":str(promo.versao),"ativa":"0"})
                assert r.status_code==303,r.text
                r=await client.get(f"/api/agendamentos/{identifier}/promocoes-caixa",params={"servicos_explicitos":"1","servico_ids":1,"produtos_qtd":'{"1":2}'})
                assert r.status_code==200,r.text
                q=r.json();assert (q["total_servicos"],q["liquido"])==("40.00","85.00"),q
                data={"servico":"1","produto_id":"1","quantidade":"2","retorno_data":day,"retorno_barbeiro":"2"}
                r=await client.post(f"/confirmar-pagamento/{identifier}",data=data)
                assert r.status_code==409,r.text
                data.update(caixa_cotacao=r.json()["cotacao"]["caixa_cotacao"],caixa_aceite="1")
                r=await client.post(f"/confirmar-pagamento/{identifier}",data=data,headers={"X-Promocoes-Resposta":"destino-v1"})
                assert r.status_code==200 and r.json()["codigo"]=="navegar",r.text
                async with AsyncSessionLocal() as db:
                    paid=await db.scalar(select(PagamentoRegistrado).where(PagamentoRegistrado.agendamento_id==identifier))
                    assert (paid.valor_bruto,paid.desconto_total,paid.total_geral)==(Decimal("130"),Decimal("45"),Decimal("85"))
                    assert (await db.get(Produto,1)).estoque==8
                r=await client.get("/estatisticas",params={"inicio":day,"fim":day})
                assert r.status_code==200 and "85,00" in r.text and "Efetivamente pago" in r.text,r.status_code
                r=await client.get("/excluir-servico/1");assert r.status_code==303 and "erro=" in r.headers.get("location",""),r.text
                async with AsyncSessionLocal() as db:
                    assert await db.scalar(select(func.count()).select_from(PagamentoRegistrado))==1
                try:socket.create_connection(("externo.invalid",443))
                except RuntimeError:pass
                else:raise AssertionError("Conexão externa não bloqueada")
            print("VERIFICAÇÃO OK: perfis, cliente, painel/CSRF, criação/aceite/snapshot, pausa, garantia40, caixa85, estoque10→8, relatório e guardas; TCP externo bloqueado. Banco da verificação descartado.",flush=True)


def main():
    parser=argparse.ArgumentParser(description="Somente homologação Docker isolada de Promoções")
    parser.add_argument("--verificar",action="store_true")
    args=parser.parse_args()
    if args.verificar:
        asyncio.run(verify())
    else:
        import uvicorn
        port=int(os.environ.get("HOMOLOGACAO_PORTA","8010"))
        app=create_app("/dados",port=port)
        uvicorn.run(app,host="0.0.0.0",port=8000,workers=1,log_level="info")

if __name__=="__main__":main()
