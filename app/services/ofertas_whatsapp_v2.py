"""Integração V2 de recorrência (opt-in): agenda, prévia, pausa, reativação e status."""
from dataclasses import replace
from datetime import datetime, timedelta, timezone
import json
import re
from uuid import uuid4
import pytz
from itsdangerous import BadSignature
from starlette.datastructures import FormData
from sqlalchemy import select, update, func
from app.models.promocao import Promocao
from app.models.ofertas_whatsapp import (
    CampanhaOferta,
    PlanoAvisoOferta,
    SlotAvisoOferta,
    OcorrenciaAvisoOferta,
    ReciboOperacaoAvisoOferta,
    IntencaoEnvioOferta,
    ConsumoSlotOferta,
)
from app.services.ofertas_whatsapp_service import ErroOfertas
from app.services.ofertas_whatsapp_politica import FUSO, utc
from app.services.ofertas_whatsapp_ocorrencias import (
    TOLERANCIA,
    AgendaAvisos,
    janela_v2,
    tem_desconto_futuro,
    fim_desconto,
    expira_ocorrencia,
    proximo_agendado,
    alvo_ativacao,
)
from app.services.promocao_admin_service import obter_promocao, regra_do_modelo, vinculos_promocoes, _escrita

MODALIDADES_V2 = ('semanal', 'pontual', 'primeira_ativacao', 'desativado')
RASCUNHO_V1 = 'aguardando_primeira_ativacao'
MOTIVOS_V2 = {
    'expedicao_desligada': 'A expedição está desligada.',
    'publico_vazio': 'Não há destino com consentimento e posse verificados.',
    'publico_excedido': 'O público excede 1000 destinos; nenhum subconjunto foi selecionado.',
    'oferta_vencida': 'A oferta já venceu.',
    'sem_data_elegivel': 'Não há data elegível.',
    'sem_beneficio_efetivo': 'A regra não oferece desconto sobre o catálogo atual.',
    'sem_janela_valida': 'Não há janela de envio antes da expiração.',
    'tipo_nao_contemplado': 'Avisos disponíveis somente para serviços e combos.',
    'avisos_desativados': 'Os avisos estão desativados para esta promoção.',
    'todos_destinos_consumidos': 'Todos os destinos elegíveis já tiveram envio iniciado ou registrado nesta ocorrência.',
}
AVISO_EXPIRACAO = (
    'Avisos pendentes podem expirar antes do envio. '
    'A programação não garante recebimento e o prazo não será prorrogado.'
)
_RE_LOCAL_MINUTO = re.compile(r'^[0-9]{4}-[0-9]{2}-[0-9]{2}[T ][0-9]{2}:[0-9]{2}$')


def _erro_422(codigo: str, campo: str, mensagem: str) -> ErroOfertas:
    detail = {
        'codigo': codigo,
        'campo': campo,
        'mensagem': mensagem,
        'proximo_aviso_em': None,
    }
    return ErroOfertas(codigo, mensagem, status=422, detail=detail)


def parse_pontual_em(bruto: str) -> datetime:
    valor = bruto.strip()
    if _RE_LOCAL_MINUTO.fullmatch(valor):
        try:
            naive = datetime.strptime(valor.replace(' ', 'T'), '%Y-%m-%dT%H:%M')
            local = FUSO.localize(naive, is_dst=None)
        except (ValueError, pytz.AmbiguousTimeError, pytz.NonExistentTimeError):
            raise _erro_422(
                'horario_aviso_invalido',
                'avisos_agenda.pontual_em',
                'Informe uma data e hora válidas em America/Sao_Paulo com precisão de minuto.',
            ) from None
        instante = utc(local)
    else:
        iso = valor[:-1] + '+00:00' if valor.endswith(('Z', 'z')) else valor
        try:
            dt = datetime.fromisoformat(iso)
        except ValueError:
            raise _erro_422(
                'horario_aviso_invalido',
                'avisos_agenda.pontual_em',
                'Informe data e hora válidas (YYYY-MM-DDTHH:MM ou ISO 8601 com fuso).',
            ) from None
        if dt.tzinfo is None or dt.utcoffset() is None:
            raise _erro_422(
                'horario_aviso_invalido',
                'avisos_agenda.pontual_em',
                'Informe data e hora válidas (YYYY-MM-DDTHH:MM ou ISO 8601 com fuso).',
            )
        instante = utc(dt)
    if instante.second or instante.microsecond:
        raise _erro_422(
            'horario_aviso_invalido',
            'avisos_agenda.pontual_em',
            'O aviso pontual deve usar precisão de minuto.',
        )
    if not janela_v2(instante):
        raise _erro_422(
            'horario_aviso_fora_da_janela',
            'avisos_agenda.pontual_em',
            'O aviso pontual deve ocorrer entre 08:00 e 19:00 (America/Sao_Paulo).',
        )
    return instante


def formatar_pontual_local(pontual_em: datetime | None) -> str:
    if pontual_em is None:
        return ''
    return utc(pontual_em).astimezone(FUSO).strftime('%Y-%m-%dT%H:%M')


def dto_agenda(agenda: AgendaAvisos) -> dict:
    return {
        'modalidade': agenda.modalidade,
        'fuso': 'America/Sao_Paulo',
        'dia_semana': 0 if agenda.modalidade == 'semanal' else None,
        'hora_local': '08:00' if agenda.modalidade == 'semanal' else None,
        'pontual_em': agenda.pontual_em.isoformat() if agenda.modalidade == 'pontual' and agenda.pontual_em else None,
    }


def dto_validade_desconto(regra) -> dict:
    return {
        'data_inicio': regra.data_inicio.isoformat() if regra.data_inicio else None,
        'data_fim': regra.data_fim.isoformat() if regra.data_fim else None,
        'dias_semana': list(regra.dias_semana),
        'hora_inicio': regra.hora_inicio.strftime('%H:%M:%S') if regra.hora_inicio else None,
        'hora_fim': regra.hora_fim.strftime('%H:%M:%S') if regra.hora_fim else None,
        'fuso': 'America/Sao_Paulo',
    }


