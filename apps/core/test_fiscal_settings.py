from django.contrib.auth import get_user_model
from django.test import TestCase, Client
from django.urls import reverse
from .models import Company, FiscalCode, Product


class FiscalSettingsTests(TestCase):
    def setUp(self):
        self.user=get_user_model().objects.create_user(username='fiscal-user')
        self.client.force_login(self.user)
        self.company=Company.objects.create(name='A')
        self.other=Company.objects.create(name='B')
        self.client.post('/',{'company_id':self.company.pk})
    def test_cards_and_create_edit_both_types(self):
        self.assertContains(self.client.get(reverse('settings_home')),reverse('settings_fiscal_home'))
        home=self.client.get(reverse('settings_fiscal_home'))
        for kind in ['ncm','cest']:
            url=reverse('settings_fiscal_codes',args=[kind])
            code='00123456' if kind=='ncm' else '0012345'
            self.assertContains(home,url)
            self.assertRedirects(self.client.post(url,{'code':f' {code} ','description':'Cadastro inicial'}),url)
            item=FiscalCode.objects.get(kind=kind)
            self.assertEqual(item.code,'0012.34.56' if kind=='ncm' else '00.123.45')
            self.assertEqual(self.client.post(url,{'code':code}).status_code,200)
            self.assertEqual(self.client.post(url,{'code':' '}).status_code,200)
            self.assertEqual(self.client.post(url,{'code':'1'*33}).status_code,200)
            self.assertEqual(FiscalCode.objects.filter(kind=kind).count(),1)
            self.assertRedirects(self.client.post(reverse('settings_fiscal_edit',args=[kind,item.pk]),{'code':code,'description':'Alterado'}),url)
            item.refresh_from_db();self.assertEqual(item.description,'Alterado')
            self.assertContains(self.client.get(url,{'q':'Alterado'}),'0012.34.56' if kind=='ncm' else '00.123.45')
            self.assertNotContains(self.client.get(url,{'q':'ausente'}),'00123456')
    def test_shared_catalog_visible_and_editable_from_all_companies(self):
        item=FiscalCode.objects.create(kind='ncm',code='0101.21.00',description='Compartilhado')
        url=reverse('settings_fiscal_edit',args=['ncm',item.pk])
        self.assertEqual(self.client.get(url).status_code,200)
        self.client.post('/',{'company_id':self.other.pk})
        self.assertContains(self.client.get(reverse('settings_fiscal_codes',args=['ncm'])),'Compartilhado')
        self.assertEqual(self.client.get(url).status_code,200)
        self.assertRedirects(self.client.post(url,{'code':'01012100','description':'Alterado globalmente'}),reverse('settings_fiscal_codes',args=['ncm']))
        self.client.post('/',{'company_id':self.company.pk})
        self.assertContains(self.client.get(reverse('settings_fiscal_codes',args=['ncm'])),'Alterado globalmente')
        future=Company.objects.create(name='Nova empresa')
        self.client.post('/',{'company_id':future.pk})
        self.assertContains(self.client.get(reverse('settings_fiscal_codes',args=['ncm'])),'Alterado globalmente')
        self.assertEqual(FiscalCode.objects.count(),1)
        self.assertEqual(self.client.get(reverse('settings_fiscal_edit',args=['cest',item.pk])).status_code,404)
        self.assertEqual(self.client.get(reverse('settings_fiscal_codes',args=['invalid'])).status_code,404)
    def test_delete_confirmation_preserves_products_and_other_type(self):
        item=FiscalCode.objects.create(kind='ncm',code='00123456')
        other=FiscalCode.objects.create(kind='cest',code='00123456')
        product=Product.objects.create(company=self.company,name='Existente',ncm='00123456')
        url=reverse('settings_fiscal_delete',args=['ncm',item.pk])
        self.assertEqual(self.client.get(url).status_code,200)
        self.assertTrue(FiscalCode.objects.filter(pk=item.pk).exists())
        self.assertRedirects(self.client.post(url),reverse('settings_fiscal_codes',args=['ncm']))
        self.assertFalse(FiscalCode.objects.filter(pk=item.pk).exists())
        self.assertTrue(FiscalCode.objects.filter(pk=other.pk).exists())
        product.refresh_from_db();self.assertEqual(product.ncm,'00123456')
    def test_auth_company_csrf_and_pagination(self):
        FiscalCode.objects.bulk_create([FiscalCode(kind='ncm',code=f'{i:08}') for i in range(31)])
        url=reverse('settings_fiscal_codes',args=['ncm'])
        self.assertEqual(len(self.client.get(url).context['page_obj']),30)
        self.assertEqual(len(self.client.get(url,{'page':2}).context['page_obj']),1)
        csrf=Client(enforce_csrf_checks=True);csrf.force_login(self.user)
        session=csrf.session;session['company_id']=self.company.pk;session.save()
        self.assertEqual(csrf.post(url,{'code':'00000099'}).status_code,403)
        self.client.logout();self.assertEqual(self.client.get(url).status_code,302)
        self.client.force_login(self.user)
        self.assertRedirects(self.client.get(url),reverse('companies'))

    def test_product_lookup_search_scope_and_formatted_codes(self):
        ncm=FiscalCode.objects.create(kind='ncm',code='3824.00.00',description='Produto químico')
        FiscalCode.objects.create(kind='cest',code='01.001.00',description='CEST local')
        FiscalCode.objects.create(kind='ncm',code='99999999',description='Outro código compartilhado')
        url=reverse('settings_fiscal_lookup',args=['ncm'])
        data=self.client.get(url,{'q':'38240000'}).json()
        self.assertEqual(data['total'],1)
        self.assertEqual(data['results'][0]['id'],ncm.pk)
        self.assertEqual(data['results'][0]['value'],'3824.00.00')
        self.assertTrue(data['results'][0]['selectable'])
        self.assertEqual(self.client.get(url,{'q':'químico'}).json()['total'],1)
        self.assertEqual(self.client.get(url).json()['total'],2)
        cest=self.client.get(reverse('settings_fiscal_lookup',args=['cest'])).json()
        self.assertEqual(cest['results'][0]['value'],'01.001.00')
        self.assertEqual(self.client.get(url,{'q':'inexistente'}).json()['total'],0)
        form=self.client.get(reverse('product_create'))
        self.assertContains(form,'data-fiscal-picker="ncm"')
        self.assertContains(form,'data-fiscal-picker="cest"')
        self.assertContains(form,'id="product-fiscal-dialog"')
    def test_product_lookup_pagination_invalid_size_and_auth(self):
        url=reverse('settings_fiscal_lookup',args=['ncm'])
        FiscalCode.objects.bulk_create([FiscalCode(kind='ncm',code=f'{i:08}') for i in range(31)])
        data=self.client.get(url).json()
        self.assertEqual(len(data['results']),30)
        self.assertEqual(data['total'],31)
        self.assertEqual(data['pages'],2)
        self.assertEqual(len(self.client.get(url,{'page':2}).json()['results']),1)
        FiscalCode.objects.create(kind='ncm',code='1234567890123',description='Muito longo')
        result=self.client.get(url,{'q':'Muito longo'}).json()['results'][0]
        self.assertFalse(result['selectable']);self.assertEqual(result['value'],'')
        self.assertEqual(self.client.post(url).status_code,405)
        self.assertEqual(self.client.get(reverse('settings_fiscal_lookup',args=['invalid'])).status_code,404)
        self.client.logout();self.assertEqual(self.client.get(url).status_code,302)
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(url).status_code,400)

    def test_ncm_format_validation_and_workbook_import(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from openpyxl import Workbook
        from .ncm_import import import_ncm_workbook,NCMImportError
        with TemporaryDirectory() as directory:
            path=Path(directory)/'ncm.xlsx'
            book=Workbook();sheet=book.active
            sheet.append(['Código','Descrição'])
            sheet.append(['0101.21.00','Descrição original'])
            sheet.append(['00123456','Zero inicial'])
            book.save(path);book.close()
            before=path.read_bytes()
            result=import_ncm_workbook(path,self.company,dry_run=True)
            self.assertEqual(result['created'],2)
            self.assertFalse(FiscalCode.objects.exists())
            result=import_ncm_workbook(path,self.company)
            self.assertEqual(result['created'],2)
            self.assertTrue(FiscalCode.objects.filter(code='0012.34.56').exists())
            item=FiscalCode.objects.get(code='0101.21.00')
            item.description='Descrição local';item.save()
            self.assertEqual(import_ncm_workbook(path,self.company)['created'],0)
            item.refresh_from_db();self.assertEqual(item.description,'Descrição local')
            self.assertEqual(FiscalCode.objects.count(),2)
            self.assertEqual(before,path.read_bytes())
            book=Workbook();sheet=book.active
            sheet.append(['Código','Descrição']);sheet.append(['0101.21.00','Válido']);sheet.append(['123','Inválido'])
            book.save(path);book.close()
            with self.assertRaises(NCMImportError):import_ncm_workbook(path,self.other)
            self.assertEqual(FiscalCode.objects.count(),2)
        url=reverse('settings_fiscal_codes',args=['ncm'])
        self.assertEqual(self.client.post(url,{'code':'1234567','description':''}).status_code,200)

    def test_cest_workbook_deduplicates_and_preserves_all_references(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from openpyxl import Workbook
        from .cest_import import import_cest_workbook,CESTImportError
        with TemporaryDirectory() as directory:
            path=Path(directory)/'cest.xlsx'
            book=Workbook();sheet=book.active
            sheet.append(['CEST','NCM/SH','DESCRIÇÃO'])
            sheet.append(['01.001.00','3815.12.10','Descrição'])
            sheet.append(['01.001.00','3815.12.90','Descrição'])
            sheet.append(['01.001.00','3815.12.90','Descrição'])
            sheet.append(['01.002.00',3917,'Outra descrição'])
            book.save(path);book.close()
            before=path.read_bytes()
            self.assertEqual(import_cest_workbook(path,self.company,dry_run=True)['created'],2)
            self.assertFalse(FiscalCode.objects.exists())
            result=import_cest_workbook(path,self.company)
            self.assertEqual(result['created'],2);self.assertEqual(result['references'],3)
            item=FiscalCode.objects.get(kind='cest',code='01.001.00')
            self.assertEqual(item.ncm_references,['3815.12.10','3815.12.90'])
            item.description='Descrição local';item.save()
            repeated=import_cest_workbook(path,self.company)
            self.assertEqual(repeated['created'],0);self.assertEqual(repeated['updated_references'],0)
            item.refresh_from_db();self.assertEqual(item.description,'Descrição local')
            self.assertEqual(before,path.read_bytes())
            self.assertEqual(FiscalCode.objects.count(),2)
            book=Workbook();sheet=book.active
            sheet.append(['CEST','NCM/SH','DESCRIÇÃO']);sheet.append(['01.001.00','3815','A']);sheet.append(['01.001.00','3816','B'])
            book.save(path);book.close()
            with self.assertRaises(CESTImportError):import_cest_workbook(path,self.other)
            self.assertEqual(FiscalCode.objects.count(),2)
    def test_cest_import_merges_references_without_replacing_existing_description(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from openpyxl import Workbook
        from .cest_import import import_cest_workbook
        existing=FiscalCode.objects.create(kind='cest',code='0100100',description='Local',ncm_references=['3815.12.10'])
        ncm=FiscalCode.objects.create(kind='ncm',code='0101.21.00',description='NCM preservado')
        with TemporaryDirectory() as directory:
            path=Path(directory)/'cest.xlsx';book=Workbook();sheet=book.active
            sheet.append(['CEST','NCM/SH','DESCRIÇÃO']);sheet.append(['01.001.00','3815.12.90','Planilha'])
            book.save(path);book.close()
            result=import_cest_workbook(path,self.company)
            self.assertEqual(result['created'],0);self.assertEqual(result['updated_references'],1)
        existing.refresh_from_db();self.assertEqual(existing.description,'Local')
        self.assertEqual(existing.ncm_references,['3815.12.10','3815.12.90'])
        ncm.refresh_from_db();self.assertEqual(ncm.description,'NCM preservado')

    def test_cfop_card_crud_lookup_and_scope(self):
        url=reverse('settings_fiscal_codes',args=['cfop'])
        self.assertContains(self.client.get(reverse('settings_fiscal_home')),url)
        self.assertRedirects(self.client.post(url,{'code':'1101','description':'Compra teste'}),url)
        item=FiscalCode.objects.get(kind='cfop')
        self.assertEqual(item.code,'1101')
        self.assertEqual(self.client.post(url,{'code':'1101'}).status_code,200)
        for code in ['123','12345','ABCD']:
            self.assertEqual(self.client.post(url,{'code':code}).status_code,200)
        self.client.post(reverse('settings_fiscal_edit',args=['cfop',item.pk]),{'code':'1101','description':'Alterado'})
        item.refresh_from_db();self.assertEqual(item.description,'Alterado')
        response=self.client.get(reverse('settings_fiscal_lookup',args=['cfop']),{'q':'Alterado'})
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json()['results'][0]['value'],'1101')
        self.assertTrue(response.json()['results'][0]['selectable'])
        self.assertEqual(self.client.post(reverse('settings_fiscal_delete',args=['ncm',item.pk])).status_code,404)
        self.client.post('/',{'company_id':self.other.pk})
        self.assertEqual(self.client.get(reverse('settings_fiscal_edit',args=['cfop',item.pk])).status_code,200)
        self.assertEqual(self.client.get(reverse('settings_fiscal_lookup',args=['cfop'])).json()['total'],1)
        self.client.post('/',{'company_id':self.company.pk})
        delete=reverse('settings_fiscal_delete',args=['cfop',item.pk])
        self.client.get(delete);self.assertTrue(FiscalCode.objects.filter(pk=item.pk).exists())
        self.client.post(delete);self.assertFalse(FiscalCode.objects.filter(pk=item.pk).exists())
    def test_cfop_workbook_numeric_codes_duplicates_and_blank_description(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from openpyxl import Workbook
        from .cfop_import import import_cfop_workbook,CFOPImportError
        with TemporaryDirectory() as directory:
            path=Path(directory)/'cfop.xlsx';book=Workbook();sheet=book.active
            sheet.append(['CFOP','DESCRIÇÃO_CFOP']);sheet.append([1101,'Compra']);sheet.append([1101,'Compra']);sheet.append([5101,None])
            book.save(path);book.close()
            before=path.read_bytes()
            self.assertEqual(import_cfop_workbook(path,self.company,dry_run=True)['created'],2)
            self.assertFalse(FiscalCode.objects.exists())
            result=import_cfop_workbook(path,self.company)
            self.assertEqual(result['created'],2)
            item=FiscalCode.objects.get(kind='cfop',code='1101')
            item.description='Descrição local';item.save()
            self.assertEqual(import_cfop_workbook(path,self.company)['created'],0)
            item.refresh_from_db();self.assertEqual(item.description,'Descrição local')
            self.assertEqual(FiscalCode.objects.get(kind='cfop',code='5101').description,'')
            self.assertEqual(FiscalCode.objects.count(),2)
            self.assertEqual(before,path.read_bytes())
            book=Workbook();sheet=book.active;sheet.append(['CFOP','DESCRIÇÃO_CFOP']);sheet.append([1101,'Válido']);sheet.append([123,'Inválido'])
            book.save(path);book.close()
            with self.assertRaises(CFOPImportError):import_cfop_workbook(path,self.other)
            self.assertEqual(FiscalCode.objects.count(),2)

    def test_catalog_is_unique_and_survives_company_deletion(self):
        from django.db import IntegrityError,transaction
        item=FiscalCode.objects.create(kind='cfop',code='1101',description='Compartilhado')
        with self.assertRaises(IntegrityError),transaction.atomic():
            FiscalCode.objects.create(kind='cfop',code='1101',description='Duplicado')
        self.company.delete()
        self.assertTrue(FiscalCode.objects.filter(pk=item.pk).exists())
        self.client.post('/',{'company_id':self.other.pk})
        self.assertContains(self.client.get(reverse('settings_fiscal_codes',args=['cfop'])),'Compartilhado')
    def test_shared_migration_merges_equivalent_codes_without_losing_references(self):
        from importlib import import_module
        from types import SimpleNamespace
        from django.apps import apps
        from django.db import connection
        merge=import_module('apps.core.migrations.0013_fiscalcataloglock_and_more').share_catalog
        first=FiscalCode.objects.create(kind='cest',code='0100100',description='',ncm_references=['3815.12.10'])
        FiscalCode.objects.create(kind='cest',code='01.001.00',description='Descrição',ncm_references=['3815.12.90'])
        merge(apps,SimpleNamespace(connection=connection))
        self.assertEqual(FiscalCode.objects.count(),1)
        first.refresh_from_db();self.assertEqual(first.code,'01.001.00')
        self.assertEqual(first.description,'Descrição')
        self.assertEqual(first.ncm_references,['3815.12.10','3815.12.90'])
        FiscalCode.objects.create(kind='ncm',code='01012100',description='A')
        FiscalCode.objects.create(kind='ncm',code='0101.21.00',description='B')
        with self.assertRaises(RuntimeError):merge(apps,SimpleNamespace(connection=connection))
        self.assertEqual(FiscalCode.objects.filter(kind='ncm').count(),2)


from unittest import skipUnless
from django.db import connection,close_old_connections,connections
from django.test import TransactionTestCase


@skipUnless(connection.vendor=='postgresql','Requires PostgreSQL row locks')
class SharedFiscalImportConcurrencyTests(TransactionTestCase):
    def test_simultaneous_imports_from_two_companies_do_not_duplicate_codes(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from openpyxl import Workbook
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        from .ncm_import import import_ncm_workbook
        companies=[Company.objects.create(name='A'),Company.objects.create(name='B')]
        with TemporaryDirectory() as directory:
            path=Path(directory)/'ncm.xlsx';book=Workbook();sheet=book.active
            sheet.append(['Código','Descrição']);sheet.append(['0101.21.00','Compartilhado'])
            book.save(path);book.close()
            barrier=Barrier(2)
            def run(company):
                close_old_connections()
                try:
                    barrier.wait(timeout=10)
                    return import_ncm_workbook(path,company)['created']
                finally:connections.close_all()
            with ThreadPoolExecutor(max_workers=2) as pool:created=list(pool.map(run,companies))
        self.assertEqual(sorted(created),[0,1])
        self.assertEqual(FiscalCode.objects.count(),1)
