from django.conf import settings
from django.http import HttpResponseForbidden
from django.shortcuts import redirect
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

@never_cache
@require_GET
def enter(request):
    if getattr(settings,'MD21_SSO_ENABLED',False):
        return redirect('md21_sso_login')
    return HttpResponseForbidden('Entre pelo login deste aplicativo. O acesso unico MD21 ainda nao esta ativado.')

@require_GET
def portal(request):
    return redirect(getattr(settings,'MD21_PORTAL_URL','') or '/')