def dto_ocorrencia(slot_id, aviso_em, origens, ativacao_seq, expira_em) -> dict:
    return {
        'slot_id': slot_id,
        'aviso_em': utc(aviso_em).isoformat(),
        'origens': sorted(set(origens)),
        'ativacao_seq': ativacao_seq,
        'expira_em': utc(expira_em).isoformat(),
    }


def agenda_do_plano(plano: PlanoAvisoOferta | None) -> AgendaAvisos:
    if plano is None:
        return AgendaAvisos(modalidade='primeira_ativacao', pontual_em=None)
    pontual = utc(plano.pontual_em) if plano.pontual_em else None
    return AgendaAvisos(modalidade=plano.modalidade, pontual_em=pontual)


def extrair_agenda(form, plano: PlanoAvisoOferta | None) -> tuple[AgendaAvisos, bool]:
    m1 = (form.get('avisos_agenda.modalidade') or '').strip() if 'avisos_agenda.modalidade' in form else None
    m2 = (form.get('avisos_modalidade') or '').strip() if 'avisos_modalidade' in form else None
    if m1 and m2 and m1 != m2:
        raise _erro_422('modalidade_aviso_invalida', 'avisos_agenda.modalidade', 'Modalidade de aviso divergente.')
    modalidade = m1 or m2 or ''

    p1 = (form.get('avisos_agenda.pontual_em') or '').strip() if 'avisos_agenda.pontual_em' in form else None
    p2 = (form.get('avisos_pontual_em') or '').strip() if 'avisos_pontual_em' in form else None
    if p1 and p2 and p1 != p2:
        raise _erro_422('horario_aviso_invalido', 'avisos_agenda.pontual_em', 'Data e hora pontual divergentes.')
    pontual_informado = p1 is not None or p2 is not None
    pontual_bruto = p1 or p2 or ''

    if not modalidade:
        if plano is not None:
            modalidade = plano.modalidade
        else:
            modalidade = 'primeira_ativacao'
    if modalidade not in MODALIDADES_V2:
        raise _erro_422(
            'modalidade_aviso_invalida',
            'avisos_agenda.modalidade',
            'Modalidade de aviso inválida. Use semanal, pontual, primeira_ativacao ou desativado.',
        )

    if modalidade == 'pontual':
        if not pontual_bruto:
            if not pontual_informado and plano is not None and plano.modalidade == 'pontual' and plano.pontual_em is not None:
                return AgendaAvisos('pontual', utc(plano.pontual_em)), False
            raise _erro_422(
                'horario_aviso_obrigatorio',
                'avisos_agenda.pontual_em',
                'Informe a data e a hora do aviso pontual.',
            )
        instante = parse_pontual_em(pontual_bruto)
        alterado = (
            plano is None
            or plano.modalidade != 'pontual'
            or plano.pontual_em is None
            or utc(plano.pontual_em) != instante
        )
        return AgendaAvisos('pontual', instante), alterado

    if pontual_bruto:
        raise _erro_422(
            'pontual_em_nao_permitido',
            'avisos_agenda.pontual_em',
            'Data e hora pontual só podem ser informadas na modalidade pontual.',
        )
    return AgendaAvisos(modalidade, None), False


def validar_agenda_pontual(regra, agenda: AgendaAvisos, agora: datetime, *, exigir_futuro: bool = True) -> None:
    if agenda.modalidade != 'pontual':
        return
    agora = utc(agora)
    alvo = agenda.pontual_em
    if exigir_futuro and alvo <= agora:
        raise _erro_422(
            'horario_aviso_passado',
            'avisos_agenda.pontual_em',
            'O horário do aviso pontual deve estar no futuro.',
        )
    try:
        expira = expira_ocorrencia(regra, alvo)
    except ValueError:
        raise _erro_422(
            'horario_aviso_inviavel',
            'avisos_agenda.pontual_em',
            'O aviso deve ocorrer antes do término da validade do desconto.',
        ) from None
    if not tem_desconto_futuro(regra, agora) or expira <= max(agora, alvo):
        raise _erro_422(
            'horario_aviso_inviavel',
            'avisos_agenda.pontual_em',
            'O aviso deve ocorrer antes do término da validade do desconto.',
        )


async def consumos_bloqueantes(db, slot_id: str) -> dict[str, ConsumoSlotOferta]:
    rows = (await db.scalars(select(ConsumoSlotOferta).where(ConsumoSlotOferta.slot_id == slot_id))).all()
    return {c.destino_id: c for c in rows}


def consumo_bloqueia(consumo: ConsumoSlotOferta | None) -> bool:
    if consumo is None:
        return False
    return consumo.estado != 'repeticao_segura' or consumo.tentativas >= 3


