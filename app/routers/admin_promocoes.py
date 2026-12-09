"""Painel opcional de promoções: não registrado em main/local_dev na Fase 1."""
from datetime import date, time
from dataclasses import replace
from decimal import Decimal, InvalidOperation
import hmac
import re
import secrets
from fastapi import APIRouter, Depends, HTTPException, Request, Query, Path
from fastapi.responses import JSONResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from app.database import get_db
from app.core.auth import require_promotions_access
from app.models import Servico, Produto, Barbeiro
from app.services.promocao_service import RegraPromocao
from app.services.promocao_admin_service import (listar_promocoes, obter_promocao, vinculos_promocoes,
    salvar_promocao, definir_estado, remover_promocao, ConflitoPromocao, regra_do_modelo)
from app.services.alerta_diario_promocoes_service import (
    gerar_banner_hoje_png,
    obter_mapa_notificar_whatsapp,
    obter_resumo_alerta_hoje,
    salvar_config_notificar_whatsapp,
)
from app.services.ofertas_whatsapp_campanhas import PreviaAviso
from app.services.ofertas_whatsapp_service import ErroOfertas

router = APIRouter(prefix='/admin/promocoes', dependencies=[Depends(require_promotions_access)])
templates = Jinja2Templates(directory='app/templates')


def _token(request):
    token = request.session.get('promocoes_csrf_token')
    if not isinstance(token, str) or not token.isascii() or len(token) < 32:
        token = secrets.token_urlsafe(32)
        request.session['promocoes_csrf_token'] = token
    return token


def _csrf(request, recebido):
    expected = request.session.get('promocoes_csrf_token')
    if (not isinstance(expected, str) or not isinstance(recebido, str) or not expected
            or not expected.isascii() or not recebido.isascii() or not hmac.compare_digest(expected, recebido)):
        raise HTTPException(403, 'Formulário inválido ou expirado. Atualize a página.')


def _inteiro(value, *, zero=False):
    if not isinstance(value, str) or not re.fullmatch(r'[0-9]{1,10}', value):
        raise ValueError('Informe uma referência inteira válida.')
    number = int(value)
    if not (0 if zero else 1) <= number <= 2147483647:
        raise ValueError('Referência fora da faixa permitida.')
    return number


def _data(value):
    if not value:
        return None
    if not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', value):
        raise ValueError('Data inválida.')
    return date.fromisoformat(value)


def _hora(value):
    if not value:
        return None
    if not re.fullmatch(r'[0-9]{2}:[0-9]{2}', value):
        raise ValueError('Horário inválido.')
    return time.fromisoformat(value)


def _alerta_diario(request):
    obj = getattr(request.app.state, 'alerta_diario_promocoes', None)
    return obj if obj else None


def _ler_notificar_whatsapp(form, *, padrao):
    vals = form.getlist('notificar_whatsapp')
    if not vals:
        return padrao
    if any(v not in ('0', '1') for v in vals):
        raise ValueError('Opção de aviso no WhatsApp inválida.')
    return vals[-1]


def _ponte(request):
    if _alerta_diario(request) is not None:
        return None
    obj=getattr(request.app.state,'promocoes_avisos',None)
    return obj if obj is not None and hasattr(obj,'antes_operacao') else None


def _prefere_json(request):
    accept = request.headers.get('accept', '')
    return 'application/json' in accept and 'text/html' not in accept


