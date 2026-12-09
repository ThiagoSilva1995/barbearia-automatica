"""Tabelas opcionais de marketing; nunca registradas na Base principal."""
from uuid import uuid4
from sqlalchemy import (Column, Integer, String, Text, Boolean, ForeignKey, UniqueConstraint,
                        CheckConstraint, Index, JSON)
from sqlalchemy.orm import DeclarativeBase
from app.models.cliente import Cliente
from app.models.pagamento_registrado import InstanteUTC

class BaseOfertas(DeclarativeBase):
    pass

def pk():return Column(String(36),primary_key=True,default=lambda:str(uuid4()))
def instante(nullable=False):return Column(InstanteUTC(),nullable=nullable)

class TitularOferta(BaseOfertas):
    __tablename__='ofertas_titulares'
    id=pk()
    cliente_id=Column(Integer,ForeignKey(Cliente.__table__.c.id,ondelete='SET NULL'),unique=True)

class DestinoOferta(BaseOfertas):
    __tablename__='ofertas_destinos'
    __table_args__=(CheckConstraint('geracao >= 1',name='ck_ofertas_destino_geracao'),)
    id=pk()
    telefone_cifrado=Column(Text,nullable=False)
    geracao=Column(Integer,nullable=False,default=1)
    suprimido=Column(Boolean,nullable=False,default=False)

class IndiceDestinoOferta(BaseOfertas):
    __tablename__='ofertas_indices_destino'
    versao=Column(String(40),primary_key=True)
    digest=Column(String(64),primary_key=True)
    destino_id=Column(String(36),ForeignKey('ofertas_destinos.id',ondelete='RESTRICT'),nullable=False,index=True)

class PreferenciaOferta(BaseOfertas):
    __tablename__='ofertas_preferencias'
    __table_args__=(UniqueConstraint('titular_id','destino_id',name='uq_ofertas_preferencia'),
        CheckConstraint("estado = 'pendente_verificacao' OR estado = 'ativo' OR estado = 'revogado'",name='ck_ofertas_preferencia_estado'),
        CheckConstraint('versao >= 1',name='ck_ofertas_preferencia_versao'))
    id=pk()
    titular_id=Column(String(36),ForeignKey('ofertas_titulares.id',ondelete='RESTRICT'),nullable=False)
    destino_id=Column(String(36),ForeignKey('ofertas_destinos.id',ondelete='RESTRICT'),nullable=False,index=True)
    estado=Column(String(30),nullable=False)
    versao=Column(Integer,nullable=False,default=1)
    texto_versao=Column(String(30),nullable=False)
    texto_aceito=Column(Text,nullable=False)
    aceite_em=instante()
    verificado_em=instante(True)
    revogado_em=instante(True)
    sessao_digest=Column(String(64),nullable=False)
    origem=Column(String(50),nullable=False)

class DesafioOferta(BaseOfertas):
    __tablename__='ofertas_desafios'
    __table_args__=(CheckConstraint('tentativas >= 0 AND tentativas <= 5',name='ck_ofertas_desafio_tentativas'),
        CheckConstraint("estado = 'pendente' OR estado = 'confirmado' OR estado = 'substituido' OR estado = 'bloqueado' OR estado = 'expirado' OR estado = 'invalidado' OR estado = 'incerto'",name='ck_ofertas_desafio_estado'),
        Index('ix_ofertas_desafio_rate','criado_em','origem_digest'))
    id=pk()
    preferencia_id=Column(String(36),ForeignKey('ofertas_preferencias.id',ondelete='RESTRICT'),nullable=False,index=True)
    destino_id=Column(String(36),ForeignKey('ofertas_destinos.id',ondelete='RESTRICT'),nullable=False,index=True)
    titular_id=Column(String(36),ForeignKey('ofertas_titulares.id',ondelete='RESTRICT'),nullable=False,index=True)
    geracao=Column(Integer,nullable=False)
    sessao_digest=Column(String(64),nullable=False)
    origem_digest=Column(String(64),nullable=False)
    codigo_digest=Column(String(64))
    estado=Column(String(20),nullable=False,default='pendente')
    tentativas=Column(Integer,nullable=False,default=0)
    criado_em=instante()
    expira_em=instante()