async def calcular_estado_plano(db, plano: PlanoAvisoOferta | None, regra, agora: datetime, *, expedicao_habilitada: bool = True):
    agora = utc(agora)
    agenda = agenda_do_plano(plano)
    if agenda.modalidade == 'desativado':
        return 'desativada', None, None
    ativa = bool(plano.ativa) if plano is not None else bool(regra.ativa)
    if not ativa:
        return 'pausada', None, None

    seq = plano.ativacao_seq if plano is not None else 0
    occ_viva = None
    slot_vivo = None
    if plano is not None and seq >= 1:
        stmt = (
            select(OcorrenciaAvisoOferta, SlotAvisoOferta)
            .join(SlotAvisoOferta, OcorrenciaAvisoOferta.slot_id == SlotAvisoOferta.id)
            .join(IntencaoEnvioOferta, IntencaoEnvioOferta.ocorrencia_id == OcorrenciaAvisoOferta.id)
            .where(
                OcorrenciaAvisoOferta.plano_id == plano.id,
                OcorrenciaAvisoOferta.ativacao_seq == seq,
                IntencaoEnvioOferta.estado.in_(('pendente', 'reservado', 'enviando')),
                IntencaoEnvioOferta.expira_em > agora,
            )
            .order_by(SlotAvisoOferta.aviso_em, OcorrenciaAvisoOferta.criada_em)
            .limit(1)
        )
        row = (await db.execute(stmt)).first()
        if row:
            occ_viva, slot_vivo = row

    alvo_futuro = None
    slot_futuro_id = None
    if expedicao_habilitada and regra.tipo_alvo in ('SERVICO', 'COMBO'):
        candidato = proximo_agendado(regra, agenda, agora, ativa=True)
        if candidato is not None and plano is not None and seq >= 1:
            slot_cand = await db.scalar(
                select(SlotAvisoOferta).where(
                    SlotAvisoOferta.plano_id == plano.id,
                    SlotAvisoOferta.aviso_em == candidato.aviso_em,
                )
            )
            if slot_cand is not None:
                occ_cand = await db.scalar(
                    select(OcorrenciaAvisoOferta).where(
                        OcorrenciaAvisoOferta.slot_id == slot_cand.id,
                        OcorrenciaAvisoOferta.ativacao_seq == seq,
                    )
                )
                if occ_cand is not None:
                    vivas = await db.scalar(
                        select(func.count())
                        .select_from(IntencaoEnvioOferta)
                        .where(
                            IntencaoEnvioOferta.ocorrencia_id == occ_cand.id,
                            IntencaoEnvioOferta.estado.in_(('pendente', 'reservado', 'enviando')),
                            IntencaoEnvioOferta.expira_em > agora,
                        )
                    )
                    if vivas:
                        slot_futuro_id = slot_cand.id
                        alvo_futuro = candidato
                    else:
                        candidato = proximo_agendado(regra, agenda, candidato.aviso_em + TOLERANCIA, ativa=True)
                        alvo_futuro = candidato
                else:
                    slot_futuro_id = slot_cand.id
                    alvo_futuro = candidato
            else:
                alvo_futuro = candidato
        else:
            alvo_futuro = candidato

    if occ_viva is not None and slot_vivo is not None:
        if alvo_futuro is not None and alvo_futuro.aviso_em < utc(slot_vivo.aviso_em):
            occ_dto = dto_ocorrencia(
                slot_futuro_id,
                alvo_futuro.aviso_em,
                alvo_futuro.origens,
                seq,
                expira_ocorrencia(regra, alvo_futuro.aviso_em),
            )
            return 'ativa', alvo_futuro.aviso_em.isoformat(), occ_dto
        occ_dto = dto_ocorrencia(
            slot_vivo.id,
            slot_vivo.aviso_em,
            occ_viva.origens,
            occ_viva.ativacao_seq,
            occ_viva.expira_em,
        )
        return 'ativa', utc(slot_vivo.aviso_em).isoformat(), occ_dto

    if alvo_futuro is not None:
        occ_dto = dto_ocorrencia(
            slot_futuro_id,
            alvo_futuro.aviso_em,
            alvo_futuro.origens,
            seq,
            expira_ocorrencia(regra, alvo_futuro.aviso_em),
        )
        return 'ativa', alvo_futuro.aviso_em.isoformat(), occ_dto

    return 'encerrada', None, None


async def cancelar_plano_v2(db, chave: str, agora: datetime, *, motivo: str = 'promocao_alterada', pausar_plano: bool = False):
    plano = await db.scalar(select(PlanoAvisoOferta).where(PlanoAvisoOferta.promocao_chave == chave))
    if plano is None:
        return None
    await db.execute(
        update(IntencaoEnvioOferta)
        .where(
            IntencaoEnvioOferta.plano_id == plano.id,
            IntencaoEnvioOferta.estado.in_(('pendente', 'reservado')),
        )
        .values(
            estado='cancelado',
            ultimo_erro=motivo,
            finalizado_em=agora,
            reserva_token=None,
            reservado_ate=None,
        )
    )
    if pausar_plano:
        plano.ativa = False
        plano.ultimo_motivo = motivo
        plano.atualizado_em = agora
    return plano


