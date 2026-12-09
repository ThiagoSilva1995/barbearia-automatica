# app/utils/horarios.py
from datetime import datetime, time, date, timedelta
import pytz
from sqlalchemy import select
from typing import List, Tuple, Optional

from app.models.bloqueio import BloqueioHorario
from app.models import Agendamento
from app.utils.intervalos_agenda import buscar_ocupacoes_intervalo

tz_br = pytz.timezone("America/Sao_Paulo")

# =============================================================================
# CONFIGURAÇÕES PADRÃO
# =============================================================================
DEFAULT_HORARIOS = {
    "inicio_m": time(8, 30),
    "fim_m": time(12, 0),
    "inicio_t": time(14, 0),
    "fim_t": time(18, 30),
}

# =============================================================================
# FUNÇÕES AUXILIARES INTERNAS
# =============================================================================


def _parse_horario_config(valor: str, padrao: time) -> time:
    """Converte string de horário para objeto time, usando padrão se falhar."""
    if not valor:
        return padrao
    try:
        return datetime.strptime(valor, "%H:%M").time()
    except Exception:
        return padrao


def _gerar_periodo_slots(data_alvo: date, inicio: time, fim: time, passo_minutos: int) -> List[str]:
    """Gera lista de strings de horário (HH:MM) entre início e fim."""
    slots = []
    if inicio >= fim:
        return slots

    atual = datetime.combine(data_alvo, inicio)
    fim_dt = datetime.combine(data_alvo, fim)

    # ✅ CORREÇÃO: Usar < em vez de <= para NÃO gerar o slot exato de fechamento
    # Ex: Se fecha às 12:00, não gera o slot "12:00" pois um agendamento
    # começando nesse horário ultrapassaria o fechamento
    while atual < fim_dt:
        slots.append(atual.strftime("%H:%M"))
        atual += timedelta(minutes=passo_minutos)

    return slots


def _calcular_minutos(hora: time) -> int:
    """Converte objeto time para minutos totais do dia."""
    return hora.hour * 60 + hora.minute


def _verificar_sobreposição(
    min_inicio_novo: int, min_fim_novo: int, min_inicio_occ: int, min_fim_occ: int
) -> bool:
    """Verifica se dois intervalos de tempo se sobrepõem."""
    return min_inicio_novo < min_fim_occ and min_fim_novo > min_inicio_occ


# =============================================================================
# FUNÇÕES PÚBLICAS DE GERAÇÃO DE SLOTS
# =============================================================================
# app/utils/horarios.py


async def _obter_periodos_funcionamento(db, config, data_alvo: date):
    """Resolve expediente e exceções da data para consulta e confirmação."""
    inicio_m = _parse_horario_config(getattr(config, "horario_inicio_manha", None), DEFAULT_HORARIOS["inicio_m"])
    fim_m = _parse_horario_config(getattr(config, "horario_fim_manha", None), DEFAULT_HORARIOS["fim_m"])
    inicio_t = _parse_horario_config(getattr(config, "horario_inicio_tarde", None), DEFAULT_HORARIOS["inicio_t"])
    fim_t = _parse_horario_config(getattr(config, "horario_fim_tarde", None), DEFAULT_HORARIOS["fim_t"])
    bloqueio = (await db.execute(select(BloqueioHorario).where(
        BloqueioHorario.data == data_alvo))).scalars().first()

    if bloqueio:
        if bloqueio.tipo == "FECHADO":
            return []
        if bloqueio.tipo == "SO_MANHA":
            inicio_t, fim_t = None, None
        elif bloqueio.tipo == "SO_TARDE":
            inicio_m, fim_m = None, None
        elif bloqueio.tipo == "PERSONALIZADO":
            inicio_m = bloqueio.horario_inicio_manha
            fim_m = bloqueio.horario_fim_manha
            inicio_t = bloqueio.horario_inicio_tarde
            fim_t = bloqueio.horario_fim_tarde
    else:
        if data_alvo.weekday() == 6:
            return []
        if data_alvo.weekday() == 5:
            fim_m = min(fim_m, time(12))
            inicio_t, fim_t = None, None

    periodos = []
    for inicio, fim in ((inicio_m, fim_m), (inicio_t, fim_t)):
        if isinstance(inicio, str):
            inicio = _parse_horario_config(inicio, None)
        if isinstance(fim, str):
            fim = _parse_horario_config(fim, None)
        if inicio and fim and inicio < fim:
            periodos.append((inicio, fim))
    return periodos


