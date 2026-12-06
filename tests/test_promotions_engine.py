"""Motor puro; não importa models/engine de banco."""
from datetime import date,time
from decimal import Decimal
from itertools import permutations
import unittest
from app.services.promocao_service import (RegraPromocao as R,ItemPreco as I,GarantiaPromocao as G,
    calcular_promocoes as calc,dinheiro,ratear_desconto)

D=date(2030,1,2)
T=time(9)
def regra(i=1,**kw):
    values=dict(id=i,titulo='Oferta fictícia',tipo_alvo='SERVICO',tipo_desconto='PRECO_FIXO',
                valor_beneficio=Decimal('40'),servico_ids=(1,))
    values.update(kw);return R(**values)
def calcular(items,rules=(),**kw):
    return calc(items,rules,data=kw.pop('data',D),hora=kw.pop('hora',T),barbeiro_id=kw.pop('barbeiro_id',1),**kw)

class PromotionsEngineTests(unittest.TestCase):
    def test_fixed_price_preserves_catalog_input(self):
        item=I('SERVICO',1,'Corte',Decimal('80'))
        r=calcular([item],[regra()]);self.assertEqual((r.bruto,r.desconto,r.liquido),(Decimal('80'),Decimal('40'),Decimal('40')))
        self.assertEqual(item.preco_unitario,Decimal('80'))

    def test_combo_beats_individual_and_never_stacks(self):
        items=[I('SERVICO',1,'Corte',Decimal('50')),I('SERVICO',2,'Barba',Decimal('30'))]
        r=calcular(items,[regra(valor_beneficio=Decimal('40')),regra(2,tipo_alvo='COMBO',servico_ids=(1,2),valor_beneficio=Decimal('60'))])
        self.assertEqual(r.liquido,Decimal('60'));self.assertEqual(len(r.aplicacoes),1)

    def test_global_choice_beats_greedy_overlapping_combos(self):
        items=[I('SERVICO',i,'Serviço',Decimal('100')) for i in range(1,5)]
        rules=[regra(1,tipo_alvo='COMBO',servico_ids=(1,2),tipo_desconto='VALOR_DESCONTO',valor_beneficio=Decimal('30')),
               regra(2,tipo_alvo='COMBO',servico_ids=(1,3),tipo_desconto='VALOR_DESCONTO',valor_beneficio=Decimal('20')),
               regra(3,tipo_alvo='COMBO',servico_ids=(2,4),tipo_desconto='VALOR_DESCONTO',valor_beneficio=Decimal('20'))]
        for order in permutations(rules):
            r=calcular(list(reversed(items)),order)
            self.assertEqual(r.desconto,Decimal('40'));self.assertEqual([a.id for a in r.aplicacoes],[2,3])

    def test_tie_breaks_by_lower_id(self):
        r=calcular([I('SERVICO',1,'Corte',Decimal('80'))],[regra(9),regra(2)])
        self.assertEqual(r.aplicacoes[0].id,2)

    def test_product_percent_rounds_total_line_half_up(self):
        item=I('PRODUTO',1,'Produto',Decimal('0.01'),3)
        r=calcular([item],[regra(tipo_alvo='PRODUTO',servico_ids=(),escopo_produtos='TODOS',tipo_desconto='PERCENTUAL',valor_beneficio=Decimal('50'))])
        self.assertEqual((r.bruto,r.desconto,r.liquido),(Decimal('0.03'),Decimal('0.02'),Decimal('0.01')))

    def test_product_fixed_and_deduction_are_per_unit(self):
        item=I('PRODUTO',1,'Produto',Decimal('10'),3)
        for kind,value in (('PRECO_FIXO','9'),('VALOR_DESCONTO','1')):
            r=calcular([item],[regra(tipo_alvo='PRODUTO',servico_ids=(),escopo_produtos='TODOS',tipo_desconto=kind,valor_beneficio=Decimal(value))])
            self.assertEqual(r.liquido,Decimal('27'))

    def test_service_and_product_offers_can_coexist(self):
        r=calcular([I('SERVICO',1,'Corte',Decimal('80')),I('PRODUTO',1,'Produto',Decimal('10'))],
            [regra(),regra(2,tipo_alvo='PRODUTO',servico_ids=(),escopo_produtos='SELECIONADOS',produto_ids=(1,),valor_beneficio=Decimal('5'))])
        self.assertEqual(r.liquido,Decimal('45'));self.assertEqual(len(r.aplicacoes),2)

    def test_no_negative_or_price_increase(self):
        item=I('SERVICO',1,'Corte',Decimal('80'))
        self.assertEqual(calcular([item],[regra(tipo_desconto='VALOR_DESCONTO',valor_beneficio=Decimal('999'))]).liquido,Decimal('0'))
        self.assertEqual(calcular([item],[regra(valor_beneficio=Decimal('100'))]).liquido,Decimal('80'))

    def test_incomplete_combo_and_inactive_rule_do_not_apply(self):
        item=I('SERVICO',1,'Corte',Decimal('80'))
        r=calcular([item],[regra(ativa=False),regra(2,tipo_alvo='COMBO',servico_ids=(1,2))])
        self.assertEqual(r.liquido,Decimal('80'));self.assertFalse(r.aplicacoes)

    def test_guarantee_compares_final_price_not_nominal_discount(self):
        g=G(1,'Garantida',(1,),Decimal('40'),D,T,1)
        r=calcular([I('SERVICO',1,'Corte',Decimal('200'))],
            [regra(2,tipo_desconto='PERCENTUAL',valor_beneficio=Decimal('30'))],garantias=[g])
        self.assertEqual(r.liquido,Decimal('40'));self.assertEqual(r.aplicacoes[0].origem,'GARANTIDA')

    def test_more_advantageous_current_offer_can_improve_guarantee(self):
        g=G(1,'Garantida',(1,),Decimal('40'),D,T,1)
        self.assertEqual(calcular([I('SERVICO',1,'Corte',Decimal('80'))],[regra(2,valor_beneficio=Decimal('30'))],garantias=[g]).liquido,Decimal('30'))

    def test_guarantee_requires_original_context_and_full_group(self):
        g=G(1,'Combo',(1,2),Decimal('40'),D,T,1)
        r=calcular([I('SERVICO',1,'Corte',Decimal('80'))],garantias=[g]);self.assertEqual(r.liquido,Decimal('80'))
        g=G(1,'Corte',(1,),Decimal('40'),D,T,1)
        for kw in ({'data':date(2030,1,3)},{'hora':time(10)},{'barbeiro_id':2}):
            self.assertEqual(calcular([I('SERVICO',1,'Corte',Decimal('80'))],garantias=[g],**kw).liquido,Decimal('80'))

    def test_date_weekday_time_professional_eligibility(self):
        rule=regra(data_inicio=D,data_fim=D,hora_inicio=T,hora_fim=time(10),dias_semana=(D.weekday(),),escopo_barbeiros='SELECIONADOS',barbeiro_ids=(1,))
        item=I('SERVICO',1,'Corte',Decimal('80'))
        for kw in ({'hora':T},{'hora':time(10)}):self.assertEqual(calcular([item],[rule],**kw).liquido,Decimal('40'))
        for kw in ({'hora':None},{'hora':time(10,1)},{'barbeiro_id':2},{'data':date(2030,1,3)}):
            self.assertEqual(calcular([item],[rule],**kw).liquido,Decimal('80'))

    def test_exact_rateio_and_high_values(self):
        parts=ratear_desconto(Decimal('0.01'),[Decimal('10')]*3,[('SERVICO',3),('SERVICO',1),('SERVICO',2)])
        self.assertEqual(parts,(Decimal('0'),Decimal('0.01'),Decimal('0')))
        item=I('SERVICO',1,'Corte',Decimal('99999999999999999999.99'))
        r=calcular([item],[regra(tipo_desconto='VALOR_DESCONTO',valor_beneficio=Decimal('0.01'))])
        self.assertEqual(r.liquido,Decimal('99999999999999999999.98'))

    def test_invalid_money_domain_and_complexity_are_refused(self):
        for value in (1.1,True,'NaN','Infinity','-1','0.001'):
            with self.assertRaises(ValueError):dinheiro(value)
        for kw in ({'tipo_desconto':'PERCENTUAL','valor_beneficio':Decimal('101')},
                   {'dias_semana':(7,)},{'servico_ids':(1,1)},{'hora_inicio':time(20),'hora_fim':time(8)}):
            with self.assertRaises(ValueError):regra(**kw)
        with self.assertRaises(ValueError):calcular([I('SERVICO',i,'Corte',Decimal('10')) for i in range(1,18)])
        with self.assertRaises(ValueError):calcular([I('SERVICO',1,'Corte',Decimal('10'))]*2)
