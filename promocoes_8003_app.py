"""Entrada candidata: ativação conjunta; sem efeito na aplicação já em execução."""
import asyncio
import base64
from contextlib import asynccontextmanager, suppress
import os
import re


def _derivar_chaves_ofertas(secret_key: str, *, env=None):
    """Resolve chaves de ofertas via 4 variáveis dedicadas ou HKDF-SHA256 sobre SECRET_KEY.

    Nunca gera chaves efêmeras em memória (que impediriam leitura após reinício) nem usa
    valores hardcoded. Se qualquer variável dedicada estiver presente, exige todas as 4.
    """
    from cryptography.fernet import Fernet
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF

    fonte = os.environ if env is None else env
    nomes = (
        "OFERTAS_CHAVE_INDICE",
        "OFERTAS_CHAVE_CIFRA",
        "OFERTAS_CHAVE_OTP",
        "OFERTAS_CHAVE_ASSINATURA",
    )
    valores = {n: fonte.get(n) for n in nomes}
    presentes = [n for n, v in valores.items() if v]
    if presentes and len(presentes) != len(nomes):
        raise RuntimeError(
            "Configure todas as quatro chaves dedicadas de ofertas "
            "(OFERTAS_CHAVE_INDICE, OFERTAS_CHAVE_CIFRA, OFERTAS_CHAVE_OTP, "
            "OFERTAS_CHAVE_ASSINATURA) ou nenhuma delas."
        )
    if len(presentes) == len(nomes):
        versao = fonte.get("OFERTAS_VERSAO_INDICE") or "v1"
        chave_indice = valores["OFERTAS_CHAVE_INDICE"].encode("utf-8")
        chave_cifra = valores["OFERTAS_CHAVE_CIFRA"].encode("utf-8")
        chave_otp = valores["OFERTAS_CHAVE_OTP"].encode("utf-8")
        chave_assinatura = valores["OFERTAS_CHAVE_ASSINATURA"].encode("utf-8")
        Fernet(chave_cifra)
        return {
            "chaves_indices": {versao: chave_indice},
            "versao_indice": versao,
            "chave_cifra": chave_cifra,
            "chave_otp": chave_otp,
            "chave_assinatura": chave_assinatura,
            "origem_chaves": "dedicadas",
        }

    ikm = secret_key.encode("utf-8")
    salt = b"barbearia-ofertas-v2-8003-hkdf-v1"

    def derivar(info: bytes) -> bytes:
        return HKDF(algorithm=hashes.SHA256(), length=32, salt=salt, info=info).derive(ikm)

    chave_indice = derivar(b"ofertas:indice:v1")
    chave_cifra = base64.urlsafe_b64encode(derivar(b"ofertas:cifra:v1"))
    chave_otp = derivar(b"ofertas:otp:v1")
    chave_assinatura = derivar(b"ofertas:assinatura:v1")
    return {
        "chaves_indices": {"hkdf_v1": chave_indice},
        "versao_indice": "hkdf_v1",
        "chave_cifra": chave_cifra,
        "chave_otp": chave_otp,
        "chave_assinatura": chave_assinatura,
        "origem_chaves": "hkdf_secret_key",
    }


