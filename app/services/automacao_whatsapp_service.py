"""Integração opcional dos produtores; não é instalada pelo lifespan atual."""
from datetime import datetime, time, timedelta, timezone
from sqlalchemy import select, update
from sqlalchemy.orm import selectinload
import pytz
from app.models import Agendamento, Cliente, Configuracao
from app.models.envio_whatsapp import EnvioWhatsApp
from app.services.envio_whatsapp_service import _agora, processar_proximo, registrar_envio
from app.services.origem_whatsapp_service import obter_uuid_origem, preparar_sessao_duravel, TIPOS_LEMBRETE
from app.services.coordenacao_agenda import proteger_gravacao_agenda
from app.services.resultado_whatsapp import EstadoEnvioWhatsApp

TZ = pytz.timezone('America/Sao_Paulo')
FLAGS = {'24h': 'lembrete_24h_enviado', '1h': 'lembrete_1h_enviado', '30min': 'lembrete_30min_enviado'}
LIMITES = {'24h': 1380, '1h': 50, '30min': 20}


def _telefone(value):
    digits = ''.join(filter(str.isdigit, value or ''))
    return digits if digits.isascii() and 10 <= len(digits) <= 20 else None


class AcaoManualBloqueada(ValueError):
    """Recusa operacional sem expor dados do destinatário."""


