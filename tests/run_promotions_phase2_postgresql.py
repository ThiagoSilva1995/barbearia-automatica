"""Fase2 em PostgreSQL descartável; mesmo isolamento e limpeza do executor existente."""
import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import run_postgresql_validation as infra
from promotion_phase2_support import Phase2Fixtures
from test_promotions_phase2 import PromotionsPhase2Tests,PromotionsDisabledTests
OriginalCase=infra.PostgreSQLValidationTests

class Phase2PostgreSQLTests(Phase2Fixtures,unittest.IsolatedAsyncioTestCase):
    remove_schema=OriginalCase.remove_schema
    async def asyncSetUp(self):
        await OriginalCase.asyncSetUp(self)
        await self.preparar_fase2()

    inserir_regras_teste=PromotionsPhase2Tests.inserir_regras_teste
    test_candidates_irrelevant_catalog_exceeds_limit_without_blocking=PromotionsPhase2Tests.test_candidates_irrelevant_catalog_exceeds_limit_without_blocking
    test_candidates_large_irrelevant_catalog_with_no_candidate=PromotionsPhase2Tests.test_candidates_large_irrelevant_catalog_with_no_candidate
    test_candidates_unrelated_rule_edit_preserves_quote=PromotionsPhase2Tests.test_candidates_unrelated_rule_edit_preserves_quote
    test_candidates_rule_becoming_applicable_requires_acceptance=PromotionsPhase2Tests.test_candidates_rule_becoming_applicable_requires_acceptance
    test_candidates_applicable_rule_edit_same_price_requires_acceptance=PromotionsPhase2Tests.test_candidates_applicable_rule_edit_same_price_requires_acceptance
    test_candidates_real_excess_is_rejected_without_truncation=PromotionsPhase2Tests.test_candidates_real_excess_is_rejected_without_truncation

    test_create=PromotionsPhase2Tests.test_api_creation_snapshot_is_atomic_and_exact
    test_public=PromotionsPhase2Tests.test_public_creation_requires_acceptance_then_saves_snapshot
    test_admin=PromotionsPhase2Tests.test_admin_creation_preserves_out_of_hours_exception
    test_stale_catalog=PromotionsPhase2Tests.test_stale_catalog_requires_new_acceptance
    test_stale_rules=PromotionsPhase2Tests.test_stale_rules_even_same_total_require_new_acceptance
    test_rollback_create=PromotionsPhase2Tests.test_snapshot_write_failure_rolls_back_new_booking
    test_reschedule=PromotionsPhase2Tests.test_api_reschedule_replaces_snapshot_and_preserves_revision
    test_reschedule_forms=PromotionsPhase2Tests.test_public_and_admin_reschedule_require_and_accept_new_quote
    test_guarantee=PromotionsPhase2Tests.test_nonmaterial_edit_keeps_guarantee_after_catalog_and_rule_changes
    test_rollback_reschedule=PromotionsPhase2Tests.test_reschedule_snapshot_failure_rolls_back_reservation_and_old_revision
    test_queue_fallback=PromotionsPhase2Tests.test_queue_fallback_preserves_existing_snapshot
    test_queue_rollback=PromotionsPhase2Tests.test_queue_snapshot_failure_keeps_original_and_does_not_cascade
    test_guaranteed40=PromotionsPhase2Tests.test_confirmed_40_survives_pause_and_catalog_change
    test_queue=PromotionsPhase2Tests.test_queue_reprices_before_saving_and_no_cascade_on_refusal
    test_token=PromotionsPhase2Tests.test_tampering_session_expiry_and_explicit_acceptance

    async def test_disabled(self):
        del self.phase_app.state.promocoes
        await PromotionsDisabledTests.test_disabled_module_does_not_query_optional_tables_and_preserves_success(self)

    def binder(self,q):
        from app.services.promocao_cotacao_service import Aceite
        modulo=self.phase_app.state.promocoes
        payload=modulo.signer.loads(q['cotacao_token'])
        return Aceite(modulo,payload['ator'],payload['sessao'],q['cotacao_token'],True)

    async def create_in(self,db,binder):
        from app.services.agendamento_service import criar_agendamento
        from app.schemas.agendamento import AgendamentoCreate
        from datetime import date,time
        return await criar_agendamento(db,AgendamentoCreate(cliente_id=1,barbeiro_id=1,data=date(2030,1,2),hora=time(10),servico_ids=[1]),
                                       ignorar_regras_horario=True,cotacao=binder)

    async def test_rule_change_while_acceptance_waits_requires_new_consent(self):
        from app.services import promocao_admin_service as admin
        from app.services.promocao_integracao import CotacaoPendente
        q=await self.quote();binder=self.binder(q)
        infra.STATE['phase2_admin']=admin
        async def first(db):
            await admin.definir_estado(db,self.promo.id,chave=self.promo.chave,versao=1,ativa=False)
            await db.commit();return 'pausada'
        async def second(db):
            try:return await self.create_in(db,binder)
            except CotacaoPendente:
                await db.rollback();return 'novo_aceite'
        results=await OriginalCase.race(self,first,second,hook='obter_promocao',module='phase2_admin')
        self.assertEqual(results,['pausada','novo_aceite']);self.assertEqual(await self.snapshots(),[])

    async def test_catalog_change_while_acceptance_waits_requires_new_consent(self):
        from app.models import Servico
        from app.services.promocao_integracao import CotacaoPendente
        from types import SimpleNamespace
        from sqlalchemy import update
        from decimal import Decimal
        async def noop():pass
        state=SimpleNamespace(after_write=noop);infra.STATE['phase2_write']=state
        q=await self.quote();binder=self.binder(q)
        async def first(db):
            await db.execute(update(Servico).where(Servico.id==1).values(preco=Decimal('80')))
            await state.after_write();await db.commit();return 'catalogo'
        async def second(db):
            try:return await self.create_in(db,binder)
            except CotacaoPendente:
                await db.rollback();return 'novo_aceite'
        results=await OriginalCase.race(self,first,second,hook='after_write',module='phase2_write')
        self.assertEqual(results,['catalogo','novo_aceite']);self.assertEqual(await self.snapshots(),[])

    async def test_concurrent_reschedules_reject_old_origin(self):
        from app.services.promocao_cotacao_service import Aceite
        from app.services.promocao_integracao import CotacaoPendente
        from app.services.agendamento_service import atualizar_agendamento
        from datetime import date,time
        q1=await self.quote(agendamento_id=1,hora='10:00');a=self.binder(q1)
        q2=await self.quote(agendamento_id=1,hora='11:00');b=self.binder(q2)
        infra.STATE['phase2_aceite']=Aceite
        async def first(db):
            await atualizar_agendamento(db,1,date(2030,1,2),time(10),1,[1],cotacao=a);return 'primeira'
        async def second(db):
            try:
                await atualizar_agendamento(db,1,date(2030,1,2),time(11),1,[1],cotacao=b);return 'indevida'
            except CotacaoPendente:
                await db.rollback();return 'origem_alterada'
        results=await OriginalCase.race(self,first,second,hook='preparar',module='phase2_aceite')
        self.assertEqual(results,['primeira','origem_alterada'])
        roots=await self.snapshots(1);self.assertEqual(len(roots),1);self.assertEqual(roots[0].id,q1['cotacao_id'])

if __name__=='__main__':
    infra.PostgreSQLValidationTests=Phase2PostgreSQLTests
    raise SystemExit(infra.main())
