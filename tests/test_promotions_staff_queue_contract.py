"""Apoio à ponte de tela: GET/POST reais, bancos descartáveis, sem executar JS."""
from datetime import date,time,datetime,timezone
from decimal import Decimal
import unittest
from unittest.mock import patch
from sqlalchemy import select,func,event
from promotion_phase2_support import Phase2Fixtures
import test_auth_access as base
setUpModule=base.setUpModule

class StaffQueueContractCases:
    def montar_static(self):
        from fastapi.staticfiles import StaticFiles
        self.phase_app.mount('/static',StaticFiles(directory='app/static'),name='static')

    async def semear_garantia_original(self):
        from app.services.promocao_service import calcular_promocoes,ItemPreco
        from app.services.promocao_admin_service import regra_do_modelo,vinculos_promocoes,snapshot_do_resultado
        async with self.sessions() as db:
            links=await vinculos_promocoes(db,[self.promo.id])
            regra=regra_do_modelo(self.promo,links[self.promo.id])
            result=calcular_promocoes([ItemPreco('SERVICO',1,'Original',Decimal('20'))],[regra],data=date(2030,1,2),hora=time(9),barbeiro_id=1)
            root=snapshot_do_resultado(result,agendamento_id=1,revisao=1,data=date(2030,1,2),hora=time(9),
                barbeiro_id=1,barbeiro_nome='Fictício',garantida_em=datetime.now(timezone.utc))
            db.add(root);await db.commit();return root.id

    async def estado_reserva(self):
        from app.models import Agendamento
        from app.models.servico import agendamento_servico
        from app.models.promocao import SnapshotPromocoes
        async with self.sessions() as db:
            booking=await db.get(Agendamento,1)
            roots=list((await db.scalars(select(SnapshotPromocoes).order_by(SnapshotPromocoes.agendamento_id,SnapshotPromocoes.revisao))).all())
            ids=list((await db.scalars(select(agendamento_servico.c.servico_id).where(
                agendamento_servico.c.agendamento_id==1).order_by(agendamento_servico.c.servico_id))).all())
            return {'total_reservas':await db.scalar(select(func.count()).select_from(Agendamento)),
                'reserva':(booking.id,booking.cliente_id,booking.barbeiro_id,booking.data,booking.hora,booking.duracao_minutos,
                    booking.pago,booking.is_confirmed,booking.lembrete_24h_enviado,booking.lembrete_1h_enviado,booking.lembrete_30min_enviado,tuple(ids)),
                'snapshots':[(s.id,s.agendamento_id,s.revisao,s.vigente,s.valor_bruto,s.desconto_total,s.valor_liquido,s.garantida_em) for s in roots]}

    async def verificar_fluxo(self,via):
        from app.services.promocao_admin_service import definir_estado
        old_id=await self.semear_garantia_original();baseline=await self.estado_reserva()
        data={'cliente':'1','barbeiro':'1','data':'2030-01-02','hora':'10:00','servico':['1'],
              'retorno_data':'2030-01-02','retorno_barbeiro':'1'}
        if via=='fila':
            self.set_role('cliente');fid=await self.preparar_fila()
            q=await self.quote(fila_id=fid);url=f'/fila-espera/confirmar/{fid}/aceitar';data={}
        elif via=='editar':
            q=await self.quote(agendamento_id=1);url='/editar-agendamento/1'
        else:
            q=await self.quote();url='/marcar-horario'
            # Server and UI must use the manual field when it overrides the select.
            data.update(hora='11:00',hora_manual='10:00')
        self.assertEqual(q['liquido'],'10.00')
        async with self.sessions() as db:
            await definir_estado(db,self.promo.id,chave=self.promo.chave,versao=1,ativa=False);await db.commit()
        r=await self.phase_client.post(url,data={**data,**self.accepted(q)})
        self.assertEqual(r.status_code,409,r.text)
        self.assertEqual(r.headers.get('cache-control'),'no-store')
        error=r.json();self.assertEqual(error['codigo'],'cotacao_desatualizada')
        new=error['cotacao'];self.assertEqual(new['liquido'],'20.00');self.assertNotEqual(new['cotacao_token'],q['cotacao_token'])
        self.assertEqual(new['selecao']['hora'],'10:00:00')
        self.assertEqual(await self.estado_reserva(),baseline)
        self.cascata.assert_not_awaited()
        # Receipt of a new quote does not count as acceptance.
        r=await self.phase_client.post(url,data={**data,'promocoes_cotacao':new['cotacao_token']})
        self.assertEqual(r.status_code,409,r.text)
        self.assertEqual(await self.estado_reserva(),baseline)
        new=r.json()['cotacao']
        accepted={**data,**self.accepted(new)}
        def fail(conn,cursor,statement,parameters,context,executemany):
            if statement.lstrip().upper().startswith('INSERT INTO AGENDAMENTO_PROMOCOES_SNAPSHOT'):
                raise RuntimeError('Falha simulada antes de inserir snapshot')
        event.listen(self.engine.sync_engine,'before_cursor_execute',fail)
        try:failed=await self.phase_client.post(url,data=accepted)
        finally:event.remove(self.engine.sync_engine,'before_cursor_execute',fail)
        self.assertTrue(failed.status_code>=400 or (failed.status_code==303 and 'erro=' in failed.headers.get('location','')),failed.text)
        self.assertEqual(await self.estado_reserva(),baseline)
        self.cascata.assert_not_awaited()
        # A fresh deliberate submission is allowed after the rolled-back failure.
        r=await self.phase_client.post(url,data=accepted)
        self.assertEqual(r.status_code,303,r.text)
        self.assertNotIn('erro=',r.headers.get('location',''))
        roots=await self.snapshots()
        self.assertEqual(len(roots),2)
        before=next(x for x in roots if x.id==old_id)
        current=next(x for x in roots if x.id==new['cotacao_id'])
        self.assertEqual((before.valor_liquido,current.valor_liquido),(Decimal('10'),Decimal('20')))
        self.assertTrue(current.vigente)
        if via=='criar':
            self.assertTrue(before.vigente)
            self.assertNotEqual(current.agendamento_id,1)
            self.assertEqual((await self.booking()).hora,time(9))
            self.assertEqual((await self.booking(current.agendamento_id)).hora,time(10))
            self.assertEqual((await self.estado_reserva())['total_reservas'],baseline['total_reservas']+1)
        else:
            self.assertFalse(before.vigente);self.assertEqual(current.agendamento_id,1)
            self.assertEqual((before.revisao,current.revisao),(1,2))
            self.assertEqual((await self.booking()).hora,time(10))
        if via=='fila':self.cascata.assert_awaited_once()

    async def test_admin_creation_409_new_acceptance_and_atomic_snapshot(self):
        await self.verificar_fluxo('criar')

    async def test_admin_edit_409_preserves_previous_snapshot_until_new_acceptance(self):
        await self.verificar_fluxo('editar')

    async def test_queue_409_preserves_previous_snapshot_until_new_acceptance(self):
        await self.verificar_fluxo('fila')

    async def test_context_flags_are_explicit_and_disabled_by_default(self):
        from app.routers import agenda,fila_espera
        fid=await self.preparar_fila()
        for enabled in (True,False):
            if not enabled:del self.phase_app.state.promocoes
            for role,url,templates,flag in [('admin','/marcar-horario',agenda.templates,'exibir_promocoes_admin'),
                ('admin','/editar-agendamento/1',agenda.templates,'exibir_promocoes_admin'),
                ('cliente',f'/fila-espera/confirmar/{fid}',fila_espera.templates,'exibir_promocoes_fila')]:
                self.set_role(role);seen=[];original=templates.TemplateResponse
                def capture(*args,**kwargs):
                    ctx=kwargs.get('context') or args[1]
                    seen.append(ctx[flag]);return original(*args,**kwargs)
                with patch.object(templates,'TemplateResponse',side_effect=capture):
                    response=await self.phase_client.get(url)
                self.assertEqual(response.status_code,200,response.text)
                self.assertEqual(seen,[enabled])
        self.assertEqual(await self.snapshots(),[])

class StaffQueueContractTests(StaffQueueContractCases,Phase2Fixtures,unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await base.PaymentRollbackTests.asyncSetUp(self)
        await self.preparar_fase2();self.montar_static()
