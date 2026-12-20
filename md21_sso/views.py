import requests
from django.utils.decorators import method_decorator
from django.conf import settings
from django.http import HttpResponseForbidden
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET
from mozilla_django_oidc.views import OIDCAuthenticationRequestView, OIDCAuthenticationCallbackView

@method_decorator(never_cache,name='dispatch')
class StartView(OIDCAuthenticationRequestView):
    def get(self,request):
        if not settings.MD21_SSO_ENABLED:
            return HttpResponseForbidden('O acesso pelo MD21 ainda nao esta disponivel.')
        response = super().get(request)
        # The destination is fixed: always choose a company after entering via MD21.
        request.session['oidc_login_next'] = reverse(settings.MD21_COMPANIES_ROUTE)
        return response

@method_decorator(never_cache,name='dispatch')
class CallbackView(OIDCAuthenticationCallbackView):
    def get(self,request):
        try:
            return super().get(request)
        except requests.RequestException:
            return self.login_failure()

    def login_success(self):
        # Keep the OIDC state until the library has validated the callback, then clear
        # application/company state even if the browser already has a local session.
        self.request.session.flush()
        from django.contrib.auth.models import AnonymousUser
        self.request.user = AnonymousUser()
        response = super().login_success()
        self.request.session.set_expiry(0)
        return redirect(settings.MD21_COMPANIES_ROUTE)

    def login_failure(self):
        return render(self.request,'md21_sso/error.html',{'portal_url':settings.MD21_PORTAL_URL},status=403)

@never_cache
@require_GET
def failure(request):
    return render(request,'md21_sso/error.html',{'portal_url':settings.MD21_PORTAL_URL},status=403)