class TokenDescadastroOferta(BaseOfertas):
    __tablename__='ofertas_tokens_descadastro'
    digest=Column(String(64),primary_key=True)
    destino_id=Column(String(36),ForeignKey('ofertas_destinos.id',ondelete='RESTRICT'),nullable=False,index=True)
    criado_em=instante()

class CampanhaOferta(BaseOfertas):
    __tablename__='ofertas_campanhas'
    __table_args__=(CheckConstraint('elegiveis >= 0 AND programados >= 0 AND programados <= elegiveis',name='ck_ofertas_campanha_totais'),)
    id=pk()
    promocao_chave=Column(String(36),unique=True,nullable=False)
    promocao_id=Column(Integer)
    operacao_digest=Column(String(64),unique=True,nullable=False)
    operador=Column(String(100),nullable=False)
    termos_digest=Column(String(64),nullable=False)
    regra_snapshot=Column(JSON,nullable=False)
    texto_modelo=Column(Text,nullable=False)
    elegiveis=Column(Integer,nullable=False)
    programados=Column(Integer,nullable=False)
    motivo=Column(String(50))
    criada_em=instante()
    expira_em=instante()
    politica_versao=Column(Integer,nullable=False,default=1)

class DestinatarioOferta(BaseOfertas):
    __tablename__='ofertas_destinatarios'
    __table_args__=(UniqueConstraint('campanha_id','destino_id',name='uq_ofertas_campanha_destino'),
        CheckConstraint("estado = 'pendente' OR estado = 'reservado' OR estado = 'enviando' OR estado = 'aceito_api' OR estado = 'rejeitado' OR estado = 'incerto' OR estado = 'cancelado'",name='ck_ofertas_destinatario_estado'),
        CheckConstraint('tentativas >= 0 AND tentativas <= 3',name='ck_ofertas_destinatario_tentativas'),
        Index('ix_ofertas_destinatario_fila','estado','disponivel_em'))
    id=pk()
    campanha_id=Column(String(36),ForeignKey('ofertas_campanhas.id',ondelete='RESTRICT'),nullable=False)
    destino_id=Column(String(36),ForeignKey('ofertas_destinos.id',ondelete='RESTRICT'),nullable=False)
    preferencia_id=Column(String(36),ForeignKey('ofertas_preferencias.id',ondelete='RESTRICT'),nullable=False)
    preferencia_versao=Column(Integer,nullable=False)
    geracao=Column(Integer,nullable=False)
    payload_cifrado=Column(Text)
    estado=Column(String(20),nullable=False,default='pendente')
    tentativas=Column(Integer,nullable=False,default=0)
    disponivel_em=instante()
    expira_em=instante()
    reserva_token=Column(String(36))
    reservado_ate=instante(True)
    iniciado_em=instante(True)
    finalizado_em=instante(True)
    ultimo_erro=Column(String(50))
    status_http=Column(Integer)
    conteudo_removido=Column(Boolean,nullable=False,default=False)

class ControleOferta(BaseOfertas):
    __tablename__='ofertas_controle'
    id=Column(Integer,primary_key=True)
    lease_token=Column(String(36))
    lease_ate=instante(True)
    proximo_inicio=instante(True)
    pausado=Column(Boolean,nullable=False,default=False)

class TentativaOferta(BaseOfertas):
    __tablename__='ofertas_tentativas'
    id=pk()
    destinatario_id=Column(String(36),ForeignKey('ofertas_destinatarios.id',ondelete='RESTRICT'),nullable=False)
    iniciado_em=Column(InstanteUTC(),nullable=False,index=True)


