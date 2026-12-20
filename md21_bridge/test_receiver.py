from django.test import TestCase, override_settings

class LegacyEndpointTests(TestCase):
    @override_settings(MD21_SSO_ENABLED=False)
    def test_legacy_code_does_not_authenticate(self):
        response=self.client.get('/md21/entrar/',{'code':'unused-legacy-code'})
        self.assertEqual(response.status_code,403)
        self.assertNotIn('_auth_user_id',self.client.session)

    @override_settings(MD21_SSO_ENABLED=False)
    def test_legacy_post_is_not_accepted(self):
        self.assertEqual(self.client.post('/md21/entrar/',{'code':'unused'}).status_code,405)
