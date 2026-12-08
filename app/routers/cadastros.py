from app.core.csrf_exclusoes import confirmar_exclusao, validar_exclusao
from fastapi import APIRouter, Request, Depends, status, Query, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime
from decimal import Decimal
import logging
from typing import Literal, Optional
from urllib.parse import quote_plus, unquote, urlencode, urlparse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from app.database import get_db
from app.core.auth import has_management_access
from app.models import Cliente, Barbeiro, Servico, Produto
from app.services import admin_service
from app.utils.formatters import format_name
from app.utils.phone_utils import format_phone_for_storage

from app.services.promocao_integracao import proteger_exclusao_catalogo

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")
templates.env.globals["now"] = datetime.now
logger = logging.getLogger(__name__)


# =============================================================================
# CLIENTES
# =============================================================================


@router.get("/cadastrar-cliente", response_class=HTMLResponse)
async def cadastrar_cliente_form(request: Request, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Cliente).order_by(Cliente.id.desc()).limit(10))
    return templates.TemplateResponse(
        "clientes/cadastrar_cliente.html",
        {
            "request": request,
            "erro": request.query_params.get("erro"),
            "msg": request.query_params.get("msg"),
            "clientes_recentes": result.scalars().all(),
        },
    )


@router.post("/cadastrar-cliente")
async def cadastrar_cliente_action(request: Request, db: AsyncSession = Depends(get_db)):
    form_data = await request.form()
    cliente_id = form_data.get("cliente_id")
    try:
        if cliente_id:
            await admin_service.atualizar_cliente(
                db,
                int(cliente_id),
                form_data["nome"],
                form_data["telefone"],
                datetime.strptime(form_data["data_nascimento"], "%Y-%m-%d").date(),
            )
            return RedirectResponse(
                url="/cadastrar-cliente?msg=Cliente+atualizado+com+sucesso",
                status_code=303,
            )
        else:
            await admin_service.criar_cliente(
                db,
                form_data["nome"],
                form_data["telefone"],
                datetime.strptime(form_data["data_nascimento"], "%Y-%m-%d").date(),
            )
            return RedirectResponse(url="/cadastrar-cliente?msg=sucesso", status_code=303)
    except ValueError as e:
        await db.rollback()
        return RedirectResponse(url=f"/cadastrar-cliente?erro={quote_plus(str(e))}", status_code=303)
    except SQLAlchemyError:
        await db.rollback()
        logger.exception("Erro de banco ao salvar cliente")
        return RedirectResponse(
            url=f"/cadastrar-cliente?erro={quote_plus('Não foi possível salvar o cliente.')}",
            status_code=303,
        )
    except Exception as e:
        await db.rollback()
        return RedirectResponse(url=f"/cadastrar-cliente?erro={quote_plus(str(e))}", status_code=303)


def _url_lista_clientes(q, pagina, **avisos):
    return "/lista-clientes?" + urlencode({"q": q.strip(), "pagina": pagina, **avisos})


@router.get("/lista-clientes", response_class=HTMLResponse)
async def listar_clientes(
    request: Request, db: AsyncSession = Depends(get_db),
    q: str = Query("", max_length=200), pagina: int = Query(1, ge=1),
):
    contexto = await admin_service.get_pagina_clientes_com_visitas(db, q=q, pagina=pagina)
    return templates.TemplateResponse(
        "clientes/lista_clientes.html",
        {
            "request": request,
            **contexto,
            "msg": request.query_params.get("msg"),
            "erro": request.query_params.get("erro"),
        },
    )


@router.get("/editar-cliente/{cliente_id}", response_class=HTMLResponse)
async def editar_cliente_form(
    cliente_id: int, request: Request, db: AsyncSession = Depends(get_db),
    origem: Optional[Literal["lista"]] = Query(None),
    q: str = Query("", max_length=200), pagina: int = Query(1, ge=1),
):
    q = q.strip()
    stmt = select(Cliente).where(Cliente.id == cliente_id)
    result = await db.execute(stmt)
    cliente = result.scalars().first()
    if not cliente:
        destino = (_url_lista_clientes(q, pagina, erro="Cliente não encontrado") if origem == "lista"
                   else "/lista-clientes?erro=Cliente+não+encontrado")
        return RedirectResponse(url=destino, status_code=303)
    return templates.TemplateResponse(
        "clientes/editar_cliente.html",
        {
            "request": request,
            "cliente": cliente,
            "erro": request.query_params.get("erro"),
            "origem": origem, "q": q, "pagina": pagina,
            "url_retorno": _url_lista_clientes(q, pagina) if origem == "lista" else "/cadastrar-cliente",
        },
    )


