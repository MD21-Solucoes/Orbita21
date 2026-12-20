import tempfile
from pathlib import Path
from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase,override_settings
from md21_bridge.tickets import issue

class ReceiverTests(TestCase):
    def setUp(self):
        test_dir=Path(settings.BASE_DIR)/'.cache'
        test_dir.mkdir(exist_ok=True)
        self.temp=tempfile.TemporaryDirectory(dir=test_dir)
        self.override=override_settings(MD21_TICKET_DATABASE=Path(self.temp.name)/'tickets.sqlite3')
        self.override.enable()
        self.user=get_user_model().objects.create_user(username='md21-test',password='test-password-123')
    def tearDown(self):
        self.override.disable()
        self.temp.cleanup()
    def test_existing_user_and_company_reset(self):
        self.client.force_login(self.user)
        session=self.client.session
        session['company_id']=999
        session.save()
        code=issue(self.user.username,settings.MD21_APP)
        response=self.client.get('/md21/entrar/',{'code':code})
        self.assertEqual(response.status_code,302)
        self.assertNotIn('company_id',self.client.session)
        self.assertEqual(self.client.session['_auth_user_id'],str(self.user.pk))
        self.assertEqual(self.client.get('/md21/entrar/',{'code':code}).status_code,403)
    def test_missing_or_inactive_account_denied(self):
        for username in ('unknown',self.user.username):
            self.user.is_active=False
            self.user.save()
            code=issue(username,settings.MD21_APP)
            self.assertEqual(self.client.get('/md21/entrar/',{'code':code}).status_code,403)
    def test_wrong_app_denied(self):
        code=issue(self.user.username,'other-app')
        self.assertEqual(self.client.get('/md21/entrar/',{'code':code}).status_code,403)