async def _pagina(request, db, *, pagina=1, editar=None, confirmar=None, erro=None, status_code=200, form=None, extra=None):
    try:
        rows, vinculos, paginacao = await listar_promocoes(db, pagina)
        escolhido = await obter_promocao(db, editar) if editar else None
        valores = {k: getattr(escolhido, k) for k in ('id', 'chave', 'versao', 'titulo', 'descricao', 'tipo_alvo',
            'tipo_desconto', 'valor_beneficio', 'ativa', 'escopo_produtos', 'escopo_barbeiros',
            'data_inicio', 'data_fim', 'hora_inicio', 'hora_fim')} if escolhido else {}
        selecionados = (await vinculos_promocoes(db, [escolhido.id])).get(escolhido.id, {}) if escolhido else {}
        alerta_diario = _alerta_diario(request)
        exibir_alerta_diario = alerta_diario is not None
        repescagem_10h_ativa = bool(getattr(request.app.state, 'alerta_diario_repescagem_10h', False))
        notificar_whatsapp_mapa = {}
        alerta_hoje_resumo = None
        if exibir_alerta_diario:
            ids_mapa = [r.id for r in rows]
            if escolhido and escolhido.id not in ids_mapa:
                ids_mapa.append(escolhido.id)
            notificar_whatsapp_mapa = await obter_mapa_notificar_whatsapp(db, ids_mapa)
            alerta_hoje_resumo = await obter_resumo_alerta_hoje(
                db,
                relogio=getattr(alerta_diario, 'relogio', None),
                incluir_repescagem_10h=repescagem_10h_ativa,
            )
        ponte=_ponte(request)
        agenda_editar=None
        if form is not None:
            valores = dict(form)
            selecionados = {k: form.getlist(k) for k in ('servico_ids', 'produto_ids', 'barbeiro_ids', 'dias_semana')}
            if exibir_alerta_diario:
                vals_notificar = form.getlist('notificar_whatsapp')
                valores['notificar_whatsapp'] = (
                    vals_notificar[-1] if vals_notificar else ('0' if form.get('id') else '1')
                )
        else:
            if exibir_alerta_diario:
                if escolhido:
                    valores['notificar_whatsapp'] = (
                        '1' if notificar_whatsapp_mapa.get(escolhido.id, True) else '0'
                    )
                else:
                    valores['ativa'] = True
                    valores['notificar_whatsapp'] = '1'
            if ponte and getattr(ponte,'politica_versao',1)==2 and escolhido:
                valores_agenda,agenda_editar=await ponte.valores_agenda_edicao(db,escolhido)
                valores.update(valores_agenda)
        selecionados = {k: {str(v) for v in values} for k, values in selecionados.items()}
        catalogo = {name: (await db.scalars(select(model).order_by(model.nome))).all()
                    for name, model in (('servicos', Servico), ('produtos', Produto), ('barbeiros', Barbeiro))}
        confirmar_obj = await obter_promocao(db, confirmar) if confirmar else None
        resultado=None
        resumos_v2={}
        if ponte and getattr(ponte,'politica_versao',1)==2:
            resumos_v2=await ponte.resumos_promocoes(db,rows,vinculos)
        if ponte and request.session.get('ofertas_resultado') and not extra:
            resultado=await ponte.status(db,request.session['ofertas_resultado'])
    except LookupError:
        raise HTTPException(404, 'Promoção não encontrada.') from None
    except Exception:
        await db.rollback()
        raise HTTPException(503, 'Não foi possível carregar o módulo de promoções.') from None
    return templates.TemplateResponse('admin/promocoes.html', {
        'request': request, 'promocoes': rows, 'vinculos': vinculos, 'paginacao': paginacao,
        'valores': valores, 'selecionados': selecionados, 'confirmar': confirmar_obj,
        'csrf_token': _token(request), 'erro': erro, 'erro_detalhe': None, 'msg': request.query_params.get('msg'),
        'alerta_resultado':resultado, 'politica_versao': getattr(ponte,'politica_versao',1) if ponte else None,
        'promocoes_avisos_v2': resumos_v2, 'avisos_agenda_editar': agenda_editar,
        'exibir_alerta_diario': exibir_alerta_diario, 'repescagem_10h_ativa': repescagem_10h_ativa,
        'notificar_whatsapp_mapa': notificar_whatsapp_mapa,
        'alerta_hoje_resumo': alerta_hoje_resumo, **catalogo, **(extra or {}),
    }, status_code=status_code)


@router.get('')
async def painel(request: Request, db=Depends(get_db), pagina: int=Query(1, ge=1, le=2147483647), editar: int|None=Query(None, gt=0, le=2147483647)):
    return await _pagina(request, db, pagina=pagina, editar=editar)


