import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', 'orbita21-local-development-only')
DEBUG = os.environ.get('DJANGO_DEBUG', 'True').lower() == 'true'
ALLOWED_HOSTS = os.environ.get('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1,testserver').split(',')
if not DEBUG and SECRET_KEY == 'orbita21-local-development-only':
    raise RuntimeError('Configure DJANGO_SECRET_KEY antes de publicar.')
INSTALLED_APPS = ['django.contrib.admin', 'django.contrib.auth', 'django.contrib.contenttypes', 'django.contrib.sessions', 'django.contrib.messages', 'django.contrib.staticfiles', 'apps.core']
MIDDLEWARE = ['django.middleware.security.SecurityMiddleware', 'django.contrib.sessions.middleware.SessionMiddleware', 'django.middleware.common.CommonMiddleware', 'django.middleware.csrf.CsrfViewMiddleware', 'django.contrib.auth.middleware.AuthenticationMiddleware', 'django.contrib.messages.middleware.MessageMiddleware', 'django.middleware.clickjacking.XFrameOptionsMiddleware']
ROOT_URLCONF = 'config.urls'
TEMPLATES = [{'BACKEND': 'django.template.backends.django.DjangoTemplates', 'DIRS': [BASE_DIR / 'templates'], 'APP_DIRS': True, 'OPTIONS': {'context_processors': ['django.template.context_processors.request', 'django.contrib.auth.context_processors.auth', 'django.contrib.messages.context_processors.messages']}}]
WSGI_APPLICATION = 'config.wsgi.application'
DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': BASE_DIR / 'db.sqlite3'}}
LANGUAGE_CODE = 'pt-br'
TIME_ZONE = 'America/Sao_Paulo'
USE_I18N = True
USE_TZ = True
STATIC_URL = 'static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
LOGIN_URL = 'login'
LOGIN_REDIRECT_URL = 'companies'
LOGOUT_REDIRECT_URL = 'login'
SESSION_COOKIE_NAME = 'orbita21_sessionid'
CSRF_COOKIE_NAME = 'orbita21_csrftoken'
GEOCODING_URL = 'https://photon.komoot.io/api/'
CACHES = {
    'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'},
    'geocoding': {'BACKEND': 'django.core.cache.backends.filebased.FileBasedCache', 'LOCATION': BASE_DIR / '.cache' / 'geocoding'},
}

# MD21 local ecosystem integration.
import sys
sys.path.insert(0, str(BASE_DIR.parent))
MD21_APP = 'orbita21'
MD21_COMPANIES_ROUTE = 'companies'
MD21_PORTAL_URL = os.environ.get('MD21_PORTAL_URL', 'http://127.0.0.1:8020/')
MD21_TICKET_DATABASE = BASE_DIR.parent / 'PORTAL21' / 'tickets.sqlite3'

# Feature-gated OpenID Connect integration. Local login remains available.
from md21_sso.configuration import configure as configure_md21_sso
configure_md21_sso(globals())

MEDIA_ROOT = BASE_DIR / "media"
MEDIA_URL = "/media/"
