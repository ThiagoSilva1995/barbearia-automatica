"""Fila promocional dedicada, somente execução explícita e transporte simulado.

Não há loop registrado, uso de env ou import da Evolution. Nenhum HTTP em transação.
"""
import asyncio
from datetime import timedelta
from uuid import uuid4
from sqlalchemy import select,update,delete,func
from app.models import Cliente
from app.models.promocao import Promocao
from app.models.ofertas_whatsapp import (CampanhaOferta,DestinatarioOferta,DestinoOferta,
    PreferenciaOferta,TitularOferta,ControleOferta,TentativaOferta,DesafioOferta,EvidenciaOferta,
    PlanoAvisoOferta,SlotAvisoOferta,OcorrenciaAvisoOferta,IntencaoEnvioOferta,ConsumoSlotOferta,
    TentativaIntencaoOferta)
from app.services.ofertas_whatsapp_politica import telefone_canonico,janela,proxima_janela
from app.services.ofertas_whatsapp_ocorrencias import (janela_v2,abertura_v2,devido_agendado,expira_ocorrencia)
from app.services.ofertas_whatsapp_v2 import agenda_do_plano,consumos_bloqueantes,consumo_bloqueia
from app.services.promocao_admin_service import _escrita,regra_do_modelo,vinculos_promocoes
from app.services.resultado_whatsapp import ResultadoEnvioWhatsApp,EstadoEnvioWhatsApp as E
import json