async def previa_v2(
    central,
    request,
    db,
    regra,
    form,
    acao: str,
    op: dict,
    referencia: datetime,
    *,
    agenda: AgendaAvisos,
    plano: PlanoAvisoOferta | None,
    seq_atual: int,
    eh_reativacao: bool,
    eh_reagendamento: bool = False,
    bloquear: bool = False,
):
    from app.services.ofertas_whatsapp_campanhas import PreviaAviso  # noqa: F401

    agora = central.agora()
    texto, termos_digest, motivo_termos = await central.termos(db, regra, bloquear=bloquear)
    base = await central.calcular_publico(db, bloquear=bloquear)
    publico = base['destinatarios']
    contagens = base['contagens']
    exclusoes = {
        'telefone_invalido': contagens.get('cadastros_telefone_invalido', 0),
        'duplicidade': contagens.get('cadastros_duplicados', 0),
        'sem_autorizacao': contagens.get('destinos_sem_autorizacao', 0),
        'descadastro': contagens.get('destinos_descadastrados', 0),
    }

    alvo_imediato = None if eh_reagendamento else alvo_ativacao(regra, agenda, agora, reativacao=eh_reativacao)
    alvo_futuro = proximo_agendado(regra, agenda, agora, ativa=True)
    prox_seq = seq_atual if eh_reagendamento else seq_atual + 1
    if eh_reagendamento and alvo_futuro is not None and plano is not None and seq_atual >= 1:
        slot_cand = await db.scalar(
            select(SlotAvisoOferta).where(
                SlotAvisoOferta.plano_id == plano.id,
                SlotAvisoOferta.aviso_em == alvo_futuro.aviso_em,
            )
        )
        if slot_cand is not None:
            occ_cand = await db.scalar(
                select(OcorrenciaAvisoOferta).where(
                    OcorrenciaAvisoOferta.slot_id == slot_cand.id,
                    OcorrenciaAvisoOferta.ativacao_seq == seq_atual,
                )
            )
            if occ_cand is not None:
                alvo_futuro = proximo_agendado(regra, agenda, alvo_futuro.aviso_em + TOLERANCIA, ativa=True)

    compartilha_ocorrencia = False
    destinos_ja_consumidos = 0
    publico_programar = []
    consumos_previos = {}
    slot_existente_id = None
    motivo = motivo_termos
    ocorrencia_dto = None
    proximo_aviso_em = None
    estado_agenda = 'ativa'
    expira = None
    vai_agendar = False
    estado_programacao = 'sem_aviso'

    if agenda.modalidade == 'desativado':
        motivo = motivo or 'avisos_desativados'
        estado_agenda = 'desativada'
    elif alvo_imediato is not None:
        expira = expira_ocorrencia(regra, alvo_imediato.aviso_em)
        if plano is not None:
            slot = await db.scalar(
                select(SlotAvisoOferta).where(
                    SlotAvisoOferta.plano_id == plano.id,
                    SlotAvisoOferta.aviso_em == alvo_imediato.aviso_em,
                )
            )
            if slot is not None:
                slot_existente_id = slot.id
                compartilha_ocorrencia = True
                consumos = await consumos_bloqueantes(db, slot.id)
                for dest_id, cons in consumos.items():
                    if not consumo_bloqueia(cons):
                        consumos_previos[dest_id] = cons.tentativas
                disponiveis = [p for p in publico if not consumo_bloqueia(consumos.get(p['destino_id']))]
                destinos_ja_consumidos = len(publico) - len(disponiveis)
            else:
                disponiveis = list(publico)
        else:
            disponiveis = list(publico)

        if len(alvo_imediato.origens) > 1:
            compartilha_ocorrencia = True

        if not motivo:
            if len(publico) > 1000:
                motivo = 'publico_excedido'
            elif not publico:
                motivo = 'publico_vazio'
            elif not central.expedicao_habilitada:
                motivo = 'expedicao_desligada'
            elif not disponiveis:
                motivo = 'todos_destinos_consumidos'

        if motivo is None:
            publico_programar = disponiveis
            proximo_aviso_em = alvo_imediato.aviso_em.isoformat()
            ocorrencia_dto = dto_ocorrencia(
                slot_existente_id,
                alvo_imediato.aviso_em,
                alvo_imediato.origens,
                prox_seq,
                expira,
            )
            estado_agenda = 'ativa'
            estado_programacao = 'programar_agora'
        elif motivo == 'todos_destinos_consumidos':
            # Todos os destinos deste slot já foram consumidos; verifica se há próxima semana futura.
            prox_pos = proximo_agendado(regra, agenda, alvo_imediato.aviso_em + TOLERANCIA, ativa=True)
            if prox_pos is not None and central.expedicao_habilitada:
                proximo_aviso_em = prox_pos.aviso_em.isoformat()
                ocorrencia_dto = dto_ocorrencia(
                    None,
                    prox_pos.aviso_em,
                    prox_pos.origens,
                    prox_seq,
                    expira_ocorrencia(regra, prox_pos.aviso_em),
                )
                estado_agenda = 'ativa'
                vai_agendar = True
                estado_programacao = 'agendado_para_depois'
            else:
                estado_agenda = 'encerrada'
                proximo_aviso_em = None
                ocorrencia_dto = dto_ocorrencia(
                    slot_existente_id,
                    alvo_imediato.aviso_em,
                    alvo_imediato.origens,
                    prox_seq,
                    expira,
                )
        else:
            estado_agenda = 'ativa'
            proximo_aviso_em = None
    elif alvo_futuro is not None:
        expira = expira_ocorrencia(regra, alvo_futuro.aviso_em)
        if not motivo:
            if not central.expedicao_habilitada:
                motivo = 'expedicao_desligada'
        if motivo is None:
            proximo_aviso_em = alvo_futuro.aviso_em.isoformat()
            ocorrencia_dto = dto_ocorrencia(
                None,
                alvo_futuro.aviso_em,
                alvo_futuro.origens,
                prox_seq,
                expira,
            )
            estado_agenda = 'ativa'
            vai_agendar = True
            estado_programacao = 'agendado_para_depois'
        else:
            estado_agenda = 'ativa'
            proximo_aviso_em = None
    else:
        if not motivo:
            motivo = 'expedicao_desligada' if not central.expedicao_habilitada else 'sem_janela_valida'
        estado_agenda = 'encerrada'
        proximo_aviso_em = None

    programados = len(publico_programar)
    agenda_dto = dto_agenda(agenda)
    validade_dto = dto_validade_desconto(regra)

    signature = central.digest([
        2,
        agenda_dto,
        seq_atual,
        bool(plano.ativa) if plano else False,
        eh_reativacao,
        eh_reagendamento,
        termos_digest,
        publico,
        publico_programar,
        contagens,
        central.expedicao_habilitada,
        motivo,
        proximo_aviso_em,
        ocorrencia_dto,
        compartilha_ocorrencia,
        destinos_ja_consumidos,
        central.campos_digest(form),
        op['identidade'],
    ])
    token = central.signer_v2.dumps({
        'ator': central.ator(request),
        'op': op['operacao_digest'],
        'nonce': op['nonce'],
        'identidade': op['identidade'],
        'campos': central.campos_digest(form),
        'digest': signature,
        'referencia': referencia.isoformat(),
        'expira_token': int((agora + timedelta(seconds=600)).timestamp()),
    })

    motivo_texto = MOTIVOS_V2.get(motivo)
    if eh_reativacao and compartilha_ocorrencia and destinos_ja_consumidos > 0 and motivo is None:
        nota_reativacao = (
            f'Reativação compartilha ocorrência existente; {destinos_ja_consumidos} '
            f'{"destino já foi consumido ou está incerto" if destinos_ja_consumidos == 1 else "destinos já foram consumidos ou estão incertos"}.'
        )
    elif eh_reativacao and compartilha_ocorrencia and motivo is None:
        nota_reativacao = 'Reativação compartilha ocorrência existente.'
    else:
        nota_reativacao = ''

    if programados > 0:
        detalhe = f'{nota_reativacao} {len(publico)} destinos elegíveis; {programados} avisos programados. {AVISO_EXPIRACAO}'.strip()
    elif vai_agendar:
        detalhe = (
            f'{(motivo_texto or "")} {len(publico)} destinos elegíveis hoje; '
            f'0 avisos programados agora. A fila será preparada na próxima ocorrência agendada. {AVISO_EXPIRACAO}'
        ).strip()
    else:
        detalhe = f'{(motivo_texto or "")} {len(publico)} destinos elegíveis; 0 avisos programados. {AVISO_EXPIRACAO}'.strip()

    previa = {
        'titulo': regra.titulo,
        'texto': texto,
        'total_clientes_cadastrados': contagens.get('total_clientes', len(publico)),
        'total_elegiveis': len(publico),
        'total_programados': programados,
        'vai_enviar': programados > 0,
        'vai_agendar': vai_agendar,
        'estado_programacao': estado_programacao,
        'motivo': detalhe,
        'motivo_sem_envio': motivo_texto,
        'codigo_motivo': motivo,
        'token': token,
        'descadastro_personalizado': True,
        'texto_observacao': 'Somente o link de descadastro será individual.',
        'validade_segundos': 600,
        'acao': acao,
        'retorno': '/admin/promocoes' + (f'?editar={regra.id}' if form.get('id') else ''),
        'politica_versao': 2,
        'expira_em': expira.isoformat() if expira else None,
        'janela_envio': {'inicio': '08:00', 'fim_exclusivo': '19:00', 'fuso': 'America/Sao_Paulo'},
        'limite_publico': 1000,
        'aviso_expiracao': AVISO_EXPIRACAO,
        'base_clientes': contagens,
        'exclusoes': exclusoes,
        'avisos_agenda': agenda_dto,
        'proximo_aviso_em': proximo_aviso_em,
        'estado_agenda': estado_agenda,
        'ocorrencia': ocorrencia_dto,
        'validade_desconto': validade_dto,
        'reativacao': eh_reativacao,
        'compartilha_ocorrencia': compartilha_ocorrencia,
        'destinos_ja_consumidos': destinos_ja_consumidos,
        'simulacao': bool(central.simulacao),
        'expedicao_real_habilitada': False,
    }
    conteudo = {
        'publico': publico_programar,
        'consumos_previos': consumos_previos,
        'texto': texto,
        'termos': termos_digest,
        'motivo': motivo,
        'elegiveis': len(publico),
        'expira': expira,
        'digest': signature,
        'alvo_imediato': alvo_imediato,
        'compartilha_ocorrencia': compartilha_ocorrencia,
        'destinos_ja_consumidos': destinos_ja_consumidos,
    }
    return previa, conteudo


