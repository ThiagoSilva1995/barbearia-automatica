"""Identidades e invalidação, somente em sessões explicitamente preparadas."""
from uuid import UUID, uuid4
from sqlalchemy import BigInteger, Integer, String, case, column, event, func, inspect, literal, select, table, update
from app.services.coordenacao_agenda import _CLIENTE_EXCLUSAO_LOCK
from app.models import Agendamento, Cliente
from app.models.envio_whatsapp import EnvioWhatsApp

ORIGENS = {
    'cliente': table('clientes', column('id', Integer), column('whatsapp_origem_uuid', String(36))),
    'agendamento': table('agendamentos', column('id', Integer), column('whatsapp_origem_uuid', String(36))),
}
TIPOS_LEMBRETE = ('lembrete_24h', 'lembrete_1h', 'lembrete_30min')


async def obter_uuid_origem(db, tipo, identificador, *, criar=False):
    origem = ORIGENS[tipo]
    await db.flush()
    if type(identificador) is not int or identificador <= 0:
        raise ValueError('Identificador de origem inválido.')
    if criar:
        value = await db.scalar(update(origem).where(origem.c.id == identificador).values(
            whatsapp_origem_uuid=case((origem.c.whatsapp_origem_uuid.is_(None), str(uuid4())),
                                      else_=origem.c.whatsapp_origem_uuid)
        ).returning(origem.c.whatsapp_origem_uuid))
    else:
        value = await db.scalar(select(origem.c.whatsapp_origem_uuid).where(origem.c.id == identificador))
    return str(UUID(value)) if value is not None else None


def _cancelar(conn, criterio):
    # Cancelamento e outros eventos futuros não são apagados/invalidados aqui.
    conn.execute(update(EnvioWhatsApp).where(
        criterio, EnvioWhatsApp.estado.in_(('pendente', 'reservado')),
        EnvioWhatsApp.tipo.in_((*TIPOS_LEMBRETE, 'aniversario')),
    ).values(estado='cancelado', reserva_token=None, reservado_ate=None,
             ultimo_erro='origem_alterada', finalizado_em=func.now()))


def _antes_flush(session, flush_context, instances):
    alteracoes = []
    for obj in list(session.dirty):
        state = inspect(obj)
        if isinstance(obj, Agendamento):
            mudou_hora = any(state.attrs[name].history.has_changes() for name in ('data', 'hora'))
            mudou_outro = any(state.attrs[name].history.has_changes()
                              for name in ('cliente_id', 'barbeiro_id', 'servicos'))
            pagou = state.attrs.pago.history.has_changes() and obj.pago
            if mudou_hora or mudou_outro or pagou:
                alteracoes.append(('agendamento', obj.id, mudou_hora))
        elif isinstance(obj, Cliente) and any(state.attrs[name].history.has_changes()
                                              for name in ('telefone', 'nome', 'data_nascimento')):
            alteracoes.append(('cliente', obj.id, False))
    for obj in list(session.deleted):
        if isinstance(obj, Agendamento):
            alteracoes.append(('agendamento', obj.id, False))
        elif isinstance(obj, Cliente):
            alteracoes.append(('cliente', obj.id, False))
    if not alteracoes:
        return
    conn = session.connection()
    if conn.dialect.name == 'postgresql':
        conn.execute(select(func.pg_advisory_xact_lock_shared(
            literal(_CLIENTE_EXCLUSAO_LOCK, type_=BigInteger))))
    # A validação do envio bloqueia origem antes do evento. A invalidação precisa
    # da mesma ordem, inclusive quando a edição ORM não pediu FOR UPDATE antes.
    for tipo, identifier in sorted({(kind, key) for kind, key, _ in alteracoes}):
        origem = ORIGENS[tipo]
        if conn.dialect.name == 'postgresql':
            conn.execute(select(origem.c.id).where(origem.c.id == identifier).with_for_update())
        else:
            conn.execute(update(origem).where(origem.c.id == identifier).values(id=origem.c.id))
    for tipo, identifier, mudou_hora in alteracoes:
        criterio = (EnvioWhatsApp.agendamento_id == identifier if tipo == 'agendamento'
                    else EnvioWhatsApp.cliente_id == identifier)
        _cancelar(conn, criterio)
        if mudou_hora:
            origem = ORIGENS['agendamento']
            conn.execute(update(origem).where(origem.c.id == identifier).values(whatsapp_origem_uuid=None))


def preparar_sessao_duravel(db):
    """Exige schema já preparado; não é chamado pelas sessões normais atuais."""
    sync = db.sync_session
    if not sync.info.get('whatsapp_duravel_preparado'):
        event.listen(sync, 'before_flush', _antes_flush)
        sync.info['whatsapp_duravel_preparado'] = True
