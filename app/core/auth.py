"""Controle de acesso compartilhado para as rotas administrativas."""

from fastapi import HTTPException, Request, status

STAFF_ROLES = frozenset({"admin", "recepcao", "super_admin"})


def _require_session(request: Request, *, api: bool = False) -> str:
    role = request.session.get("user_role")
    if request.session.get("is_logged") is not True or role not in STAFF_ROLES:
        if api:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Autenticação administrativa necessária",
            )
        raise HTTPException(
            status_code=status.HTTP_303_SEE_OTHER,
            detail="Autenticação administrativa necessária",
            headers={"Location": "/login"},
        )
    return role


def has_management_access(request: Request) -> bool:
    """Gestão de Barbeiros, Serviços, Produtos e Relatórios, com sessão válida."""
    return (request.session.get("is_logged") is True
            and request.session.get("user_role") in {"admin", "super_admin"})


def require_staff_page(request: Request) -> str:
    try:
        return _require_session(request)
    except HTTPException as exc:
        from app.services.promocao_integracao import solicita_destino
        if exc.status_code==303 and solicita_destino(request):
            raise HTTPException(status_code=401,detail='Autenticação administrativa necessária',
                                headers={'Cache-Control':'no-store'}) from None
        raise


def require_staff_api(request: Request) -> str:
    return _require_session(request, api=True)


def require_notifications_access(request: Request) -> str:
    # O mesmo router contém uma página HTML e endpoints JSON.
    return _require_session(
        request, api=request.url.path.startswith("/notificacoes/api/")
    )


def require_audit_access(request: Request) -> str:
    role = _require_session(request)
    if role not in {"admin", "super_admin"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso restrito à administração",
        )
    return role


def require_blocks_access(request: Request) -> str:
    role = _require_session(request)
    if role not in {"admin", "super_admin"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail="Acesso restrito à administração")
    return role


def require_promotions_access(request: Request) -> str:
    """Gestão opcional de promoções, somente administração."""
    role = _require_session(request)
    if role not in {"admin", "super_admin"}:
        raise HTTPException(status_code=403, detail="Acesso restrito à administração")
    return role