@router.post("/editar-cliente/{cliente_id}")
async def editar_cliente_action(
    cliente_id: int, request: Request, db: AsyncSession = Depends(get_db),
    origem: Optional[Literal["lista"]] = Form(None),
    q: str = Form("", max_length=200), pagina: int = Form(1, ge=1),
):
    q = q.strip()
    form_data = await request.form()
    try:
        await admin_service.atualizar_cliente(
            db,
            cliente_id,
            form_data["nome"],
            form_data["telefone"],
            datetime.strptime(form_data["data_nascimento"], "%Y-%m-%d").date(),
        )
        destino = (_url_lista_clientes(q, pagina, msg="Cliente atualizado com sucesso") if origem == "lista"
                   else "/cadastrar-cliente?msg=Cliente+atualizado+com+sucesso")
        return RedirectResponse(url=destino, status_code=303)
    except ValueError as e:
        await db.rollback()
        if origem == "lista":
            parametros = urlencode({"origem": "lista", "q": q, "pagina": pagina,
                "erro": "Não foi possível atualizar o cliente. Verifique os dados e tente novamente."})
            return RedirectResponse(url=f"/editar-cliente/{cliente_id}?" + parametros, status_code=303)
        return RedirectResponse(
            url=f"/editar-cliente/{cliente_id}?erro={quote_plus(str(e))}",
            status_code=303,
        )
    except Exception:
        await db.rollback()
        logger.exception("Erro inesperado ao editar cliente %s", cliente_id)
        if origem == "lista":
            parametros = urlencode({"origem": "lista", "q": q, "pagina": pagina,
                "erro": "Não foi possível atualizar o cliente. Verifique os dados e tente novamente."})
            return RedirectResponse(url=f"/editar-cliente/{cliente_id}?" + parametros, status_code=303)
        return RedirectResponse(
            url=f"/editar-cliente/{cliente_id}?erro={quote_plus('Não foi possível atualizar o cliente.')}",
            status_code=303,
        )


@router.get("/excluir-cliente/{cliente_id}")
async def confirmar_cliente_id(
    cliente_id: int, request: Request, db: AsyncSession = Depends(get_db),
    origem: Optional[Literal["lista"]] = Query(None),
    q: str = Query("", max_length=200), pagina: int = Query(1, ge=1),
):
    registro = await db.scalar(select(Cliente).where(Cliente.id == cliente_id))
    retorno = _url_lista_clientes(q, pagina) if origem == "lista" else "/cadastrar-cliente"
    if registro is None:
        return RedirectResponse(url=_url_lista_clientes(q,pagina,erro="Cliente não encontrado") if origem == "lista"
                                else "/cadastrar-cliente?erro=Não+encontrado", status_code=303)
    return confirmar_exclusao(request, titulo="Excluir cliente",
        descricao=f"Confirmar a exclusão de {registro.nome}?", cancelar_url=retorno,
        campos_retorno={"origem":"lista", "q":q.strip(), "pagina":str(pagina)} if origem == "lista" else {})


@router.post("/excluir-cliente/{cliente_id}")
async def excluir_cliente(
    cliente_id: int, request: Request, db: AsyncSession = Depends(get_db),
    origem: Optional[Literal["lista"]] = Form(None),
    q: str = Form("", max_length=200), pagina: int = Form(1, ge=1),
):
    await validar_exclusao(request)
    try:
        await admin_service.excluir_cliente(db, cliente_id)
        if origem == "lista":
            try:
                contexto = await admin_service.get_pagina_clientes_com_visitas(db, q=q, pagina=pagina)
                pagina_destino = contexto["pagina"]
            except Exception:
                # A exclusão já foi confirmada pelo serviço; falha de navegação não desfaz esse resultado.
                await db.rollback()
                logger.warning("Não foi possível recalcular a página após excluir cliente")
                pagina_destino = 1
            return RedirectResponse(url=_url_lista_clientes(q, pagina_destino, msg="Cliente excluido com sucesso"), status_code=303)
        return RedirectResponse(url="/cadastrar-cliente?msg=Cliente+excluido+com+sucesso", status_code=303)
    except Exception as e:
        await db.rollback()
        mensagem = "Cliente possui agendamentos vinculados" if "foreign key" in str(e).lower() else str(e)
        if origem == "lista":
            return RedirectResponse(url=_url_lista_clientes(q,pagina,erro=mensagem), status_code=303)
        if "foreign key" in str(e).lower():
            return RedirectResponse(url="/cadastrar-cliente?erro=Cliente+possui+agendamentos+vinculados", status_code=303)
        return RedirectResponse(url=f"/cadastrar-cliente?erro={quote_plus(str(e))}", status_code=303)