def _validar_flags_alerta_diario(*, avisos_v2=False, alerta_diario=False, alerta_diario_disparo_real=False, familia=False, repescagem_10h=False):
    if alerta_diario and avisos_v2:
        raise RuntimeError("PROMOCOES_8003_ALERTA_DIARIO e PROMOCOES_8003_AVISOS_V2 são mutuamente exclusivos.")
    if alerta_diario_disparo_real and not alerta_diario:
        raise RuntimeError("PROMOCOES_8003_ALERTA_DIARIO_DISPARO_REAL exige PROMOCOES_8003_ALERTA_DIARIO=1.")
    if familia and avisos_v2:
        raise RuntimeError("PROMOCOES_8003_FAMILIA e PROMOCOES_8003_AVISOS_V2 são mutuamente exclusivos.")
    if familia and not alerta_diario:
        raise RuntimeError("PROMOCOES_8003_FAMILIA exige PROMOCOES_8003_ALERTA_DIARIO=1.")
    if repescagem_10h and avisos_v2:
        raise RuntimeError("PROMOCOES_8003_REPESCAGEM_10H e PROMOCOES_8003_AVISOS_V2 são mutuamente exclusivos.")
    if repescagem_10h and not (alerta_diario and familia):
        raise RuntimeError("PROMOCOES_8003_REPESCAGEM_10H exige PROMOCOES_8003_ALERTA_DIARIO=1 e PROMOCOES_8003_FAMILIA=1.")


async def _enviar_whatsapp_padrao(telefone: str, mensagem: str):
    from app.services import whatsapp_service
    return await whatsapp_service.enviar_mensagem_detalhada(telefone, mensagem)


async def _enviar_imagem_padrao(telefone: str, imagem_bytes: bytes, legenda: str):
    from app.services import whatsapp_service
    return await whatsapp_service.enviar_imagem_detalhada(telefone, imagem_bytes, legenda)


async def _verificar_conexao_padrao() -> bool:
    from app.services import whatsapp_service
    return await whatsapp_service.verificar_instancia_conectada()


def montar(app, *, chave, contingencia=False, avisos_v2=False, base_url=None, chaves_ofertas=None, alerta_diario=False, familia=False, repescagem_10h=False):
    _validar_flags_alerta_diario(avisos_v2=avisos_v2, alerta_diario=alerta_diario, familia=familia, repescagem_10h=repescagem_10h)
    from app.routers import admin_promocoes,promocoes_consulta,promocoes_caixa
    from app.services.promocao_cotacao_service import PromocoesAgendamento
    from app.services.promocao_caixa_service import CaixaPromocoes
    from app.services.registro_financeiro_service import RegistroFinanceiro
    from fastapi.responses import JSONResponse
    app.state.promocoes=PromocoesAgendamento(chave)
    app.state.promocoes_caixa=CaixaPromocoes(chave)
    app.state.registro_financeiro=RegistroFinanceiro()
    app.state.exibir_menu_promocoes=True
    app.include_router(admin_promocoes.router)
    app.include_router(promocoes_consulta.router)
    app.include_router(promocoes_caixa.router)
    if alerta_diario:
        app.state.alerta_diario_promocoes=True
    if repescagem_10h:
        app.state.alerta_diario_repescagem_10h=True
    if familia:
        from app.routers import familia_agendamentos
        from app.services import reminder_service
        app.state.familia_agendamentos=True
        app.include_router(familia_agendamentos.router)
        reminder_service.definir_usar_grupos_familia(True)
    if avisos_v2:
        from app.services.ofertas_whatsapp_campanhas import CentralAvisos
        from app.routers.ofertas_whatsapp import montar_ofertas
        cfg=chaves_ofertas or _derivar_chaves_ofertas(chave)
        origem_url=base_url or os.getenv("OFERTAS_BASE_URL","http://127.0.0.1:8003")
        central=CentralAvisos(
            chaves_indices=cfg["chaves_indices"],
            versao_indice=cfg["versao_indice"],
            chave_cifra=cfg["chave_cifra"],
            chave_otp=cfg["chave_otp"],
            chave_assinatura=cfg["chave_assinatura"],
            base_url=origem_url,
            simulacao=False,
            enviar_codigo=None,
            enviar_oferta=None,
            politica_versao=2,
        )
        montar_ofertas(app,central)
    if contingencia:
        @app.middleware("http")
        async def bloquear_novas_garantias(request,call_next):
            path=request.url.path
            affected=(request.method=="POST" and (path in ("/marcar-horario","/marcar-horario-grupo","/cliente/agendar/confirmar","/cliente/agendar/grupo/confirmar","/api/agendamentos/")
                or re.fullmatch(r"/(?:editar-agendamento|cliente/editar)/-?[0-9]+",path)
                or re.fullmatch(r"/fila-espera/confirmar/-?[0-9]+/aceitar",path)))
            affected=affected or (request.method=="PUT" and re.fullmatch(r"/api/agendamentos/-?[0-9]+",path))
            if affected:
                return JSONResponse({"codigo":"contingencia_promocoes","mensagem":"Novas reservas e remarcações temporariamente suspensas; preços já garantidos permanecem preservados."},status_code=503,headers={"Cache-Control":"no-store"})
            return await call_next(request)
    return app


