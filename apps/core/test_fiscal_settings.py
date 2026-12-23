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
            self.assertContains(home,url)
            self.assertRedirects(self.client.post(url,{'code':' 00123456 ','description':'Cadastro inicial'}),url)
            item=FiscalCode.objects.get(company=self.company,kind=kind)
            self.assertEqual(item.code,'00123456')
            self.assertEqual(self.client.post(url,{'code':'00123456'}).status_code,200)
            self.assertEqual(self.client.post(url,{'code':' '}).status_code,200)
            self.assertEqual(self.client.post(url,{'code':'1'*33}).status_code,200)
            self.assertEqual(FiscalCode.objects.filter(company=self.company,kind=kind).count(),1)
            self.assertRedirects(self.client.post(reverse('settings_fiscal_edit',args=[kind,item.pk]),{'code':'00123456','description':'Alterado'}),url)
            item.refresh_from_db();self.assertEqual(item.description,'Alterado')
            self.assertContains(self.client.get(url,{'q':'Alterado'}),'00123456')
            self.assertNotContains(self.client.get(url,{'q':'ausente'}),'00123456')
    def test_company_and_type_scope(self):
        item=FiscalCode.objects.create(company=self.other,kind='ncm',code='EXCLUSIVO')
        for name in ['settings_fiscal_edit','settings_fiscal_delete']:
            url=reverse(name,args=['ncm',item.pk])
            self.assertEqual(self.client.get(url).status_code,404)
            self.assertEqual(self.client.post(url,{'code':'NOVO'}).status_code,404)
        own=FiscalCode.objects.create(company=self.company,kind='ncm',code='00123456')
        self.assertEqual(self.client.get(reverse('settings_fiscal_edit',args=['cest',own.pk])).status_code,404)
        self.assertNotContains(self.client.get(reverse('settings_fiscal_codes',args=['ncm'])),'EXCLUSIVO')
        self.assertEqual(self.client.get(reverse('settings_fiscal_codes',args=['invalid'])).status_code,404)
    def test_delete_confirmation_preserves_products_and_other_type(self):
        item=FiscalCode.objects.create(company=self.company,kind='ncm',code='00123456')
        other=FiscalCode.objects.create(company=self.company,kind='cest',code='00123456')
        product=Product.objects.create(company=self.company,name='Existente',ncm='00123456')
        url=reverse('settings_fiscal_delete',args=['ncm',item.pk])
        self.assertEqual(self.client.get(url).status_code,200)
        self.assertTrue(FiscalCode.objects.filter(pk=item.pk).exists())
        self.assertRedirects(self.client.post(url),reverse('settings_fiscal_codes',args=['ncm']))
        self.assertFalse(FiscalCode.objects.filter(pk=item.pk).exists())
        self.assertTrue(FiscalCode.objects.filter(pk=other.pk).exists())
        product.refresh_from_db();self.assertEqual(product.ncm,'00123456')
    def test_auth_company_csrf_and_pagination(self):
        FiscalCode.objects.bulk_create([FiscalCode(company=self.company,kind='ncm',code=f'{i:08}') for i in range(31)])
        url=reverse('settings_fiscal_codes',args=['ncm'])
        self.assertEqual(len(self.client.get(url).context['page_obj']),30)
        self.assertEqual(len(self.client.get(url,{'page':2}).context['page_obj']),1)
        csrf=Client(enforce_csrf_checks=True);csrf.force_login(self.user)
        session=csrf.session;session['company_id']=self.company.pk;session.save()
        self.assertEqual(csrf.post(url,{'code':'00000099'}).status_code,403)
        self.client.logout();self.assertEqual(self.client.get(url).status_code,302)
        self.client.force_login(self.user)
        self.assertRedirects(self.client.get(url),reverse('companies'))