# =============================================================================
# SERVIÇOS ✂️ (CORRIGIDO)
# =============================================================================

CATEGORIAS_SERVICO_VALIDAS = {
    "cortes": "Cortes",
    "barba": "Barba",
    "combos": "Combos",
    "outros": "Outros",
}


def _validar_categoria_servico(valor: Optional[str]) -> Optional[str]:
    categoria_raw = (valor or "").strip()
    if not categoria_raw:
        return None
    categoria_normalizada = CATEGORIAS_SERVICO_VALIDAS.get(categoria_raw.lower())
    if categoria_normalizada is None:
        raise ValueError("Categoria inválida. Use Cortes, Barba, Combos ou Outros")
    return categoria_normalizada


def _validar_imagem_url_servico(valor: Optional[str]) -> Optional[str]:
    imagem_url_raw = (valor or "").strip()
    if not imagem_url_raw:
        return None
    if len(imagem_url_raw) > 500 or "\\" in imagem_url_raw or any(
        ch.isspace() or ord(ch) < 32 for ch in imagem_url_raw
    ):
        raise ValueError("URL da imagem inválida")

    parsed = urlparse(imagem_url_raw)
    if parsed.scheme == "" and parsed.netloc == "" and imagem_url_raw.startswith("/static/"):
        decoded_path = unquote(parsed.path)
        if "\\" in decoded_path:
            raise ValueError("URL da imagem inválida")
        if ".." in parsed.path.split("/") or ".." in decoded_path.split("/"):
            raise ValueError("URL da imagem inválida")
        restante = decoded_path[len("/static/"):]
        if not any(seg for seg in restante.split("/")):
            raise ValueError("URL da imagem inválida")
        return imagem_url_raw

    if parsed.scheme in ("http", "https"):
        if not parsed.netloc or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError("URL da imagem inválida")
        try:
            _ = parsed.port
        except ValueError:
            raise ValueError("URL da imagem inválida")
        return imagem_url_raw

    raise ValueError("URL da imagem inválida")


@router.get("/servicos", response_class=HTMLResponse)
async def listar_servicos(request: Request, db: AsyncSession = Depends(get_db)):
    if not has_management_access(request):
        return RedirectResponse(url="/login?erro=Acesso+restrito", status_code=303)

    result = await db.execute(select(Servico).order_by(Servico.nome))

    # Verifica se estamos no modo de edição
    edit_id = request.query_params.get("editar")
    servico_editando = None
    if edit_id:
        try:
            edit_id_int = int(edit_id)
        except ValueError:
            edit_id_int = None
        if edit_id_int is not None and 1 <= edit_id_int <= 2147483647:
            stmt = select(Servico).where(Servico.id == edit_id_int)
            res = await db.execute(stmt)
            servico_editando = res.scalars().first()

    return templates.TemplateResponse(
        "administrador/servicos.html",
        {
            "request": request,
            "servicos": result.scalars().all(),
            "msg": request.query_params.get("msg"),
            "erro": request.query_params.get("erro"),
            "servico_editando": servico_editando,
        },
    )