def proteger_inicio(
    app,
    engine,
    *,
    lifespan_original,
    automacoes=False,
    avisos_v2=False,
    alerta_diario=False,
    alerta_diario_disparo_real=False,
    familia=False,
    repescagem_10h=False,
    session_factory=None,
    enviar_whatsapp_fn=None,
    enviar_imagem_fn=None,
    verificar_conexao_fn=None,
):
    _validar_flags_alerta_diario(
        avisos_v2=avisos_v2,
        alerta_diario=alerta_diario,
        alerta_diario_disparo_real=alerta_diario_disparo_real,
        familia=familia,
        repescagem_10h=repescagem_10h,
    )
    if alerta_diario_disparo_real and session_factory is None:
        raise RuntimeError("Disparo real do alerta diário exige session_factory configurada.")

    @asynccontextmanager
    async def guarded(instance):
        alerta_task = None
        stop_event = None
        try:
            if repescagem_10h:
                from migrar_repescagem_10h import validar_instalacao_repescagem
                async with engine.connect() as conn:
                    await validar_instalacao_repescagem(conn)
            elif familia:
                from migrar_familia_agendamentos import validar_instalacao_familia
                async with engine.connect() as conn:
                    await validar_instalacao_familia(conn)
            elif alerta_diario:
                from migrar_alerta_diario_promocoes import validar_instalacao_alerta_diario
                async with engine.connect() as conn:
                    await validar_instalacao_alerta_diario(conn)
            elif avisos_v2:
                from migrar_avisos_8003 import validar_instalacao_avisos
                async with engine.connect() as conn:await validar_instalacao_avisos(conn)
            else:
                from migrar_promocoes_8003 import validar_instalacao
                async with engine.connect() as conn:await validar_instalacao(conn)

            if alerta_diario:
                instance.state.alerta_diario_disparo_real = bool(alerta_diario_disparo_real)
                if alerta_diario_disparo_real:
                    from app.services.alerta_diario_promocoes_service import iniciar_loop_alerta_diario
                    stop_event = asyncio.Event()
                    enviar_fn = enviar_whatsapp_fn if enviar_whatsapp_fn is not None else _enviar_whatsapp_padrao
                    img_fn = enviar_imagem_fn if enviar_imagem_fn is not None else _enviar_imagem_padrao
                    conn_fn = verificar_conexao_fn if verificar_conexao_fn is not None else _verificar_conexao_padrao
                    alerta_task = asyncio.create_task(
                        iniciar_loop_alerta_diario(
                            session_factory,
                            enviar_fn=enviar_fn,
                            enviar_imagem_fn=img_fn,
                            verificar_conexao_fn=conn_fn,
                            habilitar_repescagem_10h=bool(repescagem_10h),
                            stop_event=stop_event,
                        ),
                        name="alerta-diario-promocoes-8003",
                    )
                    instance.state.alerta_diario_task = alerta_task
                else:
                    instance.state.alerta_diario_task = None

            if automacoes:
                async with lifespan_original(instance):yield
            else:
                # Janela inicial explicitamente sem robôs. Rotas ainda podem enviar WhatsApp.
                yield
        finally:
            try:
                if alerta_task is not None:
                    stop_event.set()
                    try:
                        await asyncio.wait_for(alerta_task, timeout=5.0)
                    except asyncio.TimeoutError:
                        alerta_task.cancel()
                        with suppress(asyncio.CancelledError):
                            await alerta_task
                    except asyncio.CancelledError:
                        pass
                    instance.state.alerta_diario_task = None
                from app.services.whatsapp_service import aguardar_envios_background
                await aguardar_envios_background(timeout=5.0)
            finally:
                await engine.dispose()
    app.router.lifespan_context=guarded
    return app


