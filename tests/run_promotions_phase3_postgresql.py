"""Caixa/financeiro da Fase3 e concorrência em PostgreSQL temporário local."""
import sys
from pathlib import Path
import unittest
from decimal import Decimal
sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import run_postgresql_validation as infra
from promotion_phase3_support import Phase3Fixtures
from test_promotions_phase3 import Phase3Cases
OriginalCase=infra.PostgreSQLValidationTests

class Phase3PostgreSQLTests(Phase3Cases,Phase3Fixtures,unittest.IsolatedAsyncioTestCase):
    remove_schema=OriginalCase.remove_schema
    async def asyncSetUp(self):
        await OriginalCase.asyncSetUp(self)
        await self.preparar_caixa()

    def escritor(self,q):
        from app.services.promocao_caixa_service import EscritorCaixa
        modulo=self.phase_app.state.promocoes_caixa
        payload=modulo.signer.loads(q['caixa_cotacao'])
        return EscritorCaixa(modulo,payload['ator'],payload['sessao'],'Equipe','admin',False,'',q['caixa_cotacao'],True,True)

    async def pagamento(self,db,writer,products=None):
        return await infra.STATE['service'].confirmar_pagamento_e_baixar_estoque(
            db,1,[1],{} if products is None else products,registro_financeiro=writer)

    async def test_concurrent_repeat_payment_records_and_decrements_once(self):
        from app.services.promocao_caixa_service import EscritorCaixa
        await self.garantir();q=await self.cotar(products={1:2})
        a,b=self.escritor(q),self.escritor(q)
        infra.STATE['phase3_writer']=EscritorCaixa
        result=await OriginalCase.race(self,lambda db:self.pagamento(db,a,{1:2}),
            lambda db:self.pagamento(db,b,{1:2}),module='phase3_writer',hook='preparar')
        self.assertIsInstance(result[0],dict);self.assertIsInstance(result[1],ValueError)
        state=await self.estado();self.assertEqual(state[2][0],(1,3));self.assertEqual(state[3],1)
        self.assertEqual((await self.registro()).total_geral,Decimal('70'))

    async def test_rule_update_while_checkout_waits_requires_acceptance(self):
        from app.services import promocao_admin_service as admin
        from app.services.promocao_integracao import CotacaoCaixaPendente
        await self.garantir();q=await self.cotar();writer=self.escritor(q);before=await self.estado()
        infra.STATE['phase3_admin']=admin
        async def first(db):
            await admin.definir_estado(db,self.promo.id,chave=self.promo.chave,versao=2,ativa=False)
            await db.commit();return 'pausada'
        result=await OriginalCase.race(self,first,lambda db:self.pagamento(db,writer),
            module='phase3_admin',hook='obter_promocao')
        self.assertEqual(result[0],'pausada');self.assertIsInstance(result[1],CotacaoCaixaPendente)
        self.assertEqual(result[1].cotacao['liquido'],'40.00');self.assertEqual(await self.estado(),before)

    async def test_catalog_update_while_checkout_waits_requires_acceptance(self):
        from types import SimpleNamespace
        from sqlalchemy import update
        from app.models import Servico
        from app.services.promocao_integracao import CotacaoCaixaPendente
        await self.garantir();q=await self.cotar();writer=self.escritor(q);before=await self.estado()
        async def noop():pass
        gate=SimpleNamespace(after_update=noop);infra.STATE['phase3_catalog']=gate
        async def first(db):
            await db.execute(update(Servico).where(Servico.id==1).values(preco=200))
            await gate.after_update();await db.commit();return 'catalogo'
        result=await OriginalCase.race(self,first,lambda db:self.pagamento(db,writer),
            module='phase3_catalog',hook='after_update')
        self.assertEqual(result[0],'catalogo');self.assertIsInstance(result[1],CotacaoCaixaPendente)
        self.assertEqual(result[1].cotacao['liquido'],'40.00');self.assertEqual(await self.estado(),before)

if __name__=='__main__':
    infra.PostgreSQLValidationTests=Phase3PostgreSQLTests
    raise SystemExit(infra.main())