@router.post("/servicos")
async def criar_ou_editar_servico(request: Request, db: AsyncSession = Depends(get_db)):
    if not has_management_access(request):
        return RedirectResponse(url="/login?erro=Acesso+negado", status_code=303)

    form_data = await request.form()
    servico_id = form_data.get("servico_id")  # ← Se existir, é edição

    try:
        nome_bruto = (form_data.get("nome") or "").strip()
        if not nome_bruto:
            return RedirectResponse(url="/servicos?erro=Informe+o+nome+do+serviço", status_code=303)
        nome_formatado = format_name(nome_bruto)
        preco = Decimal(str(form_data["preco"]).replace(",", "."))
        if not preco.is_finite() or preco < 0:
            return RedirectResponse(url="/servicos?erro=Preço+inválido", status_code=303)
        duracao_raw = form_data.get("duracao_minutos")
        duracao_str = str(duracao_raw).strip() if duracao_raw is not None else ""
        if duracao_str == "":
            duracao_minutos = 30
        else:
            try:
                duracao_minutos = int(duracao_str)
            except ValueError:
                return RedirectResponse(url="/servicos?erro=Duração+deve+ser+um+número+inteiro", status_code=303)
        if duracao_minutos <= 0 or duracao_minutos > 720:
            return RedirectResponse(url="/servicos?erro=Duração+deve+ser+entre+1+e+720+minutos", status_code=303)

        try:
            categoria = _validar_categoria_servico(form_data.get("categoria"))
        except ValueError as err_cat:
            return RedirectResponse(url=f"/servicos?erro={quote_plus(str(err_cat))}", status_code=303)

        try:
            imagem_url = _validar_imagem_url_servico(form_data.get("imagem_url"))
        except ValueError:
            return RedirectResponse(url="/servicos?erro=URL+da+imagem+inv%C3%A1lida", status_code=303)

        if servico_id:
            # ✏️ ATUALIZAR SERVIÇO EXISTENTE
            stmt = select(Servico).where(Servico.id == int(servico_id))
            res = await db.execute(stmt)
            servico = res.scalars().first()
            if servico:
                servico.nome = nome_formatado
                servico.preco = preco
                servico.duracao_minutos = duracao_minutos
                servico.categoria = categoria
                servico.imagem_url = imagem_url
                msg = "Serviço+atualizado+com+sucesso!"
            else:
                return RedirectResponse(
                    url="/servicos?erro=Serviço+não+encontrado", status_code=303
                )
        else:
            # ➕ CRIAR NOVO SERVIÇO
            stmt_check = select(Servico).where(Servico.nome.ilike(nome_formatado))
            if (await db.execute(stmt_check)).scalars().first():
                return RedirectResponse(url="/servicos?erro=Serviço+já+cadastrado", status_code=303)

            db.add(Servico(
                nome=nome_formatado,
                preco=preco,
                duracao_minutos=duracao_minutos,
                categoria=categoria,
                imagem_url=imagem_url,
            ))
            msg = "Serviço+cadastrado+com+sucesso!"

        await db.commit()
        return RedirectResponse(url=f"/servicos?msg={msg}", status_code=303)
    except Exception as e:
        await db.rollback()
        return RedirectResponse(url=f"/servicos?erro={quote_plus(str(e))}", status_code=303)


@router.get("/excluir-servico/{servico_id}")
async def confirmar_servico_id(servico_id: int, request: Request, db: AsyncSession = Depends(get_db)):
    if not has_management_access(request):
        return RedirectResponse(url="/login?erro=Acesso+negado", status_code=303)
    registro = await db.scalar(select(Servico).where(Servico.id == servico_id))
    if registro is None:
        return RedirectResponse(url="/servicos?erro=Não+encontrado", status_code=303)
    return confirmar_exclusao(request, titulo="Excluir serviço",
        descricao=f"Confirmar a exclusão de {registro.nome}?", cancelar_url="/servicos")


@router.post("/excluir-servico/{servico_id}")
async def excluir_servico(servico_id: int, request: Request, db: AsyncSession = Depends(get_db)):
    """Exclui um serviço"""
    if not has_management_access(request):
        return RedirectResponse(url="/login?erro=Acesso+negado", status_code=303)

    await validar_exclusao(request)
    try:
        await proteger_exclusao_catalogo(request,db,'SERVICO',servico_id)
        stmt = select(Servico).where(Servico.id == servico_id)
        if db.get_bind().dialect.name == 'postgresql':
            # Bloquear catálogo antes de remover associações, como o pagamento.
            stmt = stmt.with_for_update()
        res = await db.execute(stmt)
        servico = res.scalars().first()
        if servico:
            await db.delete(servico)
            await db.commit()
            return RedirectResponse(url="/servicos?msg=excluido", status_code=303)
        return RedirectResponse(url="/servicos?erro=Não+encontrado", status_code=303)
    except ValueError as e:
        await db.rollback()
        return RedirectResponse(url=f"/servicos?erro={quote_plus(str(e))}", status_code=303)
    except Exception as e:
        await db.rollback()
        if "foreign key" in str(e).lower():
            return RedirectResponse(url="/servicos?erro=Em+uso+em+agendamentos", status_code=303)
        logger.exception("Erro inesperado ao excluir serviço %s", servico_id)
        return RedirectResponse(
            url=f"/servicos?erro={quote_plus('Não foi possível excluir o serviço.')}",
            status_code=303,
        )


