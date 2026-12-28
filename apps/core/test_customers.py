from io import BytesIO
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from openpyxl import Workbook
from .models import Company, Customer, Contact, CustomerGroup, Salesperson
from .customer_import import import_customers, ImportErrorDetail


class CustomerTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_user(username='customers', password='test-password-only'))
        self.company = Company.objects.create(name='Empresa A')
        self.other = Company.objects.create(name='Empresa B')
        self.client.post('/', {'company_id': self.company.pk})

    def data(self, **changes):
        data = {'name': 'Razão social teste', 'suggested_name': 'Cliente sugerido', 'customer_type': 'company', 'tax_id': '30.827.694/0001-04', 'email': 'cliente@example.com', 'whatsapp': '(15) 99999-1234', 'status': 'Ativo', 'segment': 'Indústria', 'salesperson': 'Vendedor local', 'group': 'Grupo local', 'tags': 'VIP, Parceiro', 'contacts-TOTAL_FORMS': '1', 'contacts-INITIAL_FORMS': '0', 'contacts-0-name': 'Contato principal', 'contacts-0-email': 'contato@example.com', 'contacts-0-is_primary': 'on'}
        data.update(changes)
        return data

    def test_create_update_contacts_and_sections(self):
        self.assertContains(self.client.get(reverse('customer_create')), 'data-customer-section=', count=5)
        response = self.client.post(reverse('customer_create'), self.data())
        customer = Customer.objects.get()
        self.assertRedirects(response, reverse('customer_edit', args=[customer.pk]))
        self.assertEqual(customer.tax_id, '30827694000104')
        self.assertEqual(customer.tags.count(), 2)
        self.assertEqual(customer.salesperson.company, self.company)
        self.assertEqual(customer.group.company, self.company)
        self.assertTrue(customer.contacts.get().is_primary)
        data = self.data(name='Nome atualizado', **{'contacts-INITIAL_FORMS': '1', 'contacts-0-id': str(customer.contacts.get().pk), 'contacts-0-DELETE': 'on', 'tags': 'VIP'})
        self.assertRedirects(self.client.post(reverse('customer_edit', args=[customer.pk]), data), reverse('customer_edit', args=[customer.pk]))
        customer.refresh_from_db()
        self.assertEqual(customer.name, 'Nome atualizado')
        self.assertEqual(customer.contacts.count(), 0)
        self.assertEqual(customer.tags.count(), 1)
        self.assertContains(self.client.get(reverse('customer_detail', args=[customer.pk])), 'Cliente sugerido')

    def test_validation_atomicity_and_company_scope(self):
        for changes in [{'email': 'inválido'}, {'contacts-0-email': 'inválido'}, {'tax_id': '123'}]:
            self.assertEqual(self.client.post(reverse('customer_create'), self.data(**changes)).status_code, 200)
            self.assertEqual(Customer.objects.count(), 0)
            self.assertEqual(Salesperson.objects.count(), 0)
        self.client.post(reverse('customer_create'), self.data())
        customer = Customer.objects.get()
        response = self.client.post(reverse('customer_create'), self.data())
        self.assertContains(response, 'Já existe um cliente')
        self.assertEqual(Customer.objects.count(), 1)
        self.client.post('/', {'company_id': self.other.pk})
        self.assertNotContains(self.client.get(reverse('customer_list')), 'Cliente sugerido')
        for route in ['customer_edit', 'customer_delete', 'customer_detail']:
            self.assertEqual(self.client.get(reverse(route, args=[customer.pk])).status_code, 404)
        self.client.post(reverse('customer_create'), self.data())
        self.assertEqual(Customer.objects.count(), 2)
        self.assertEqual(CustomerGroup.objects.count(), 2)

    def test_filters_confirmation_and_bulk_deletion(self):
        self.client.post(reverse('customer_create'), self.data())
        customer = Customer.objects.get()
        for params in [{'q': 'sugerido'}, {'q': '30.827.694/0001-04'}, {'name': 'teste', 'status': 'Ativo', 'salesperson': 'Vendedor local', 'segment': 'Indústria'}, {'whatsapp': '99999-1234'}]:
            self.assertContains(self.client.get(reverse('customer_list'), params), 'Cliente sugerido')
        self.assertNotContains(self.client.get(reverse('customer_list'), {'status': 'Inativo'}), 'Cliente sugerido')
        self.assertEqual(self.client.get(reverse('customer_delete', args=[customer.pk])).status_code, 200)
        self.assertTrue(Customer.objects.filter(pk=customer.pk).exists())
        foreign = Customer.objects.create(company=self.other, name='Fora da empresa')
        self.assertEqual(self.client.post(reverse('customer_bulk_delete'), {'selected': [foreign.pk], 'confirm': 'yes'}).status_code, 404)
        self.client.post(reverse('customer_bulk_delete'), {'selected': [customer.pk], 'confirm': 'yes'})
        self.assertFalse(Customer.objects.filter(pk=customer.pk).exists())
        self.assertTrue(Customer.objects.filter(pk=foreign.pk).exists())
        self.assertEqual(Contact.objects.count(), 0)

    def test_foreign_contact_and_primary_validation(self):
        self.client.post(reverse('customer_create'), self.data())
        customer = Customer.objects.get()
        other = Customer.objects.create(company=self.other, name='Outro cliente')
        contact = Contact.objects.create(customer=other, name='Contato externo')
        data = self.data(**{'contacts-INITIAL_FORMS': '1', 'contacts-0-id': str(contact.pk)})
        self.assertContains(self.client.post(reverse('customer_edit', args=[customer.pk]), data), 'Contato inválido')
        contact.refresh_from_db()
        self.assertEqual(contact.name, 'Contato externo')
        data = self.data(tax_id='', **{'contacts-TOTAL_FORMS': '2', 'contacts-1-name': 'Outro principal', 'contacts-1-is_primary': 'on'})
        self.assertContains(self.client.post(reverse('customer_create'), data), 'apenas um contato principal')
        self.assertEqual(Customer.objects.count(), 2)

    def spreadsheet(self, rows):
        workbook = Workbook()
        workbook.active.title = 'Clientes'
        for row in rows:
            workbook.active.append(row)
        output = BytesIO()
        workbook.save(output)
        workbook.close()
        return SimpleUploadedFile('clientes.xlsx', output.getvalue())

    def test_import_rollback_and_template(self):
        rows = [['Razão social / Nome', 'CNPJ/CPF', 'Contato - Nome', 'Contato - E-mail'], ['Importado', '30827694000104', 'Ana', 'ana@example.com'], ['Inválido', '30827694000104', '', '']]
        with self.assertRaises(ImportErrorDetail):
            import_customers(self.spreadsheet(rows), self.company)
        self.assertEqual(Customer.objects.count(), 0)
        count = import_customers(self.spreadsheet(rows[:2]), self.company)
        self.assertEqual(count, 1)
        self.assertEqual(Contact.objects.get().name, 'Ana')
        self.assertEqual(self.client.get(reverse('customer_template')).status_code, 200)
        self.assertEqual(self.client.get(reverse('customer_import')).status_code, 200)

    def test_lookups_auth_and_provider_errors(self):
        cache.clear()
        with patch('apps.core.customer_lookups.urlopen') as provider:
            response = self.client.post(reverse('customer_lookup'), {'kind': 'address', 'address_line': 'Rua', 'city': 'Sorocaba', 'state': 'SP'})
            self.assertEqual(response.status_code, 400)
            provider.assert_not_called()
        cache.clear()
        with patch('apps.core.customer_lookups.urlopen', side_effect=OSError):
            self.assertEqual(self.client.post(reverse('customer_lookup'), {'kind': 'cnpj', 'tax_id': '30827694000104'}).status_code, 502)
        self.client.logout()
        self.assertEqual(self.client.get(reverse('customer_list')).status_code, 302)

    def test_map_fields_removed_and_old_coordinates_preserved(self):
        from decimal import Decimal
        customer = Customer.objects.create(company=self.company,name='Existente',latitude=Decimal('-23.500000'),longitude=Decimal('-47.400000'))
        url=reverse('customer_edit',args=[customer.pk])
        page=self.client.get(url)
        for text in ['name="latitude"','name="longitude"','data-locate','data-open-map','Endereço e mapa']:
            self.assertNotContains(page,text)
        self.assertContains(page,'name="address_line"')
        data=self.data(latitude='1',longitude='2')
        self.assertRedirects(self.client.post(url,data),url)
        customer.refresh_from_db()
        self.assertEqual(customer.latitude,Decimal('-23.500000'))
        self.assertEqual(customer.longitude,Decimal('-47.400000'))
        self.assertNotContains(self.client.get(reverse('customer_detail',args=[customer.pk])),'data-overview-map')
        self.client.post(reverse('customer_create'),self.data(tax_id='',latitude='3',longitude='4'))
        new_customer=Customer.objects.exclude(pk=customer.pk).get()
        self.assertIsNone(new_customer.latitude)
        self.assertIsNone(new_customer.longitude)
        from .customer_import import COLUMNS
        self.assertNotIn('latitude',[name for name,label in COLUMNS])
        self.assertNotIn('longitude',[name for name,label in COLUMNS])
    def test_customer_fiscal_tab_fields_and_persistence(self):
        page=self.client.get(reverse('customer_create'))
        self.assertContains(page,'data-customer-tab="fiscal"')
        data=self.data(fiscal_data_present='1',state_registration='123456',municipal_registration='987',suframa_registration='1234',tax_contributor='contributor',fiscal_notes='Texto para a nota',fiscal_notes_on_invoice='on',notes='Apenas interno')
        response=self.client.post(reverse('customer_create'),data)
        self.assertEqual(response.status_code,302)
        customer=Customer.objects.get(company=self.company)
        self.assertEqual((customer.state_registration,customer.municipal_registration,customer.suframa_registration),('123456','987','1234'))
        self.assertEqual((customer.tax_contributor,customer.fiscal_notes,customer.fiscal_notes_on_invoice),('contributor','Texto para a nota',True))
        self.assertEqual(customer.notes,'Apenas interno')
        self.assertContains(self.client.get(reverse('customer_detail',args=[customer.pk])),'Texto para a nota')

    def test_empty_state_registration_forces_non_contributor(self):
        data=self.data(fiscal_data_present='1',state_registration='  ',tax_contributor='contributor',fiscal_notes='Não publicar',fiscal_notes_on_invoice='')
        self.assertEqual(self.client.post(reverse('customer_create'),data).status_code,302)
        customer=Customer.objects.get(company=self.company)
        self.assertEqual(customer.tax_contributor,'non_contributor')
        self.assertFalse(customer.fiscal_notes_on_invoice)
        customer.tax_contributor='contributor';customer.save()
        customer.refresh_from_db();self.assertEqual(customer.tax_contributor,'non_contributor')

    def test_old_form_submissions_preserve_customer_fiscal_data(self):
        from .customer_forms import CustomerForm
        customer=Customer.objects.create(company=self.company,name='Anterior',state_registration='123',tax_contributor='contributor',fiscal_notes='Preservar',fiscal_notes_on_invoice=True)
        form=CustomerForm(self.data(),company=self.company,instance=customer)
        self.assertTrue(form.is_valid(),form.errors)
        form.save();customer.refresh_from_db()
        self.assertEqual((customer.state_registration,customer.tax_contributor,customer.fiscal_notes,customer.fiscal_notes_on_invoice),('123','contributor','Preservar',True))
