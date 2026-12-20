def configure(namespace):
    import os
    enabled=os.environ.get('MD21_SSO_ENABLED','False').lower()=='true'
    namespace['MD21_SSO_ENABLED']=enabled
    if not enabled:
        return
    issuer=os.environ.get('MD21_ISSUER','https://app.md21.com.br/o').rstrip('/')
    if not namespace.get('DEBUG',False) and not issuer.startswith('https://'):
        raise RuntimeError('MD21_ISSUER precisa usar HTTPS.')
    namespace['INSTALLED_APPS']=[*namespace['INSTALLED_APPS'],'mozilla_django_oidc','md21_sso']
    namespace.update({
        'AUTHENTICATION_BACKENDS':['django.contrib.auth.backends.ModelBackend','md21_sso.backend.MD21Backend'],
        'MD21_ISSUER':issuer,
        'MD21_PORTAL_URL':os.environ.get('MD21_PORTAL_URL','https://app.md21.com.br/portal/'),
        'OIDC_RP_CLIENT_ID':os.environ['MD21_CLIENT_ID'],
        'OIDC_RP_CLIENT_SECRET':os.environ['MD21_CLIENT_SECRET'],
        'OIDC_OP_AUTHORIZATION_ENDPOINT':issuer+'/authorize/',
        'OIDC_OP_TOKEN_ENDPOINT':issuer+'/token/',
        'OIDC_OP_USER_ENDPOINT':issuer+'/userinfo/',
        'OIDC_OP_JWKS_ENDPOINT':issuer+'/.well-known/jwks.json',
        'OIDC_RP_SIGN_ALGO':'RS256','OIDC_RP_SCOPES':'openid',
        'OIDC_CREATE_USER':False,'OIDC_USE_NONCE':True,
        'OIDC_USE_PKCE':True,'OIDC_PKCE_CODE_CHALLENGE_METHOD':'S256',
        'OIDC_STORE_ACCESS_TOKEN':False,'OIDC_STORE_ID_TOKEN':False,
        'OIDC_VERIFY_SSL':True,'OIDC_TIMEOUT':10,
        'OIDC_CALLBACK_CLASS':'md21_sso.views.CallbackView',
        'LOGIN_REDIRECT_URL_FAILURE':'/sso/erro/',
    })
