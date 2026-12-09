"""Endpoints opcionais, montados só explicitamente. Não registrados em main."""
import hmac
import secrets
from fastapi import APIRouter,Depends,Request,HTTPException
from fastapi.responses import JSONResponse,RedirectResponse
from fastapi.templating import Jinja2Templates
from app.database import get_db
from app.core.cliente_auth import require_cliente_api
from app.services.ofertas_whatsapp_service import ErroOfertas
from app.services.ofertas_whatsapp_politica import TEXTO_ACEITE,TEXTO_VERSAO
from app.models.ofertas_whatsapp import DesafioOferta
from app.services.resultado_whatsapp import ResultadoEnvioWhatsApp,EstadoEnvioWhatsApp

router=APIRouter()
templates=Jinja2Templates(directory='app/templates')
CABECALHOS={'Cache-Control':'no-store','Referrer-Policy':'no-referrer',
    'Content-Security-Policy':"default-src 'none'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"}
CABECALHOS_PREFERENCIAS_HTML={'Cache-Control':'no-store','Referrer-Policy':'no-referrer',
    'Content-Security-Policy':"default-src 'none'; style-src 'self'; img-src 'self' data:; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"}
MENSAGENS_PREFERENCIAS={
    'codigo_enviado':'Enviamos um código de 6 dígitos para o seu WhatsApp cadastrado. Digite o código abaixo para confirmar (válido por 5 minutos).',
    'autorizado':'Pronto! Seu número foi confirmado e você passou a receber avisos de promoções pelo WhatsApp.',
    'revogado':'Pronto! Você não receberá mais avisos promocionais pelo WhatsApp. Seus agendamentos continuam normais.',
}

def _prefere_html(request):
    accept=request.headers.get('accept','')
    if not accept or 'text/html' not in accept.lower():
        return False
    q_html=None;q_json=None
    for parte in accept.split(','):
        itens=[p.strip() for p in parte.strip().split(';') if p.strip()]
        if not itens:continue
        tipo=itens[0].lower()
        peso=1.0
        for param in itens[1:]:
            if param.lower().startswith('q='):
                try:peso=float(param.split('=',1)[1])
                except ValueError:peso=0.0
        if tipo=='text/html':q_html=max(q_html or 0.0,peso)
        elif tipo=='application/json':q_json=max(q_json or 0.0,peso)
    if q_html is None or q_html<=0.0:return False
    if q_json is None:return True
    return q_html>q_json

def adaptador(request):
    obj=getattr(request.app.state,'promocoes_avisos',None)
    if obj is None:raise HTTPException(404,'Recurso indisponível.')
    return obj

def token(request):
    valor=request.session.get('ofertas_csrf_token')
    if not isinstance(valor,str) or len(valor)<32:
        valor=secrets.token_urlsafe(32);request.session['ofertas_csrf_token']=valor
    return valor

def sessao(request):
    valor=request.session.get('ofertas_sessao_nonce')
    if not isinstance(valor,str) or len(valor)<32:
        valor=secrets.token_urlsafe(32);request.session['ofertas_sessao_nonce']=valor
    return valor

def csrf(request,form):
    expected=request.session.get('ofertas_csrf_token');received=form.get('csrf_token')
    if (not isinstance(expected,str) or not isinstance(received,str) or not received.isascii()
        or not hmac.compare_digest(expected,received)):
        raise HTTPException(403,'Formulário inválido ou expirado.',headers=CABECALHOS)

def resposta(data,status=200):
    headers=dict(CABECALHOS)
    if status==429:headers['Retry-After']=str(data.get('retry_after',60))
    return JSONResponse(data,status_code=status,headers=headers)

async def falha(db,exc):
    await db.rollback()
    if isinstance(exc,ErroOfertas):return resposta({'codigo':exc.codigo,'mensagem':str(exc)},exc.status)
    return resposta({'codigo':'ofertas_indisponiveis','mensagem':'Não foi possível concluir. Tente novamente.'},503)

