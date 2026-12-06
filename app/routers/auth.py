from fastapi import APIRouter, Request, Depends, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession
import hmac
import os
import time
from app.database import get_db
from sqlalchemy import select
from app.models.configuracao import Configuracao

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")

# Credenciais (Idealmente viriam do .env)
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin123")
RECEPCAO_PASSWORD = os.getenv("RECEPCAO_PASSWORD", "recepcao123")
SUPER_ADMIN_PASSWORD = os.getenv("SUPER_ADMIN_PASSWORD", "")  # Super admin (desenvolvedor)

# Controle leve em memória apenas para falhas consecutivas por IP
_FALHAS_LOGIN: dict[str, list[float]] = {}
_JANELA_FALHAS_SEGUNDOS = 60.0
_MAX_FALHAS_CONSECUTIVAS = 10


def _senha_confere(informada: object, esperada: object) -> bool:
    if not isinstance(informada, str) or not isinstance(esperada, str):
        return False
    if not informada or not esperada:
        return False
    return hmac.compare_digest(
        informada.encode("utf-8"),
        esperada.encode("utf-8"),
    )


def _ip_bloqueado_login(ip: str, agora: float) -> bool:
    tentativas = [ts for ts in _FALHAS_LOGIN.get(ip, []) if agora - ts < _JANELA_FALHAS_SEGUNDOS]
    if tentativas:
        _FALHAS_LOGIN[ip] = tentativas
    else:
        _FALHAS_LOGIN.pop(ip, None)
    return len(tentativas) >= _MAX_FALHAS_CONSECUTIVAS


def _registrar_falha_login(ip: str, agora: float) -> None:
    tentativas = [ts for ts in _FALHAS_LOGIN.get(ip, []) if agora - ts < _JANELA_FALHAS_SEGUNDOS]
    tentativas.append(agora)
    _FALHAS_LOGIN[ip] = tentativas


@router.get("/")
async def root(request: Request):
    """Redireciona a página inicial para a Home."""
    return RedirectResponse(url="/home", status_code=status.HTTP_303_SEE_OTHER)


@router.get("/home", response_class=HTMLResponse)
async def home_simplificada(request: Request):
    # CORREÇÃO: Verifica se está logado antes de mostrar a home
    is_logged = request.session.get("is_logged", False)

    if not is_logged:
        # Se não estiver logado, manda para o login
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)

    # Se estiver logado, mostra a home com as informações da sessão
    user_role = request.session.get("user_role", "recepcao")
    user_name = request.session.get("user_name", "Usuário")

    return templates.TemplateResponse(
        "home.html",
        {
            "request": request,
            "is_logged": is_logged,
            "user_role": user_role,
            "user_name": user_name,
        },
    )


@router.get("/login", response_class=HTMLResponse)
async def login_form(request: Request):
    erro = request.query_params.get("erro")
    return templates.TemplateResponse("login.html", {"request": request, "erro": erro})


@router.post("/login")
async def login_action(request: Request, db: AsyncSession = Depends(get_db)):
    form_data = await request.form()
    senha = form_data.get("senha")

    # Buscar senha atual armazenada no banco
    stmt = select(Configuracao).limit(1)
    res = await db.execute(stmt)
    config = res.scalars().first()

    # Define a senha correta: Banco > Variável de Ambiente > Padrão
    senha_admin_correta = (
        config.admin_senha
        if (config and config.admin_senha)
        else os.getenv("ADMIN_PASSWORD", "admin123")
    )
    senha_recepcao = os.getenv("RECEPCAO_PASSWORD", "recepcao123")
    senha_super_admin = os.getenv("SUPER_ADMIN_PASSWORD", "")

    ip_cliente = request.client.host if request.client else "local"
    agora_mono = time.monotonic()
    if _ip_bloqueado_login(ip_cliente, agora_mono):
        return RedirectResponse(
            url="/login?erro=Muitas+tentativas.+Aguarde+um+minuto+e+tente+novamente",
            status_code=status.HTTP_303_SEE_OTHER,
        )

    # Verificar Super Admin primeiro (acesso de desenvolvedor)
    if _senha_confere(senha, senha_super_admin):
        _FALHAS_LOGIN.pop(ip_cliente, None)
        request.session.clear()
        request.session["is_logged"] = True
        request.session["user_role"] = "super_admin"
        request.session["user_name"] = "Super Admin"
        return RedirectResponse(
            url="/agendamentos", status_code=status.HTTP_303_SEE_OTHER
        )

    elif _senha_confere(senha, senha_admin_correta):
        _FALHAS_LOGIN.pop(ip_cliente, None)
        request.session.clear()
        request.session["is_logged"] = True
        request.session["user_role"] = "admin"
        request.session["user_name"] = "Administrador"
        return RedirectResponse(
            url="/agendamentos", status_code=status.HTTP_303_SEE_OTHER
        )

    elif _senha_confere(senha, senha_recepcao):
        _FALHAS_LOGIN.pop(ip_cliente, None)
        request.session.clear()
        request.session["is_logged"] = True
        request.session["user_role"] = "recepcao"
        request.session["user_name"] = "Recepção"
        return RedirectResponse(
            url="/agendamentos", status_code=status.HTTP_303_SEE_OTHER
        )

    else:
        _registrar_falha_login(ip_cliente, agora_mono)
        return RedirectResponse(
            url="/login?erro=Senha+incorreta+ou+perfil+não+reconhecido",
            status_code=status.HTTP_303_SEE_OTHER,
        )


@router.get("/logout")
async def logout(request: Request):
    request.session.clear()
    return RedirectResponse(url="/home", status_code=status.HTTP_303_SEE_OTHER)