def criar_app():
    if os.getenv("PROMOCOES_8003_ATIVAR")!="1":
        raise RuntimeError("Entrada de Promoções exige ativação conjunta explícita; não faz fallback legado.")
    for name in (
        "PROMOCOES_8003_AUTOMACOES",
        "PROMOCOES_8003_CONTINGENCIA",
        "PROMOCOES_8003_AVISOS_V2",
        "PROMOCOES_8003_ALERTA_DIARIO",
        "PROMOCOES_8003_ALERTA_DIARIO_DISPARO_REAL",
        "PROMOCOES_8003_FAMILIA",
        "PROMOCOES_8003_REPESCAGEM_10H",
    ):
        if os.getenv(name,"0") not in ("0","1"):raise RuntimeError("Sinal de operação inválido.")
    avisos_v2=os.getenv("PROMOCOES_8003_AVISOS_V2","0")=="1"
    alerta_diario=os.getenv("PROMOCOES_8003_ALERTA_DIARIO","0")=="1"
    alerta_diario_disparo_real=os.getenv("PROMOCOES_8003_ALERTA_DIARIO_DISPARO_REAL","0")=="1"
    familia=os.getenv("PROMOCOES_8003_FAMILIA","0")=="1"
    repescagem_10h=os.getenv("PROMOCOES_8003_REPESCAGEM_10H","0")=="1"
    _validar_flags_alerta_diario(
        avisos_v2=avisos_v2,
        alerta_diario=alerta_diario,
        alerta_diario_disparo_real=alerta_diario_disparo_real,
        familia=familia,
        repescagem_10h=repescagem_10h,
    )
    chave=os.getenv("SECRET_KEY")
    if not isinstance(chave,str) or len(chave)<32:
        raise RuntimeError("A entrada exige SECRET_KEY configurada com pelo menos 32 caracteres; nenhum valor é exibido.")
    if not (os.getenv("EVOLUTION_API_KEY") and os.getenv("EVOLUTION_API_URL")
            and (os.getenv("EVOLUTION_INSTANCE_NAME") or os.getenv("INSTANCE_NAME"))):
        raise RuntimeError("A entrada exige Evolution configurada por ambiente, sem credenciais de fallback.")
    chaves_ofertas=_derivar_chaves_ofertas(chave) if avisos_v2 else None
    from app.main import app
    from app.database import AsyncSessionLocal, engine
    original=app.router.lifespan_context
    montar(
        app,
        chave=chave,
        contingencia=os.getenv("PROMOCOES_8003_CONTINGENCIA","0")=="1",
        avisos_v2=avisos_v2,
        base_url=os.getenv("OFERTAS_BASE_URL","http://127.0.0.1:8003") if avisos_v2 else None,
        chaves_ofertas=chaves_ofertas,
        alerta_diario=alerta_diario,
        familia=familia,
        repescagem_10h=repescagem_10h,
    )
    return proteger_inicio(
        app,
        engine,
        lifespan_original=original,
        automacoes=os.getenv("PROMOCOES_8003_AUTOMACOES","0")=="1",
        avisos_v2=avisos_v2,
        alerta_diario=alerta_diario,
        alerta_diario_disparo_real=alerta_diario_disparo_real,
        familia=familia,
        repescagem_10h=repescagem_10h,
        session_factory=AsyncSessionLocal if alerta_diario_disparo_real else None,
    )