async def _desafio_pendente(db,obj,request,cliente_id):
    nonce=request.session.get('ofertas_desafio_id')
    if not isinstance(nonce,str) or len(nonce)!=36:
        request.session.pop('ofertas_desafio_id',None)
        return None,None
    try:
        p,d,_=await obj.preferencia(db,cliente_id)
    except ErroOfertas:
        request.session.pop('ofertas_desafio_id',None)
        return None,None
    r=await db.get(DesafioOferta,nonce)
    if (not p or not d or not r or r.preferencia_id!=p.id or r.destino_id!=d.id
        or r.geracao!=d.geracao or r.sessao_digest!=obj.digest(sessao(request))
        or r.estado!='pendente' or r.expira_em<=obj.agora()):
        request.session.pop('ofertas_desafio_id',None)
        return None,None
    return r.id,r.expira_em.isoformat()

async def _render_preferencias_html(request,db,obj,cliente_id,*,status=200,erro=None,codigo_erro=None,msg_codigo=None,extra_headers=None):
    try:
        data=await obj.contexto(db,cliente_id)
    except ErroOfertas as exc:
        data=dict(estado=exc.codigo,telefone_mascarado='',texto_aceite=TEXTO_ACEITE,
            texto_versao=TEXTO_VERSAO,verificacao_disponivel=False)
        if not erro:erro=str(exc);codigo_erro=exc.codigo
    desafio_id,desafio_expira_em=await _desafio_pendente(db,obj,request,cliente_id)
    msg_chave=msg_codigo if msg_codigo in MENSAGENS_PREFERENCIAS else None
    data.update(
        csrf_token=token(request),
        desafio_id=desafio_id,
        desafio_expira_em=desafio_expira_em,
        msg_codigo=msg_chave,
        msg_sucesso=MENSAGENS_PREFERENCIAS.get(msg_chave),
        erro=erro,
        codigo_erro=codigo_erro,
    )
    sessao(request)
    headers=dict(CABECALHOS_PREFERENCIAS_HTML)
    if extra_headers:headers.update(extra_headers)
    return templates.TemplateResponse('cliente/preferencias_ofertas.html',{'request':request,**data},status_code=status,headers=headers)

@router.get('/cliente/preferencias/ofertas')
async def preferencias(request:Request,cliente_id:int=Depends(require_cliente_api),db=Depends(get_db)):
    obj=adaptador(request)
    if _prefere_html(request):
        try:
            return await _render_preferencias_html(request,db,obj,cliente_id,msg_codigo=request.query_params.get('msg'))
        except Exception as exc:
            await db.rollback()
            return await falha(db,exc)
    try:
        data=await obj.contexto(db,cliente_id)
        desafio_id,desafio_expira_em=await _desafio_pendente(db,obj,request,cliente_id)
    except Exception as exc:return await falha(db,exc)
    data['csrf_token']=token(request);sessao(request)
    data['desafio_id']=desafio_id;data['desafio_expira_em']=desafio_expira_em
    return resposta(data)

@router.post('/cliente/preferencias/ofertas/verificar-posse')
async def verificar_posse(request:Request,cliente_id:int=Depends(require_cliente_api),db=Depends(get_db)):
    form=await request.form();csrf(request,form);obj=adaptador(request);quer_html=_prefere_html(request)
    try:
        data,status,envio=await obj.solicitar_codigo(db,cliente_id,sessao=sessao(request),
            origem=request.client.host if request.client else 'desconhecida',aceite=form.get('ofertas_aceite'),
            texto_versao=form.get('ofertas_texto_versao'))
        await db.commit()
        if envio:
            nonce,numero,codigo=envio
            try:resultado=await obj.enviar_codigo(numero,'Seu código para receber ofertas é '+codigo+'. Válido por 5 minutos.')
            except Exception:resultado=None
            if not isinstance(resultado,ResultadoEnvioWhatsApp) or resultado.estado is not EstadoEnvioWhatsApp.ACEITO:
                row=await db.get(DesafioOferta,nonce);row.estado='incerto';await db.commit()
                request.session.pop('ofertas_desafio_id',None)
                if quer_html:
                    return await _render_preferencias_html(request,db,obj,cliente_id,status=503,
                        erro='Não foi possível confirmar o envio do código.',codigo_erro='verificacao_nao_confirmada')
                return resposta({'codigo':'verificacao_nao_confirmada','mensagem':'Não foi possível confirmar o envio do código.'},503)
        if quer_html:
            if status in (200,201,202) and data.get('desafio_id'):
                request.session['ofertas_desafio_id']=data['desafio_id']
                return RedirectResponse('/cliente/preferencias/ofertas?msg=codigo_enviado',status_code=303,headers=CABECALHOS_PREFERENCIAS_HTML)
            extra={'Retry-After':str(data.get('retry_after',60))} if status==429 else None
            return await _render_preferencias_html(request,db,obj,cliente_id,status=status,
                erro=data.get('mensagem') or 'Não foi possível solicitar o código.',codigo_erro=data.get('codigo'),extra_headers=extra)
        return resposta(data,status)
    except Exception as exc:
        if quer_html:
            await db.rollback()
            if isinstance(exc,ErroOfertas):
                return await _render_preferencias_html(request,db,obj,cliente_id,status=exc.status,erro=str(exc),codigo_erro=exc.codigo)
            return await _render_preferencias_html(request,db,obj,cliente_id,status=503,
                erro='Não foi possível concluir. Tente novamente.',codigo_erro='ofertas_indisponiveis')
        return await falha(db,exc)