async def antes_operacao_v2(central, request, db, regra, form, acao: str, *, identifier=None):
    from app.services.ofertas_whatsapp_campanhas import PreviaAviso

    recebida = None
    if form.get('alerta_acao') == 'confirmar':
        value = form.get('alerta_token')
        try:
            if not isinstance(value, str) or len(value) > 8192:
                raise BadSignature('Inválido')
            recebida = central.signer_v2.loads(value)
            if recebida['ator'] != central.ator(request) or form.get('alerta_confirmacao') != '1':
                raise BadSignature('Inválido')
        except (BadSignature, KeyError, TypeError):
            raise ErroOfertas('aceite_invalido', 'Confirmação inválida.', 403) from None

    nonce = recebida['nonce'] if recebida else request.session.get('ofertas_nova_nonce') or str(uuid4())
    if identifier is None:
        request.session['ofertas_nova_nonce'] = nonce
    identidade = [acao, identifier, form.get('chave'), form.get('versao'), 'v2']
    operacao = central.digest([central.ator(request), nonce, identidade])
    campos_hash = central.campos_digest(form)
    op = {
        'nonce': nonce,
        'identidade': identidade,
        'operacao_digest': operacao,
        'campos_digest': campos_hash,
        'nova': identifier is None,
        'primeira': False,
        'transicao': 'cadastro',
    }

    if recebida:
        if recebida['op'] != operacao:
            raise ErroOfertas('aceite_invalido', 'Operação divergente.', 403)
        await central.lock(db, 'confirmacao')
        await _escrita(db)
        recibo = await db.get(ReciboOperacaoAvisoOferta, operacao)
        if recibo is not None:
            if recibo.campos_digest != campos_hash or recebida['campos'] != campos_hash:
                raise ErroOfertas('aceite_invalido', 'Operação divergente.', 403)
            op['repetida'] = await db.get(PlanoAvisoOferta, recibo.plano_id)
            return op

    obj = await obter_promocao(db, identifier) if identifier else None
    plano = (
        await db.scalar(select(PlanoAvisoOferta).where(PlanoAvisoOferta.promocao_chave == obj.chave))
        if obj
        else None
    )
    campanha_v1 = (
        await db.scalar(select(CampanhaOferta).where(CampanhaOferta.promocao_chave == obj.chave))
        if obj
        else None
    )

    if acao == '/admin/promocoes/salvar':
        agenda, pontual_alterado = extrair_agenda(form, plano)
    else:
        agenda = agenda_do_plano(plano)
        pontual_alterado = False

    estava_ativa = bool(obj and obj.ativa)
    seq_atual = (
        plano.ativacao_seq
        if plano is not None
        else (1 if (obj and (obj.ativa or (campanha_v1 and campanha_v1.motivo != RASCUNHO_V1))) else 0)
    )
    agenda_anterior = agenda_do_plano(plano)
    agenda_mudou = (
        agenda.modalidade != agenda_anterior.modalidade
        or agenda.pontual_em != agenda_anterior.pontual_em
    )
    eh_primeira = regra.ativa and not estava_ativa and seq_atual == 0 and regra.tipo_alvo in ('SERVICO', 'COMBO')
    eh_reativacao = regra.ativa and not estava_ativa and seq_atual >= 1 and regra.tipo_alvo in ('SERVICO', 'COMBO')
    eh_reagendamento = (
        estava_ativa
        and regra.ativa
        and acao == '/admin/promocoes/salvar'
        and regra.tipo_alvo in ('SERVICO', 'COMBO')
        and agenda_mudou
        and agenda.modalidade in ('semanal', 'pontual')
    )
    op['agenda'] = agenda
    op['pontual_alterado'] = pontual_alterado
    op['seq_atual'] = seq_atual

    # Validação estrita 422 para pontual (inclui alteração de validade mantendo pontual_em sem slot criado).
    if agenda.modalidade == 'pontual':
        ja_existe_slot = False
        if plano is not None and plano.pontual_em is not None and not pontual_alterado:
            ja_existe_slot = (
                await db.scalar(
                    select(SlotAvisoOferta.id).where(
                        SlotAvisoOferta.plano_id == plano.id,
                        SlotAvisoOferta.aviso_em == agenda.pontual_em,
                    )
                )
            ) is not None
        eh_pausa = estava_ativa and not regra.ativa
        deve_validar = (
            obj is None
            or pontual_alterado
            or (not ja_existe_slot and not eh_pausa)
        )
        if deve_validar:
            validar_agenda_pontual(
                regra,
                agenda,
                central.agora(),
                exigir_futuro=(obj is None or pontual_alterado or eh_primeira),
            )

    exige_previa = eh_primeira or eh_reativacao or eh_reagendamento
    if not exige_previa:
        if estava_ativa and not regra.ativa:
            op['transicao'] = 'pausa'
            await central.lock(db, 'pausar')
        else:
            op['transicao'] = 'cadastro'
            await central.lock(db, 'cadastro')
        await _escrita(db)
        return op

    if recebida and obj and str(obj.versao) != form.get('versao') and obj.chave == form.get('chave'):
        form = FormData([(k, str(obj.versao) if k == 'versao' else v) for k, v in form.multi_items()])
        op['identidade'] = [acao, identifier, form.get('chave'), form.get('versao'), 'v2']
        op['operacao_digest'] = central.digest([central.ator(request), nonce, op['identidade']])
        op['campos_digest'] = central.campos_digest(form)
        previa, _ = await previa_v2(
            central,
            request,
            db,
            regra,
            form,
            acao,
            op,
            central.agora(),
            agenda=agenda,
            plano=plano,
            seq_atual=seq_atual,
            eh_reativacao=eh_reativacao,
            eh_reagendamento=eh_reagendamento,
            bloquear=True,
        )
        raise PreviaAviso(previa, codigo='previa_desatualizada', status=409, form=form)

    referencia = datetime.fromisoformat(recebida['referencia']) if recebida else central.agora()
    previa, conteudo = await previa_v2(
        central,
        request,
        db,
        regra,
        form,
        acao,
        op,
        referencia,
        agenda=agenda,
        plano=plano,
        seq_atual=seq_atual,
        eh_reativacao=eh_reativacao,
        eh_reagendamento=eh_reagendamento,
        bloquear=recebida is not None,
    )
    codigo = None
    if recebida:
        if recebida['expira_token'] <= central.agora().timestamp():
            codigo = 'previa_expirada'
        elif recebida['digest'] != conteudo['digest']:
            codigo = 'previa_desatualizada'
    if not recebida or codigo:
        if codigo:
            previa, conteudo = await previa_v2(
                central,
                request,
                db,
                regra,
                form,
                acao,
                op,
                central.agora(),
                agenda=agenda,
                plano=plano,
                seq_atual=seq_atual,
                eh_reativacao=eh_reativacao,
                eh_reagendamento=eh_reagendamento,
                bloquear=False,
            )
        raise PreviaAviso(previa, codigo=codigo, status=409 if codigo else 200)

    op.update(conteudo)
    op['primeira'] = eh_primeira
    op['transicao'] = (
        'reagendamento'
        if eh_reagendamento
        else ('reativacao' if eh_reativacao else 'primeira_ativacao')
    )
    return op


