from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.models.auditoria import AuditoriaAgendamento
from app.models.agendamento import Agendamento
from app.models.cliente import Cliente
from app.models.barbeiro import Barbeiro
from datetime import datetime
import pytz
import logging

logger = logging.getLogger(__name__)
tz_br = pytz.timezone("America/Sao_Paulo")


async def registrar_auditoria(
    db: AsyncSession,
    acao: str,
    agendamento: Agendamento = None,
    agendamento_id: int = None,
    usuario_tipo: str = "sistema",
    usuario_id: int = None,
    usuario_nome: str = None,
    detalhes: dict = None,
    ip_origem: str = None,
    *,
    snapshot: dict = None,
):
    """Registra uma operação na tabela de auditoria"""
    try:
        # Buscar dados do agendamento se fornecido (ou usar snapshot pré-extraído antes de delete)
        cliente_nome = snapshot.get("cliente_nome") if snapshot else None
        barbeiro_nome = snapshot.get("barbeiro_nome") if snapshot else None
        data_agd = snapshot.get("data_agendamento") if snapshot else None
        hora_agd = snapshot.get("hora_agendamento") if snapshot else None
        servicos = snapshot.get("servicos") if snapshot else None
        if snapshot and agendamento_id is None:
            agendamento_id = snapshot.get("agendamento_id")

        if agendamento is not None and snapshot is None:
            agendamento_id = agendamento.id
            data_agd = agendamento.data.isoformat() if agendamento.data else None
            hora_agd = agendamento.hora.strftime("%H:%M") if agendamento.hora else None
            
            # Buscar nomes relacionados
            if agendamento.cliente_id:
                result = await db.execute(
                    select(Cliente).where(Cliente.id == agendamento.cliente_id)
                )
                cliente = result.scalar_one_or_none()
                if cliente:
                    cliente_nome = cliente.nome
            
            if agendamento.barbeiro_id:
                result = await db.execute(
                    select(Barbeiro).where(Barbeiro.id == agendamento.barbeiro_id)
                )
                barbeiro = result.scalar_one_or_none()
                if barbeiro:
                    barbeiro_nome = barbeiro.nome
            
            if agendamento.servicos:
                # Converte objetos Servico em lista de dicionários serializáveis em JSON
                servicos = [
                    {"id": s.id, "nome": s.nome, "preco": float(s.preco) if s.preco else 0.0}
                    for s in agendamento.servicos
                ]
        
        auditoria = AuditoriaAgendamento(
            agendamento_id=agendamento_id,
            acao=acao,
            usuario_tipo=usuario_tipo,
            usuario_id=usuario_id,
            usuario_nome=usuario_nome,
            cliente_nome=cliente_nome,
            barbeiro_nome=barbeiro_nome,
            data_agendamento=data_agd,
            hora_agendamento=hora_agd,
            servicos=servicos,
            detalhes=detalhes,
            ip_origem=ip_origem
        )
        
        db.add(auditoria)
        await db.commit()
        logger.info(f"✅ Auditoria registrada: {acao} (agendamento={agendamento_id})")
        return auditoria
        
    except Exception as e:
        logger.error(f"❌ Erro ao registrar auditoria: {e}")
        # Não quebrar a operação principal se a auditoria falhar
        await db.rollback()
        return None


def _filtrar_auditoria(query, data_inicio, data_fim, acao, agendamento_id):
    if data_inicio:
        query = query.where(AuditoriaAgendamento.criada_em >= data_inicio)
    if data_fim:
        query = query.where(AuditoriaAgendamento.criada_em <= data_fim)
    if acao:
        query = query.where(AuditoriaAgendamento.acao == acao)
    if agendamento_id:
        query = query.where(AuditoriaAgendamento.agendamento_id == agendamento_id)
    return query


async def buscar_auditoria(
    db: AsyncSession,
    data_inicio: datetime = None,
    data_fim: datetime = None,
    acao: str = None,
    agendamento_id: int = None,
    limite: int = 100,
    *, deslocamento: int = 0
):
    """Busca registros de auditoria com filtros"""
    if type(deslocamento) is not int or deslocamento < 0:
        raise ValueError("O deslocamento deve ser inteiro não negativo.")
    query = _filtrar_auditoria(select(AuditoriaAgendamento), data_inicio, data_fim, acao, agendamento_id)
    query = query.order_by(AuditoriaAgendamento.criada_em.desc(), AuditoriaAgendamento.id.desc()).limit(limite).offset(deslocamento)

    result = await db.execute(query)
    return result.scalars().all()


async def resumir_auditoria(db: AsyncSession, data_inicio: datetime = None,
                           data_fim: datetime = None, acao: str = None,
                           agendamento_id: int = None) -> dict:
    """Contagem por ação no resultado completo, sem limitar à página."""
    query = _filtrar_auditoria(select(AuditoriaAgendamento.acao, func.count(AuditoriaAgendamento.id)),
                              data_inicio, data_fim, acao, agendamento_id)
    result = await db.execute(query.group_by(AuditoriaAgendamento.acao))
    return dict(result.all())
