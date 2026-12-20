from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from md21_sso.models import IdentityLink
from md21_sso.backend import MD21Backend

class ReceiverAccountTests(TestCase):
    def setUp(self):
        self.user=get_user_model().objects.create_user(username='local-only',password='local-test-password',is_staff=True)
        self.link=IdentityLink.objects.create(user=self.user,issuer=settings.MD21_ISSUER,subject='central-subject')
        self.backend=MD21Backend()

    def test_linked_account_keeps_local_permissions_and_password(self):
        users=self.backend.filter_users_by_claims({'sub':'central-subject','email':'untrusted@example.com'})
        self.assertEqual(list(users),[self.user])
        password=self.user.password
        user=self.backend.update_user(self.user,{'is_superuser':True,'is_staff':False})
        user.refresh_from_db()
        self.assertEqual(user.password,password)
        self.assertTrue(user.is_staff)
        self.assertFalse(user.is_superuser)

    def test_email_and_username_are_not_used_to_link_accounts(self):
        self.assertFalse(self.backend.filter_users_by_claims({'sub':'unlinked','preferred_username':self.user.username}).exists())

    def test_disabled_user_or_link_is_not_authenticated(self):
        self.link.active=False
        self.link.save()
        self.assertFalse(self.backend.filter_users_by_claims({'sub':'central-subject'}).exists())
        self.link.active=True
        self.link.save()
        self.user.is_active=False
        self.user.save()
        self.assertFalse(self.backend.filter_users_by_claims({'sub':'central-subject'}).exists())
        self.assertIsNone(self.backend.get_user(self.user.pk))

    def test_operator_cannot_silently_replace_an_existing_link(self):
        with self.assertRaises(CommandError):
            call_command('link_md21_identity',username=self.user.username,subject='another-subject')
        self.link.refresh_from_db()
        self.assertEqual(self.link.subject,'central-subject')
