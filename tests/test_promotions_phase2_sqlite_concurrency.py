"""Duas conexões SQLite reais em arquivo temporário, nunca banco existente."""
import asyncio
from datetime import date,time
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from sqlalchemy import event,select,func
from sqlalchemy.ext.asyncio import create_async_engine,async_sessionmaker
from promotion_phase2_support import Phase2Fixtures
import test_auth_access as base
setUpModule=base.setUpModule

class SQLitePhase2ConcurrencyTests(Phase2Fixtures,unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from app.database import Base
        from app.models import Cliente,Barbeiro,Servico,Agendamento
        self.temp=TemporaryDirectory(prefix='promocoes-fase2-');self.addCleanup(self.temp.cleanup)
        self.engine=create_async_engine('sqlite+aiosqlite:///'+(Path(self.temp.name)/'descartavel.db').as_posix(),connect_args={'timeout':5})
        self.addAsyncCleanup(self.engine.dispose)
        @event.listens_for(self.engine.sync_engine,'connect')
        def fk(conn,record):
            cursor=conn.cursor();cursor.execute('PRAGMA foreign_keys=ON');cursor.close()
        self.sessions=async_sessionmaker(self.engine,expire_on_commit=False)
        async with self.engine.begin() as conn:await conn.run_sync(Base.metadata.create_all)
        async with self.sessions() as db:
            c=Cliente(id=1,nome='Fictício',telefone='5500000000000',data_nascimento=date(2000,1,1))
            b=Barbeiro(id=1,nome='Fictício',telefone='5500000000001')
            s=Servico(id=1,nome='Original',preco=Decimal('20'),duracao_minutos=20)
            db.add_all([c,b,s]);await db.flush()
            db.add(Agendamento(id=1,cliente_id=1,barbeiro_id=1,data=date(2030,1,2),hora=time(9),duracao_minutos=20,servicos=[s]))
            await db.commit()
        await self.preparar_fase2()

    async def test_two_connections_cannot_save_same_accepted_slot_twice(self):
        from app.services import agendamento_service as service
        from app.services.promocao_cotacao_service import Aceite
        from app.schemas.agendamento import AgendamentoCreate
        from app.models import Agendamento
        q=await self.quote();modulo=self.phase_app.state.promocoes;payload=modulo.signer.loads(q['cotacao_token'])
        def binder():return Aceite(modulo,payload['ator'],payload['sessao'],q['cotacao_token'],True)
        ready,attempt,release=asyncio.Event(),asyncio.Event(),asyncio.Event()
        original=service._get_duracao_total
        async def pause(db,ids):
            result=await original(db,ids)
            if not ready.is_set():ready.set();await release.wait()
            return result
        count=0
        def watch(conn,cursor,statement,parameters,context,executemany):
            nonlocal count
            if statement.upper().startswith('UPDATE PROMOCOES '):
                count+=1
                if count==2:attempt.set()
        async def worker():
            async with self.sessions() as db:
                return await service.criar_agendamento(db,AgendamentoCreate(cliente_id=1,barbeiro_id=1,
                    data=date(2030,1,2),hora=time(10),servico_ids=[1]),ignorar_regras_horario=True,cotacao=binder())
        event.listen(self.engine.sync_engine,'before_cursor_execute',watch)
        tasks=[]
        try:
            with patch.object(service,'_get_duracao_total',new=pause):
                tasks.append(asyncio.create_task(worker()))
                await asyncio.wait_for(ready.wait(),5)
                tasks.append(asyncio.create_task(worker()))
                await asyncio.wait_for(attempt.wait(),5)
                await asyncio.sleep(0.05)
                self.assertFalse(tasks[1].done())
                release.set()
                results=await asyncio.wait_for(asyncio.gather(*tasks,return_exceptions=True),10)
            self.assertNotIsInstance(results[0],Exception)
            self.assertIsInstance(results[1],ValueError)
            self.assertEqual(len(await self.snapshots()),1)
            async with self.sessions() as db:
                self.assertEqual(await db.scalar(select(func.count()).select_from(Agendamento).where(Agendamento.hora==time(10))),1)
        finally:
            release.set()
            for task in tasks:
                if not task.done():task.cancel()
            await asyncio.gather(*tasks,return_exceptions=True)
            event.remove(self.engine.sync_engine,'before_cursor_execute',watch)