@router.get('/banner-hoje.png')
async def banner_hoje_png(request: Request, db=Depends(get_db)):
    alerta_diario = _alerta_diario(request)
    if alerta_diario is None:
        raise HTTPException(404, 'Alerta diário não habilitado.')
    try:
        resultado = await gerar_banner_hoje_png(
            db, relogio=getattr(alerta_diario, 'relogio', None)
        )
    except Exception:
        await db.rollback()
        raise HTTPException(503, 'Não foi possível gerar o banner do dia.') from None
    if resultado is None:
        raise HTTPException(404, 'Nenhuma promoção ativa para o banner de hoje.')
    png_bytes, _ = resultado
    return Response(
        content=png_bytes,
        media_type='image/png',
        headers={'Cache-Control': 'no-store'},
    )


@router.post('/salvar')
async def salvar(request: Request, db=Depends(get_db)):
    form = await request.form()
    _csrf(request, form.get('csrf_token'))
    try:
        identifier = _inteiro(form['id']) if form.get('id') else None
        versao = _inteiro(form['versao']) if identifier else None
        alvo = form.get('tipo_alvo', '')
        escopo = form.get('escopo_produtos', 'TODOS') if alvo == 'PRODUTO' else None
        def ids(campo, zero=False):
            values = form.getlist(campo)
            if len(values) > 128:
                raise ValueError('Seleção muito extensa.')
            return tuple(_inteiro(v, zero=zero) for v in values)
        if form.get('ativa', '0') not in ('0', '1'):
            raise ValueError('Estado inválido.')
        alerta_diario = _alerta_diario(request)
        notificar_whatsapp = None
        if alerta_diario is not None:
            raw_notificar = _ler_notificar_whatsapp(form, padrao='1' if identifier is None else '0')
            notificar_whatsapp = raw_notificar == '1'
        valor = form.get('valor_beneficio', '').strip()
        if ',' in valor and '.' not in valor:
            valor = valor.replace(',', '.')
        regra = RegraPromocao(id=identifier or 1, titulo=form.get('titulo', '').strip(),
            tipo_alvo=alvo, tipo_desconto=form.get('tipo_desconto', ''), valor_beneficio=Decimal(valor),
            ativa=form.get('ativa', '0') == '1', escopo_produtos=escopo,
            escopo_barbeiros=form.get('escopo_barbeiros', 'TODOS'),
            servico_ids=ids('servico_ids') if alvo in ('SERVICO', 'COMBO') else (),
            produto_ids=ids('produto_ids') if escopo == 'SELECIONADOS' else (),
            barbeiro_ids=ids('barbeiro_ids') if form.get('escopo_barbeiros') == 'SELECIONADOS' else (),
            dias_semana=ids('dias_semana', True), data_inicio=_data(form.get('data_inicio')),
            data_fim=_data(form.get('data_fim')), hora_inicio=_hora(form.get('hora_inicio')), hora_fim=_hora(form.get('hora_fim')))
        ponte=_ponte(request)
        op=await ponte.antes_operacao(request,db,regra,form,'/admin/promocoes/salvar',identifier=identifier) if ponte else None
        if op and op.get('repetida'):
            request.session['ofertas_resultado']=op['repetida'].id
            return RedirectResponse('/admin/promocoes?msg=sucesso',status_code=303)
        obj=await salvar_promocao(db, regra, identifier=identifier, chave=form.get('chave'), versao=versao, descricao=form.get('descricao'))
        if alerta_diario is not None:
            await salvar_config_notificar_whatsapp(db, obj.id, notificar_whatsapp)
        campanha=await ponte.registrar_operacao(request,db,obj,regra,op) if ponte else None
        await db.commit()
        if campanha:request.session['ofertas_resultado']=campanha.id
    except PreviaAviso as exc:
        await db.rollback()
        return await _pagina(request,db,form=exc.form if exc.form is not None else form,status_code=exc.status,
            extra={'alerta_previa':exc.previa,'alerta_codigo':exc.codigo})
    except ErroOfertas as exc:
        await db.rollback()
        if exc.status == 422 and exc.detail is not None:
            if _prefere_json(request):
                return JSONResponse({'detail': exc.detail}, status_code=422, headers={'Cache-Control': 'no-store'})
            return await _pagina(request,db,form=form,erro=exc.detail['mensagem'],status_code=422,
                extra={'erro_detalhe':exc.detail})
        return await _pagina(request,db,form=form,erro=str(exc),status_code=exc.status)
    except LookupError:
        await db.rollback(); raise HTTPException(404, 'Promoção não encontrada.') from None
    except (ValueError, InvalidOperation) as exc:
        await db.rollback()
        return await _pagina(request, db, erro=str(exc) if not isinstance(exc, InvalidOperation) else 'Valor decimal inválido.',
                             status_code=409 if isinstance(exc, ConflitoPromocao) else 400, form=form)
    except Exception:
        await db.rollback(); raise HTTPException(503, 'Não foi possível salvar a promoção.') from None
    return RedirectResponse('/admin/promocoes?msg=sucesso', status_code=303)