class EvidenciaOferta(BaseOfertas):
    __tablename__='ofertas_evidencias'
    id=pk()
    preferencia_id=Column(String(36),ForeignKey('ofertas_preferencias.id',ondelete='RESTRICT'),nullable=False,index=True)
    tipo=Column(String(30),nullable=False)
    snapshot_cifrado=Column(Text)
    criado_em=instante()
    preservar_ate=instante(True)


class PlanoAvisoOferta(BaseOfertas):
    __tablename__='ofertas_planos_aviso'
    __table_args__=(
        CheckConstraint('politica_versao = 2',name='ck_ofertas_plano_politica_versao'),
        CheckConstraint("modalidade = 'semanal' OR modalidade = 'pontual' OR modalidade = 'primeira_ativacao' OR modalidade = 'desativado'",name='ck_ofertas_plano_modalidade'),
        CheckConstraint('ativacao_seq >= 0',name='ck_ofertas_plano_ativacao_seq'),
        CheckConstraint('ultimo_elegiveis >= 0 AND ultimo_programados >= 0 AND ultimo_programados <= ultimo_elegiveis',name='ck_ofertas_plano_totais'),
    )
    id=pk()
    promocao_chave=Column(String(36),unique=True,nullable=False)
    promocao_id=Column(Integer)
    politica_versao=Column(Integer,nullable=False,default=2)
    modalidade=Column(String(30),nullable=False)
    pontual_em=instante(True)
    ativa=Column(Boolean,nullable=False,default=False)
    ativacao_seq=Column(Integer,nullable=False,default=0)
    termos_digest=Column(String(64),nullable=False,default='')
    regra_snapshot=Column(JSON,nullable=False,default=dict)
    texto_modelo=Column(Text,nullable=False,default='')
    ultimo_elegiveis=Column(Integer,nullable=False,default=0)
    ultimo_programados=Column(Integer,nullable=False,default=0)
    ultimo_motivo=Column(String(50))
    criado_em=instante()
    atualizado_em=instante()


class SlotAvisoOferta(BaseOfertas):
    __tablename__='ofertas_slots_aviso'
    __table_args__=(
        UniqueConstraint('plano_id','aviso_em',name='uq_ofertas_slot_plano_aviso'),
    )
    id=pk()
    plano_id=Column(String(36),ForeignKey('ofertas_planos_aviso.id',ondelete='RESTRICT'),nullable=False,index=True)
    aviso_em=instante()


class OcorrenciaAvisoOferta(BaseOfertas):
    __tablename__='ofertas_ocorrencias_aviso'
    __table_args__=(
        UniqueConstraint('slot_id','ativacao_seq',name='uq_ofertas_ocorrencia_slot_seq'),
        CheckConstraint('ativacao_seq >= 1',name='ck_ofertas_ocorrencia_seq'),
        CheckConstraint('elegiveis >= 0 AND programados >= 0 AND programados <= elegiveis',name='ck_ofertas_ocorrencia_totais'),
    )
    id=pk()
    plano_id=Column(String(36),ForeignKey('ofertas_planos_aviso.id',ondelete='RESTRICT'),nullable=False,index=True)
    slot_id=Column(String(36),ForeignKey('ofertas_slots_aviso.id',ondelete='RESTRICT'),nullable=False,index=True)
    ativacao_seq=Column(Integer,nullable=False)
    origens=Column(JSON,nullable=False)
    operador=Column(String(100),nullable=False)
    termos_digest=Column(String(64),nullable=False)
    regra_snapshot=Column(JSON,nullable=False)
    texto_modelo=Column(Text,nullable=False)
    elegiveis=Column(Integer,nullable=False)
    programados=Column(Integer,nullable=False)
    motivo=Column(String(50))
    criada_em=instante()
    expira_em=instante()