async def registrar_operacao_v2(central, request, db, obj, regra, op: dict):
    agora = central.agora()
    agenda: AgendaAvisos = op['agenda']
    plano = await db.scalar(select(PlanoAvisoOferta).where(PlanoAvisoOferta.promocao_chave == obj.chave))
    regra_atual = replace(regra, id=obj.id, chave=obj.chave, versao=obj.versao, ativa=obj.ativa)
    snapshot_dict = json.loads(regra_atual.json_snapshot())

    if plano is None:
        seq_inicial = op.get('seq_atual', 0)
        plano = PlanoAvisoOferta(
            promocao_chave=obj.chave,
            promocao_id=obj.id,
            politica_versao=2,
            modalidade=agenda.modalidade,
            pontual_em=agenda.pontual_em,
            ativa=bool(obj.ativa),
            ativacao_seq=seq_inicial,
            termos_digest='',
            regra_snapshot=snapshot_dict,
            texto_modelo='',
            ultimo_elegiveis=0,
            ultimo_programados=0,
            ultimo_motivo=None,
            criado_em=agora,
            atualizado_em=agora,
        )
        db.add(plano)
        await db.flush()

    if op['transicao'] == 'pausa':
        plano.promocao_id = obj.id
        plano.modalidade = agenda.modalidade
        plano.pontual_em = agenda.pontual_em
        plano.regra_snapshot = snapshot_dict
        await cancelar_plano_v2(db, obj.chave, agora, motivo='promocao_pausada', pausar_plano=True)
        await central.cancelar_promocao(db, obj.chave, motivo='promocao_pausada')
        await db.flush()
        return plano

    if op['transicao'] == 'cadastro':
        agenda_mudou = plano.modalidade != agenda.modalidade or (
            (utc(plano.pontual_em) if plano.pontual_em else None) != agenda.pontual_em
        )
        plano.promocao_id = obj.id
        plano.modalidade = agenda.modalidade
        plano.pontual_em = agenda.pontual_em
        plano.ativa = bool(obj.ativa)
        plano.regra_snapshot = snapshot_dict
        plano.atualizado_em = agora
        if obj.ativa and regra.tipo_alvo in ('SERVICO', 'COMBO'):
            texto, termos_digest, _ = await central.termos(db, regra)
            if agenda_mudou or (plano.termos_digest and termos_digest != plano.termos_digest):
                await cancelar_plano_v2(db, obj.chave, agora, motivo='promocao_alterada', pausar_plano=False)
                await central.cancelar_promocao(db, obj.chave, motivo='promocao_alterada')
            plano.termos_digest = termos_digest
            plano.texto_modelo = texto
        elif not obj.ativa:
            await cancelar_plano_v2(db, obj.chave, agora, motivo='promocao_pausada', pausar_plano=True)
            await central.cancelar_promocao(db, obj.chave, motivo='promocao_pausada')
        await db.flush()
        return plano if plano.ativacao_seq >= 1 else None

    if op['transicao'] == 'reagendamento':
        await cancelar_plano_v2(db, obj.chave, agora, motivo='promocao_alterada', pausar_plano=False)
        await central.cancelar_promocao(db, obj.chave, motivo='promocao_alterada')
        plano.promocao_id = obj.id
        plano.modalidade = agenda.modalidade
        plano.pontual_em = agenda.pontual_em
        plano.ativa = True
        if plano.ativacao_seq < 1:
            plano.ativacao_seq = 1
        plano.termos_digest = op['termos']
        plano.regra_snapshot = snapshot_dict
        plano.texto_modelo = op['texto']
        plano.ultimo_elegiveis = op['elegiveis']
        plano.ultimo_programados = 0
        plano.ultimo_motivo = op['motivo']
        plano.atualizado_em = agora
        db.add(
            ReciboOperacaoAvisoOferta(
                operacao_digest=op['operacao_digest'],
                plano_id=plano.id,
                ativacao_seq=plano.ativacao_seq,
                estado_desejado=True,
                campos_digest=op['campos_digest'],
                ocorrencia_id=None,
                criado_em=agora,
            )
        )
        await db.flush()
        request.session.pop('ofertas_nova_nonce', None)
        return plano

    # Transição real de primeira ativação ou reativação.
    plano.promocao_id = obj.id
    plano.modalidade = agenda.modalidade
    plano.pontual_em = agenda.pontual_em
    plano.ativa = True
    plano.ativacao_seq += 1
    plano.termos_digest = op['termos']
    plano.regra_snapshot = snapshot_dict
    plano.texto_modelo = op['texto']
    plano.ultimo_elegiveis = op['elegiveis']
    plano.ultimo_programados = len(op['publico'])
    plano.ultimo_motivo = op['motivo']
    plano.atualizado_em = agora
    await db.flush()

    ocorrencia_id = None
    alvo = op.get('alvo_imediato')
    if alvo is not None and (op['publico'] or op.get('compartilha_ocorrencia')):
        slot = await db.scalar(
            select(SlotAvisoOferta).where(
                SlotAvisoOferta.plano_id == plano.id,
                SlotAvisoOferta.aviso_em == alvo.aviso_em,
            )
        )
        if slot is None:
            slot = SlotAvisoOferta(plano_id=plano.id, aviso_em=alvo.aviso_em)
            db.add(slot)
            await db.flush()
        occ = await db.scalar(
            select(OcorrenciaAvisoOferta).where(
                OcorrenciaAvisoOferta.slot_id == slot.id,
                OcorrenciaAvisoOferta.ativacao_seq == plano.ativacao_seq,
            )
        )
        if occ is not None:
            occ.origens = sorted(set(occ.origens) | set(alvo.origens))
        else:
            occ = OcorrenciaAvisoOferta(
                plano_id=plano.id,
                slot_id=slot.id,
                ativacao_seq=plano.ativacao_seq,
                origens=sorted(alvo.origens),
                operador=str(request.session.get('user_name', 'equipe'))[:100],
                termos_digest=op['termos'],
                regra_snapshot=snapshot_dict,
                texto_modelo=op['texto'],
                elegiveis=op['elegiveis'],
                programados=len(op['publico']),
                motivo=op['motivo'],
                criada_em=agora,
                expira_em=op['expira'],
            )
            db.add(occ)
            await db.flush()
            disponivel = max(agora, alvo.aviso_em)
            consumos_previos = op.get('consumos_previos') or {}
            for p in op['publico']:
                db.add(
                    IntencaoEnvioOferta(
                        ocorrencia_id=occ.id,
                        plano_id=plano.id,
                        slot_id=slot.id,
                        ativacao_seq=plano.ativacao_seq,
                        destino_id=p['destino_id'],
                        preferencia_id=p['preferencia_id'],
                        preferencia_versao=p['versao'],
                        geracao=p['geracao'],
                        estado='pendente',
                        tentativas=consumos_previos.get(p['destino_id'], 0),
                        disponivel_em=disponivel,
                        expira_em=op['expira'],
                        conteudo_removido=False,
                    )
                )
        ocorrencia_id = occ.id

    db.add(
        ReciboOperacaoAvisoOferta(
            operacao_digest=op['operacao_digest'],
            plano_id=plano.id,
            ativacao_seq=plano.ativacao_seq,
            estado_desejado=True,
            campos_digest=op['campos_digest'],
            ocorrencia_id=ocorrencia_id,
            criado_em=agora,
        )
    )
    await db.flush()
    request.session.pop('ofertas_nova_nonce', None)
    return plano


