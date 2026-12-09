"""Hooks leves: sem import de models opcionais ou ativação automática."""
from fastapi.responses import JSONResponse

class CotacaoPendente(ValueError):
    def __init__(self, cotacao):
        super().__init__('Confira o preço atualizado e confirme novamente.')
        self.cotacao = cotacao


def resposta_cotacao(error):
    if isinstance(error, CotacaoPendente):
        return JSONResponse({'codigo': 'cotacao_desatualizada', 'mensagem': str(error),
                             'cotacao': error.cotacao}, status_code=409,
                            headers={'Cache-Control': 'no-store'})
    return None


def integracao(request, form=None):
    modulo = getattr(request.app.state, 'promocoes', None)
    return modulo.aceite(request, form) if modulo is not None else None


async def iniciar(request, db, form=None):
    aceite=integracao(request,form)
    if aceite is not None:await aceite.bloquear(db)
    return aceite


async def preparar_destino(aceite, db, *, cliente_id, barbeiro_id, data, hora, servico_ids, original=None, fila=None):
    if aceite is None:return
    from app.services.promocao_cotacao_service import Selecao
    await aceite.preparar(db,Selecao(cliente_id,barbeiro_id,data,hora,tuple(servico_ids)),original=original,fila=fila)


# Resposta de transporte exclusiva das pontes, sem alterar APIs ou outros POSTs.
def solicita_destino(request):
    import re
    if (request.method=='POST' and request.headers.get('X-Promocoes-Resposta')=='destino-v1'
            and getattr(request.app.state,'promocoes_caixa',None) is not None
            and re.fullmatch(r'/confirmar-pagamento/-?[0-9]+',request.url.path)):
        return True
    return (request.method=='POST'
        and getattr(request.app.state,'promocoes',None) is not None
        and request.headers.get('X-Promocoes-Resposta')=='destino-v1'
        and (request.url.path in ('/marcar-horario','/cliente/agendar/confirmar')
             or re.fullmatch(r'/(?:editar-agendamento|cliente/editar)/-?[0-9]+',request.url.path)
             or re.fullmatch(r'/fila-espera/confirmar/-?[0-9]+/(?:aceitar|recusar)',request.url.path)))


def destino_interno(destino):
    import re
    from urllib.parse import urlsplit
    if not isinstance(destino,str) or any(ord(c)<32 or ord(c)==127 for c in destino) or '\\' in destino:
        return False
    try:
        partes=urlsplit(destino)
    except ValueError:
        return False
    return (not partes.scheme and not partes.netloc and destino.startswith('/') and not destino.startswith('//')
        and (partes.path in ('/agendamentos','/marcar-horario','/cliente','/cliente/agendar','/cliente/meus-agendamentos','/login')
             or re.fullmatch(r'/(?:editar-agendamento|confirmar-pagamento|cliente/editar|fila-espera/confirmar)/-?[0-9]+',partes.path)))


def resposta_formulario(request,*args,**kwargs):
    from fastapi.responses import RedirectResponse
    response=RedirectResponse(*args,**kwargs)
    if response.status_code!=303 or not solicita_destino(request):
        return response
    destino=response.headers.get('location')
    headers={'Cache-Control':'no-store','Vary':'Cookie, X-Promocoes-Resposta'}
    if not destino_interno(destino):
        return JSONResponse({'codigo':'destino_indisponivel','mensagem':'Não foi possível determinar um destino interno.'},status_code=503,headers=headers)
    return JSONResponse({'codigo':'navegar','destino':destino},headers=headers)


class CotacaoCaixaPendente(ValueError):
    def __init__(self,cotacao):
        super().__init__('Confira os valores atualizados do caixa e confirme novamente.')
        self.cotacao=cotacao


class RetiradaGarantiaNegada(ValueError):
    pass


def erro_caixa(error):
    if isinstance(error,CotacaoCaixaPendente):
        return JSONResponse({'codigo':'cotacao_caixa_desatualizada','mensagem':str(error),'cotacao':error.cotacao},
                            status_code=409,headers={'Cache-Control':'no-store'})
    if isinstance(error,RetiradaGarantiaNegada):
        return JSONResponse({'codigo':'retirada_garantia_negada','mensagem':str(error)},
                            status_code=403,headers={'Cache-Control':'no-store'})
    return None


def caixa_do_request(request,form=None,*,exigir_aceite=True):
    modulo=getattr(request.app.state,'promocoes_caixa',None)
    if modulo is None:return None
    if getattr(request.app.state,'promocoes',None) is None:
        raise ValueError('Caixa de promoções indisponível: reserva garantida não está configurada.')
    return modulo.vincular(request,form,exigir_aceite=exigir_aceite)


async def proteger_exclusao_catalogo(request,db,tipo,identifier):
    if getattr(request.app.state,'promocoes_caixa',None) is None:return
    if getattr(request.app.state,'promocoes',None) is None:
        raise ValueError('Configuração de promoções incompleta; exclusão bloqueada.')
    from datetime import datetime,timezone
    from app.services.promocao_admin_service import desvincular_catalogo_sem_futuro
    await desvincular_catalogo_sem_futuro(db,tipo,identifier,agora=datetime.now(timezone.utc))