def _slots_dos_periodos(data_alvo, periodos, passo_minutos=10):
    agora = datetime.now(tz_br).replace(tzinfo=None)
    if data_alvo < agora.date():
        return []
    return [slot for inicio, fim in periodos
            for slot in _gerar_periodo_slots(data_alvo, inicio, fim, passo_minutos)
            if datetime.combine(data_alvo, time.fromisoformat(slot)) > agora]


async def gerar_slots_disponiveis(
    db, config, data_alvo: date, passo_minutos: int = 10
) -> List[str]:
    """Gera slots futuros do expediente efetivo da data."""
    periodos = await _obter_periodos_funcionamento(db, config, data_alvo)
    return _slots_dos_periodos(data_alvo, periodos, passo_minutos)


async def gerar_horarios_livres_cliente(
    db, config, data_alvo: date, duracao_necessaria: int,
    barbeiro_id: Optional[int] = None, exclude_id: Optional[int] = None,
    hora_candidata: Optional[time] = None,
    *, sem_buffer_ids: Optional[set[int]] = None,
) -> List[str]:
    """Aplica as mesmas regras à lista pública e ao horário recebido ao salvar.

    A confirmação aceita horários válidos fora da grade visual de dez minutos,
    preservando os horários recebidos pela API. O intervalo entre clientes é 10min,
    exceto contra agendamentos irmãos explícitos em `sem_buffer_ids` (mesmo grupo
    familiar), que exigem apenas ausência de sobreposição real (gap 0).
    """
    periodos = await _obter_periodos_funcionamento(db, config, data_alvo)
    if not periodos or duracao_necessaria <= 0:
        return []
    if hora_candidata is None:
        horarios = [time.fromisoformat(slot) for slot in _slots_dos_periodos(data_alvo, periodos)]
    else:
        horarios = [hora_candidata]
    if not horarios:
        return []
    inicio_consulta = min(datetime.combine(data_alvo, hora) for hora in horarios)
    fim_consulta = max(datetime.combine(data_alvo, hora) for hora in horarios) + timedelta(minutes=duracao_necessaria)
    usar_sem_buffer = bool(sem_buffer_ids)
    ocupados = await buscar_ocupacoes_intervalo(
        db, inicio_consulta, fim_consulta, barbeiro_id, exclude_id,
        buffer=10, incluir_id=usar_sem_buffer)
    agora = datetime.now(tz_br).replace(tzinfo=None)
    intervalo = timedelta(minutes=10)
    zero = timedelta(0)
    livres = []
    for hora in horarios:
        inicio = datetime.combine(data_alvo, hora)
        fim = inicio + timedelta(minutes=duracao_necessaria)
        if inicio <= agora:
            continue
        if not any(datetime.combine(data_alvo, abertura) <= inicio
                   and fim <= datetime.combine(data_alvo, fechamento)
                   for abertura, fechamento in periodos):
            continue
        conflito = False
        if usar_sem_buffer:
            for occ_id, data_ocupada, hora_ocupada, duracao_ocupada in ocupados:
                margem = zero if occ_id in sem_buffer_ids else intervalo
                inicio_occ = datetime.combine(data_ocupada, hora_ocupada)
                fim_occ = inicio_occ + timedelta(minutes=duracao_ocupada or 30)
                if inicio < fim_occ + margem and fim + margem > inicio_occ:
                    conflito = True
                    break
        else:
            for data_ocupada, hora_ocupada, duracao_ocupada in ocupados:
                inicio_occ = datetime.combine(data_ocupada, hora_ocupada)
                fim_occ = inicio_occ + timedelta(minutes=duracao_ocupada or 30)
                if inicio < fim_occ + intervalo and fim + intervalo > inicio_occ:
                    conflito = True
                    break
        if conflito:
            continue
        livres.append(hora.strftime("%H:%M"))
    return livres


async def validar_horario_cliente(
    db, config, data: date, hora_inicio: time, duracao_minutos: int,
    barbeiro_id: int, exclude_id: Optional[int] = None,
    *, sem_buffer_ids: Optional[set[int]] = None,
) -> None:
    livres = await gerar_horarios_livres_cliente(
        db, config, data, duracao_minutos, barbeiro_id, exclude_id,
        hora_candidata=hora_inicio, sem_buffer_ids=sem_buffer_ids)
    if not livres:
        raise ValueError(
            "Horário indisponível: verifique expediente, bloqueios, duração e intervalo entre atendimentos."
        )


