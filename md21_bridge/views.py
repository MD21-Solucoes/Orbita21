import sqlite3
from django.conf import settings
from django.contrib.auth import get_user_model, login
from django.http import HttpResponseForbidden, HttpResponse
from django.shortcuts import redirect
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET
from .tickets import consume

@never_cache
@require_GET
def enter(request):
    try:
        username=consume(request.GET.get('code'), settings.MD21_APP)
    except sqlite3.Error:
        username=None
    user=get_user_model().objects.filter(username=username, is_active=True).first() if username else None
    if user is None:
        response=HttpResponseForbidden('Acesso indisponÃ­vel. Volte ao MD21 e tente novamente ou solicite ao administrador o vÃ­nculo da sua conta neste aplicativo.')
    else:
        # Existing application account preserves its companies and permissions.
        request.session.flush()
        login(request,user,backend='django.contrib.auth.backends.ModelBackend')
        request.session.set_expiry(0)
        response=redirect(settings.MD21_COMPANIES_ROUTE)
    response['Referrer-Policy']='no-referrer'
    return response

def portal(request):
    if not settings.MD21_PORTAL_URL:
        return HttpResponse('O portal MD21 ainda não está disponível neste ambiente. Acesse o Órbita pelo login deste aplicativo.')
    return redirect(settings.MD21_PORTAL_URL)
