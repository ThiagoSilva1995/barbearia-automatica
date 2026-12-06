"""PostgreSQL descartável da Fase 1; reutiliza o executor seguro sem URL externa."""
import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import run_postgresql_validation as infra
from promotion_test_support import PromotionFixtures,criar_estrutura_teste
from test_promotions_admin import PromotionsAdminTests
OriginalCase=infra.PostgreSQLValidationTests

class PromotionsPostgreSQLTests(PromotionFixtures,unittest.IsolatedAsyncioTestCase):
    remove_schema=OriginalCase.remove_schema
    count=PromotionsAdminTests.count
    async def asyncSetUp(self):
        await OriginalCase.asyncSetUp(self)
        await criar_estrutura_teste(self.engine)
        await self.preparar_painel(infra.KEY)

    campos_ocultos=staticmethod(PromotionsAdminTests.campos_ocultos)
    test_identity_fields=PromotionsAdminTests.test_forms_send_persisted_identity_and_creation_generates_its_own
    test_identity_rejection=PromotionsAdminTests.test_missing_or_wrong_identity_is_rejected_for_all_mutations

    test_permissions_before_database=PromotionsAdminTests.test_unauthorized_roles_fail_before_database
    test_post_mutations_require_csrf=PromotionsAdminTests.test_all_mutations_require_csrf_before_lookup_or_write
    test_crud_versions=PromotionsAdminTests.test_crud_and_version_conflict_keep_existing_record
    test_snapshot_survives_pause_and_delete=PromotionsAdminTests.test_pause_delete_preserve_guaranteed_snapshot
    test_snapshot_immutable_and_revision_unique=PromotionsAdminTests.test_snapshot_is_immutable_and_has_one_active_revision
    test_catalog_future_guard_and_past_prices=PromotionsAdminTests.test_catalog_deletion_guard_respects_future_and_preserves_past_prices
    test_transaction_rollback=PromotionsAdminTests.test_failed_link_insert_rolls_back_header_and_links

    async def test_empty_migration_reversal_and_recreation(self):
        from migrar_promocoes import criar_estrutura_promocoes,reverter_estrutura_promocoes
        async with self.engine.begin() as conn:
            await reverter_estrutura_promocoes(conn,autorizado=True)
            await criar_estrutura_promocoes(conn,autorizado=True)
        self.assertEqual(await self.count(),0)

    async def test_concurrent_edits_wait_and_reject_stale_version(self):
        from app.services import promocao_admin_service as admin
        from app.services.promocao_service import RegraPromocao
        from decimal import Decimal
        self.assertEqual((await self.criar()).status_code,303)
        obj=await self.promocao()
        infra.STATE['promo_admin']=admin
        async def first(db):
            await admin.definir_estado(db,obj.id,chave=obj.chave,versao=1,ativa=False)
            await db.commit();return 'pausada'
        async def second(db):
            try:
                await admin.salvar_promocao(db,RegraPromocao(obj.id,'Não sobrescrever','SERVICO','PRECO_FIXO',Decimal('5'),servico_ids=(1,)),identifier=obj.id,chave=obj.chave,versao=1)
                await db.commit();return 'salva'
            except admin.ConflitoPromocao:
                await db.rollback();return 'conflito'
        results=await OriginalCase.race(self,first,second,hook='obter_promocao',module='promo_admin')
        self.assertEqual(results,['pausada','conflito'])
        obj=await self.promocao();self.assertFalse(obj.ativa);self.assertEqual(obj.versao,2)
        self.assertEqual(obj.titulo,'Oferta fictícia')

if __name__=='__main__':
    infra.PostgreSQLValidationTests=PromotionsPostgreSQLTests
    raise SystemExit(infra.main())
