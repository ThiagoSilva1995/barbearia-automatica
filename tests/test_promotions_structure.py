"""DDL opcional em bancos descartáveis, sem URL de ambiente."""
import unittest
from sqlalchemy import text,inspect,event,select
from promotion_test_support import criar_estrutura_teste
import test_auth_access as base
setUpModule=base.setUpModule

class PromotionsStructureTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):await base.PaymentRollbackTests.asyncSetUp(self)

    async def test_requires_explicit_authorization_and_foreign_keys(self):
        from migrar_promocoes import criar_estrutura_promocoes
        async with self.engine.begin() as conn:
            with self.assertRaises(PermissionError):await criar_estrutura_promocoes(conn)
            with self.assertRaises(RuntimeError):await criar_estrutura_promocoes(conn,autorizado=True)

    async def test_create_recreate_refused_and_empty_reversal(self):
        from migrar_promocoes import criar_estrutura_promocoes,reverter_estrutura_promocoes
        from app.models.promocao import BasePromocoes
        await criar_estrutura_teste(self.engine)
        self.assertEqual(len(BasePromocoes.metadata.tables),8)
        async with self.engine.begin() as conn:
            with self.assertRaises(RuntimeError):await criar_estrutura_promocoes(conn,autorizado=True)
            await reverter_estrutura_promocoes(conn,autorizado=True)
            names=await conn.run_sync(lambda sync:inspect(sync).get_table_names())
            self.assertFalse(set(names)&set(BasePromocoes.metadata.tables))
            self.assertIn('agendamentos',names)

    async def test_partial_ddl_failure_is_atomic(self):
        from migrar_promocoes import criar_estrutura_promocoes
        from app.models.promocao import BasePromocoes
        async with self.engine.connect() as conn:
            await conn.execute(text('PRAGMA foreign_keys=ON'));await conn.commit()
        def fail(conn,cursor,statement,parameters,context,executemany):
            if 'CREATE TABLE agendamento_promocao_itens' in statement:raise RuntimeError('Falha fictícia')
        event.listen(self.engine.sync_engine,'before_cursor_execute',fail)
        try:
            async with self.engine.begin() as conn:
                with self.assertRaises(RuntimeError):await criar_estrutura_promocoes(conn,autorizado=True)
        finally:event.remove(self.engine.sync_engine,'before_cursor_execute',fail)
        async with self.engine.connect() as conn:names=await conn.run_sync(lambda sync:inspect(sync).get_table_names())
        self.assertFalse(set(names)&set(BasePromocoes.metadata.tables))

    async def test_schema_divergence_refuses_reversal(self):
        from migrar_promocoes import reverter_estrutura_promocoes
        await criar_estrutura_teste(self.engine)
        async with self.engine.begin() as conn:
            await conn.execute(text('ALTER TABLE promocoes ADD COLUMN campo_inesperado TEXT'))
            with self.assertRaises(RuntimeError):await reverter_estrutura_promocoes(conn,autorizado=True)
            self.assertTrue(await conn.run_sync(lambda sync:inspect(sync).has_table('promocoes')))

    async def test_persisted_rules_prevent_destructive_reversal(self):
        from app.services.promocao_admin_service import salvar_promocao
        from app.services.promocao_service import RegraPromocao
        from migrar_promocoes import reverter_estrutura_promocoes
        from decimal import Decimal
        await criar_estrutura_teste(self.engine)
        async with self.sessions() as db:
            await salvar_promocao(db,RegraPromocao(1,'Oferta','SERVICO','PRECO_FIXO',Decimal('10'),servico_ids=(1,)))
            await db.commit()
        async with self.engine.begin() as conn:
            with self.assertRaises(RuntimeError):await reverter_estrutura_promocoes(conn,autorizado=True)
