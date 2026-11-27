"""Passagem do tempo entre GET e POST público; SQLite descartável/rede bloqueada."""
from datetime import date, datetime, timezone
from urllib.parse import unquote_plus
import unittest
from unittest.mock import AsyncMock, patch
from sqlalchemy import select
import test_auth_access as base

setUpModule=base.setUpModule

class Relogio(datetime):
    instante=datetime(2030,1,2,11,59,59,tzinfo=timezone.utc)
    @classmethod
    def now(cls,tz=None):
        value=cls.instante
        return value.astimezone(tz) if tz else value.replace(tzinfo=None)

class CustomerEditTimeGuardTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await base.PaymentRollbackTests.asyncSetUp(self)
        self.client.cookies.clear()
        self.client.cookies.set('session',base.session_cookie({'cliente_id':1,'cliente_autenticado':True}),domain='testserver.local',path='/')
        Relogio.instante=datetime(2030,1,2,11,59,59,tzinfo=timezone.utc)
        self.clock=patch('app.routers.cliente_publico.datetime',Relogio)
        self.clock.start();self.addCleanup(self.clock.stop)
        sender=patch('app.routers.cliente_publico.enviar_notificacoes_alteracao',new=AsyncMock())
        self.sender=sender.start();self.addCleanup(sender.stop)
        notice=patch('app.routers.cliente_publico.NotificacaoService.criar_notificacao_agendamento',new=AsyncMock())
        self.notice=notice.start();self.addCleanup(notice.stop)
        from app.models import Agendamento
        async with self.sessions() as db:
            booking=await db.get(Agendamento,1)
            booking.lembrete_24h_enviado=True
            booking.lembrete_1h_enviado=True
            booking.lembrete_30min_enviado=True
            await db.commit()

    async def state(self):
        from app.models import Agendamento,Produto
        from app.models.servico import agendamento_servico
        from app.models.produto import agendamento_produto
        from app.models.notificacao import Notificacao
        from app.models.auditoria import AuditoriaAgendamento
        tables=(Agendamento.__table__,Produto.__table__,agendamento_servico,agendamento_produto,
                Notificacao.__table__,AuditoriaAgendamento.__table__)
        async with self.sessions() as db:
            return [[tuple(r) for r in (await db.execute(select(table).order_by(*table.primary_key.columns))).all()] for table in tables]

    async def post(self):
        return await self.client.post('/cliente/editar/1',data={'data':'2030-01-03','hora':'10:00','barbeiro':'1','servico':'2'})

    async def assert_refused_unchanged(self,before):
        r=await self.post()
        self.assertEqual(r.status_code,303,r.text)
        self.assertEqual(unquote_plus(r.headers['location']),'/cliente/meus-agendamentos?erro=Este agendamento não pode ser editado')
        self.assertEqual(await self.state(),before)
        self.sender.assert_not_awaited();self.notice.assert_not_awaited()

    async def test_stale_form_and_availability_cannot_remark_after_original_start(self):
        self.assertEqual((await self.client.get('/cliente/editar/1')).status_code,200)
        slots=await self.client.get('/cliente/editar/1/horarios-disponiveis',params={'data':'2030-01-03','barbeiro':1,'servico':2})
        self.assertEqual(slots.status_code,200,slots.text)
        self.assertIn('10:00',slots.json()['horarios_disponiveis'])
        before=await self.state()
        Relogio.instante=datetime(2030,1,2,12,0,1,tzinfo=timezone.utc)
        await self.assert_refused_unchanged(before)

    async def test_now_is_read_after_waiting_for_existing_lock(self):
        from app.routers import cliente_publico
        real_lock=cliente_publico.bloquear_remarcacao_agendamento
        async def delayed(*args,**kwargs):
            result=await real_lock(*args,**kwargs)
            Relogio.instante=datetime(2030,1,2,12,0,1,tzinfo=timezone.utc)
            return result
        before=await self.state()
        with patch.object(cliente_publico,'bloquear_remarcacao_agendamento',side_effect=delayed) as lock:
            await self.assert_refused_unchanged(before)
        lock.assert_awaited_once()

    async def test_past_day_cannot_be_moved_to_valid_future_destination(self):
        from app.models import Agendamento
        async with self.sessions() as db:
            (await db.get(Agendamento,1)).data=date(2030,1,1)
            await db.commit()
        before=await self.state()
        await self.assert_refused_unchanged(before)

    async def test_one_microsecond_after_start_is_refused(self):
        Relogio.instante=datetime(2030,1,2,12,0,0,1,tzinfo=timezone.utc)
        before=await self.state()
        await self.assert_refused_unchanged(before)

    async def assert_allowed(self):
        from app.models import Agendamento
        r=await self.post()
        self.assertEqual(r.status_code,303,r.text)
        self.assertIn('msg=Agendamento',r.headers['location'])
        async with self.sessions() as db:
            booking=await db.get(Agendamento,1)
            self.assertEqual((booking.data,booking.hora.hour,booking.duracao_minutos),(date(2030,1,3),10,45))
            self.assertFalse(booking.lembrete_24h_enviado)
        self.sender.assert_awaited_once();self.notice.assert_awaited_once()

    async def test_future_origin_can_still_be_remarked(self):
        # 11:59:59 UTC corresponde a 08:59:59 em São Paulo, antes das 09h.
        await self.assert_allowed()

    async def test_exact_start_preserves_get_strict_less_than_rule(self):
        Relogio.instante=datetime(2030,1,2,12,tzinfo=timezone.utc)
        slots=await self.client.get('/cliente/editar/1/horarios-disponiveis',params={'data':'2030-01-03','barbeiro':1,'servico':2})
        self.assertEqual(slots.status_code,200,slots.text)
        await self.assert_allowed()

    async def test_paid_past_origin_keeps_paid_error_priority(self):
        from app.models import Agendamento
        async with self.sessions() as db:
            booking=await db.get(Agendamento,1);booking.pago=True;booking.data=date(2030,1,1)
            await db.commit()
        before=await self.state();r=await self.post()
        self.assertEqual(r.status_code,303)
        self.assertIn('Agendamento pago',unquote_plus(r.headers['location']))
        self.assertEqual(await self.state(),before)
        self.sender.assert_not_awaited();self.notice.assert_not_awaited()

    async def test_foreign_origin_keeps_not_found_return(self):
        self.client.cookies.clear()
        self.client.cookies.set('session',base.session_cookie({'cliente_id':2,'cliente_autenticado':True}),domain='testserver.local',path='/')
        Relogio.instante=datetime(2030,1,2,12,0,1,tzinfo=timezone.utc)
        before=await self.state();r=await self.post()
        self.assertEqual(r.status_code,303)
        self.assertIn('Agendamento não encontrado',unquote_plus(r.headers['location']))
        self.assertEqual(await self.state(),before)
        self.sender.assert_not_awaited();self.notice.assert_not_awaited()