@router.post('/cliente/preferencias/ofertas/confirmar-posse')
async def confirmar_posse(request:Request,cliente_id:int=Depends(require_cliente_api),db=Depends(get_db)):
    form=await request.form();csrf(request,form);obj=adaptador(request);quer_html=_prefere_html(request)
    nonce=form.get('desafio_id') or (request.session.get('ofertas_desafio_id') if quer_html else None)
    codigo_raw=form.get('codigo')
    codigo=codigo_raw.strip() if isinstance(codigo_raw,str) else codigo_raw
    try:
        data,status=await obj.confirmar_codigo(db,cliente_id,sessao=sessao(request),nonce=nonce,codigo=codigo)
        await db.commit()  # Erros/expiração/tentativas também são duráveis.
        if status==200 and data.get('estado')=='ativo':
            request.session.pop('ofertas_desafio_id',None)
            if quer_html:
                return RedirectResponse('/cliente/preferencias/ofertas?msg=autorizado',status_code=303,headers=CABECALHOS_PREFERENCIAS_HTML)
            return resposta(data,status)
        if quer_html:
            row=await db.get(DesafioOferta,nonce) if isinstance(nonce,str) and len(nonce)==36 else None
            try:pref_atual,_,_=await obj.preferencia(db,cliente_id)
            except ErroOfertas:pref_atual=None
            pertence=(row is not None and pref_atual is not None
                and row.preferencia_id==pref_atual.id and row.sessao_digest==obj.digest(sessao(request)))
            agora=obj.agora()
            if pertence and row.estado=='pendente' and row.expira_em>agora:
                request.session['ofertas_desafio_id']=row.id
                restantes=max(0,5-row.tentativas)
                codigo_erro='codigo_incorreto'
                erro_msg=f'Código incorreto. Tente novamente (restam {restantes} {"tentativa" if restantes==1 else "tentativas"}).'
            elif pertence and (row.estado=='expirado' or row.expira_em<=agora):
                request.session.pop('ofertas_desafio_id',None)
                codigo_erro='desafio_expirado'
                erro_msg='O código expirou. Solicite um novo código para confirmar.'
            elif pertence and row.estado=='bloqueado':
                request.session.pop('ofertas_desafio_id',None)
                codigo_erro='tentativas_esgotadas'
                erro_msg='Limite de tentativas atingido para este código. Solicite um novo código.'
            else:
                request.session.pop('ofertas_desafio_id',None)
                codigo_erro='desafio_invalido'
                erro_msg='Este código não é mais válido. Solicite um novo código.'
            return await _render_preferencias_html(request,db,obj,cliente_id,status=status,erro=erro_msg,codigo_erro=codigo_erro)
        return resposta(data,status)
    except Exception as exc:
        if quer_html:
            await db.rollback()
            if isinstance(exc,ErroOfertas):
                return await _render_preferencias_html(request,db,obj,cliente_id,status=exc.status,erro=str(exc),codigo_erro=exc.codigo)
            return await _render_preferencias_html(request,db,obj,cliente_id,status=503,
                erro='Não foi possível concluir. Tente novamente.',codigo_erro='ofertas_indisponiveis')
        return await falha(db,exc)

