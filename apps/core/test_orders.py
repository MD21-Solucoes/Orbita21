from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from .models import Company, Order


class OrderTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='orders-user', password='test-only-password')
        self.client.force_login(self.user)
        self.company = Company.objects.create(name='Empresa A')
        self.other = Company.objects.create(name='Empresa B')
        self.client.post('/', {'company_id': self.company.pk})

    def data(self):
        return {'customer_name': 'Cliente de teste', 'seller': 'Vendedor', 'status': 'draft', 'freight_amount': '25.00', 'discount': '10.00', 'product-TOTAL_FORMS': '1', 'product-INITIAL_FORMS': '0', 'product-0-description': 'Produto', 'product-0-quantity': '2.500', 'product-0-unit_price': '10.01', 'service-TOTAL_FORMS': '1', 'service-INITIAL_FORMS': '0', 'service-0-description': 'Serviço', 'service-0-quantity': '1', 'service-0-unit_price': '50.00', 'total': '0.01'}

    def test_create_edit_search_and_delete_item(self):
        self.assertEqual(self.client.get(reverse('order_create')).status_code, 200)
        response = self.client.post(reverse('order_create'), self.data())
        order = Order.objects.get()
        self.assertRedirects(response, reverse('order_edit', args=[order.pk]))
        self.assertEqual(order.products_total, Decimal('25.03'))
        self.assertEqual(order.total, Decimal('90.03'))
        self.assertEqual(order.items.count(), 2)
        self.assertContains(self.client.get(reverse('order_list'), {'q': 'teste'}), order.code)
        self.assertNotContains(self.client.get(reverse('order_list'), {'q': 'ausente'}), order.code)
        product = order.items.get(kind='product')
        service = order.items.get(kind='service')
        data = self.data()
        data.update({'product-INITIAL_FORMS': '1', 'product-0-id': str(product.pk), 'product-0-DELETE': 'on', 'service-INITIAL_FORMS': '1', 'service-0-id': str(service.pk), 'service-0-unit_price': '60.00'})
        self.client.post(reverse('order_edit', args=[order.pk]), data)
        order.refresh_from_db()
        self.assertEqual(order.total, Decimal('75.00'))
        self.assertEqual(order.items.count(), 1)
        self.assertEqual(order.items.get().kind, 'service')

    def test_invalid_data_and_company_scope(self):
        for change in [{'product-0-quantity': '-1'}, {'product-0-unit_price': '-1'}, {'discount': '9999'}, {'product-TOTAL_FORMS': '201'}, {'product-TOTAL_FORMS': ''}]:
            data = self.data()
            data.update(change)
            self.assertEqual(self.client.post(reverse('order_create'), data).status_code, 200)
            self.assertEqual(Order.objects.count(), 0)
        self.client.post(reverse('order_create'), self.data())
        order = Order.objects.get()
        self.client.post('/', {'company_id': self.other.pk})
        self.assertNotContains(self.client.get(reverse('order_list')), order.code)
        self.assertEqual(self.client.get(reverse('order_edit', args=[order.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse('order_edit', args=[order.pk]), self.data()).status_code, 404)
        self.client.logout()
        self.assertEqual(self.client.get(reverse('order_list')).status_code, 302)

    def test_foreign_item_rejected_without_changes(self):
        self.client.post(reverse('order_create'), self.data())
        first = Order.objects.get()
        self.client.post(reverse('order_create'), self.data())
        second = Order.objects.exclude(pk=first.pk).get()
        data = self.data()
        data.update({'product-INITIAL_FORMS': '1', 'product-0-id': str(second.items.get(kind='product').pk)})
        response = self.client.post(reverse('order_edit', args=[first.pk]), data)
        self.assertContains(response, 'Item inválido')
        self.assertEqual(first.items.count(), 2)
        self.assertEqual(second.items.count(), 2)
