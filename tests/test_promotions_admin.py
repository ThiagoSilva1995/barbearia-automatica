"""Painel e snapshots somente em app/banco descartáveis, sem main/lifespan."""
from datetime import datetime,timezone
from decimal import Decimal
import unittest
from unittest.mock import patch
from sqlalchemy import select,func,event,text
from sqlalchemy.exc import IntegrityError
from promotion_test_support import PromotionFixtures,criar_estrutura_teste
import test_auth_access as base
setUpModule=base.setUpModule

class PromotionsAdminTests(PromotionFixtures,unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await base.PaymentRollbackTests.asyncSetUp(self)
        await criar_estrutura_teste(self.engine)
        await self.preparar_painel(base.TEST_KEY)

    async def count(self):
        from app.models.promocao import Promocao
        async with self.sessions() as db:return await db.scalar(select(func.count()).select_from(Promocao))

    async def test_normal_main_and_base_remain_without_promotions(self):
        self.assertNotIn('promocoes',base.database.Base.metadata.tables)
        self.assertFalse(any(getattr(r,'path','').startswith('/admin/promocoes') for r in base.application.routes))
        self.assertEqual((await self.prom_client.get('/admin/promocoes')).status_code,200)

    async def test_admin_and_super_admin_create_without_changing_catalog(self):
        from app.models import Servico
        for role in ('admin','super_admin'):
            self.role(role);r=await self.criar(titulo='Oferta '+role)
            self.assertEqual(r.status_code,303,r.text)
        self.assertEqual(await self.count(),2)
        async with self.sessions() as db:self.assertEqual((await db.get(Servico,1)).preco,Decimal('20'))

    async def test_unauthorized_roles_fail_before_database(self):
        from app.database import get_db
        calls=[]
        async def forbidden():calls.append(True);raise AssertionError('Banco não autorizado')
        self.prom_app.dependency_overrides[get_db]=forbidden
        paths=(('GET','/admin/promocoes'),('POST','/admin/promocoes/salvar'),('POST','/admin/promocoes/1/alternar'),
               ('GET','/admin/promocoes/remover/1'),('POST','/admin/promocoes/remover/1'))
        for role,status in ((None,303),('recepcao',403),('desconhecido',303)):
            self.role(role)
            for method,path in paths:self.assertEqual((await self.prom_client.request(method,path)).status_code,status)
        self.assertEqual(calls,[])

    async def test_all_mutations_require_csrf_before_lookup_or_write(self):
        for path in ('/admin/promocoes/salvar','/admin/promocoes/1/alternar','/admin/promocoes/remover/1'):
            for token in (None,'incorreto','não-ascii'):
                r=await self.prom_client.post(path,data={'csrf_token':token} if token else {})
                self.assertEqual(r.status_code,403,r.text)
        self.assertEqual(await self.count(),0)

    async def test_crud_and_version_conflict_keep_existing_record(self):
        self.assertEqual((await self.criar()).status_code,303)
        obj=await self.promocao();token=await self.token()
        self.assertEqual((await self.prom_client.get('/admin/promocoes',params={'editar':obj.id})).status_code,200)
        r=await self.criar(id=str(obj.id),chave=obj.chave,versao='1',titulo='Alterada')
        self.assertEqual(r.status_code,303,r.text)
        self.assertEqual((await self.promocao()).versao,2)
        r=await self.criar(id=str(obj.id),chave=obj.chave,versao='1',titulo='Não gravar')
        self.assertEqual(r.status_code,409,r.text)
        self.assertEqual((await self.promocao()).titulo,'Alterada')
        r=await self.prom_client.post(f'/admin/promocoes/{obj.id}/alternar',data={'csrf_token':token,'chave':obj.chave,'versao':'2','ativa':'0'})
        self.assertEqual(r.status_code,303,r.text)
        self.assertFalse((await self.promocao()).ativa)
        r=await self.prom_client.post(f'/admin/promocoes/{obj.id}/alternar',data={'csrf_token':token,'chave':obj.chave,'versao':'2','ativa':'0'})
        self.assertEqual(r.status_code,409);self.assertFalse((await self.promocao()).ativa)
        before=await self.count()
        r=await self.prom_client.get(f'/admin/promocoes/remover/{obj.id}')
        self.assertEqual(r.status_code,200,r.text);self.assertEqual(await self.count(),before)
        self.assertIn('Confirmar remoção',r.text)
        r=await self.prom_client.post(f'/admin/promocoes/remover/{obj.id}',data={'csrf_token':token,'chave':obj.chave,'versao':'3'})
        self.assertEqual(r.status_code,303,r.text);self.assertEqual(await self.count(),0)

    async def test_invalid_rules_and_missing_catalog_roll_back(self):
        cases=({'servico_ids':'999'},{'tipo_alvo':'COMBO'},{'tipo_desconto':'PERCENTUAL','valor_beneficio':'101'},
            {'valor_beneficio':'NaN'},{'valor_beneficio':'0.001'},{'dias_semana':'7'},
            {'hora_inicio':'20:00','hora_fim':'08:00'}, {'escopo_barbeiros':'SELECIONADOS','barbeiro_ids':'999'},
            {'data_inicio':'2030-02-30'},{'tipo_alvo':'PRODUTO','escopo_produtos':'SELECIONADOS'})
        for kw in cases:
            r=await self.criar(**kw);self.assertEqual(r.status_code,400,r.text)
            self.assertEqual(await self.count(),0)

    async def test_product_combo_and_optional_fields_survive_edit_render(self):
        r=await self.criar(tipo_alvo='COMBO',servico_ids=['1','2'],dias_semana=['1','2'],
            data_inicio='2030-01-01',data_fim='2030-01-31',hora_inicio='08:00',hora_fim='12:00',
            escopo_barbeiros='SELECIONADOS',barbeiro_ids='1',descricao='Descrição fictícia')
        self.assertEqual(r.status_code,303,r.text)
        obj=await self.promocao();r=await self.prom_client.get('/admin/promocoes',params={'editar':obj.id})
        self.assertEqual(r.status_code,200,r.text)
        self.assertIn('2030-01-31',r.text);self.assertIn('08:00',r.text)
        self.assertEqual((await self.criar(tipo_alvo='PRODUTO',escopo_produtos='TODOS',tipo_desconto='PERCENTUAL',valor_beneficio='10')).status_code,303)

    async def test_titles_and_descriptions_are_escaped(self):
        self.assertEqual((await self.criar(titulo='<script>teste</script>',descricao='<img src=x>')).status_code,303)
        r=await self.prom_client.get('/admin/promocoes')
        self.assertIn('&lt;script&gt;',r.text);self.assertNotIn('<script>teste</script>',r.text)
        self.assertIn('&lt;img src=x&gt;',r.text)

    async def test_pause_delete_preserve_guaranteed_snapshot(self):
        from app.models.promocao import SnapshotPromocoes,SnapshotPromocaoAplicacao
        self.assertEqual((await self.criar(valor_beneficio='40')).status_code,303)
        obj=await self.promocao();sid=await self.salvar_snapshot();token=await self.token()
        self.assertEqual((await self.prom_client.post(f'/admin/promocoes/{obj.id}/alternar',data={'csrf_token':token,'chave':obj.chave,'versao':'1','ativa':'0'})).status_code,303)
        self.assertEqual((await self.prom_client.post(f'/admin/promocoes/remover/{obj.id}',data={'csrf_token':token,'chave':obj.chave,'versao':'2'})).status_code,303)
        async with self.sessions() as db:
            snap=await db.get(SnapshotPromocoes,sid);a=await db.scalar(select(SnapshotPromocaoAplicacao))
            self.assertEqual(snap.valor_liquido,Decimal('40'));self.assertIsNone(a.promocao_id)
            self.assertEqual((a.titulo_snapshot,a.versao_snapshot,a.promocao_id_snapshot),('Oferta fictícia',1,obj.id))

    async def test_snapshot_is_immutable_and_has_one_active_revision(self):
        from app.models.promocao import SnapshotPromocoes
        await self.criar(valor_beneficio='40');sid=await self.salvar_snapshot()
        async with self.sessions() as db:
            snap=await db.get(SnapshotPromocoes,sid);snap.valor_liquido=Decimal('1')
            with self.assertRaises(ValueError):await db.flush()
            await db.rollback()
        with self.assertRaises(IntegrityError):await self.salvar_snapshot(revisao=2)
        async with self.sessions() as db:
            snap=await db.get(SnapshotPromocoes,sid);snap.vigente=False;await db.commit()
        second=await self.salvar_snapshot(revisao=2)
        self.assertNotEqual(sid,second)

    async def test_catalog_deletion_guard_respects_future_and_preserves_past_prices(self):
        from app.services.promocao_admin_service import desvincular_catalogo_sem_futuro,definir_estado
        from app.models import Servico
        from app.models.promocao import SnapshotPromocoes
        await self.criar(valor_beneficio='40');sid=await self.salvar_snapshot()
        async with self.sessions() as db:
            with self.assertRaisesRegex(ValueError,'futuro'):
                await desvincular_catalogo_sem_futuro(db,'SERVICO',1,agora=datetime(2029,1,1,tzinfo=timezone.utc))
            await db.rollback()
        self.assertTrue((await self.promocao()).ativa)
        async with self.sessions() as db:
            self.assertEqual(await desvincular_catalogo_sem_futuro(db,'SERVICO',1,agora=datetime(2031,1,1,tzinfo=timezone.utc)),1)
            await db.delete(await db.get(Servico,1));await db.commit()
        obj=await self.promocao();self.assertFalse(obj.ativa);self.assertTrue(obj.requer_revisao)
        async with self.sessions() as db:
            self.assertEqual((await db.get(SnapshotPromocoes,sid)).valor_liquido,Decimal('40'))
            with self.assertRaises(ValueError):await definir_estado(db,obj.id,chave=obj.chave,versao=obj.versao,ativa=True)
            await db.rollback()

    async def test_get_confirmation_executes_only_select(self):
        await self.criar();obj=await self.promocao();statements=[]
        def capture(conn,cursor,statement,parameters,context,executemany):statements.append(statement)
        event.listen(self.engine.sync_engine,'before_cursor_execute',capture)
        try:r=await self.prom_client.get(f'/admin/promocoes/remover/{obj.id}')
        finally:event.remove(self.engine.sync_engine,'before_cursor_execute',capture)
        self.assertEqual(r.status_code,200,r.text)
        self.assertTrue(all(s.lstrip().upper().startswith('SELECT') for s in statements))

    async def test_failed_link_insert_rolls_back_header_and_links(self):
        def fail(conn,cursor,statement,parameters,context,executemany):
            if statement.lstrip().startswith('INSERT INTO promocao_servicos'):raise RuntimeError('erro-ficticio-interno')
        event.listen(self.engine.sync_engine,'before_cursor_execute',fail)
        try:r=await self.criar()
        finally:event.remove(self.engine.sync_engine,'before_cursor_execute',fail)
        self.assertEqual(r.status_code,503);self.assertNotIn('erro-ficticio-interno',r.text)
        self.assertEqual(await self.count(),0)

    async def test_absent_schema_is_safe_503_not_empty_success(self):
        from migrar_promocoes import reverter_estrutura_promocoes
        async with self.engine.begin() as conn:await reverter_estrutura_promocoes(conn,autorizado=True)
        r=await self.prom_client.get('/admin/promocoes')
        self.assertEqual(r.status_code,503);self.assertNotIn('SELECT',r.text)

    async def test_list_pagination_keeps_older_promotions_accessible(self):
        from app.services.promocao_admin_service import salvar_promocao
        from app.services.promocao_service import RegraPromocao
        async with self.sessions() as db:
            for i in range(27):
                await salvar_promocao(db,RegraPromocao(1,'Oferta '+str(i),'SERVICO','PRECO_FIXO',Decimal('10'),servico_ids=(1,)))
            await db.commit()
        r=await self.prom_client.get('/admin/promocoes',params={'pagina':2})
        self.assertEqual(r.status_code,200,r.text);self.assertIn('Página 2 de 2',r.text)
        self.assertIn('Oferta 0',r.text)

    async def test_invalid_path_and_query_ids_are_rejected_without_writes(self):
        for identifier in ('0', '-1', '2147483648', '999999999999999999999999999999'):
            for method, path in (('GET', '/admin/promocoes/remover/'), ('POST', '/admin/promocoes/remover/')):
                self.assertEqual((await self.prom_client.request(method, path+identifier)).status_code,422)
            self.assertEqual((await self.prom_client.post('/admin/promocoes/'+identifier+'/alternar')).status_code,422)
            self.assertEqual((await self.prom_client.get('/admin/promocoes',params={'editar':identifier})).status_code,422)
        self.assertEqual(await self.count(),0)

    @staticmethod
    def campos_ocultos(html, *, form_id=None, action=None):
        from html.parser import HTMLParser
        class Campos(HTMLParser):
            ativo=False
            values={}
            def handle_starttag(self,tag,attrs):
                attrs=dict(attrs)
                if tag=='form':
                    self.ativo=(attrs.get('id')==form_id if form_id else attrs.get('action')==action)
                if tag=='input' and self.ativo and attrs.get('type')=='hidden':
                    self.values[attrs['name']]=attrs.get('value','')
            def handle_endtag(self,tag):
                if tag=='form':self.ativo=False
        parser=Campos();parser.values={};parser.feed(html);return parser.values

    async def test_forms_send_persisted_identity_and_creation_generates_its_own(self):
        supplied='00000000-0000-0000-0000-000000000001'
        self.assertEqual((await self.criar(chave=supplied)).status_code,303)
        obj=await self.promocao();self.assertNotEqual(obj.chave,supplied)
        page=await self.prom_client.get('/admin/promocoes')
        self.assertNotIn('chave',self.campos_ocultos(page.text,form_id='promocoes-form'))
        fields=self.campos_ocultos(page.text,action=f'/admin/promocoes/{obj.id}/alternar')
        self.assertEqual((fields['chave'],fields['versao']),(obj.chave,'1'))
        edit=await self.prom_client.get('/admin/promocoes',params={'editar':obj.id})
        fields=self.campos_ocultos(edit.text,form_id='promocoes-form')
        self.assertEqual((fields['id'],fields['chave'],fields['versao']),(str(obj.id),obj.chave,'1'))
        confirm=await self.prom_client.get(f'/admin/promocoes/remover/{obj.id}')
        fields=self.campos_ocultos(confirm.text,action=f'/admin/promocoes/remover/{obj.id}')
        self.assertEqual(fields['chave'],obj.chave)
        self.assertEqual((await self.prom_client.post(f'/admin/promocoes/remover/{obj.id}',data=fields)).status_code,303)

    async def test_missing_or_wrong_identity_is_rejected_for_all_mutations(self):
        self.assertEqual((await self.criar()).status_code,303)
        obj=await self.promocao();token=await self.token()
        for key in (None,'','incorreta','00000000-0000-0000-0000-000000000001'):
            data={'csrf_token':token,'id':str(obj.id),'versao':'1','ativa':'0',
                  'titulo':'Não gravar','tipo_alvo':'SERVICO','tipo_desconto':'PRECO_FIXO',
                  'valor_beneficio':'1','servico_ids':'2','escopo_barbeiros':'TODOS'}
            if key is not None:data['chave']=key
            for path in ('/admin/promocoes/salvar',f'/admin/promocoes/{obj.id}/alternar',f'/admin/promocoes/remover/{obj.id}'):
                response=await self.prom_client.post(path,data=data)
                self.assertEqual(response.status_code,409,response.text)
                current=await self.promocao()
                self.assertEqual((current.chave,current.versao,current.titulo,current.ativa),(obj.chave,1,'Oferta fictícia',True))
        from app.services.promocao_admin_service import vinculos_promocoes
        async with self.sessions() as db:
            self.assertEqual((await vinculos_promocoes(db,[obj.id]))[obj.id]['servico_ids'],[1])
        self.assertEqual(await self.count(),1)

    async def verificar_formulario_substituido(self,acao):
        self.assertEqual(self.engine.dialect.name,'sqlite')
        self.assertEqual((await self.criar()).status_code,303)
        old=await self.promocao()
        if acao=='editar':
            page=await self.prom_client.get('/admin/promocoes',params={'editar':old.id})
            stale=self.campos_ocultos(page.text,form_id='promocoes-form')
        else:
            url=f'/admin/promocoes/remover/{old.id}' if acao=='remover' else '/admin/promocoes'
            action=f'/admin/promocoes/remover/{old.id}' if acao=='remover' else f'/admin/promocoes/{old.id}/alternar'
            page=await self.prom_client.get(url)
            stale=self.campos_ocultos(page.text,action=action)
        self.assertEqual(stale['chave'],old.chave)
        self.assertEqual((await self.prom_client.post(f'/admin/promocoes/remover/{old.id}',data={
            'csrf_token':stale['csrf_token'],'chave':old.chave,'versao':'1'})).status_code,303)
        self.assertEqual((await self.criar(titulo='Registro novo')).status_code,303)
        new=await self.promocao()
        self.assertEqual((new.id,new.versao),(old.id,1));self.assertNotEqual(new.chave,old.chave)
        if acao=='editar':
            response=await self.criar(**stale,titulo='Não sobrescrever',servico_ids='2')
            kept=self.campos_ocultos(response.text,form_id='promocoes-form')
            self.assertEqual((kept['id'],kept['chave'],kept['versao']),(str(old.id),old.chave,'1'))
        else:
            path=f'/admin/promocoes/remover/{old.id}' if acao=='remover' else f'/admin/promocoes/{old.id}/alternar'
            response=await self.prom_client.post(path,data=stale)
        self.assertEqual(response.status_code,409,response.text)
        current=await self.promocao()
        self.assertEqual((current.id,current.chave,current.versao,current.titulo,current.ativa),(new.id,new.chave,1,'Registro novo',True))
        self.assertEqual(await self.count(),1)
        from app.services.promocao_admin_service import vinculos_promocoes
        async with self.sessions() as db:
            self.assertEqual((await vinculos_promocoes(db,[new.id]))[new.id]['servico_ids'],[1])

    async def test_reused_id_rejects_old_edit_form(self):
        await self.verificar_formulario_substituido('editar')

    async def test_reused_id_rejects_old_state_form(self):
        await self.verificar_formulario_substituido('pausar')

    async def test_reused_id_rejects_old_delete_form(self):
        await self.verificar_formulario_substituido('remover')