@router.post('/cliente/preferencias/ofertas')
async def revogar_preferencia(request:Request,cliente_id:int=Depends(require_cliente_api),db=Depends(get_db)):
    form=await request.form();csrf(request,form);obj=adaptador(request);quer_html=_prefere_html(request)
    if form.get('acao')!='revogar':
        if quer_html:
            return await _render_preferencias_html(request,db,obj,cliente_id,status=400,
                erro='Ação inválida.',codigo_erro='acao_invalida')
        return resposta({'codigo':'acao_invalida'},400)
    try:
        await obj.revogar_cliente(db,cliente_id);await db.commit()
        request.session.pop('ofertas_desafio_id',None)
    except Exception as exc:
        if quer_html:
            await db.rollback()
            if isinstance(exc,ErroOfertas):
                return await _render_preferencias_html(request,db,obj,cliente_id,status=exc.status,erro=str(exc),codigo_erro=exc.codigo)
            return await _render_preferencias_html(request,db,obj,cliente_id,status=503,
                erro='Não foi possível concluir. Tente novamente.',codigo_erro='ofertas_indisponiveis')
        return await falha(db,exc)
    if quer_html:
        return RedirectResponse('/cliente/preferencias/ofertas?msg=revogado',status_code=303,headers=CABECALHOS_PREFERENCIAS_HTML)
    return RedirectResponse('/cliente/preferencias/ofertas',status_code=303,headers=CABECALHOS)

@router.get('/ofertas/descadastro/{valor}')
async def confirmar_descadastro(request:Request,valor:str):
    adaptador(request)
    # Mesma resposta para token conhecido/desconhecido. GET não consulta nem altera banco.
    return templates.TemplateResponse('cliente/descadastro_ofertas.html',{'request':request,'csrf_token':token(request),
        'concluido':False},headers=CABECALHOS)

@router.post('/ofertas/descadastro/{valor}')
async def descadastro(request:Request,valor:str,db=Depends(get_db)):
    form=await request.form();csrf(request,form)
    try:
        await adaptador(request).descadastrar(db,valor);await db.commit()
    except Exception as exc:return await falha(db,exc)
    return templates.TemplateResponse('cliente/descadastro_ofertas.html',{'request':request,'concluido':True},headers=CABECALHOS)

@router.get('/admin/promocoes/avisos/{campanha_id}/status')
async def status_avisos(request:Request,campanha_id:str,db=Depends(get_db)):
    from uuid import UUID
    if request.session.get('is_logged') is not True:
        return resposta({'codigo':'autenticacao_necessaria'},401)
    if request.session.get('user_role') not in ('admin','super_admin'):
        return resposta({'codigo':'acesso_negado'},403)
    try:
        UUID(campanha_id)
    except (ValueError,TypeError):return resposta({'codigo':'campanha_ausente'},404)
    obj=adaptador(request)
    if not hasattr(obj,'status'):return resposta({'codigo':'recurso_indisponivel'},404)
    try:return resposta(await obj.status(db,campanha_id))
    except Exception as exc:return await falha(db,exc)


class RedigirCaminhoDescadastro:
    """Redige o scope externo usado pelo access logger; router usa cópia original.

    Não substitui a validação dos logs do proxy/infraestrutura pública.
    """
    def __init__(self,app):self.app=app
    async def __call__(self,scope,receive,send):
        inner=scope
        if scope['type']=='http' and scope.get('path','').startswith('/ofertas/descadastro/'):
            inner=dict(scope)
            scope['path']='/ofertas/descadastro/[redigido]'
            scope['raw_path']=scope['path'].encode();scope['query_string']=b''
        await self.app(inner,receive,send)

def montar_ofertas(app,obj):
    # Nenhuma criação de schema, transporte, loop ou env é realizada aqui.
    app.state.promocoes_avisos=obj
    app.add_middleware(RedigirCaminhoDescadastro)
    app.include_router(router)