def filtrar_conflitos(
    slots_gerados: List[str],
    agendamentos_ocupados: List[Tuple[time, int]],
    duracao_necessaria: int,
    buffer: int = 10,
    horario_fim_manha: time = None,
    horario_inicio_tarde: time = None,
    horario_fim_tarde: time = None,
    horario_fechamento: time = None,  # Depreciado, mantido para compatibilidade
) -> List[str]:
    """
    Filtra slots que colidem com agendamentos existentes.
    
    ✅ CORREÇÃO CRÍTICA: Valida se o agendamento ultrapassa o horário de fechamento
    considerando os DOIS períodos (manhã e tarde) separadamente.
    
    Ex: Se manhã fecha às 12:00 e serviço dura 55min, o último slot da manhã
    será 11:05 (11:05 + 55 = 12:00). Slots como 11:50 + 55min = 12:45 são bloqueados
    pois ultrapassam o fechamento da manhã (12:00).
    """
    horarios_livres = []
    tempo_total = duracao_necessaria + buffer
    
    # Converter horários de fechamento para minutos
    min_fim_manha = None
    if horario_fim_manha:
        min_fim_manha = _calcular_minutos(horario_fim_manha)
    
    min_inicio_tarde = None
    if horario_inicio_tarde:
        min_inicio_tarde = _calcular_minutos(horario_inicio_tarde)
    
    min_fim_tarde = None
    if horario_fim_tarde:
        min_fim_tarde = _calcular_minutos(horario_fim_tarde)

    for h_str in slots_gerados:
        h_time = datetime.strptime(h_str, "%H:%M").time()
        min_inicio_novo = _calcular_minutos(h_time)
        
        # ✅ CORREÇÃO CRÍTICA: Separa duração do serviço do tempo total (com buffer)
        # - Para validar contra FECHAMENTO: usa APENAS duração do serviço (sem buffer)
        # - Para validar contra OUTROS AGENDAMENTOS: usa duração + buffer
        min_fim_servico = min_inicio_novo + duracao_necessaria  # Sem buffer (para fechamento)
        min_fim_com_buffer = min_inicio_novo + tempo_total     # Com buffer (para conflitos)

        # ✅ VALIDAÇÃO INTELIGENTE: Determinar em qual período o slot está
        # e usar o fechamento correto de cada período
        min_fechamento = None
        
        # Se houver parâmetro antigo (compatibilidade), usa ele
        if horario_fechamento is not None:
            min_fechamento = _calcular_minutos(horario_fechamento)
        else:
            # Nova lógica: validar baseado no período do slot
            if min_inicio_tarde is not None:
                # Tem tarde configurada - verificar se slot é manhã ou tarde
                if min_inicio_novo < min_inicio_tarde:
                    # Slot é da MANHÃ → usar fechamento da manhã
                    min_fechamento = min_fim_manha
                else:
                    # Slot é da TARDE → usar fechamento da tarde
                    min_fechamento = min_fim_tarde
            else:
                # Só tem manhã (ex: sábado) → usar fechamento da manhã
                min_fechamento = min_fim_manha

        # ✅ VALIDAÇÃO: Verificar se ultrapassa o horário de fechamento
        # IMPORTANTE: Usa min_fim_servico (SEM buffer) pois o buffer não se aplica ao fechamento
        if min_fechamento is not None and min_fim_servico > min_fechamento:
            continue  # Pula este slot pois ultrapassa o fechamento

        esta_livre = True

        for occ_hora, occ_duracao in agendamentos_ocupados:
            dur_real = occ_duracao if occ_duracao else 30
            min_inicio_occ = _calcular_minutos(occ_hora)
            min_fim_occ = min_inicio_occ + dur_real + buffer

            # ✅ Usa min_fim_com_buffer (com buffer) para verificar conflitos com outros agendamentos
            if _verificar_sobreposição(min_inicio_novo, min_fim_com_buffer, min_inicio_occ, min_fim_occ):
                esta_livre = False
                break

        if esta_livre:
            horarios_livres.append(h_str)

    return horarios_livres


