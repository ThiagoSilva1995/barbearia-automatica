"""Confirmações HTML e CSRF das seis exclusões. Sem acesso ao banco."""
import hmac
import secrets
from fastapi import HTTPException
from fastapi.templating import Jinja2Templates

templates = Jinja2Templates(directory="app/templates")


def token_exclusao(request):
    token = request.session.get("exclusoes_csrf_token")
    if not isinstance(token, str) or not token.isascii() or len(token) < 32:
        token = secrets.token_urlsafe(32)
        request.session["exclusoes_csrf_token"] = token
    return token


async def validar_exclusao(request):
    form = await request.form()
    recebido = form.get("csrf_token")
    esperado = request.session.get("exclusoes_csrf_token")
    if (not isinstance(esperado, str) or not isinstance(recebido, str)
            or len(esperado) < 32 or not esperado.isascii() or not recebido.isascii()
            or not hmac.compare_digest(esperado, recebido)):
        raise HTTPException(403, "Formulário inválido ou expirado. Atualize a página.")
    return form


def confirmar_exclusao(request, *, titulo, descricao, cancelar_url, cliente=False, campos_retorno=None):
    return templates.TemplateResponse("confirmar_exclusao.html", {
        "request": request, "titulo": titulo, "descricao": descricao,
        "acao": request.url.path, "cancelar_url": cancelar_url,
        "csrf_token": token_exclusao(request), "campos_retorno": campos_retorno or {},
        "base_template": "cliente/base_cliente.html" if cliente else "base.html",
    }, headers={"Cache-Control": "no-store"})
