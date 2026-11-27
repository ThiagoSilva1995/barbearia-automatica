"""Demonstração descartável das automações; nunca usar em produção.

Sem argumentos: servidor em 127.0.0.1:8001, em pasta temporária nova.
--check: testes internos ASGI, sem servidor HTTP nem mensagens reais.
"""
import argparse
import asyncio
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
import importlib
import json
import os
import secrets
from pathlib import Path
import tempfile
from unittest.mock import patch

from local_dev import create_local_app, ADMIN_PASSWORD, RECEPTION_PASSWORD, SUPER_PASSWORD


def criar_simulacao(state_dir, *, iniciar_worker=True, relogio=None):
    if os.getenv('FLY_APP_NAME') or os.getenv('FLY_MACHINE_ID'):
        raise RuntimeError('Simulação de automações recusada em ambiente Fly.io.')
    state_dir = Path(state_dir)
    if state_dir.is_symlink() or getattr(state_dir, 'is_junction', lambda: False)():
        raise RuntimeError('A simulação exige pasta nova, sem links.')
    if state_dir.exists() and any(state_dir.iterdir()):
        raise RuntimeError('A simulação exige pasta nova e vazia; estado existente preservado.')
    app, simular_bool = create_local_app(state_dir, port=8001)
    from starlette.middleware.sessions import SessionMiddleware
    sessions_middleware = [item for item in app.user_middleware if item.cls is SessionMiddleware]
    if len(sessions_middleware) != 1 or app.middleware_stack is not None:
        raise RuntimeError('Não foi possível isolar a sessão da simulação antes do primeiro acesso.')
    # Cookies não são separados por porta: não reutilizar nome/chave de 8000.
    sessions_middleware[0].kwargs['session_cookie'] = 'session_automacoes_simuladas'
    sessions_middleware[0].kwargs['secret_key'] = secrets.token_urlsafe(32)
    database = importlib.import_module('app.database')
    from fastapi import Depends
    from sqlalchemy import select
    from app.core.auth import require_staff_api
    from app.models.envio_whatsapp import EnvioWhatsApp
    from app.services.automacao_whatsapp_service import AutomacaoWhatsAppDuravel, TZ
    from app.services.resultado_whatsapp import EstadoEnvioWhatsApp, ResultadoEnvioWhatsApp
    from app.services.worker_whatsapp_service import loop_automacoes_duraveis
    adaptador = AutomacaoWhatsAppDuravel(pular_aniversario_legado=False, relogio=relogio)

    async def simular_detalhado(telefone, mensagem):
        await simular_bool(telefone, mensagem)
        return ResultadoEnvioWhatsApp(EstadoEnvioWhatsApp.ACEITO, status_http=201)

    whatsapp = importlib.import_module('app.services.whatsapp_service')
    whatsapp.enviar_mensagem_detalhada = simular_detalhado
    anterior_lifespan = app.router.lifespan_context
    runtime = {'adaptador': adaptador, 'enviar': simular_detalhado, 'state_dir': state_dir.resolve()}

    @asynccontextmanager
    async def lifespan_simulado(application):
        async with anterior_lifespan(application):
            from migrar_envios_whatsapp import criar_estrutura_envios, criar_identidades_envios
            from app.models import Agendamento, Cliente
            async with database.engine.begin() as conn:
                await criar_estrutura_envios(conn, autorizado=True)
                await criar_identidades_envios(conn, autorizado=True)
            factory = database.AsyncSessionLocal
            original_class = factory.class_
            class SessaoSimulada(original_class):
                def __init__(self, *args, **kwargs):
                    super().__init__(*args, **kwargs)
                    adaptador.preparar_sessao(self)
            parar = asyncio.Event()
            tarefa = None
            try:
                # Alterar a classe da mesma fábrica preserva os aliases importados
                # pelos serviços; só este processo novo da simulação é afetado.
                factory.class_ = SessaoSimulada
                local = adaptador.agora().astimezone(TZ)
                inicio = (local + timedelta(minutes=60)).replace(second=0, microsecond=0)
                async with factory() as db:
                    async with db.begin():
                        birthday = Cliente(nome='Aniversariante Fictício', telefone='5500000000003',
                            data_nascimento=date(2000, local.month, local.day), parabens_enviado=True)
                        booking = Agendamento(cliente_id=1, barbeiro_id=1,
                            data=inicio.date(), hora=inicio.time().replace(tzinfo=None),
                            duracao_minutos=20, pago=False, is_confirmed=False)
                        db.add_all([birthday, booking])
                        await db.flush()
                        runtime.update(cliente_aniversario_id=birthday.id, agendamento_lembrete_id=booking.id)
                application.state.envios_duraveis = adaptador
                runtime['sessions'] = factory
                if iniciar_worker:
                    tarefa = asyncio.create_task(loop_automacoes_duraveis(
                        factory, adaptador, simular_detalhado, parar))
                modo = 'worker simulado ativo' if iniciar_worker else 'verificação por ciclos explícitos'
                print(f'SIMULAÇÃO DESCARTÁVEL: {modo}; produção e banco local atual preservados.', flush=True)
                yield
            finally:
                parar.set()
                if tarefa is not None:
                    tarefa.cancel()
                    await asyncio.gather(tarefa, return_exceptions=True)
                if hasattr(application.state, 'envios_duraveis'):
                    del application.state.envios_duraveis
                factory.class_ = original_class
    app.router.lifespan_context = lifespan_simulado

    @app.get('/_simulacao/automacoes', dependencies=[Depends(require_staff_api)], include_in_schema=False)
    async def diagnostico(db=Depends(database.get_db)):
        rows = (await db.execute(select(EnvioWhatsApp).order_by(EnvioWhatsApp.criado_em, EnvioWhatsApp.id))).scalars()
        return {'simulado': True, 'envios': [
            {'id': row.id, 'tipo': row.tipo, 'referencia': row.referencia, 'estado': row.estado,
             'tentativas': row.tentativas, 'ultimo_erro': row.ultimo_erro,
             'cliente_id': row.cliente_id, 'agendamento_id': row.agendamento_id,
             'status_http': row.status_http} for row in rows]}
    return app, runtime