async def validar_horario_funcionamento(
    data: date,
    hora_inicio: time,
    duracao_minutos: int,
    config,
    tolerancia_minutos: int = 5,
) -> None:
    """
    Valida se um agendamento cabe no horário de funcionamento da barbearia.
    Considera os DOIS períodos (manhã e tarde) separadamente.
    
    Args:
        data: Data do agendamento
        hora_inicio: Hora de início (objeto time)
        duracao_minutos: Duração do serviço em minutos
        config: Objeto Configuracao com os horários
        tolerancia_minutos: Minutos de tolerância após o fechamento (padrão 5)
    
    Raises:
        ValueError: Se o agendamento ultrapassar o horário de funcionamento
    """
    dia_semana = data.weekday()
    
    # Domingo: sempre bloqueado
    if dia_semana == 6:
        raise ValueError("A barbearia não funciona aos domingos.")
    
    # Sábado: fecha às 12:00 (padrão)
    if dia_semana == 5:
        limite_horario = time(12, 0)
        periodo_nome = "sábado (12:00)"
    else:
        # Dias de semana: extrair horários da config
        horario_fim_manha = None
        horario_inicio_tarde = None
        horario_fim_tarde = None
        
        try:
            if config and config.horario_fim_manha:
                horario_fim_manha = datetime.strptime(config.horario_fim_manha, "%H:%M").time()
            if config and config.horario_inicio_tarde:
                horario_inicio_tarde = datetime.strptime(config.horario_inicio_tarde, "%H:%M").time()
            if config and config.horario_fim_tarde:
                horario_fim_tarde = datetime.strptime(config.horario_fim_tarde, "%H:%M").time()
        except (ValueError, TypeError):
            pass
        
        # Determinar em qual período o slot está
        min_inicio = _calcular_minutos(hora_inicio)
        min_inicio_tarde = _calcular_minutos(horario_inicio_tarde) if horario_inicio_tarde else None
        
        if min_inicio_tarde is not None and min_inicio < min_inicio_tarde:
            # Slot é da MANHÃ → usar fechamento da manhã
            limite_horario = horario_fim_manha or time(12, 0)
            periodo_nome = f"da manhã ({limite_horario.strftime('%H:%M')})"
        else:
            # Slot é da TARDE → usar fechamento da tarde
            limite_horario = horario_fim_tarde or time(18, 30)
            periodo_nome = f"da tarde ({limite_horario.strftime('%H:%M')})"
    
    # Calcular horário de término do agendamento
    dt_inicio = datetime.combine(data, hora_inicio)
    dt_fim = dt_inicio + timedelta(minutes=duracao_minutos)
    
    # Aplicar tolerância
    limite_com_tolerancia_dt = datetime.combine(data, limite_horario) + timedelta(
        minutes=tolerancia_minutos
    )
    
    if dt_fim > limite_com_tolerancia_dt:
        raise ValueError(
            f"Este serviço de {duracao_minutos} minutos ultrapassa o horário {periodo_nome}. Escolha um horário mais cedo."
        )


async def gerar_slots_admin(
    db,
    data_alvo: date,
    passo_minutos: int = 10,
    duracao_necessaria: int = 30,
    buffer: int = 10,
    barbeiro_id: Optional[int] = None,
    exclude_id: Optional[int] = None,
    horario_limite: time = time(23, 0),
) -> List[str]:
    """
    Gera horários para ADMIN sem restrição de horário de funcionamento.
    Gera slots das 00:00 às 23:00 com passo configurável, validando apenas
    conflitos com agendamentos existentes (não aplica regras de fechamento).
    
    Args:
        passo_minutos: Intervalo entre slots (padrão 10min)
        duracao_necessaria: Duração do serviço em minutos (para validar conflitos)
        buffer: Minutos de buffer entre agendamentos (limpeza)
        barbeiro_id: Se fornecido, filtra conflitos apenas desse barbeiro
        exclude_id: ID de agendamento a ser ignorado no cálculo de conflitos (útil em edições)
        horario_limite: Último início candidato (padrão 23:00, preservado nos usos existentes)
    """
    # 1. Gerar os slots do dia até o último início solicitado.
    slots_gerados = []
    inicio_dia = datetime.combine(data_alvo, time(0, 0))
    fim_dia = datetime.combine(data_alvo, horario_limite)

    atual = inicio_dia
    while atual <= fim_dia:
        slots_gerados.append(atual.strftime("%H:%M"))
        atual += timedelta(minutes=passo_minutos)

    # Inclui ocupações de outras datas que podem atingir algum slot candidato.
    fim_consulta = fim_dia + timedelta(minutes=duracao_necessaria)
    ocupados = await buscar_ocupacoes_intervalo(
        db, inicio_dia, fim_consulta, barbeiro_id, exclude_id, buffer)
    intervalo = timedelta(minutes=buffer)
    horarios_livres = []
    for slot in slots_gerados:
        inicio = datetime.combine(data_alvo, time.fromisoformat(slot))
        fim = inicio + timedelta(minutes=duracao_necessaria)
        if any(inicio < datetime.combine(data_ocupada, hora_ocupada.replace(second=0, microsecond=0))
               + timedelta(minutes=duracao_ocupada or 30) + intervalo
               and fim + intervalo > datetime.combine(data_ocupada, hora_ocupada.replace(second=0, microsecond=0))
               for data_ocupada, hora_ocupada, duracao_ocupada in ocupados):
            continue
        horarios_livres.append(slot)
    return horarios_livres