@router.post('/{id}/alternar')
async def alternar(request: Request, id: int=Path(..., ge=1, le=2147483647), db=Depends(get_db)):
    form=await request.form(); _csrf(request, form.get('csrf_token'))
    try:
        if form.get('ativa') not in ('0', '1'):
            raise ValueError('Informe o estado desejado.')
        ponte=_ponte(request)
        op=None;regra=None
        if ponte:
            if form['ativa']=='0' or form.get('alerta_acao')=='confirmar':await ponte.lock(db,'alternar')
            obj=await obter_promocao(db,id)
            links=(await vinculos_promocoes(db,[id]))[id]
            regra=replace(regra_do_modelo(obj,links),ativa=form['ativa']=='1')
            op=await ponte.antes_operacao(request,db,regra,form,f'/admin/promocoes/{id}/alternar',identifier=id)
            if op.get('repetida'):
                request.session['ofertas_resultado']=op['repetida'].id
                return RedirectResponse('/admin/promocoes?msg=estado',status_code=303)
        obj=await definir_estado(db, id, chave=form.get('chave'), versao=_inteiro(form.get('versao')), ativa=form['ativa']=='1')
        campanha=await ponte.registrar_operacao(request,db,obj,regra,op) if ponte else None
        await db.commit()
        if campanha:request.session['ofertas_resultado']=campanha.id
    except PreviaAviso as exc:
        await db.rollback()
        return await _pagina(request,db,form=exc.form if exc.form is not None else form,status_code=exc.status,
            extra={'alerta_previa':exc.previa,'alerta_codigo':exc.codigo})
    except ErroOfertas as exc:
        await db.rollback()
        if exc.status == 422 and exc.detail is not None:
            if _prefere_json(request):
                return JSONResponse({'detail': exc.detail}, status_code=422, headers={'Cache-Control': 'no-store'})
            return await _pagina(request,db,form=form,erro=exc.detail['mensagem'],status_code=422,
                extra={'erro_detalhe':exc.detail})
        return await _pagina(request,db,form=form,erro=str(exc),status_code=exc.status)
    except LookupError:
        await db.rollback(); raise HTTPException(404, 'Promoção não encontrada.') from None
    except ValueError as exc:
        await db.rollback()
        return await _pagina(request, db, erro=str(exc), status_code=409 if isinstance(exc, ConflitoPromocao) else 400)
    except Exception:
        await db.rollback(); raise HTTPException(503, 'Não foi possível alterar a promoção.') from None
    return RedirectResponse('/admin/promocoes?msg=estado', status_code=303)


@router.get('/remover/{id}')
async def confirmar_remocao(request: Request, id: int=Path(..., ge=1, le=2147483647), db=Depends(get_db)):
    return await _pagina(request, db, confirmar=id)


@router.post('/remover/{id}')
async def remover(request: Request, id: int=Path(..., ge=1, le=2147483647), db=Depends(get_db)):
    form=await request.form(); _csrf(request, form.get('csrf_token'))
    try:
        ponte=_ponte(request)
        if ponte:await ponte.lock(db,'remover')
        await remover_promocao(db, id, chave=form.get('chave'), versao=_inteiro(form.get('versao')))
        if ponte:await ponte.cancelar_promocao(db,form.get('chave'),motivo='promocao_removida')
        await db.commit()
    except LookupError:
        await db.rollback(); raise HTTPException(404, 'Promoção não encontrada.') from None
    except ValueError as exc:
        await db.rollback()
        return await _pagina(request, db, erro=str(exc), status_code=409 if isinstance(exc, ConflitoPromocao) else 400)
    except Exception:
        await db.rollback(); raise HTTPException(503, 'Não foi possível remover a promoção.') from None
    return RedirectResponse('/admin/promocoes?msg=removido', status_code=303)