async def _regra_do_plano(db, plano: PlanoAvisoOferta):
    p = await db.scalar(select(Promocao).where(Promocao.chave == plano.promocao_chave))
    if p is not None:
        links = (await vinculos_promocoes(db, [p.id]))[p.id]
        return regra_do_modelo(p, links)
    snap = plano.regra_snapshot or {}
    from datetime import date as _date, time as _time
    from decimal import Decimal
    from app.services.promocao_service import RegraPromocao

    return RegraPromocao(
        id=snap.get('id') or plano.promocao_id or 1,
        titulo=snap.get('titulo') or 'Promoção',
        tipo_alvo=snap.get('tipo_alvo') or 'SERVICO',
        tipo_desconto=snap.get('tipo_desconto') or 'PRECO_FIXO',
        valor_beneficio=Decimal(str(snap.get('valor_beneficio') or '0.01')),
        ativa=bool(plano.ativa),
        escopo_produtos=snap.get('escopo_produtos'),
        escopo_barbeiros=snap.get('escopo_barbeiros') or 'TODOS',
        servico_ids=tuple(snap.get('servico_ids') or (1,)),
        produto_ids=tuple(snap.get('produto_ids') or ()),
        barbeiro_ids=tuple(snap.get('barbeiro_ids') or ()),
        dias_semana=tuple(snap.get('dias_semana') or ()),
        data_inicio=_date.fromisoformat(snap['data_inicio']) if snap.get('data_inicio') else None,
        data_fim=_date.fromisoformat(snap['data_fim']) if snap.get('data_fim') else None,
        hora_inicio=_time.fromisoformat(snap['hora_inicio']) if snap.get('hora_inicio') else None,
        hora_fim=_time.fromisoformat(snap['hora_fim']) if snap.get('hora_fim') else None,
    )


