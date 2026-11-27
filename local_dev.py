"""Inicialização local isolada. Não usar este módulo em produção."""

import argparse
import asyncio
from contextlib import asynccontextmanager
from datetime import date, timedelta
from decimal import Decimal
import importlib
import json
import logging
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
ADMIN_PASSWORD = "admin-local123"
RECEPTION_PASSWORD = "recepcao-local123"
SUPER_PASSWORD = "super-local123"


def create_local_app(state_dir, *, port=8000):
    if os.getenv("FLY_APP_NAME") or os.getenv("FLY_MACHINE_ID"):
        raise RuntimeError("Inicialização local recusada em ambiente Fly.io.")
    if "app.database" in sys.modules or "app.main" in sys.modules:
        raise RuntimeError("Execute local_dev.py em um processo novo.")
    if type(port) is not int or not 1024 <= port <= 65535:
        raise ValueError("Porta local inválida.")
    os.chdir(ROOT)
    state_dir = Path(state_dir)
    if state_dir.is_symlink() or getattr(state_dir, "is_junction", lambda: False)():
        raise RuntimeError("A pasta de dados locais não pode ser um link.")
    state_dir = state_dir.resolve()
    state_dir.mkdir(parents=True, exist_ok=True)
    db_path = state_dir / "desenvolvimento.db"
    marker = state_dir / "ambiente-local.json"
    if db_path.is_symlink():
        raise RuntimeError("O banco local não pode ser um link.")
    if db_path.exists() and not marker.is_file():
        raise RuntimeError("Banco preexistente sem identificação de teste; nada foi alterado.")
    if marker.exists() and json.loads(marker.read_text(encoding="utf-8")) != {"ambiente": "teste-local-v1"}:
        raise RuntimeError("Identificação de ambiente local inválida.")
    # Não lê .env nem aceita a URL de banco ou credenciais herdadas do terminal.
    os.environ.update({
        "DATABASE_URL": "sqlite+aiosqlite:///" + db_path.as_posix(),
        "SECRET_KEY": "sessao-ficticia-somente-local-nao-usar-em-producao",
        "ADMIN_PASSWORD": ADMIN_PASSWORD,
        "RECEPCAO_PASSWORD": RECEPTION_PASSWORD,
        "SUPER_ADMIN_PASSWORD": SUPER_PASSWORD,
        "EVOLUTION_API_URL": "http://whatsapp.invalid",
        "EVOLUTION_API_KEY": "credencial-ficticia-sem-integracao",
        "EVOLUTION_INSTANCE_NAME": "simulacao-local",
        "INSTANCE_NAME": "simulacao-local",
        "BASE_URL": f"http://127.0.0.1:{port}",
    })

    import httpx

    def block_http(*args, **kwargs):
        raise RuntimeError("Requisição HTTP externa bloqueada no ambiente local.")

    async def block_async_http(*args, **kwargs):
        raise RuntimeError("Requisição HTTP externa bloqueada no ambiente local.")

    # ASGITransport continua disponível para testes internos, sem conexão de rede.
    httpx.HTTPTransport.handle_request = block_http
    httpx.AsyncHTTPTransport.handle_async_request = block_async_http

    async def simulate_whatsapp(telefone, mensagem):
        entry = {"telefone": str(telefone), "mensagem": mensagem, "simulado": True}
        with (state_dir / "whatsapp-simulado.jsonl").open("a", encoding="utf-8") as output:
            output.write(json.dumps(entry, ensure_ascii=False) + "\n")
        logging.getLogger(__name__).info("WhatsApp simulado: nenhum envio externo.")
        return True

    def simulate_link(telefone, mensagem):
        return "/agendamentos?msg=WhatsApp+simulado:+nenhum+envio+externo"

    whatsapp = importlib.import_module("app.services.whatsapp_service")
    whatsapp.enviar_mensagem_automatica = simulate_whatsapp
    whatsapp.gerar_link_whatsapp = simulate_link
    # A implementação alternativa também fica sem envio externo.
    alternative = importlib.import_module("app.services.whatsapp_auto")
    alternative.enviar_mensagem_whatsapp = simulate_whatsapp

    # Apenas console neste processo local; não cria os logs usados em produção.
    log_config = importlib.import_module("app.core.logging_config")
    log_config.setup_logging = lambda: logging.basicConfig(level=logging.INFO)
    main_module = importlib.import_module("app.main")
    database = importlib.import_module("app.database")
    if database.DATABASE_URL != os.environ["DATABASE_URL"]:
        raise RuntimeError("Banco importado não corresponde ao ambiente isolado.")

    @asynccontextmanager
    async def local_lifespan(app):
        from sqlalchemy import select
        from app.models import Agendamento, Barbeiro, Cliente, Configuracao, Produto, Servico
        from datetime import time
        try:
            async with database.engine.begin() as connection:
                await connection.run_sync(database.Base.metadata.create_all)
            if not marker.exists():
                async with database.AsyncSessionLocal() as db:
                    if (await db.execute(select(Configuracao))).scalars().first():
                        raise RuntimeError("Banco sem identificação já contém configuração.")
                    cliente = Cliente(nome="Cliente Fictício", telefone="5500000000001",
                                      data_nascimento=date(2000, 1, 1))
                    barbeiro = Barbeiro(nome="Barbeiro Fictício", telefone="5500000000002")
                    corte = Servico(nome="Corte de Teste", preco=Decimal("30.00"), duracao_minutos=30)
                    barba = Servico(nome="Barba de Teste", preco=Decimal("20.00"), duracao_minutos=20)
                    config = Configuracao(
                        nome_fantasia="Barbearia - TESTE LOCAL",
                        telefone_barbearia="5500000000000", endereco="Endereço fictício",
                        admin_nome="Administrador Local", admin_login="admin",
                        admin_senha=ADMIN_PASSWORD, horario_inicio_manha="08:30",
                        horario_fim_manha="12:00", horario_inicio_tarde="14:00",
                        horario_fim_tarde="18:30")
                    next_day = date.today() + timedelta(days=1)
                    while next_day.weekday() >= 5:
                        next_day += timedelta(days=1)
                    db.add_all([config, cliente, barbeiro, corte, barba,
                                Produto(nome="Pomada de Teste", preco=Decimal("25.00"), estoque=10),
                                Produto(nome="Shampoo de Teste", preco=Decimal("18.00"), estoque=5),
                                Agendamento(cliente=cliente, barbeiro=barbeiro, data=next_day,
                                            hora=time(9), duracao_minutos=30, servicos=[corte],
                                            pago=False, is_confirmed=False)])
                    await db.commit()
                marker.write_text(json.dumps({"ambiente": "teste-local-v1"}), encoding="utf-8")
            print("TESTE LOCAL: SQLite separado; WhatsApp simulado; robôs desativados.", flush=True)
            # Não chama main.lifespan: não inicia lembretes nem expiração da fila.
            yield
        finally:
            await database.engine.dispose()

    main_module.app.router.lifespan_context = local_lifespan
    return main_module.app, simulate_whatsapp