class ReciboOperacaoAvisoOferta(BaseOfertas):
    __tablename__='ofertas_recibos_operacao'
    __table_args__=(
        CheckConstraint('ativacao_seq >= 0',name='ck_ofertas_recibo_seq'),
    )
    operacao_digest=Column(String(64),primary_key=True)
    plano_id=Column(String(36),ForeignKey('ofertas_planos_aviso.id',ondelete='RESTRICT'),nullable=False,index=True)
    ativacao_seq=Column(Integer,nullable=False)
    estado_desejado=Column(Boolean,nullable=False)
    campos_digest=Column(String(64),nullable=False)
    ocorrencia_id=Column(String(36),ForeignKey('ofertas_ocorrencias_aviso.id',ondelete='SET NULL'))
    criado_em=instante()


class IntencaoEnvioOferta(BaseOfertas):
    __tablename__='ofertas_intencoes_envio'
    __table_args__=(
        UniqueConstraint('ocorrencia_id','destino_id',name='uq_ofertas_intencao_ocorrencia_destino'),
        CheckConstraint("estado = 'pendente' OR estado = 'reservado' OR estado = 'enviando' OR estado = 'aceito_api' OR estado = 'rejeitado' OR estado = 'incerto' OR estado = 'cancelado'",name='ck_ofertas_intencao_estado'),
        CheckConstraint('tentativas >= 0 AND tentativas <= 3',name='ck_ofertas_intencao_tentativas'),
        Index('ix_ofertas_intencao_fila','estado','disponivel_em'),
    )
    id=pk()
    ocorrencia_id=Column(String(36),ForeignKey('ofertas_ocorrencias_aviso.id',ondelete='RESTRICT'),nullable=False,index=True)
    plano_id=Column(String(36),ForeignKey('ofertas_planos_aviso.id',ondelete='RESTRICT'),nullable=False,index=True)
    slot_id=Column(String(36),ForeignKey('ofertas_slots_aviso.id',ondelete='RESTRICT'),nullable=False,index=True)
    ativacao_seq=Column(Integer,nullable=False)
    destino_id=Column(String(36),ForeignKey('ofertas_destinos.id',ondelete='RESTRICT'),nullable=False,index=True)
    preferencia_id=Column(String(36),ForeignKey('ofertas_preferencias.id',ondelete='RESTRICT'),nullable=False)
    preferencia_versao=Column(Integer,nullable=False)
    geracao=Column(Integer,nullable=False)
    payload_cifrado=Column(Text)
    estado=Column(String(20),nullable=False,default='pendente')
    tentativas=Column(Integer,nullable=False,default=0)
    disponivel_em=instante()
    expira_em=instante()
    reserva_token=Column(String(36))
    reservado_ate=instante(True)
    iniciado_em=instante(True)
    finalizado_em=instante(True)
    ultimo_erro=Column(String(50))
    status_http=Column(Integer)
    conteudo_removido=Column(Boolean,nullable=False,default=False)


class ConsumoSlotOferta(BaseOfertas):
    __tablename__='ofertas_consumos_slot'
    __table_args__=(
        CheckConstraint("estado = 'enviando' OR estado = 'aceito_api' OR estado = 'rejeitado' OR estado = 'incerto' OR estado = 'repeticao_segura'",name='ck_ofertas_consumo_estado'),
        CheckConstraint('tentativas >= 1 AND tentativas <= 3',name='ck_ofertas_consumo_tentativas'),
    )
    slot_id=Column(String(36),ForeignKey('ofertas_slots_aviso.id',ondelete='RESTRICT'),primary_key=True)
    destino_id=Column(String(36),ForeignKey('ofertas_destinos.id',ondelete='RESTRICT'),primary_key=True)
    intencao_id=Column(String(36),ForeignKey('ofertas_intencoes_envio.id',ondelete='RESTRICT'),nullable=False,index=True)
    estado=Column(String(20),nullable=False)
    tentativas=Column(Integer,nullable=False,default=1)
    atualizado_em=instante()


class TentativaIntencaoOferta(BaseOfertas):
    __tablename__='ofertas_tentativas_v2'
    id=pk()
    intencao_id=Column(String(36),ForeignKey('ofertas_intencoes_envio.id',ondelete='RESTRICT'),nullable=False)
    iniciado_em=Column(InstanteUTC(),nullable=False,index=True)
