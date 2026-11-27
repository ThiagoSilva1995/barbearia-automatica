"""Sessão do cliente após a verificação de telefone e nascimento."""
from typing import Optional
from fastapi import HTTPException, Request


def obter_cliente_autenticado(request: Request) -> Optional[int]:
    cliente_id = request.session.get("cliente_id")
    if (request.session.get("cliente_autenticado") is True
            and type(cliente_id) is int and cliente_id > 0):
        return cliente_id
    return None


def limpar_sessao_cliente(request: Request) -> None:
    for campo in ("cliente_id", "cliente_nome", "cliente_autenticado"):
        request.session.pop(campo, None)


def autenticar_cliente(request: Request, cliente) -> None:
    request.session["cliente_id"] = cliente.id
    request.session["cliente_nome"] = cliente.nome
    request.session["cliente_autenticado"] = True


def require_cliente_api(request: Request) -> int:
    """Exige a sessão pública verificada antes de consultas JSON ao banco."""
    cliente_id = obter_cliente_autenticado(request)
    if cliente_id is None:
        raise HTTPException(status_code=401, detail="Acesse novamente a área do cliente.",
                            headers={"Cache-Control": "no-store"})
    return cliente_id
