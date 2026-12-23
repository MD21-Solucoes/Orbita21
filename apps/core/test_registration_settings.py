from django.contrib.auth import get_user_model
from django.test import TestCase, Client
from django.urls import reverse
from .models import Company, Customer, CustomerStatus, CustomerSegment, CustomerTag, Salesperson, OrderKanbanColumn
from .customer_forms import CustomerForm

class RegistrationSettingsTests(TestCase):
    def setUp(self):
        self.user=get_user_model().objects.create_user(username='settings-user')
        self.client.force_login(self.user)
        self.company=Company.objects.create(name='A')
        self.other=Company.objects.create(name='B')
        self.client.post('/',{'company_id':self.company.pk})
    def url(self,kind,pk=None):
        return reverse('settings_registration_edit',args=[kind,pk]) if pk else reverse('settings_registration',args=[kind])
    def test_all_lists_create_validate_and_edit(self):
        for kind,model in [('status',CustomerStatus),('segment',CustomerSegment),('tag',CustomerTag),('salesperson',Salesperson)]:
            data={'name':'Teste','color':'#AABBCC','email':'vendedor@example.com','phone':'123'}
            self.assertRedirects(self.client.post(self.url(kind),data),self.url(kind))
            item=model.objects.get(company=self.company)
            self.assertEqual(item.name,'Teste')
            duplicate=dict(data,name='teste')
            self.assertEqual(self.client.post(self.url(kind),duplicate).status_code,200)
            self.assertEqual(model.objects.filter(company=self.company).count(),1)
            self.assertEqual(self.client.post(self.url(kind),dict(data,name=' ')).status_code,200)
            self.client.post(self.url(kind,item.pk),dict(data,name='Alterado'))
            item.refresh_from_db(); self.assertEqual(item.name,'Alterado')
            if kind in ('status','tag'):
                self.assertEqual(self.client.post(self.url(kind,item.pk),dict(data,color='invalid')).status_code,200)
                item.refresh_from_db(); self.assertEqual(item.color,'#AABBCC')
        self.assertContains(self.client.get(reverse('settings_registrations')),'settings-status.png')
    def test_renames_preserve_classification_and_delete_in_use_is_blocked(self):
        status=CustomerStatus.objects.create(company=self.company,name='Ativo')
        segment=CustomerSegment.objects.create(company=self.company,name='Varejo')
        customer=Customer.objects.create(company=self.company,name='Cliente',status='Ativo',segment='Varejo')
        for kind,item in [('status',status),('segment',segment)]:
            self.client.post(self.url(kind,item.pk),{'name':'Novo','color':'#D3AF37'})
            customer.refresh_from_db(); self.assertEqual(getattr(customer,kind),'Novo')
            delete=reverse('settings_registration_delete',args=[kind,item.pk])
            self.assertEqual(self.client.get(delete).status_code,200)
            self.client.post(delete)
            self.assertTrue(type(item).objects.filter(pk=item.pk).exists())
        self.assertIn(('Novo','Novo'),CustomerForm(company=self.company).fields['status'].choices)
        empty=CustomerTag.objects.create(company=self.company,name='Livre')
        self.client.post(reverse('settings_registration_delete',args=['tag',empty.pk]))
        self.assertFalse(CustomerTag.objects.filter(pk=empty.pk).exists())
    def test_foreign_records_and_csrf_rejected(self):
        foreign=CustomerTag.objects.create(company=self.other,name='Exclusivo')
        for name in ['settings_registration_edit','settings_registration_delete']:
            self.assertEqual(self.client.post(reverse(name,args=['tag',foreign.pk]),{'name':'Novo'}).status_code,404)
        self.assertNotContains(self.client.get(self.url('tag')),'Exclusivo')
        self.assertEqual(self.client.get(self.url('invalid')).status_code,404)
        csrf=Client(enforce_csrf_checks=True);csrf.force_login(self.user)
        session=csrf.session;session['company_id']=self.company.pk;session.save()
        self.assertEqual(csrf.post(self.url('tag'),{'name':'Sem token'}).status_code,403)
    def test_kanban_score_limit_and_company_independence(self):
        for index in range(1,11):
            response=self.client.post(reverse('commercial_settings'),{'name':f'Etapa {index}','score':index*10,'position':index})
            self.assertRedirects(response,reverse('commercial_settings'))
        self.assertEqual(OrderKanbanColumn.objects.filter(company=self.company).count(),10)
        self.assertEqual(self.client.post(reverse('commercial_settings'),{'name':'Excesso','score':0,'position':11}).status_code,200)
        column=OrderKanbanColumn.objects.filter(company=self.company).first()
        self.client.post(reverse('column_edit',args=[column.pk]),{'name':'Renomeada','score':99,'position':10})
        column.refresh_from_db();self.assertEqual(column.score,99);self.assertEqual(column.position,10)
        self.client.post(reverse('column_edit',args=[column.pk]),{'name':'Inválida','score':-1,'position':1})
        column.refresh_from_db();self.assertEqual(column.score,99)
        self.client.post('/',{'company_id':self.other.pk})
        self.assertRedirects(self.client.post(reverse('commercial_settings'),{'name':'Outra','score':1,'position':1}),reverse('commercial_settings'))

    def test_order_sequence_and_payment_settings_preserve_existing_orders(self):
        from .models import OrderSettings, PaymentCondition, Order
        order=Order.objects.create(company=self.company,customer_name='Cliente',payment_terms='Original')
        code=order.code
        url=reverse('settings_proposals')
        self.assertEqual(self.client.get(url).status_code,200)
        self.assertEqual(self.client.post(url,{'action':'sequence','next_number':0}).status_code,200)
        self.assertEqual(OrderSettings.objects.get(company=self.company).next_number,2)
        self.assertRedirects(self.client.post(url,{'action':'sequence','next_number':42}),url)
        self.assertEqual(OrderSettings.objects.get(company=self.company).next_number,42)
        new_order=Order.objects.create(company=self.company,customer_name='Novo')
        self.assertEqual(new_order.number,42)
        self.assertEqual(new_order.code,'PED-000042')
        self.assertEqual(OrderSettings.objects.get(company=self.company).next_number,43)
        new_order.customer_name='Editado';new_order.save()
        self.assertEqual(OrderSettings.objects.get(company=self.company).next_number,43)
        self.assertEqual(self.client.post(url,{'action':'sequence','next_number':42}).status_code,200)
        self.assertRedirects(self.client.post(url,{'action':'condition','name':'À vista'}),url)
        condition=PaymentCondition.objects.get(company=self.company)
        self.assertEqual(self.client.post(url,{'action':'condition','name':'à vista'}).status_code,200)
        edit=reverse('settings_payment_edit',args=[condition.pk])
        self.client.post(edit,{'action':'condition','name':'30 dias'})
        condition.refresh_from_db();self.assertEqual(condition.name,'30 dias')
        self.assertContains(self.client.get(reverse('order_create')),'30 dias')
        order.refresh_from_db();self.assertEqual(order.code,code);self.assertEqual(order.payment_terms,'Original')
        self.client.post('/',{'company_id':self.other.pk})
        self.assertEqual(self.client.post(edit,{'action':'condition','name':'Outra'}).status_code,404)
        self.assertEqual(self.client.post(reverse('settings_payment_delete',args=[condition.pk])).status_code,404)
        self.assertNotContains(self.client.get(url),'30 dias')
        self.client.post('/',{'company_id':self.company.pk})
        delete=reverse('settings_payment_delete',args=[condition.pk])
        self.client.get(delete);self.assertTrue(PaymentCondition.objects.filter(pk=condition.pk).exists())
        self.client.post(delete);self.assertFalse(PaymentCondition.objects.filter(pk=condition.pk).exists())
    def test_seed_preserves_existing_customer_classification(self):
        from importlib import import_module
        from types import SimpleNamespace
        from django.apps import apps
        from django.db import connection
        customer=Customer.objects.create(company=self.company,name='Existente',status='Especial',segment='Varejo')
        seed=import_module('apps.core.migrations.0006_seed_registration_lists').seed
        seed(apps,SimpleNamespace(connection=connection))
        seed(apps,SimpleNamespace(connection=connection))
        self.assertTrue(CustomerStatus.objects.filter(company=self.company,name='Especial').exists())
        self.assertEqual(CustomerSegment.objects.filter(company=self.company,name='Varejo').count(),1)
        customer.refresh_from_db();self.assertEqual(customer.status,'Especial');self.assertEqual(customer.segment,'Varejo')


from unittest import skipUnless
from django.db import connection, close_old_connections, connections
from django.test import TransactionTestCase


@skipUnless(connection.vendor == 'postgresql', 'Requires PostgreSQL row locks')
class OrderNumberConcurrencyTests(TransactionTestCase):
    def test_concurrent_orders_have_distinct_sequential_numbers(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        from .models import Order, OrderSettings
        company=Company.objects.create(name='Concorrência')
        barrier=Barrier(2)
        def create_order(index):
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                return Order.objects.create(company_id=company.pk,customer_name=f'Cliente {index}').number
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:
            numbers=list(pool.map(create_order,[1,2]))
        self.assertEqual(sorted(numbers),[1,2])
        self.assertEqual(OrderSettings.objects.get(company=company).next_number,3)
