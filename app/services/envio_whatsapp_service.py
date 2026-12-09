"""Base de envios duráveis, ainda sem produtores/worker ativos na aplicação."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import json
import re
from uuid import UUID, uuid4
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from app.models.envio_whatsapp import EnvioWhatsApp
from app.services.resultado_whatsapp import EstadoEnvioWhatsApp, ResultadoEnvioWhatsApp


def _agora(valor=None):
    valor = datetime.now(timezone.utc) if valor is None else valor
    if valor.tzinfo is None or valor.utcoffset() is None:
        raise ValueError('Informe data/hora com fuso explícito.')
    return valor.astimezone(timezone.utc)


def _utc_banco(valor):
    # SQLite remove tzinfo de DateTime; os valores desta tabela são sempre UTC.
    if valor is None:
        return None
    return valor.replace(tzinfo=timezone.utc) if valor.tzinfo is None else valor.astimezone(timezone.utc)


async def registrar_envio(db, *, origem_uuid, tipo, referencia, destinatario, mensagem,
                         destino='cliente', cliente_id=None, agendamento_id=None,
                         disponivel_em=None, expira_em=None, agora=None):
    """Participa da transação do chamador; não faz commit nem envio.

    origem_uuid precisa ser persistente para a mesma origem e mudar se um ID
    numérico for reutilizado. Nunca gerar UUID novo a cada ciclo do produtor.
    """
    origem = str(UUID(str(origem_uuid)))
    if not isinstance(tipo, str) or not re.fullmatch(r'[a-z][a-z0-9_]{1,39}', tipo):
        raise ValueError('Tipo de evento inválido.')
    if not isinstance(referencia, str) or not 1 <= len(referencia) <= 80:
        raise ValueError('Referência de evento inválida.')
    if destino not in ('cliente', 'barbearia'):
        raise ValueError('Destino lógico inválido.')
    if not isinstance(destinatario, str) or not re.fullmatch(r'[0-9]{10,20}', destinatario):
        raise ValueError('Destinatário inválido.')
    if not isinstance(mensagem, str) or not mensagem.strip():
        raise ValueError('Mensagem vazia ou inválida.')
    for identificador in (cliente_id, agendamento_id):
        if identificador is not None and (type(identificador) is not int or identificador <= 0):
            raise ValueError('Referência numérica inválida.')
    momento = _agora(agora)
    disponibilidade = _agora(disponivel_em) if disponivel_em is not None else momento
    expiracao = _agora(expira_em) if expira_em is not None else None
    if expiracao is not None and expiracao <= disponibilidade:
        raise ValueError('Expiração precisa ser posterior à disponibilidade.')
    chave = hashlib.sha256(json.dumps([origem, tipo, referencia, destino],
                                      separators=(',', ':')).encode()).hexdigest()
    dialect = db.get_bind().dialect.name
    if dialect not in ('sqlite', 'postgresql'):
        raise RuntimeError('Banco sem estratégia de registro atômico.')
    inserir = pg_insert if dialect == 'postgresql' else sqlite_insert
    stmt = inserir(EnvioWhatsApp).values(
        id=str(uuid4()), chave_evento=chave, origem_uuid=origem, tipo=tipo,
        referencia=referencia, destino=destino, destinatario=destinatario, mensagem=mensagem,
        cliente_id=cliente_id, agendamento_id=agendamento_id, estado='pendente', tentativas=0,
        criado_em=momento, disponivel_em=disponibilidade, expira_em=expiracao,
    ).on_conflict_do_nothing(index_elements=['chave_evento'])
    await db.execute(stmt)
    evento = (await db.execute(select(EnvioWhatsApp).where(
        EnvioWhatsApp.chave_evento == chave))).scalar_one()
    if (evento.destinatario != destinatario or evento.mensagem != mensagem
            or evento.cliente_id != cliente_id or evento.agendamento_id != agendamento_id
            or _utc_banco(evento.expira_em) != expiracao):
        raise ValueError('Evento já registrado com conteúdo diferente.')
    return evento


async def recuperar_reservas(db, *, agora=None):
    momento = _agora(agora)
    # Nenhuma nova tentativa se HTTP pode ter começado no worker desaparecido.
    await db.execute(update(EnvioWhatsApp).where(
        EnvioWhatsApp.estado == 'enviando', EnvioWhatsApp.reservado_ate <= momento,
    ).values(estado='incerto', finalizado_em=momento, ultimo_erro='worker_interrompido'))
    await db.execute(update(EnvioWhatsApp).where(
        EnvioWhatsApp.estado == 'reservado', EnvioWhatsApp.reservado_ate <= momento,
    ).values(estado='pendente', reserva_token=None, reservado_ate=None,
             ultimo_erro='reserva_expirada'))
    await db.execute(update(EnvioWhatsApp).where(
        EnvioWhatsApp.estado.in_(('pendente', 'reservado')),
        EnvioWhatsApp.expira_em <= momento,
    ).values(estado='cancelado', finalizado_em=momento, reserva_token=None,
             reservado_ate=None, ultimo_erro='evento_expirado'))


@dataclass(frozen=True)
class EnvioReservado:
    id: str
    token: str
    destinatario: str
    mensagem: str


async def reservar_proximo(db, *, agora=None, prazo_segundos=120, tipos=None):
    if type(prazo_segundos) is not int or prazo_segundos <= 0:
        raise ValueError('Prazo de reserva inválido.')
    momento = _agora(agora)
    candidato = select(EnvioWhatsApp.id).where(
        EnvioWhatsApp.estado == 'pendente', EnvioWhatsApp.disponivel_em <= momento,
        (EnvioWhatsApp.expira_em.is_(None)) | (EnvioWhatsApp.expira_em > momento),
    ).order_by(EnvioWhatsApp.disponivel_em, EnvioWhatsApp.criado_em, EnvioWhatsApp.id).limit(1)
    if tipos is not None:
        candidato = candidato.where(EnvioWhatsApp.tipo.in_(tipos))
    dialect = db.get_bind().dialect.name
    if dialect == 'postgresql':
        candidato = candidato.with_for_update(skip_locked=True)
    elif dialect != 'sqlite':
        raise RuntimeError('Banco sem estratégia de reserva atômica.')
    token = str(uuid4())
    stmt = update(EnvioWhatsApp).where(
        EnvioWhatsApp.id == candidato.scalar_subquery(), EnvioWhatsApp.estado == 'pendente',
    ).values(estado='reservado', reserva_token=token,
             reservado_ate=momento + timedelta(seconds=prazo_segundos)).returning(
                 EnvioWhatsApp.id, EnvioWhatsApp.destinatario, EnvioWhatsApp.mensagem)
    row = (await db.execute(stmt)).first()
    return EnvioReservado(row.id, token, row.destinatario, row.mensagem) if row else None


async def marcar_envio_iniciado(db, reserva, *, agora=None, prazo_segundos=120):
    if type(prazo_segundos) is not int or prazo_segundos <= 0:
        raise ValueError('Prazo de envio inválido.')
    momento = _agora(agora)
    result = await db.execute(update(EnvioWhatsApp).where(
        EnvioWhatsApp.id == reserva.id, EnvioWhatsApp.reserva_token == reserva.token,
        EnvioWhatsApp.estado == 'reservado', EnvioWhatsApp.reservado_ate > momento,
        (EnvioWhatsApp.expira_em.is_(None)) | (EnvioWhatsApp.expira_em > momento),
    ).values(estado='enviando', iniciado_em=momento,
             reservado_ate=momento + timedelta(seconds=prazo_segundos),
             tentativas=EnvioWhatsApp.tentativas + 1))
    return result.rowcount == 1


async def finalizar_envio(db, reserva, resultado, *, agora=None):
    if not isinstance(resultado, ResultadoEnvioWhatsApp):
        raise ValueError('Resultado de transporte inválido.')
    momento = _agora(agora)
    evento = (await db.execute(select(EnvioWhatsApp).where(
        EnvioWhatsApp.id == reserva.id, EnvioWhatsApp.reserva_token == reserva.token,
        EnvioWhatsApp.estado == 'enviando'))).scalar_one_or_none()
    if evento is None:
        return False
    proxima = momento + timedelta(seconds=60 * 2 ** max(0, evento.tentativas - 1))
    repetir = (resultado.retentativa_segura and evento.tentativas < 3
               and (_utc_banco(evento.expira_em) is None or proxima < _utc_banco(evento.expira_em)))
    estado = ('pendente' if repetir else 'rejeitado') if resultado.estado is EstadoEnvioWhatsApp.NAO_ENVIADO else resultado.estado.value
    values = dict(estado=estado, ultimo_erro=resultado.codigo_erro, status_http=resultado.status_http,
                  finalizado_em=None if repetir else momento, reserva_token=None, reservado_ate=None)
    if repetir:
        values['disponivel_em'] = proxima
    result = await db.execute(update(EnvioWhatsApp).where(
        EnvioWhatsApp.id == reserva.id, EnvioWhatsApp.reserva_token == reserva.token,
        EnvioWhatsApp.estado == 'enviando',
    ).values(**values))
    return result.rowcount == 1


async def processar_proximo(session_factory, enviar, *, agora=None, validar=None, apos_resultado=None, tipos=None):
    """Processa no máximo um evento; transporte é injetado explicitamente.

    Não é iniciado pelo lifespan. Não mantém sessão/transação durante HTTP.
    """
    async with session_factory() as db:
        async with db.begin():
            await recuperar_reservas(db, agora=agora)
            reserva = await reservar_proximo(db, agora=agora, tipos=tipos)
    if reserva is None:
        return None
    async with session_factory() as db:
        async with db.begin():
            if validar is not None and not await validar(db, reserva, agora=agora):
                await db.execute(update(EnvioWhatsApp).where(
                    EnvioWhatsApp.id == reserva.id, EnvioWhatsApp.reserva_token == reserva.token,
                    EnvioWhatsApp.estado == 'reservado',
                ).values(estado='cancelado', finalizado_em=_agora(agora),
                         reserva_token=None, reservado_ate=None, ultimo_erro='origem_alterada'))
                iniciado = False
            else:
                iniciado = await marcar_envio_iniciado(db, reserva, agora=agora)
    if not iniciado:
        return None
    try:
        resultado = await enviar(reserva.destinatario, reserva.mensagem)
        if not isinstance(resultado, ResultadoEnvioWhatsApp):
            resultado = ResultadoEnvioWhatsApp(EstadoEnvioWhatsApp.INCERTO, 'erro_inesperado')
    except Exception:
        resultado = ResultadoEnvioWhatsApp(EstadoEnvioWhatsApp.INCERTO, 'erro_inesperado')
    async with session_factory() as db:
        async with db.begin():
            aplicado = await finalizar_envio(db, reserva, resultado, agora=agora)
            if aplicado and apos_resultado is not None:
                await apos_resultado(db, reserva, resultado, agora=agora)
    return reserva.id