# =============================================================================
# PRODUTOS 🧴
# =============================================================================


@router.get("/produtos", response_class=HTMLResponse)
async def listar_produtos(request: Request, db: AsyncSession = Depends(get_db)):
    if not has_management_access(request):
        return RedirectResponse(url="/login?erro=Acesso+restrito", status_code=303)

    result = await db.execute(select(Produto).order_by(Produto.nome))
    return templates.TemplateResponse(
        "administrador/produtos.html",
        {
            "request": request,
            "produtos": result.scalars().all(),
            "msg": request.query_params.get("msg"),
            "erro": request.query_params.get("erro"),
        },
    )


@router.post("/produtos")
async def criar_produto(request: Request, db: AsyncSession = Depends(get_db)):
    if not has_management_access(request):
        return RedirectResponse(url="/login?erro=Acesso+negado", status_code=303)

    form_data = await request.form()
    try:
        nome_bruto = (form_data.get("nome") or "").strip()
        if not nome_bruto:
            return RedirectResponse(url="/produtos?erro=Informe+o+nome+do+produto", status_code=303)
        nome_formatado = format_name(nome_bruto)
        preco = Decimal(str(form_data["preco"]).replace(",", "."))
        if not preco.is_finite() or preco < 0:
            return RedirectResponse(url="/produtos?erro=Preço+inválido", status_code=303)
        estoque = int(form_data.get("estoque", 0))
        if estoque < 0:
            return RedirectResponse(url="/produtos?erro=Estoque+não+pode+ser+negativo", status_code=303)

        stmt_check = select(Produto).where(Produto.nome.ilike(nome_formatado))
        if (await db.execute(stmt_check)).scalars().first():
            return RedirectResponse(url="/produtos?erro=Produto+já+cadastrado", status_code=303)

        db.add(Produto(nome=nome_formatado, preco=preco, estoque=estoque))
        await db.commit()
        return RedirectResponse(url="/produtos?msg=sucesso", status_code=303)
    except Exception as e:
        await db.rollback()
        return RedirectResponse(url=f"/produtos?erro={quote_plus(str(e))}", status_code=303)


@router.get("/excluir-produto/{produto_id}")
async def confirmar_produto_id(produto_id: int, request: Request, db: AsyncSession = Depends(get_db)):
    if not has_management_access(request):
        return RedirectResponse(url="/login?erro=Acesso+negado", status_code=303)
    registro = await db.scalar(select(Produto).where(Produto.id == produto_id))
    if registro is None:
        return RedirectResponse(url="/produtos?erro=Não+encontrado", status_code=303)
    return confirmar_exclusao(request, titulo="Excluir produto",
        descricao=f"Confirmar a exclusão de {registro.nome}?", cancelar_url="/produtos")


@router.post("/excluir-produto/{produto_id}")
async def excluir_produto(produto_id: int, request: Request, db: AsyncSession = Depends(get_db)):
    if not has_management_access(request):
        return RedirectResponse(url="/login?erro=Acesso+negado", status_code=303)

    await validar_exclusao(request)
    try:
        await proteger_exclusao_catalogo(request,db,'PRODUTO',produto_id)
        stmt = select(Produto).where(Produto.id == produto_id)
        if ((getattr(request.app.state,'registro_financeiro',None) is not None
                or getattr(request.app.state,'promocoes_caixa',None) is not None)
                and db.get_bind().dialect.name == 'postgresql'):
            # Bloquear catálogo antes de remover associações, como o pagamento.
            stmt = stmt.with_for_update()
        res = await db.execute(stmt)
        produto = res.scalars().first()
        if produto:
            await db.delete(produto)
            await db.commit()
            return RedirectResponse(url="/produtos?msg=excluido", status_code=303)
        return RedirectResponse(url="/produtos?erro=Não+encontrado", status_code=303)
    except Exception as e:
        await db.rollback()
        return RedirectResponse(url=f"/produtos?erro={quote_plus(str(e))}", status_code=303)


# =============================================================================
# BARBEIROS ✂️
# =============================================================================


@router.get("/cadastrar-barbeiro", response_class=HTMLResponse)
async def listar_barbeiros(request: Request, db: AsyncSession = Depends(get_db)):
    if not has_management_access(request):
        return RedirectResponse(
            url="/login?erro=Acesso+restrito+apenas+para+Administradores",
            status_code=303,
        )

    stmt = select(Barbeiro).order_by(Barbeiro.nome)
    res = await db.execute(stmt)
    barbeiros = res.scalars().all()

    return templates.TemplateResponse(
        "admin/barbeiros.html",
        {
            "request": request,
            "barbeiros": barbeiros,
            "msg": request.query_params.get("msg"),
            "erro": request.query_params.get("erro"),
        },
    )


