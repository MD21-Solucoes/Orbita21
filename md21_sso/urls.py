from django.urls import path
from .views import StartView, CallbackView, failure
urlpatterns = [
    path('entrar/',StartView.as_view(),name='md21_sso_login'),
    path('callback/',CallbackView.as_view(),name='oidc_authentication_callback'),
    path('erro/',failure,name='md21_sso_error'),
]