class AutomacaoWhatsAppDuravel:
    def __init__(self, *, pular_aniversario_legado=None, relogio=None):
        if pular_aniversario_legado is not None and type(pular_aniversario_legado) is not bool:
            raise ValueError('Política de aniversário inválida.')
        self.pular_legado = pular_aniversario_legado
        self.relogio = relogio or (lambda: datetime.now(timezone.utc))

    def agora(self, value=None):
        return _agora(self.relogio() if value is None else value)

    def preparar_sessao(self, db):
        preparar_sessao_duravel(db)

    async def _agendamento(self, db, identifier, *, bloquear=False):
        self.preparar_sessao(db)
        await proteger_gravacao_agenda(db)
        if bloquear:
            from app.services.agendamento_service import bloquear_remarcacao_agendamento
            if await bloquear_remarcacao_agendamento(db, identifier) is None:
                return None, None
        origem = await obter_uuid_origem(db, 'agendamento', identifier, criar=True)
        if origem is None:
            return None, None
        stmt = select(Agendamento).where(Agendamento.id == identifier).options(
            selectinload(Agendamento.cliente), selectinload(Agendamento.barbeiro),
            selectinload(Agendamento.servicos)).execution_options(populate_existing=True)
        return (await db.execute(stmt)).scalar_one_or_none(), origem

    async def _cliente(self, db, identifier):
        self.preparar_sessao(db)
        await proteger_gravacao_agenda(db)
        origem = await obter_uuid_origem(db, 'cliente', identifier, criar=True)
        if origem is None:
            return None, None
        stmt = select(Cliente).where(Cliente.id == identifier).execution_options(populate_existing=True)
        return (await db.execute(stmt)).scalar_one_or_none(), origem

    async def _registrar(self, db, *, origem, tipo, referencia, cliente_id, agendamento_id,
                         telefone, mensagem, momento, expira):
        evento = (await db.execute(select(EnvioWhatsApp).where(
            EnvioWhatsApp.origem_uuid == origem, EnvioWhatsApp.tipo == tipo,
            EnvioWhatsApp.referencia == referencia, EnvioWhatsApp.destino == 'cliente',
        ))).scalar_one_or_none()
        if evento is not None:
            # Atualizar conteúdo só antes de qualquer tentativa; nunca repetir um
            # envio aceito/incerto por causa de alteração de texto ou cadastro.
            pode_atualizar = (evento.tentativas == 0 and (
                evento.estado in ('pendente', 'reservado')
                or evento.estado == 'cancelado' and evento.ultimo_erro == 'origem_alterada'))
            if pode_atualizar and (evento.mensagem != mensagem or evento.destinatario != telefone
                                   or evento.estado == 'cancelado'):
                await db.execute(update(EnvioWhatsApp).where(
                    EnvioWhatsApp.id == evento.id, EnvioWhatsApp.tentativas == 0,
                    EnvioWhatsApp.estado.in_(('pendente', 'reservado', 'cancelado')),
                ).values(mensagem=mensagem, destinatario=telefone, cliente_id=cliente_id,
                         agendamento_id=agendamento_id, estado='pendente', disponivel_em=momento,
                         expira_em=expira, finalizado_em=None, reserva_token=None,
                         reservado_ate=None, ultimo_erro=None))
                await db.refresh(evento)
            return evento
        return await registrar_envio(db, origem_uuid=origem, tipo=tipo, referencia=referencia,
            destinatario=telefone, mensagem=mensagem, cliente_id=cliente_id,
            agendamento_id=agendamento_id, agora=momento, expira_em=expira)

    async def preparar_lembretes(self, db, *, agora=None):
        from app.services.reminder_service import selecionar_conteudo_lembrete
        self.preparar_sessao(db)
        momento = self.agora(agora)
        local = momento.astimezone(TZ)
        ids = list((await db.execute(select(Agendamento.id).where(
            Agendamento.data.between(local.date(), local.date() + timedelta(days=1)),
            Agendamento.pago.is_(False)).order_by(Agendamento.id))).scalars())
        events = []
        for identifier in ids:
            agd, origem = await self._agendamento(db, identifier)
            if agd is None or agd.pago:
                continue
            conteudo = selecionar_conteudo_lembrete(agd, local)
            if conteudo is None:
                continue
            tipo, mensagem, _ = conteudo
            telefone = _telefone(agd.cliente.telefone)
            if telefone is None:
                continue
            referencia = datetime.combine(agd.data, agd.hora).isoformat()
            horario = TZ.localize(datetime.combine(agd.data, agd.hora))
            expira = horario - timedelta(minutes=LIMITES[tipo]) + timedelta(microseconds=1)
            evento = await self._registrar(db, origem=origem, tipo='lembrete_' + tipo,
                referencia=referencia, cliente_id=agd.cliente_id, agendamento_id=agd.id,
                telefone=telefone, mensagem=mensagem, momento=momento,
                expira=expira.astimezone(timezone.utc))
            events.append(evento.id)
        return events

    async def preparar_aniversarios(self, db, *, agora=None):
        momento = self.agora(agora)
        clientes = list((await db.execute(select(Cliente).order_by(Cliente.id))).scalars())
        return await self.preparar_aniversarios_lista(db, clientes, agora=momento)

    async def preparar_aniversarios_lista(self, db, clientes, *, texto_personalizado=None, agora=None):
        from app.services.whatsapp_service import gerar_mensagem_aniversario
        if self.pular_legado is None:
            raise PermissionError('Defina explicitamente a política de aniversário legado antes de usar o novo fluxo.')
        self.preparar_sessao(db)
        momento = self.agora(agora)
        local = momento.astimezone(TZ)
        # A janela útil anterior começava após o reset das 08:00–08:04.
        if not time(8, 5) <= local.time() < time(23):
            return []
        if texto_personalizado is None:
            config = (await db.execute(select(Configuracao).limit(1))).scalar_one_or_none()
            texto_personalizado = config.msg_aniversario if config else None
        results = []
        for identifier in sorted({cliente.id for cliente in clientes}):
            cliente, origem = await self._cliente(db, identifier)
            if (cliente is None or cliente.data_nascimento is None
                    or (cliente.data_nascimento.month, cliente.data_nascimento.day) != (local.month, local.day)):
                continue
            telefone = _telefone(cliente.telefone)
            if telefone is None:
                continue
            anteriores = list((await db.execute(select(EnvioWhatsApp).where(
                EnvioWhatsApp.origem_uuid == origem, EnvioWhatsApp.tipo == 'aniversario',
            ))).scalars())
            ano = str(local.year)
            atual = next((item for item in anteriores if item.referencia == ano), None)
            if atual is None:
                mensagem = gerar_mensagem_aniversario(cliente, texto_personalizado)
                expira = TZ.localize(datetime.combine(local.date(), time(23))).astimezone(timezone.utc)
                atual = await self._registrar(db, origem=origem, tipo='aniversario', referencia=ano,
                    cliente_id=cliente.id, agendamento_id=None, telefone=telefone,
                    mensagem=mensagem, momento=momento, expira=expira)
                if cliente.parabens_enviado and not anteriores and self.pular_legado:
                    # Não afirmar que houve envio em determinado ano: só suprimir
                    # a primeira ocorrência incerta conforme política explícita.
                    atual.estado = 'cancelado'
                    atual.ultimo_erro = 'legado_sem_ano'
                    atual.finalizado_em = momento
                else:
                    cliente.parabens_enviado = False
            elif (not cliente.parabens_enviado and (atual.estado in ('pendente', 'reservado')
                    or atual.estado == 'cancelado' and atual.ultimo_erro == 'origem_alterada')):
                atual = await self._registrar(db, origem=origem, tipo='aniversario', referencia=ano,
                    cliente_id=cliente.id, agendamento_id=None, telefone=telefone,
                    mensagem=gerar_mensagem_aniversario(cliente, texto_personalizado), momento=momento,
                    expira=TZ.localize(datetime.combine(local.date(), time(23))).astimezone(timezone.utc))
            status = 'enviado_auto' if atual.estado == 'aceito_api' else atual.estado
            results.append({'cliente': cliente, 'status': status, 'mensagem': atual.mensagem})
        return results

    async def validar_reserva(self, db, reserva, *, agora=None):
        from app.services.reminder_service import selecionar_conteudo_lembrete
        momento = self.agora(agora)
        evento = await db.get(EnvioWhatsApp, reserva.id)
        if (evento is None or evento.reserva_token != reserva.token or evento.estado != 'reservado'
                or evento.mensagem != reserva.mensagem or evento.destinatario != reserva.destinatario):
            return False
        if evento.tipo in TIPOS_LEMBRETE:
            agd, origem = await self._agendamento(db, evento.agendamento_id, bloquear=True)
            if agd is None or agd.pago or origem != evento.origem_uuid:
                return False
            conteudo = selecionar_conteudo_lembrete(agd, momento.astimezone(TZ))
            return (conteudo is not None and 'lembrete_' + conteudo[0] == evento.tipo
                    and conteudo[1] == evento.mensagem and _telefone(agd.cliente.telefone) == evento.destinatario
                    and datetime.combine(agd.data, agd.hora).isoformat() == evento.referencia)
        if evento.tipo == 'aniversario':
            cliente, origem = await self._cliente(db, evento.cliente_id)
            local = momento.astimezone(TZ)
            return (cliente is not None and origem == evento.origem_uuid and not cliente.parabens_enviado
                    and _telefone(cliente.telefone) == evento.destinatario and evento.referencia == str(local.year)
                    and cliente.data_nascimento is not None
                    and (cliente.data_nascimento.month, cliente.data_nascimento.day) == (local.month, local.day)
                    and time(8, 5) <= local.time() < time(23))
        return False

    async def apos_resultado(self, db, reserva, resultado, *, agora=None):
        if resultado.estado is not EstadoEnvioWhatsApp.ACEITO:
            return
        evento = await db.get(EnvioWhatsApp, reserva.id)
        if evento.tipo in TIPOS_LEMBRETE:
            agd, origem = await self._agendamento(db, evento.agendamento_id, bloquear=True)
            if (agd is not None and not agd.pago and origem == evento.origem_uuid
                    and datetime.combine(agd.data, agd.hora).isoformat() == evento.referencia):
                setattr(agd, FLAGS[evento.tipo.removeprefix('lembrete_')], True)
        elif evento.tipo == 'aniversario':
            cliente, origem = await self._cliente(db, evento.cliente_id)
            if cliente is not None and origem == evento.origem_uuid and evento.referencia == str(self.agora(agora).astimezone(TZ).year):
                cliente.parabens_enviado = True

    @staticmethod
    def permissao_manual(evento, acao):
        if evento is None:
            return True, None
        if evento.estado == 'cancelado' and evento.ultimo_erro in ('manual_iniciado', 'manual_declarado'):
            return (True, None) if acao == 'marcar' else (
                False, 'Ação manual deste ano já registrada. Não abra outro envio.')
        motivos = {
            'enviando': 'Envio automático em andamento. Aguarde o resultado.',
            'aceito_api': 'Parabéns deste ano já aceitos pela API. Novo envio bloqueado.',
            'incerto': 'Resultado do envio incerto. Ação manual bloqueada para evitar duplicidade.',
        }
        if evento.estado in motivos:
            return False, motivos[evento.estado]
        if evento.estado in ('pendente', 'reservado', 'rejeitado', 'cancelado'):
            return True, None
        return False, 'Estado do envio não permite ação manual.'

    async def listar_aniversarios_painel(self, db, clientes, *, texto_personalizado=None, agora=None):
        momento = self.agora(agora)
        local = momento.astimezone(TZ)
        await self.preparar_aniversarios_lista(db, clientes, texto_personalizado=texto_personalizado, agora=momento)
        result = []
        elegiveis = sorted({c.id for c in clientes if c.data_nascimento is not None
                            and (c.data_nascimento.month, c.data_nascimento.day) == (local.month, local.day)})
        for identifier in elegiveis:
            cliente, origem = await self._cliente(db, identifier)
            if cliente is None or cliente.data_nascimento is None or (
                    cliente.data_nascimento.month, cliente.data_nascimento.day) != (local.month, local.day):
                continue
            evento = (await db.execute(select(EnvioWhatsApp).where(
                EnvioWhatsApp.origem_uuid == origem, EnvioWhatsApp.tipo == 'aniversario',
                EnvioWhatsApp.referencia == str(local.year), EnvioWhatsApp.destino == 'cliente',
            ))).scalar_one_or_none()
            estado = evento.estado if evento else ('aguardando_janela' if local.time() < time(8, 5) else 'janela_encerrada')
            if evento and evento.estado == 'cancelado' and evento.ultimo_erro in ('manual_iniciado', 'manual_declarado'):
                estado = evento.ultimo_erro
            enviar, motivo = self.permissao_manual(evento, 'enviar')
            marcar, _ = self.permissao_manual(evento, 'marcar')
            if _telefone(cliente.telefone) is None:
                enviar = marcar = False
                motivo = 'Telefone do cliente inválido para registrar a ação.'
                if evento is None:
                    estado = 'telefone_invalido'
            result.append({'cliente': cliente, 'status': 'enviado_auto' if estado == 'aceito_api' else estado,
                'mensagem': evento.mensagem if evento else '', 'estado_envio': estado,
                'pode_enviar_manual': enviar, 'pode_marcar_manual': marcar, 'motivo_bloqueio': motivo})
        return result

    async def registrar_acao_manual(self, db, cliente_id, *, acao, agora=None):
        from app.services.whatsapp_service import gerar_mensagem_aniversario
        if acao not in ('enviar', 'marcar'):
            raise ValueError('Ação manual inválida.')
        momento = self.agora(agora)
        cliente, origem = await self._cliente(db, cliente_id)
        if cliente is None:
            raise LookupError('Cliente não encontrado.')
        telefone = _telefone(cliente.telefone)
        if telefone is None:
            raise AcaoManualBloqueada('Telefone do cliente inválido para registrar a ação.')
        ano = str(momento.astimezone(TZ).year)
        evento = (await db.execute(select(EnvioWhatsApp).where(
            EnvioWhatsApp.origem_uuid == origem, EnvioWhatsApp.tipo == 'aniversario',
            EnvioWhatsApp.referencia == ano, EnvioWhatsApp.destino == 'cliente',
        ))).scalar_one_or_none()
        permitido, motivo = self.permissao_manual(evento, acao)
        if not permitido:
            raise AcaoManualBloqueada(motivo)
        config = (await db.execute(select(Configuracao).limit(1))).scalar_one_or_none()
        mensagem = gerar_mensagem_aniversario(cliente, config.msg_aniversario if config else None)
        if evento is None:
            evento = await registrar_envio(db, origem_uuid=origem, tipo='aniversario', referencia=ano,
                destinatario=telefone, mensagem=mensagem, cliente_id=cliente.id, agora=momento)
        # A origem segue bloqueada até o commit do chamador. O worker valida a
        # mesma origem antes de declarar intenção; pendente/reservado é revogado.
        codigo = 'manual_iniciado' if acao == 'enviar' else 'manual_declarado'
        outcome = await db.execute(update(EnvioWhatsApp).where(
            EnvioWhatsApp.id == evento.id,
            EnvioWhatsApp.estado.in_(('pendente', 'reservado', 'rejeitado', 'cancelado')),
        ).values(estado='cancelado', ultimo_erro=codigo, finalizado_em=momento,
                 destinatario=telefone, mensagem=mensagem, reserva_token=None, reservado_ate=None))
        if outcome.rowcount != 1:
            raise AcaoManualBloqueada('Estado do envio mudou. Ação manual não realizada.')
        cliente.parabens_enviado = True
        return cliente, mensagem

    async def processar(self, sessions, enviar, *, agora=None):
        return await processar_proximo(sessions, enviar, agora=self.agora(agora),
            validar=self.validar_reserva, apos_resultado=self.apos_resultado, tipos=(*TIPOS_LEMBRETE, 'aniversario'))
