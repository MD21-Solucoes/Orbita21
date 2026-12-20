from secrets import compare_digest
from functools import lru_cache
import jwt
from django.conf import settings
from django.core.exceptions import SuspiciousOperation
from mozilla_django_oidc.auth import OIDCAuthenticationBackend
from .models import IdentityLink

@lru_cache(maxsize=8)
def jwks_client(url):
    return jwt.PyJWKClient(url, timeout=10, cache_keys=True)

class MD21Backend(OIDCAuthenticationBackend):
    def verify_token(self, token, **kwargs):
        try:
            key = jwks_client(settings.OIDC_OP_JWKS_ENDPOINT).get_signing_key_from_jwt(token).key
            claims = jwt.decode(token, key, algorithms=['RS256'], audience=settings.OIDC_RP_CLIENT_ID,
                                issuer=settings.MD21_ISSUER, leeway=30,
                                options={'require':['iss','sub','aud','exp','iat','nonce']})
            nonce = kwargs.get('nonce')
            if not isinstance(nonce,str) or not nonce or not isinstance(claims['nonce'],str) or not compare_digest(nonce,claims['nonce']):
                raise ValueError('Invalid nonce')
            if isinstance(claims['aud'],list) and len(claims['aud'])>1 and claims.get('azp') != settings.OIDC_RP_CLIENT_ID:
                raise ValueError('Invalid authorized party')
            if claims.get('azp',settings.OIDC_RP_CLIENT_ID) != settings.OIDC_RP_CLIENT_ID:
                raise ValueError('Invalid authorized party')
            if not isinstance(claims['sub'],str) or not claims['sub']:
                raise ValueError('Missing subject')
            return claims
        except (jwt.PyJWTError,ValueError,TypeError,KeyError) as exc:
            raise SuspiciousOperation('Identidade MD21 nao validada.') from exc

    def get_userinfo(self, access_token, id_token, payload):
        claims = super().get_userinfo(access_token,id_token,payload)
        if claims.get('sub') != payload.get('sub'):
            raise SuspiciousOperation('Identidade MD21 divergente.')
        return claims

    def verify_claims(self, claims):
        return isinstance(claims.get('sub'),str) and bool(claims['sub'])

    def filter_users_by_claims(self, claims):
        return self.UserModel.objects.filter(is_active=True,md21_identities__issuer=settings.MD21_ISSUER,
            md21_identities__subject=claims.get('sub'),md21_identities__active=True)

    def update_user(self,user,claims):
        # Never replace local permissions, company memberships, passwords or profile.
        return user

    def create_user(self,claims):
        raise SuspiciousOperation('O acesso precisa ser vinculado pelo administrador.')

    def get_user(self,user_id):
        return self.UserModel.objects.filter(pk=user_id,is_active=True).first()
