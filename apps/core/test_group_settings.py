from django.contrib.auth import get_user_model
from django.test import TestCase, Client
from django.urls import reverse
from .models import Company, Customer, CustomerGroup

class GroupSettingsTests(TestCase):
    def setUp(self):
        self.user=get_user_model().objects.create_user(username='groups-user')
        self.client.force_login(self.user)
        self.company=Company.objects.create(name='A')
        self.other=Company.objects.create(name='B')
        self.client.post('/',{'company_id':self.company.pk})
        self.foreign=CustomerGroup.objects.create(company=self.other,name='Grupo exclusivo B')
    def test_create_validate_and_rename_preserves_customers(self):
        url=reverse('settings_groups')
        self.assertRedirects(self.client.post(url,{'name':'  Royal  '}),url)
        group=CustomerGroup.objects.get(company=self.company)
        self.assertEqual(group.name,'Royal')
        for value in ['royal','   ','a'*121]:
            self.assertEqual(self.client.post(url,{'name':value}).status_code,200)
        self.assertEqual(CustomerGroup.objects.filter(company=self.company).count(),1)
        customer=Customer.objects.create(company=self.company,name='Cliente',group=group)
        self.client.post(reverse('settings_group_edit',args=[group.pk]),{'name':'Novo nome'})
        customer.refresh_from_db(); self.assertEqual(customer.group_id,group.pk)
        self.assertEqual(customer.group.name,'Novo nome')
        self.assertContains(self.client.get(url),'Novo nome')
        self.assertNotContains(self.client.get(url),'Grupo exclusivo B')
        self.assertContains(self.client.get(reverse('customer_create')),'Novo nome')
    def test_delete_requires_post_and_preserves_customer(self):
        group=CustomerGroup.objects.create(company=self.company,name='Grupo')
        customer=Customer.objects.create(company=self.company,name='Cliente',group=group)
        url=reverse('settings_group_delete',args=[group.pk])
        self.assertEqual(self.client.get(url).status_code,200)
        self.assertTrue(CustomerGroup.objects.filter(pk=group.pk).exists())
        self.assertRedirects(self.client.post(url),reverse('settings_groups'))
        customer.refresh_from_db(); self.assertIsNone(customer.group_id)
        self.assertTrue(Customer.objects.filter(pk=customer.pk).exists())
    def test_company_scope_auth_and_csrf(self):
        for name in ['settings_group_edit','settings_group_delete']:
            url=reverse(name,args=[self.foreign.pk])
            self.assertEqual(self.client.get(url).status_code,404)
            self.assertEqual(self.client.post(url,{'name':'Ataque'}).status_code,404)
        self.foreign.refresh_from_db(); self.assertEqual(self.foreign.name,'Grupo exclusivo B')
        csrf=Client(enforce_csrf_checks=True);csrf.force_login(self.user)
        session=csrf.session;session['company_id']=self.company.pk;session.save()
        self.assertEqual(csrf.post(reverse('settings_groups'),{'name':'Sem token'}).status_code,403)
        self.client.logout()
        self.assertEqual(self.client.get(reverse('settings_groups')).status_code,302)
        self.client.force_login(self.user)
        self.assertRedirects(self.client.get(reverse('settings_groups')),reverse('companies'))
