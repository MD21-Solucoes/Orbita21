from tempfile import TemporaryDirectory
import json
from django.core.cache import cache
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, Client
from django.urls import reverse
from .models import Company
from .company_settings_views import CertificateForm
from .private_storage import PrivateCertificateStorage


class CompanySettingsTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='company-settings', password='test-only')
        self.company = Company.objects.create(name='Minha empresa')
        self.other = Company.objects.create(name='Outra empresa')
        self.client.force_login(self.user)
        session = self.client.session
        session['company_id'] = self.company.pk
        session.save()
        self.url = reverse('settings_company')

    def test_menu_card_and_tabs(self):
        response = self.client.get(reverse('settings_home'))
        self.assertContains(response, 'Minha empresa')
        self.assertContains(response, reverse('taxes_home'))
        self.assertNotContains(response, 'Central de cadastros')
        self.assertContains(self.client.get(self.url), 'CNAE principal')
        self.assertContains(self.client.get(self.url+'?tab=certificate'), 'type="file"')
        self.assertEqual(self.client.get(reverse('taxes_home')).status_code, 200)

    def test_details_are_scoped_to_selected_company(self):
        response = self.client.post(self.url, {'action':'details', 'name':'Empresa atualizada', 'legal_name':'Razão social', 'tax_regime':'presumido', 'state':'sp', 'main_cnae':'6201-5/01', 'state_registration':'123', 'municipal_registration':'456'})
        self.assertRedirects(response, self.url)
        self.company.refresh_from_db()
        self.other.refresh_from_db()
        self.assertEqual(self.company.name, 'Empresa atualizada')
        self.assertEqual(self.company.state, 'SP')
        self.assertEqual(self.company.tax_regime, 'presumido')
        self.assertEqual(self.other.name, 'Outra empresa')

    def test_cnpj_lookup_is_available_without_saving_company(self):
        page = self.client.get(self.url)
        self.assertContains(page, 'data-company-cnpj-search')
        self.assertContains(page, reverse('customer_lookup'))
        self.assertContains(page, 'js/company-settings.js')
        cache.clear()
        with patch('apps.core.customer_lookups.urlopen') as provider:
            provider.return_value.__enter__.return_value.read.return_value = json.dumps({
                'razao_social':'Empresa consultada', 'nome_fantasia':'Fantasia',
                'cnae_fiscal':6201501, 'logradouro':'Rua exemplo', 'uf':'SP',
            }).encode()
            response = self.client.post(reverse('customer_lookup'), {'kind':'cnpj', 'tax_id':'30827694000104'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['main_cnae'], '6201501')
        self.assertEqual(response.json()['name'], 'Empresa consultada')
        self.company.refresh_from_db()
        self.assertEqual(self.company.name, 'Minha empresa')
        self.assertEqual(self.company.main_cnae, '')
        cache.clear()

    def test_certificate_upload_is_private_and_replacement_removes_old_file(self):
        field = Company._meta.get_field('certificate')
        with TemporaryDirectory() as folder, patch.object(field, 'storage', PrivateCertificateStorage(location=folder)):
            response = self.client.post(self.url, {'action':'certificate', 'certificate':SimpleUploadedFile('empresa.pfx', b'upload fixture')})
            self.assertEqual(response.status_code, 302)
            self.company.refresh_from_db()
            previous = self.company.certificate.name
            self.assertTrue(self.company.certificate.storage.exists(previous))
            self.assertTrue(previous.startswith(f'company-{self.company.pk}/'))
            with self.assertRaises(ValueError):
                self.company.certificate.url
            self.assertNotContains(self.client.get(self.url+'?tab=certificate'), previous)
            with self.captureOnCommitCallbacks(execute=True):
                self.client.post(self.url, {'action':'certificate', 'certificate':SimpleUploadedFile('novo.p12', b'new fixture')})
            self.company.refresh_from_db()
            self.assertFalse(self.company.certificate.storage.exists(previous))
            self.assertTrue(self.company.certificate.storage.exists(self.company.certificate.name))
            self.assertIsNotNone(self.company.certificate_uploaded_at)

    def test_rejects_unsupported_and_oversized_files(self):
        for name, content in [('arquivo.html', b'wrong type'), ('grande.pfx', b'x'*(5*1024*1024+1))]:
            form = CertificateForm(files={'certificate':SimpleUploadedFile(name, content)})
            self.assertFalse(form.is_valid())
        self.company.refresh_from_db()
        self.assertFalse(self.company.certificate)

    def test_login_selected_company_and_csrf_required(self):
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code, 302)
        self.client.force_login(self.user)
        self.assertRedirects(self.client.get(self.url), reverse('companies'))
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        session = client.session
        session['company_id'] = self.company.pk
        session.save()
        self.assertEqual(client.post(self.url, {'action':'details', 'name':'Tentativa'}).status_code, 403)
