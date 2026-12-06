"""Política pura de avisos; sem relógio implícito, banco ou transporte."""
from datetime import datetime, time, timedelta, timezone
import re
import pytz

FUSO=pytz.timezone('America/Sao_Paulo')
TEXTO_VERSAO='1'
TEXTO_ACEITE=('Quero receber avisos de promoções desta barbearia pelo WhatsApp. '
    'Posso cancelar a qualquer momento pelo link das mensagens ou nas minhas preferências.')

def telefone_canonico(valor):
    if not isinstance(valor,str) or not re.fullmatch(r'[0-9+ ()-]+',valor):return None
    n=re.sub(r'[^0-9]','',valor)
    if len(n) in (10,11):n='55'+n
    return n if re.fullmatch(r'55[1-9]{2}(?:9[0-9]{8}|[2-5][0-9]{7})',n) else None

def utc(valor):
    if not isinstance(valor,datetime) or valor.tzinfo is None or valor.utcoffset() is None:
        raise ValueError('Instante UTC explícito obrigatório.')
    return valor.astimezone(timezone.utc)

def janela(agora):return time(9)<=utc(agora).astimezone(FUSO).time().replace(tzinfo=None)<time(19)

def proxima_janela(agora):
    local=utc(agora).astimezone(FUSO)
    if janela(agora):return utc(agora)
    dia=local.date()+timedelta(days=1 if local.hour>=19 else 0)
    return FUSO.localize(datetime.combine(dia,time(9))).astimezone(timezone.utc)

def validade(regra,agora):
    fim=utc(agora)+timedelta(hours=24)
    if regra.data_fim:
        fim=min(fim,FUSO.localize(datetime.combine(regra.data_fim,time.max)).astimezone(timezone.utc))
    return fim

def mensagem(regra,servicos,profissionais,base_url,link='[link individual de descadastro]'):
    if regra.tipo_alvo not in ('SERVICO','COMBO'):return ''
    clean=lambda s:' '.join(s.split())
    nomes=' + '.join(clean(servicos[i]) for i in regra.servico_ids)
    combo=regra.tipo_alvo=='COMBO';alvo='combo' if combo else 'serviço'
    moeda=lambda v:'R$ '+format(v,'.2f').replace('.',',')
    if regra.tipo_desconto=='PRECO_FIXO':beneficio=f'{alvo} por {moeda(regra.valor_beneficio)}'
    elif regra.tipo_desconto=='PERCENTUAL':
        pct=format(regra.valor_beneficio,'.2f').rstrip('0').rstrip('.').replace('.',',')
        beneficio=f'{pct}% de desconto no {alvo}'
    else:beneficio=f'{moeda(regra.valor_beneficio)} de desconto no {alvo}, limitado ao valor bruto'
    ini,fim=regra.data_inicio,regra.data_fim
    datas=(f'de {ini:%d/%m/%Y} até {fim:%d/%m/%Y} (inclusive)' if ini and fim else
        f'a partir de {ini:%d/%m/%Y} (inclusive)' if ini else f'até {fim:%d/%m/%Y} (inclusive)' if fim
        else 'sem limite de datas da promoção')
    dias=('segunda-feira','terça-feira','quarta-feira','quinta-feira','sexta-feira','sábado','domingo')
    dias=', '.join(dias[d] for d in regra.dias_semana) if regra.dias_semana else 'todos os dias, conforme disponibilidade'
    ini,fim=regra.hora_inicio,regra.hora_fim
    horas=(f'{ini:%H:%M} até {fim:%H:%M}' if ini and fim else f'a partir de {ini:%H:%M}' if ini
        else f'até {fim:%H:%M}' if fim else 'sem restrição da promoção, conforme expediente e disponibilidade')
    profs=('todos os profissionais, conforme disponibilidade' if regra.escopo_barbeiros=='TODOS'
        else ', '.join(clean(profissionais[i]) for i in regra.barbeiro_ids))
    texto='\n'.join([f'Oferta: {clean(regra.titulo)}',
        ('Combo: '+nomes+' (selecionar todos juntos)') if combo else 'Serviço: '+nomes,
        'Benefício: '+beneficio,'Datas de atendimento: '+datas,'Dias: '+dias,
        'Horários de atendimento: '+horas+' (America/Sao_Paulo)','Profissionais: '+profs,
        f'Para aproveitar: acesse {base_url}/cliente e selecione os serviços, data, horário e profissional elegíveis. Confira e confirme a cotação.',
        'Sujeito à disponibilidade. O preço é garantido somente na reserva confirmada.',
        f'Não quer receber ofertas? Acesse {link} e confirme.'])
    if len(texto)>6000:raise ValueError('Condições extensas demais para o aviso; nenhuma condição foi truncada.')
    return texto