@router.post("/cadastrar-barbeiro/salvar")
async def salvar_barbeiro(request: Request, db: AsyncSession = Depends(get_db)):
    if not has_management_access(request):
        return RedirectResponse(url="/login?erro=Acesso+negado", status_code=303)

    form = await request.form()
    id_barbeiro = form.get("id_barbeiro")

    try:
        nome = (form.get("nome") or "").strip()
        if not nome:
            return RedirectResponse(url="/cadastrar-barbeiro?erro=Informe+o+nome+do+barbeiro", status_code=303)
        nome_formatado = format_name(nome)
        telefone = "".join(filter(str.isdigit, form.get("telefone", "")))
        if not telefone:
            return RedirectResponse(url="/cadastrar-barbeiro?erro=Informe+o+telefone+do+barbeiro", status_code=303)
        if id_barbeiro:
            stmt = select(Barbeiro).where(Barbeiro.id == int(id_barbeiro))
            res = await db.execute(stmt)
            barbeiro = res.scalars().first()
            if barbeiro:
                barbeiro.nome = nome_formatado
                barbeiro.telefone = telefone
        else:
            stmt_check = select(Barbeiro).where(Barbeiro.telefone == telefone)
            if (await db.execute(stmt_check)).scalars().first():
                return RedirectResponse(
                    url="/cadastrar-barbeiro?erro=Telefone+já+cadastrado",
                    status_code=303,
                )
            novo_barbeiro = Barbeiro(nome=nome_formatado, telefone=telefone)
            db.add(novo_barbeiro)

        await db.commit()
        return RedirectResponse(
            url="/cadastrar-barbeiro?msg=Barbeiro+salvo+com+sucesso", status_code=303
        )
    except Exception as e:
        await db.rollback()
        return RedirectResponse(url=f"/cadastrar-barbeiro?erro={quote_plus(str(e))}", status_code=303)


@router.get("/remover-barbeiro/{barbeiro_id}")
async def confirmar_barbeiro_id(barbeiro_id: int, request: Request, db: AsyncSession = Depends(get_db)):
    if not has_management_access(request):
        return RedirectResponse(url="/login?erro=Acesso+negado", status_code=303)
    registro = await db.scalar(select(Barbeiro).where(Barbeiro.id == barbeiro_id))
    if registro is None:
        return RedirectResponse(url="/cadastrar-barbeiro?erro=Não+encontrado", status_code=303)
    return confirmar_exclusao(request, titulo="Remover barbeiro",
        descricao=f"Confirmar a exclusão de {registro.nome}?", cancelar_url="/cadastrar-barbeiro")


@router.post("/remover-barbeiro/{barbeiro_id}")
async def remover_barbeiro(barbeiro_id: int, request: Request, db: AsyncSession = Depends(get_db)):
    if not has_management_access(request):
        return RedirectResponse(url="/login?erro=Acesso+negado", status_code=303)

    await validar_exclusao(request)
    try:
        await proteger_exclusao_catalogo(request,db,'BARBEIRO',barbeiro_id)
    except ValueError:
        await db.rollback()
        return RedirectResponse(url='/cadastrar-barbeiro?erro=Há+atendimento+futuro+ou+configuração+incompleta',status_code=303)

    try:
        stmt = select(Barbeiro).where(Barbeiro.id == barbeiro_id)
        res = await db.execute(stmt)
        barbeiro = res.scalars().first()

        if barbeiro:
            await db.delete(barbeiro)
            await db.commit()
            return RedirectResponse(url="/cadastrar-barbeiro?msg=Barbeiro+removido", status_code=303)

        return RedirectResponse(url="/cadastrar-barbeiro?erro=Não+encontrado", status_code=303)
    except IntegrityError:
        await db.rollback()
        return RedirectResponse(
            url="/cadastrar-barbeiro?erro=Barbeiro+possui+agendamentos+vinculados",
            status_code=303,
        )
    except Exception:
        await db.rollback()
        return RedirectResponse(
            url="/cadastrar-barbeiro?erro=Não+foi+possível+remover+o+barbeiro",
            status_code=303,
        )