async def check_local(state_dir):
    import httpx
    from sqlalchemy import func, select

    app, simulate = create_local_app(state_dir)
    from app.database import AsyncSessionLocal
    from app.models import Agendamento, Cliente

    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                     base_url="http://testserver", follow_redirects=False) as client:
            for path in ("/health", "/login", "/cliente"):
                response = await client.get(path)
                if response.status_code != 200:
                    raise RuntimeError("Falha ao abrir " + path)
            for password, role in ((ADMIN_PASSWORD, "admin"), (RECEPTION_PASSWORD, "recepcao"),
                                   (SUPER_PASSWORD, "super_admin")):
                client.cookies.clear()
                response = await client.post("/login", data={"senha": password})
                if response.status_code != 303 or response.headers.get("location") != "/agendamentos":
                    raise RuntimeError("Falha no login fictício: " + role)
                response = await client.get("/agendamentos")
                if response.status_code != 200:
                    raise RuntimeError("Falha na agenda: " + role)
            client.cookies.clear()
            response = await client.post("/cliente/acessar", data={"telefone": "5500000000001", "data_nascimento": "2000"})
            if response.status_code != 303:
                raise RuntimeError("Falha no acesso do cliente fictício.")
            response = await client.get("/cliente/agendar")
            if response.status_code != 200:
                raise RuntimeError("Falha ao abrir o agendamento público.")
        await simulate("5500000000001", "Mensagem fictícia de verificação")
        async with AsyncSessionLocal() as db:
            clients = (await db.execute(select(func.count(Cliente.id)))).scalar_one()
            appointments = (await db.execute(select(func.count(Agendamento.id)))).scalar_one()
        if clients != 1 or appointments != 1:
            raise RuntimeError("Dados fictícios inesperados.")
        print("CHECK OK: páginas, três perfis, cliente e simulação; sem servidor ou integração externa.")


def main():
    parser = argparse.ArgumentParser(description="Ambiente local com dados fictícios.")
    parser.add_argument("--check", action="store_true", help="Verifica em banco temporário e encerra.")
    parser.add_argument("--prepare", action="store_true", help="Prepara o banco local e encerra.")
    args = parser.parse_args()
    if args.check and args.prepare:
        parser.error("Escolha --check ou --prepare.")
    if args.check:
        with tempfile.TemporaryDirectory(prefix="barbearia-check-") as temporary:
            asyncio.run(check_local(Path(temporary)))
    elif args.prepare:
        async def prepare():
            app, _ = create_local_app(ROOT / "local_data")
            async with app.router.lifespan_context(app):
                print("Banco local preparado com dados fictícios.")
        asyncio.run(prepare())
    else:
        import uvicorn
        app, _ = create_local_app(ROOT / "local_data")
        uvicorn.run(app, host="127.0.0.1", port=8000, reload=False)


if __name__ == "__main__":
    main()