async def verificar_simulacao(state_dir):
    import httpx
    import pytz
    momento = [pytz.timezone('America/Sao_Paulo').localize(datetime(2030, 1, 2, 9))]
    app, runtime = criar_simulacao(state_dir, iniciar_worker=False, relogio=lambda: momento[0])
    agenda = importlib.import_module('app.routers.agenda')
    from app.services.worker_whatsapp_service import executar_ciclo_duravel
    from app.services.resultado_whatsapp import EstadoEnvioWhatsApp, ResultadoEnvioWhatsApp
    with patch.object(agenda, 'datetime', wraps=datetime) as clock:
        clock.now.side_effect = lambda tz=None: (momento[0].astimezone(tz) if tz else momento[0].replace(tzinfo=None))
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                         base_url='http://127.0.0.1:8001', follow_redirects=False) as client:
                for senha in (ADMIN_PASSWORD, RECEPTION_PASSWORD, SUPER_PASSWORD):
                    client.cookies.clear()
                    client.cookies.set('session', 'cookie-ficticio-preservado-do-ambiente-antigo',
                                       domain='127.0.0.1', path='/')
                    login = await client.post('/login', data={'senha': senha})
                    if login.status_code != 303 or (await client.get('/agendamentos')).status_code != 200:
                        raise RuntimeError('Falha de acesso administrativo na simulação.')
                    if ('session_automacoes_simuladas' not in client.cookies
                            or client.cookies.get('session') != 'cookie-ficticio-preservado-do-ambiente-antigo'):
                        raise RuntimeError('Login da simulação interferiu no cookie do ambiente antigo.')
                identifier = runtime['cliente_aniversario_id']
                response = await client.get(f'/enviar-parabens-whatsapp/{identifier}')
                if response.status_code != 303 or not response.headers['location'].startswith('/agendamentos?msg=WhatsApp'):
                    raise RuntimeError('Handoff manual não permaneceu simulado.')
                await executar_ciclo_duravel(runtime['sessions'], runtime['adaptador'], runtime['enviar'], agora=momento[0])
                marked = await client.get(f'/marcar-parabens-enviado/{identifier}')
                if marked.status_code != 303 or '?erro=' in marked.headers['location']:
                    raise RuntimeError('Declaração manual não confirmou o handoff.')
                momento[0] = momento[0].replace(year=2031)
                await executar_ciclo_duravel(runtime['sessions'], runtime['adaptador'], runtime['enviar'], agora=momento[0])
                blocked = await client.get(f'/enviar-parabens-whatsapp/{identifier}')
                if blocked.status_code != 303 or '?erro=' not in blocked.headers['location']:
                    raise RuntimeError('Aceitação anual não bloqueou um segundo envio manual.')
                momento[0] = momento[0].replace(year=2032)
                async def incerto(telefone, mensagem):
                    return ResultadoEnvioWhatsApp(EstadoEnvioWhatsApp.INCERTO, 'transporte_incerto')
                await executar_ciclo_duravel(runtime['sessions'], runtime['adaptador'], incerto, agora=momento[0])
                for action in ('enviar-parabens-whatsapp', 'marcar-parabens-enviado'):
                    blocked = await client.get(f'/{action}/{identifier}')
                    if blocked.status_code != 303 or '?erro=' not in blocked.headers['location']:
                        raise RuntimeError('Resultado incerto permitiu ação manual.')
                response = await client.get('/_simulacao/automacoes')
                if response.status_code != 200 or not response.json()['simulado']:
                    raise RuntimeError('Diagnóstico da simulação indisponível.')
                events = response.json()['envios']
                birthdays = {row['referencia']: row for row in events if row['tipo'] == 'aniversario'}
                if (birthdays['2030']['ultimo_erro'] != 'manual_declarado'
                        or birthdays['2031']['estado'] != 'aceito_api' or birthdays['2032']['estado'] != 'incerto'):
                    raise RuntimeError('Histórico anual simulado inesperado.')
                client.cookies.clear()
                if (await client.get('/_simulacao/automacoes')).status_code != 401:
                    raise RuntimeError('Diagnóstico sem sessão administrativa.')
            records = [json.loads(line) for line in (Path(state_dir) / 'whatsapp-simulado.jsonl').read_text(
                encoding='utf-8').splitlines()]
            if len(records) != 2 or not all(row['simulado'] for row in records):
                raise RuntimeError('Quantidade de envios simulados inesperada.')
        if hasattr(app.state, 'envios_duraveis'):
            raise RuntimeError('Estado da simulação não foi removido no encerramento.')
    print('AUTOMAÇÕES CHECK OK: agenda, handoff manual, lembrete, envio anual, incerteza e acesso; nenhum WhatsApp real.', flush=True)


def main():
    if os.getenv('FLY_APP_NAME') or os.getenv('FLY_MACHINE_ID'):
        raise SystemExit('Simulação de automações recusada em ambiente Fly.io.')
    parser = argparse.ArgumentParser(description='Automações somente em simulação local descartável.')
    parser.add_argument('--check', action='store_true', help='Verifica por ASGI, sem servidor HTTP.')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='barbearia-automacoes-') as temporary:
        if args.check:
            asyncio.run(verificar_simulacao(Path(temporary)))
        else:
            import uvicorn
            app, _ = criar_simulacao(Path(temporary))
            print('Abra http://127.0.0.1:8001/login; diagnóstico após login em /_simulacao/automacoes.', flush=True)
            print('Os dados desta simulação serão descartados ao encerrar. Use somente dados fictícios.', flush=True)
            uvicorn.run(app, host='127.0.0.1', port=8001, reload=False)


if __name__ == '__main__':
    main()
