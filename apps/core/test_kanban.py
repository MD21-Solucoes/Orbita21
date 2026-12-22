from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase, Client
from django.urls import reverse
from .models import Company, Order, OrderKanbanColumn

class KanbanTests(TestCase):
    def setUp(self):
        self.user=get_user_model().objects.create_user(username='kanban-user')
        self.client.force_login(self.user)
        self.company=Company.objects.create(name='Empresa A')
        self.other=Company.objects.create(name='Empresa B')
        self.client.post('/',{'company_id':self.company.pk})
        self.order=Order.objects.create(company=self.company,customer_name='Cliente A',total=Decimal('125.50'),status='confirmed')
        self.foreign=Order.objects.create(company=self.other,customer_name='Cliente exclusivo B')
    def column(self,name,position):
        return self.client.post(reverse('column_create'),{'name':name,'position':position})
    def test_existing_orders_and_company_scope(self):
        response=self.client.get(reverse('order_kanban'))
        self.assertContains(response,'Cliente A')
        self.assertContains(response,'Sem coluna')
        self.assertNotContains(response,'Cliente exclusivo B')
        self.assertEqual(response.context['total_amount'],Decimal('125.50'))
        self.assertContains(self.client.get(reverse('settings_home')),'Parâmetros da gestão comercial')
    def test_columns_assign_existing_and_reorder(self):
        self.assertRedirects(self.column('Entrada',1),reverse('commercial_settings'))
        first=OrderKanbanColumn.objects.get()
        self.order.refresh_from_db()
        self.assertEqual(self.order.kanban_column,first)
        self.foreign.refresh_from_db()
        self.assertIsNone(self.foreign.kanban_column)
        self.column('Finalização',2)
        self.column('Análise',2)
        self.assertEqual(list(OrderKanbanColumn.objects.values_list('name','position')),[('Entrada',1),('Análise',2),('Finalização',3)])
        self.client.post(reverse('column_edit',args=[first.pk]),{'name':'Recebidos','position':3})
        self.assertEqual(list(OrderKanbanColumn.objects.values_list('name','position')),[('Análise',1),('Finalização',2),('Recebidos',3)])
        self.assertEqual(self.column('análise',1).status_code,200)
        self.assertEqual(self.column('Inválida',99).status_code,200)
        self.assertEqual(OrderKanbanColumn.objects.count(),3)
    def test_move_conflict_and_protection(self):
        self.column('Entrada',1); self.column('Pronto',2)
        first,last=list(OrderKanbanColumn.objects.all())
        url=reverse('order_move',args=[self.order.pk])
        headers={'HTTP_X_REQUESTED_WITH':'XMLHttpRequest'}
        self.assertEqual(self.client.get(url).status_code,405)
        response=self.client.post(url,{'expected_column':first.pk,'column':last.pk},**headers)
        self.assertEqual(response.status_code,200)
        self.order.refresh_from_db()
        self.assertEqual(self.order.kanban_column,last)
        self.assertEqual(self.order.total,Decimal('125.50'))
        self.assertEqual(self.order.status,'confirmed')
        self.assertEqual(self.client.post(url,{'expected_column':first.pk,'column':last.pk},**headers).status_code,409)
        self.assertEqual(self.client.post(url,{},**headers).status_code,400)
        foreign=OrderKanbanColumn.objects.create(company=self.other,name='Outra',position=1)
        self.assertEqual(self.client.post(url,{'expected_column':last.pk,'column':foreign.pk},**headers).status_code,404)
        self.assertEqual(self.client.get(reverse('column_edit',args=[foreign.pk])).status_code,404)
        self.client.post(reverse('column_delete',args=[last.pk]))
        self.assertTrue(OrderKanbanColumn.objects.filter(pk=last.pk).exists())
        self.client.post(reverse('column_delete',args=[first.pk]))
        last.refresh_from_db(); self.assertEqual(last.position,1)
        csrf=Client(enforce_csrf_checks=True); csrf.force_login(self.user)
        session=csrf.session; session['company_id']=self.company.pk; session.save()
        self.assertEqual(csrf.post(url,{'expected_column':last.pk,'column':''}).status_code,403)
    def test_new_orders_default_and_edit_preserves_column(self):
        from .test_orders import OrderTests
        self.column('Entrada',1); self.column('Pronto',2)
        first,last=list(OrderKanbanColumn.objects.all())
        self.client.post(reverse('order_create'),OrderTests.data(self))
        order=Order.objects.filter(company=self.company).exclude(pk=self.order.pk).get()
        self.assertEqual(order.kanban_column,first)
        order.kanban_column=last; order.save()
        data=OrderTests.data(self)
        product=order.items.get(kind='product'); service=order.items.get(kind='service')
        data.update({'product-INITIAL_FORMS':'1','product-0-id':product.pk,'service-INITIAL_FORMS':'1','service-0-id':service.pk})
        self.client.post(reverse('order_edit',args=[order.pk]),data)
        order.refresh_from_db(); self.assertEqual(order.kanban_column,last)