class ExpedidorOfertas:
    def __init__(self,sessions,adaptador,*,aguardar=asyncio.sleep):
        self.sessions=sessions;self.adapter=adaptador;self.aguardar=aguardar

    @property
    def _v2(self):
        return getattr(self.adapter,'politica_versao',1)==2

    async def recuperar(self,db):
        agora=self.adapter.agora()
        await db.execute(update(DestinatarioOferta).where(DestinatarioOferta.estado=='enviando',
            DestinatarioOferta.reservado_ate<=agora).values(estado='incerto',ultimo_erro='worker_interrompido',
                finalizado_em=agora,reserva_token=None,reservado_ate=None))
        await db.execute(update(DestinatarioOferta).where(DestinatarioOferta.estado=='reservado',
            DestinatarioOferta.reservado_ate<=agora).values(estado='pendente',reserva_token=None,reservado_ate=None))
        await db.execute(update(DestinatarioOferta).where(DestinatarioOferta.estado.in_(('pendente','reservado')),
            DestinatarioOferta.expira_em<=agora).values(estado='cancelado',ultimo_erro='campanha_expirada',
                finalizado_em=agora,reserva_token=None,reservado_ate=None))
        if self._v2:
            travadas=(await db.scalars(select(IntencaoEnvioOferta.id).where(IntencaoEnvioOferta.estado=='enviando',
                IntencaoEnvioOferta.reservado_ate<=agora))).all()
            if travadas:
                await db.execute(update(IntencaoEnvioOferta).where(IntencaoEnvioOferta.id.in_(travadas)).values(
                    estado='incerto',ultimo_erro='worker_interrompido',finalizado_em=agora,
                    reserva_token=None,reservado_ate=None))
                await db.execute(update(ConsumoSlotOferta).where(ConsumoSlotOferta.intencao_id.in_(travadas),
                    ConsumoSlotOferta.estado=='enviando').values(estado='incerto',atualizado_em=agora))
            await db.execute(update(IntencaoEnvioOferta).where(IntencaoEnvioOferta.estado=='reservado',
                IntencaoEnvioOferta.reservado_ate<=agora).values(estado='pendente',reserva_token=None,reservado_ate=None))
            await db.execute(update(IntencaoEnvioOferta).where(IntencaoEnvioOferta.estado.in_(('pendente','reservado')),
                IntencaoEnvioOferta.expira_em<=agora).values(estado='cancelado',ultimo_erro='campanha_expirada',
                    finalizado_em=agora,reserva_token=None,reservado_ate=None))

    async def valido(self,db,r):
        if r.expira_em<=self.adapter.agora():return False
        c=await db.get(CampanhaOferta,r.campanha_id)
        stmt=select(Promocao).where(Promocao.chave==c.promocao_chave)
        if db.get_bind().dialect.name=='postgresql':stmt=stmt.with_for_update(read=True)
        p=await db.scalar(stmt.execution_options(populate_existing=True))
        if not p or not p.ativa or p.requer_revisao:return False
        regra=regra_do_modelo(p,(await vinculos_promocoes(db,[p.id]))[p.id])
        _,digest,motivo=await self.adapter.termos(db,regra,bloquear=True)
        if motivo or digest!=c.termos_digest:return False
        stmt=(select(PreferenciaOferta,DestinoOferta,Cliente)
            .join(DestinoOferta,PreferenciaOferta.destino_id==DestinoOferta.id)
            .join(TitularOferta,PreferenciaOferta.titular_id==TitularOferta.id)
            .join(Cliente,TitularOferta.cliente_id==Cliente.id).where(PreferenciaOferta.id==r.preferencia_id))
        if db.get_bind().dialect.name=='postgresql':stmt=stmt.with_for_update(read=True)
        row=(await db.execute(stmt.execution_options(populate_existing=True))).first()
        if not row:return False
        pref,dest,cliente=row
        return (pref.estado=='ativo' and pref.verificado_em is not None and pref.versao==r.preferencia_versao
            and not dest.suprimido and dest.geracao==r.geracao
            and telefone_canonico(cliente.telefone)==self.adapter.abrir(dest.telefone_cifrado))

    def cancelar(self,r,motivo):
        r.estado='cancelado';r.ultimo_erro=motivo;r.finalizado_em=self.adapter.agora()
        r.reserva_token=None;r.reservado_ate=None

    async def valido_v2(self,db,r):
        if r.expira_em<=self.adapter.agora():return False
        plano=await db.get(PlanoAvisoOferta,r.plano_id,populate_existing=True)
        occ=await db.get(OcorrenciaAvisoOferta,r.ocorrencia_id,populate_existing=True)
        if not plano or not plano.ativa or plano.ativacao_seq!=r.ativacao_seq or not occ:return False
        stmt=select(Promocao).where(Promocao.chave==plano.promocao_chave)
        if db.get_bind().dialect.name=='postgresql':stmt=stmt.with_for_update(read=True)
        p=await db.scalar(stmt.execution_options(populate_existing=True))
        if not p or not p.ativa or p.requer_revisao:return False
        regra=regra_do_modelo(p,(await vinculos_promocoes(db,[p.id]))[p.id])
        _,digest,motivo=await self.adapter.termos(db,regra,bloquear=True)
        if motivo or digest!=occ.termos_digest:return False
        stmt=(select(PreferenciaOferta,DestinoOferta,Cliente)
            .join(DestinoOferta,PreferenciaOferta.destino_id==DestinoOferta.id)
            .join(TitularOferta,PreferenciaOferta.titular_id==TitularOferta.id)
            .join(Cliente,TitularOferta.cliente_id==Cliente.id).where(PreferenciaOferta.id==r.preferencia_id))
        if db.get_bind().dialect.name=='postgresql':stmt=stmt.with_for_update(read=True)
        row=(await db.execute(stmt.execution_options(populate_existing=True))).first()
        if not row:return False
        pref,dest,cliente=row
        return (pref.estado=='ativo' and pref.verificado_em is not None and pref.versao==r.preferencia_versao
            and not dest.suprimido and dest.geracao==r.geracao
            and telefone_canonico(cliente.telefone)==self.adapter.abrir(dest.telefone_cifrado))

    async def programar_ocorrencias_devidas(self):
        if not self._v2 or not self.adapter.expedicao_habilitada:return 0
        criadas=0
        async with self.sessions.begin() as db:
            await self.adapter.lock(db,'cron_v2');await _escrita(db);await self.recuperar(db)
            agora=self.adapter.agora()
            planos=(await db.scalars(select(PlanoAvisoOferta).where(PlanoAvisoOferta.ativa==True,
                PlanoAvisoOferta.modalidade.in_(('semanal','pontual'))).order_by(PlanoAvisoOferta.id))).all()
            for plano in planos:
                stmt=select(Promocao).where(Promocao.chave==plano.promocao_chave)
                if db.get_bind().dialect.name=='postgresql':stmt=stmt.with_for_update(read=True)
                p=await db.scalar(stmt.execution_options(populate_existing=True))
                if not p or not p.ativa or p.requer_revisao:continue
                regra=regra_do_modelo(p,(await vinculos_promocoes(db,[p.id]))[p.id])
                agenda=agenda_do_plano(plano)
                alvo=devido_agendado(regra,agenda,agora,ativa=True)
                if alvo is None:continue
                texto,digest,motivo_termos=await self.adapter.termos(db,regra,bloquear=True)
                if motivo_termos:continue
                slot=await db.scalar(select(SlotAvisoOferta).where(SlotAvisoOferta.plano_id==plano.id,
                    SlotAvisoOferta.aviso_em==alvo.aviso_em))
                if slot is None:
                    slot=SlotAvisoOferta(plano_id=plano.id,aviso_em=alvo.aviso_em)
                    db.add(slot);await db.flush()
                occ=await db.scalar(select(OcorrenciaAvisoOferta).where(OcorrenciaAvisoOferta.slot_id==slot.id,
                    OcorrenciaAvisoOferta.ativacao_seq==plano.ativacao_seq))
                if occ is not None:
                    occ.origens=sorted(set(occ.origens)|set(alvo.origens))
                    continue
                base=await self.adapter.calcular_publico(db,bloquear=True)
                publico=base['destinatarios']
                expira=expira_ocorrencia(regra,alvo.aviso_em)
                consumos=await consumos_bloqueantes(db,slot.id)
                disponiveis=[d for d in publico if not consumo_bloqueia(consumos.get(d['destino_id']))]
                motivo=('publico_excedido' if len(publico)>1000 else 'publico_vazio' if not publico
                    else 'todos_destinos_consumidos' if not disponiveis else None)
                programar=disponiveis if motivo is None else []
                snap=json.loads(regra.json_snapshot())
                occ=OcorrenciaAvisoOferta(plano_id=plano.id,slot_id=slot.id,ativacao_seq=plano.ativacao_seq,
                    origens=sorted(alvo.origens),operador='agendador_v2',termos_digest=digest,
                    regra_snapshot=snap,texto_modelo=texto,elegiveis=len(publico),programados=len(programar),
                    motivo=motivo,criada_em=agora,expira_em=expira)
                db.add(occ);await db.flush()
                disponivel=max(agora,alvo.aviso_em)
                for item in programar:
                    cons=consumos.get(item['destino_id'])
                    db.add(IntencaoEnvioOferta(ocorrencia_id=occ.id,plano_id=plano.id,slot_id=slot.id,
                        ativacao_seq=plano.ativacao_seq,destino_id=item['destino_id'],
                        preferencia_id=item['preferencia_id'],preferencia_versao=item['versao'],
                        geracao=item['geracao'],estado='pendente',
                        tentativas=cons.tentativas if cons and not consumo_bloqueia(cons) else 0,
                        disponivel_em=disponivel,expira_em=expira,conteudo_removido=False))
                plano.termos_digest=digest;plano.texto_modelo=texto;plano.regra_snapshot=snap
                plano.ultimo_elegiveis=len(publico);plano.ultimo_programados=len(programar)
                plano.ultimo_motivo=motivo;plano.atualizado_em=agora
                criadas+=1
        return criadas

    async def materializar(self,*,limite=100):
        if type(limite) is not int or not 1<=limite<=100:raise ValueError('Lote de materialização inválido.')
        if not self.adapter.expedicao_habilitada:return 0
        if self._v2:
            await self.programar_ocorrencias_devidas()
            total=0
            async with self.sessions.begin() as db:
                await self.adapter.lock(db,'materializar');await _escrita(db);await self.recuperar(db)
                rows=(await db.scalars(select(IntencaoEnvioOferta).where(IntencaoEnvioOferta.estado=='pendente',
                    IntencaoEnvioOferta.payload_cifrado.is_(None),IntencaoEnvioOferta.conteudo_removido==False)
                    .order_by(IntencaoEnvioOferta.id).limit(limite))).all()
                for r in rows:
                    if not await self.valido_v2(db,r):self.cancelar(r,'origem_alterada');continue
                    occ=await db.get(OcorrenciaAvisoOferta,r.ocorrencia_id);d=await db.get(DestinoOferta,r.destino_id)
                    token=await self.adapter.novo_token_descadastro(db,d.id)
                    marker='[link individual de descadastro]';partes=occ.texto_modelo.rsplit(marker,1)
                    if len(partes)!=2:raise RuntimeError('Modelo sem descadastro; lote revertido.')
                    texto=partes[0]+self.adapter.base_url+'/ofertas/descadastro/'+token+partes[1]
                    r.payload_cifrado=self.adapter.cifrar(dict(telefone=self.adapter.abrir(d.telefone_cifrado),mensagem=texto));total+=1
            return total
        total=0
        async with self.sessions.begin() as db:
            await self.adapter.lock(db,'materializar');await _escrita(db);await self.recuperar(db)
            rows=(await db.scalars(select(DestinatarioOferta).where(DestinatarioOferta.estado=='pendente',
                DestinatarioOferta.payload_cifrado.is_(None),DestinatarioOferta.conteudo_removido==False)
                .order_by(DestinatarioOferta.id).limit(limite))).all()
            for r in rows:
                if not await self.valido(db,r):self.cancelar(r,'origem_alterada');continue
                c=await db.get(CampanhaOferta,r.campanha_id);d=await db.get(DestinoOferta,r.destino_id)
                token=await self.adapter.novo_token_descadastro(db,d.id)
                marker='[link individual de descadastro]';partes=c.texto_modelo.rsplit(marker,1)
                if len(partes)!=2:raise RuntimeError('Modelo sem descadastro; lote revertido.')
                texto=partes[0]+self.adapter.base_url+'/ofertas/descadastro/'+token+partes[1]
                r.payload_cifrado=self.adapter.cifrar(dict(telefone=self.adapter.abrir(d.telefone_cifrado),mensagem=texto));total+=1
        return total

    async def adquirir_lease(self):
        async with self.sessions.begin() as db:
            await self.adapter.lock(db,'lease');await self.recuperar(db)
            c=await db.get(ControleOferta,1,populate_existing=True);agora=self.adapter.agora()
            if c.pausado or c.lease_token and c.lease_ate and c.lease_ate>agora:return None
            lease=str(uuid4());c.lease_token=lease;c.lease_ate=agora+timedelta(seconds=120)
            return lease

    async def iniciar(self,lease):
        async with self.sessions.begin() as db:
            await self.adapter.lock(db,'enviar');await _escrita(db)
            agora=self.adapter.agora();c=await db.get(ControleOferta,1,populate_existing=True)
            if c.lease_token!=lease or c.lease_ate<=agora or c.pausado:return None,0,'lease_indisponivel'
            janela_ok=janela_v2(agora) if self._v2 else janela(agora)
            if not self.adapter.expedicao_habilitada or not janela_ok:return None,0,'janela_fechada'
            em_curso=await db.scalar(select(DestinatarioOferta.id).where(DestinatarioOferta.estado=='enviando').limit(1))
            if not em_curso and self._v2:
                em_curso=await db.scalar(select(IntencaoEnvioOferta.id).where(IntencaoEnvioOferta.estado=='enviando').limit(1))
            if em_curso:return None,0,'envio_em_andamento'
            inicios=await db.scalar(select(func.count()).select_from(TentativaOferta).where(TentativaOferta.iniciado_em>agora-timedelta(hours=1)))
            if self._v2:
                inicios+=await db.scalar(select(func.count()).select_from(TentativaIntencaoOferta).where(TentativaIntencaoOferta.iniciado_em>agora-timedelta(hours=1)))
            if inicios>=100:return None,0,'limite_hora'
            if c.proximo_inicio and c.proximo_inicio>agora:return None,(c.proximo_inicio-agora).total_seconds(),'intervalo'
            if self._v2:
                r=await db.scalar(select(IntencaoEnvioOferta).where(IntencaoEnvioOferta.estado=='pendente',
                    IntencaoEnvioOferta.payload_cifrado.is_not(None),IntencaoEnvioOferta.disponivel_em<=agora,
                    IntencaoEnvioOferta.expira_em>agora).order_by(IntencaoEnvioOferta.disponivel_em,IntencaoEnvioOferta.id).limit(1))
                if r is None:return None,0,'sem_trabalho'
                if not await self.valido_v2(db,r):self.cancelar(r,'origem_alterada');return None,0,'cancelado'
                cons=await db.get(ConsumoSlotOferta,(r.slot_id,r.destino_id),populate_existing=True)
                if consumo_bloqueia(cons):
                    self.cancelar(r,'ocorrencia_consumida');return None,0,'cancelado'
                tentativas=(cons.tentativas if cons else 0)+1
                token=str(uuid4());r.estado='enviando';r.reserva_token=token;r.reservado_ate=agora+timedelta(seconds=120)
                r.iniciado_em=agora;r.tentativas=tentativas;c.lease_ate=agora+timedelta(seconds=120);c.proximo_inicio=agora+timedelta(seconds=2)
                if cons is not None:
                    cons.intencao_id=r.id;cons.estado='enviando';cons.tentativas=tentativas;cons.atualizado_em=agora
                else:
                    db.add(ConsumoSlotOferta(slot_id=r.slot_id,destino_id=r.destino_id,intencao_id=r.id,
                        estado='enviando',tentativas=tentativas,atualizado_em=agora))
                db.add(TentativaIntencaoOferta(intencao_id=r.id,iniciado_em=agora))
                return (r.id,token,r.payload_cifrado),0,None
            r=await db.scalar(select(DestinatarioOferta).where(DestinatarioOferta.estado=='pendente',
                DestinatarioOferta.payload_cifrado.is_not(None),DestinatarioOferta.disponivel_em<=agora,
                DestinatarioOferta.expira_em>agora).order_by(DestinatarioOferta.disponivel_em,DestinatarioOferta.id).limit(1))
            if r is None:return None,0,'sem_trabalho'
            if not await self.valido(db,r):self.cancelar(r,'origem_alterada');return None,0,'cancelado'
            token=str(uuid4());r.estado='enviando';r.reserva_token=token;r.reservado_ate=agora+timedelta(seconds=120)
            r.iniciado_em=agora;r.tentativas+=1;c.lease_ate=agora+timedelta(seconds=120);c.proximo_inicio=agora+timedelta(seconds=2)
            db.add(TentativaOferta(destinatario_id=r.id,iniciado_em=agora))
            return (r.id,token,r.payload_cifrado),0,None

    async def finalizar(self,identifier,token,resultado):
        async with self.sessions.begin() as db:
            await self.adapter.lock(db,'resultado')
            if self._v2:
                r=await db.get(IntencaoEnvioOferta,identifier,populate_existing=True)
                if r is None or r.estado!='enviando' or r.reserva_token!=token:return
                agora=self.adapter.agora();r.ultimo_erro=resultado.codigo_erro;r.status_http=resultado.status_http
                r.finalizado_em=agora;r.reserva_token=None;r.reservado_ate=None
                cons=await db.get(ConsumoSlotOferta,(r.slot_id,r.destino_id),populate_existing=True)
                if resultado.estado is E.NAO_ENVIADO:
                    proxima=abertura_v2(agora+timedelta(seconds=60*2**max(0,r.tentativas-1)))
                    if resultado.retentativa_segura and r.tentativas<3 and proxima<r.expira_em:
                        r.estado='pendente';r.disponivel_em=proxima;r.finalizado_em=None
                        if cons is not None:cons.estado='repeticao_segura';cons.atualizado_em=agora
                    else:
                        r.estado='rejeitado'
                        if cons is not None:cons.estado='rejeitado';cons.atualizado_em=agora
                else:
                    r.estado=resultado.estado.value
                    if cons is not None:cons.estado=resultado.estado.value;cons.atualizado_em=agora
                if resultado.status_http in (401,403):
                    c=await db.get(ControleOferta,1);c.pausado=True
                return
            r=await db.get(DestinatarioOferta,identifier,populate_existing=True)
            if r.estado!='enviando' or r.reserva_token!=token:return
            agora=self.adapter.agora();r.ultimo_erro=resultado.codigo_erro;r.status_http=resultado.status_http
            r.finalizado_em=agora;r.reserva_token=None;r.reservado_ate=None
            if resultado.estado is E.NAO_ENVIADO:
                proxima=proxima_janela(agora+timedelta(seconds=60*2**max(0,r.tentativas-1)))
                if resultado.retentativa_segura and r.tentativas<3 and proxima<r.expira_em:
                    r.estado='pendente';r.disponivel_em=proxima;r.finalizado_em=None
                else:r.estado='rejeitado'
            else:r.estado=resultado.estado.value
            if resultado.status_http in (401,403):
                c=await db.get(ControleOferta,1);c.pausado=True

    async def executar_ciclo_simulado(self,*,limite=25):
        if type(limite) is not int or not 1<=limite<=25:raise ValueError('Limite de1 a25 tentativas.')
        report=dict(tentativas=0,cancelados=0,materializados=0,motivo=None)
        if not self.adapter.simulacao or not self.adapter.expedicao_habilitada:
            report['motivo']='expedicao_desligada';return report
        lease=await self.adquirir_lease()
        if not lease:report['motivo']='lease_indisponivel';return report
        inicio=self.adapter.agora()
        try:
            report['materializados']=await self.materializar()
            for _ in range(limite):
                while True:
                    envio,espera,motivo=await self.iniciar(lease)
                    if not espera:break
                    if self.adapter.agora()+timedelta(seconds=espera)>=inicio+timedelta(seconds=60):
                        report['motivo']='limite_ciclo';return report
                    await self.aguardar(espera)
                if envio is None:
                    report['motivo']=motivo
                    if motivo=='cancelado':report['cancelados']+=1;continue
                    break
                identifier,token,payload=envio
                try:
                    dados=self.adapter.abrir(payload)
                    resultado=await asyncio.wait_for(self.adapter.enviar_oferta(dados['telefone'],dados['mensagem']),timeout=15)
                    if not isinstance(resultado,ResultadoEnvioWhatsApp):resultado=ResultadoEnvioWhatsApp(E.INCERTO,'erro_inesperado')
                except Exception:resultado=ResultadoEnvioWhatsApp(E.INCERTO,'transporte_incerto')
                await self.finalizar(identifier,token,resultado);report['tentativas']+=1
                if self.adapter.agora()>=inicio+timedelta(seconds=60):break
            return report
        finally:
            async with self.sessions.begin() as db:
                await self.adapter.lock(db,'liberar_lease')
                await db.execute(update(ControleOferta).where(ControleOferta.id==1,ControleOferta.lease_token==lease)
                    .values(lease_token=None,lease_ate=None))

    async def manter(self):
        """Limpa expirados/retém provas sem enviar; chamada explícita, nunca no lifespan."""
        async with self.sessions.begin() as db:
            await self.adapter.lock(db,'manutencao');await _escrita(db);await self.recuperar(db)
            rows=(await db.scalars(select(DestinatarioOferta).where(DestinatarioOferta.estado.in_(('pendente','reservado'))))).all()
            for r in rows:
                if not await self.valido(db,r):self.cancelar(r,'origem_alterada')
            agora=self.adapter.agora()
            await db.execute(update(DestinatarioOferta).where(DestinatarioOferta.finalizado_em<=agora-timedelta(days=30),
                DestinatarioOferta.estado.in_(('aceito_api','rejeitado','incerto','cancelado')))
                .values(payload_cifrado=None,conteudo_removido=True))
            if self._v2:
                rows_v2=(await db.scalars(select(IntencaoEnvioOferta).where(IntencaoEnvioOferta.estado.in_(('pendente','reservado'))))).all()
                for r in rows_v2:
                    if not await self.valido_v2(db,r):self.cancelar(r,'origem_alterada')
                await db.execute(update(IntencaoEnvioOferta).where(IntencaoEnvioOferta.finalizado_em<=agora-timedelta(days=30),
                    IntencaoEnvioOferta.estado.in_(('aceito_api','rejeitado','incerto','cancelado')))
                    .values(payload_cifrado=None,conteudo_removido=True))
                await db.execute(delete(TentativaIntencaoOferta).where(TentativaIntencaoOferta.iniciado_em<=agora-timedelta(days=7)))
            await db.execute(update(DesafioOferta).where(DesafioOferta.expira_em<=agora-timedelta(days=1)).values(codigo_digest=None))

            await db.execute(delete(DesafioOferta).where(DesafioOferta.expira_em<=agora-timedelta(days=7)))
            await db.execute(delete(TentativaOferta).where(TentativaOferta.iniciado_em<=agora-timedelta(days=7)))
            await db.execute(update(EvidenciaOferta).where(EvidenciaOferta.preservar_ate<=agora).values(snapshot_cifrado=None))
            import calendar
            ano=agora.year-2
            limite=agora.replace(year=ano,day=min(agora.day,calendar.monthrange(ano,agora.month)[1]))
            await db.execute(update(PreferenciaOferta).where(PreferenciaOferta.estado=='revogado',
                PreferenciaOferta.revogado_em<=limite).values(texto_aceito='',sessao_digest='removido',origem='conteudo_removido'))