async def status_v2(central, db, identifier: str) -> dict | None:
    occ_alvo = await db.get(OcorrenciaAvisoOferta, identifier)
    plano = None
    if occ_alvo is not None:
        plano = await db.get(PlanoAvisoOferta, occ_alvo.plano_id)
        alvo_id = occ_alvo.id
    else:
        plano = await db.get(PlanoAvisoOferta, identifier)
        if plano is None:
            return None
        alvo_id = plano.id
        occ_alvo = await db.scalar(
            select(OcorrenciaAvisoOferta)
            .where(OcorrenciaAvisoOferta.plano_id == plano.id)
            .order_by(OcorrenciaAvisoOferta.ativacao_seq.desc(), OcorrenciaAvisoOferta.criada_em.desc())
            .limit(1)
        )

    regra = await _regra_do_plano(db, plano)
    agenda = agenda_do_plano(plano)
    agora = central.agora()
    estado_agenda, proximo_aviso_em, ocorrencia_prox = await calcular_estado_plano(
        db, plano, regra, agora, expedicao_habilitada=central.expedicao_habilitada
    )

    nomes = {
        'pendente': 'pendentes',
        'reservado': 'reservados',
        'enviando': 'enviando',
        'aceito_api': 'aceitos_api',
        'rejeitado': 'rejeitados',
        'incerto': 'incertos',
        'cancelado': 'cancelados',
    }
    q = {k: 0 for k in nomes.values()}
    ocorrencia_dto = ocorrencia_prox
    expira_em_iso = None
    elegiveis = plano.ultimo_elegiveis
    programados = plano.ultimo_programados
    codigo_motivo = plano.ultimo_motivo

    if occ_alvo is not None:
        for estado_i, total in (
            await db.execute(
                select(IntencaoEnvioOferta.estado, func.count())
                .where(IntencaoEnvioOferta.ocorrencia_id == occ_alvo.id)
                .group_by(IntencaoEnvioOferta.estado)
            )
        ).all():
            q[nomes[estado_i]] = total
        slot_alvo = await db.get(SlotAvisoOferta, occ_alvo.slot_id)
        if ocorrencia_dto is None and slot_alvo is not None:
            ocorrencia_dto = dto_ocorrencia(
                slot_alvo.id,
                slot_alvo.aviso_em,
                occ_alvo.origens,
                occ_alvo.ativacao_seq,
                occ_alvo.expira_em,
            )
        expira_em_iso = utc(occ_alvo.expira_em).isoformat()
        elegiveis = occ_alvo.elegiveis
        programados = occ_alvo.programados
        codigo_motivo = occ_alvo.motivo
    elif ocorrencia_prox is not None:
        expira_em_iso = ocorrencia_prox['expira_em']

    q['planejados'] = sum(q.values())
    if not q['planejados']:
        estado = 'sem_aviso'
    elif q['pendentes'] + q['reservados'] + q['enviando']:
        estado = 'em_fila'
    elif q['aceitos_api'] == q['planejados']:
        estado = 'concluida'
    else:
        estado = 'concluida_com_ocorrencias'

    if estado_agenda == 'pausada':
        estado_programacao = 'pausada'
    elif estado_agenda == 'desativada':
        estado_programacao = 'desativada'
    elif estado == 'em_fila':
        estado_programacao = 'em_fila'
    elif estado == 'sem_aviso' and estado_agenda == 'ativa' and proximo_aviso_em:
        estado_programacao = 'agendado_para_depois'
    elif estado == 'concluida':
        estado_programacao = 'concluida'
    elif estado == 'concluida_com_ocorrencias':
        estado_programacao = 'concluida_com_ocorrencias'
    elif estado_agenda == 'encerrada':
        estado_programacao = 'encerrada'
    else:
        estado_programacao = 'sem_aviso'

    if estado_programacao == 'agendado_para_depois':
        detalhe = (
            f'{elegiveis} destinos elegíveis na consulta; 0 avisos programados agora. '
            'A fila será preparada na próxima ocorrência agendada.'
        )
    elif estado_programacao == 'pausada':
        detalhe = 'Programação pausada. Pendências não iniciadas foram canceladas; histórico e agenda preservados.'
    elif estado_programacao == 'desativada':
        detalhe = 'Avisos desativados para esta promoção.'
    else:
        detalhe = f'{elegiveis} destinos elegíveis; {programados} avisos programados. Pendentes podem expirar antes do envio.'

    return {
        'campanha_id': alvo_id,
        'plano_id': plano.id,
        'politica_versao': 2,
        'estado': estado,
        'estado_programacao': estado_programacao,
        'estado_agenda': estado_agenda,
        'codigo_motivo': codigo_motivo,
        'titulo': 'Resultado dos avisos promocionais',
        'detalhe': detalhe,
        'total_elegiveis': elegiveis,
        'total_programados': programados,
        'quantidades': q,
        'status_url': f'/admin/promocoes/avisos/{alvo_id}/status',
        'expira_em': expira_em_iso,
        'avisos_agenda': dto_agenda(agenda),
        'proximo_aviso_em': proximo_aviso_em,
        'ocorrencia': ocorrencia_dto,
        'validade_desconto': dto_validade_desconto(regra),
        'ativacao_seq': plano.ativacao_seq,
        'simulacao': bool(central.simulacao),
        'expedicao_real_habilitada': False,
    }


async def resumo_lista_v2(central, db, promocoes, vinculos) -> dict[int, dict]:
    if not promocoes:
        return {}
    chaves = [p.chave for p in promocoes]
    planos = {
        pl.promocao_chave: pl
        for pl in (await db.scalars(select(PlanoAvisoOferta).where(PlanoAvisoOferta.promocao_chave.in_(chaves)))).all()
    }
    agora = central.agora()
    resumos = {}
    for p in promocoes:
        regra = regra_do_modelo(p, vinculos.get(p.id, {}))
        plano = planos.get(p.chave)
        agenda = agenda_do_plano(plano)
        estado_agenda, proximo_aviso_em, ocorrencia_dto = await calcular_estado_plano(
            db, plano, regra, agora, expedicao_habilitada=central.expedicao_habilitada
        )
        resumos[p.id] = {
            'politica_versao': 2,
            'plano_id': plano.id if plano else None,
            'status_url': f'/admin/promocoes/avisos/{plano.id}/status' if plano else None,
            'avisos_agenda': dto_agenda(agenda),
            'proximo_aviso_em': proximo_aviso_em,
            'estado_agenda': estado_agenda,
            'ocorrencia': ocorrencia_dto,
            'validade_desconto': dto_validade_desconto(regra),
            'pontual_em_local': formatar_pontual_local(agenda.pontual_em),
        }
    return resumos
