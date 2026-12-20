from django.test import TestCase
from django.urls import reverse
from .models import Company
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.contrib.auth import authenticate
from django.contrib.auth.hashers import make_password
from tempfile import TemporaryDirectory
from pathlib import Path
import sqlite3
import io
from contextlib import closing


class WorkspaceTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='operador', password='test-password-only')
        self.client.force_login(self.user)

    def test_company_creation_selection_and_modules(self):
        response = self.client.post(reverse('company_create'), {'name': 'Empresa de teste', 'legal_name': '', 'tax_id': ''})
        self.assertRedirects(response, reverse('dashboard'))
        company = Company.objects.get()
        self.assertEqual(self.client.session['company_id'], company.pk)
        self.assertContains(self.client.get(reverse('dashboard')), company.name)
        home = self.client.get(reverse('dashboard'))
        self.assertContains(home, 'Visão 360°')
        self.assertContains(home, 'Módulo futuro', count=3)
        self.assertContains(home, 'class="home-focus"')
        self.assertRedirects(self.client.get(reverse('module', args=['comercial'])), reverse('order_list'))
        for slug in ['financeiro', 'compras', 'estoque', 'visao-360', 'notas-fiscais', 'contas-pagar', 'contas-receber', 'fluxo-caixa', 'cadastros', 'relatorios', 'configuracoes']:
            self.assertContains(self.client.get(reverse('module', args=[slug])), 'Módulo em estruturação')
        other = Company.objects.create(name='Outra empresa')
        self.client.post(reverse('companies'), {'company_id': other.pk})
        self.assertEqual(self.client.session['company_id'], other.pk)

    def test_company_required_and_invalid_routes(self):
        self.assertRedirects(self.client.get(reverse('dashboard')), reverse('companies'))
        self.assertRedirects(self.client.get(reverse('module', args=['notas-fiscais'])), reverse('companies'))
        self.assertEqual(self.client.post(reverse('companies'), {'company_id': '999'}).status_code, 404)
        self.assertEqual(self.client.post(reverse('companies'), {'company_id': 'invalid'}).status_code, 404)
        response = self.client.post(reverse('company_create'), {'name': ''})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Company.objects.count(), 0)
        company = Company.objects.create(name='Teste')
        self.client.post(reverse('companies'), {'company_id': company.pk})
        self.assertEqual(self.client.get(reverse('module', args=['inexistente'])).status_code, 404)


class LoginTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='operador', password='test-password-only')

    def test_login_required_and_valid_login(self):
        for url in ['/', '/inicio/', '/empresas/nova/', '/modulos/notas-fiscais/']:
            self.assertRedirects(self.client.get(url), '/login/?next=' + url)
        response = self.client.post('/login/', {'username': 'operador', 'password': 'test-password-only'})
        self.assertRedirects(response, '/')
        self.assertTrue(self.client.session.get_expire_at_browser_close())
        self.assertRedirects(self.client.get('/login/'), '/')
        self.assertRedirects(self.client.post('/sair/'), '/login/')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_invalid_password_remember_and_safe_redirect(self):
        response = self.client.post('/login/', {'username': 'operador', 'password': 'wrong'})
        self.assertContains(response, 'Usuário ou senha inválidos')
        self.assertNotIn('_auth_user_id', self.client.session)
        response = self.client.post('/login/', {'username': 'operador', 'password': 'test-password-only', 'remember_me': 'on', 'next': 'https://example.com'})
        self.assertRedirects(response, '/')
        self.assertFalse(self.client.session.get_expire_at_browser_close())


class Task21ImportTests(TestCase):
    def test_import_preserves_password_and_does_not_overwrite(self):
        with TemporaryDirectory() as directory:
            source = Path(directory) / 'task.sqlite3'
            with closing(sqlite3.connect(source)) as connection, connection:
                connection.execute('CREATE TABLE accounts_user (username TEXT, password TEXT, first_name TEXT, last_name TEXT, email TEXT, is_active INTEGER, is_staff INTEGER, is_superuser INTEGER)')
                connection.execute('INSERT INTO accounts_user VALUES (?, ?, ?, ?, ?, ?, ?, ?)', ('task-user', make_password('test-task-password'), 'Nome', '', '', 1, 1, 1))
                connection.execute('INSERT INTO accounts_user VALUES (?, ?, ?, ?, ?, ?, ?, ?)', ('inactive', make_password('test-task-password'), '', '', '', 0, 0, 0))
            original = source.read_bytes()
            call_command('import_task21_user', database=str(source), username='task-user', stdout=io.StringIO())
            user = authenticate(username='task-user', password='test-task-password')
            self.assertIsNotNone(user)
            self.assertTrue(user.is_superuser)
            self.assertIsNone(authenticate(username='task-user', password='wrong'))
            with self.assertRaises(CommandError):
                call_command('import_task21_user', database=str(source), username='task-user')
            with self.assertRaises(CommandError):
                call_command('import_task21_user', database=str(source), username='inactive')
            self.assertEqual(source.read_bytes(), original)
