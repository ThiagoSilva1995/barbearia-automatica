"""Contrato V2 puro, não montado no painel/worker V1. Sem banco, env ou transporte."""
from dataclasses import dataclass
from datetime import datetime,time,timedelta
from app.services.ofertas_whatsapp_politica import FUSO,utc

TOLERANCIA=timedelta(minutes=15)

@dataclass(frozen=True)
class AgendaAvisos:
    modalidade:str='semanal'
    pontual_em:datetime|None=None
    def __post_init__(self):
        if self.modalidade not in ('primeira_ativacao','semanal','pontual','desativado'):
            raise ValueError('Modalidade inválida.')
        if self.modalidade=='pontual':
            if self.pontual_em is None:raise ValueError('Informe data e hora do aviso.')
            instante=utc(self.pontual_em)
            if instante.second or instante.microsecond:raise ValueError('Avisos usam precisão de minuto.')
            if not janela_v2(instante):raise ValueError('Aviso pontual precisa estar entre 08:00 e 19:00.')
            object.__setattr__(self,'pontual_em',instante)
        elif self.pontual_em is not None:raise ValueError('Data/hora pontual somente na modalidade pontual.')

@dataclass(frozen=True)
class AlvoAviso:
    aviso_em:datetime
    origens:frozenset

def janela_v2(agora):
    return time(8)<=utc(agora).astimezone(FUSO).time().replace(tzinfo=None)<time(19)

def abertura_v2(agora):
    local=utc(agora).astimezone(FUSO)
    if janela_v2(agora):return utc(agora).replace(second=0,microsecond=0)
    dia=local.date()+timedelta(days=1 if local.hour>=19 else 0)
    return utc(FUSO.localize(datetime.combine(dia,time(8))))

def tem_desconto_futuro(regra,agora):
    agora=utc(agora);dia=max(agora.astimezone(FUSO).date(),regra.data_inicio or agora.astimezone(FUSO).date())
    for i in range(7):
        atual=dia+timedelta(days=i)
        if regra.data_fim and atual>regra.data_fim:break
        if regra.dias_semana and atual.weekday() not in regra.dias_semana:continue
        fim=FUSO.localize(datetime.combine(atual,regra.hora_fim or time.max))
        if utc(fim)>=agora:return True
    return False

def fim_desconto(regra):
    if regra.data_fim is None:return None
    for i in range(7):
        dia=regra.data_fim-timedelta(days=i)
        if regra.data_inicio and dia<regra.data_inicio:break
        if not regra.dias_semana or dia.weekday() in regra.dias_semana:
            return utc(FUSO.localize(datetime.combine(dia,regra.hora_fim or time.max)))
    raise ValueError('Regra não tem data elegível.')

def expira_ocorrencia(regra,aviso_em):
    fim=fim_desconto(regra)
    return min(utc(aviso_em)+timedelta(hours=24),fim) if fim else utc(aviso_em)+timedelta(hours=24)

def semana_elegivel(regra,segunda):
    for i in range(7):
        dia=segunda+timedelta(days=i)
        if regra.data_inicio and dia<regra.data_inicio:continue
        if regra.data_fim and dia>regra.data_fim:continue
        if not regra.dias_semana or dia.weekday() in regra.dias_semana:return True
    return False

def proximo_agendado(regra,agenda,agora,*,ativa=True):
    agora=utc(agora)
    if not ativa or not tem_desconto_futuro(regra,agora):return None
    if agenda.modalidade=='pontual':
        alvo=agenda.pontual_em
        return AlvoAviso(alvo,frozenset({'pontual'})) if agora<alvo+TOLERANCIA and expira_ocorrencia(regra,alvo)>max(agora,alvo) else None
    if agenda.modalidade!='semanal':return None
    local=agora.astimezone(FUSO);segunda=local.date()-timedelta(days=local.weekday())
    inicio=regra.data_inicio
    if inicio and inicio>segunda+timedelta(days=6):segunda=inicio-timedelta(days=inicio.weekday())
    for _ in range(3):
        alvo=utc(FUSO.localize(datetime.combine(segunda,time(8))))
        if agora<alvo+TOLERANCIA and semana_elegivel(regra,segunda) and expira_ocorrencia(regra,alvo)>max(alvo,agora):
            return AlvoAviso(alvo,frozenset({'semanal'}))
        segunda+=timedelta(days=7)
    return None

def devido_agendado(regra,agenda,agora,*,ativa=True):
    alvo=proximo_agendado(regra,agenda,agora,ativa=ativa)
    return alvo if alvo and alvo.aviso_em<=utc(agora) else None

def alvo_ativacao(regra,agenda,agora,*,reativacao=False):
    agora=utc(agora)
    if agenda.modalidade=='desativado' or not tem_desconto_futuro(regra,agora):return None
    if not reativacao and agenda.modalidade!='primeira_ativacao':return None
    instante=abertura_v2(agora)
    origens={'reativacao' if reativacao else 'primeira_ativacao'}
    programado=proximo_agendado(regra,agenda,instante)
    if programado and programado.aviso_em<=instante<programado.aviso_em+TOLERANCIA:
        instante=programado.aviso_em;origens.update(programado.origens)
    if expira_ocorrencia(regra,instante)<=max(instante,agora):return None
    return AlvoAviso(instante,frozenset(origens))
