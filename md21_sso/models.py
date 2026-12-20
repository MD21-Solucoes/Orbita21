from django.conf import settings
from django.db import models

class IdentityLink(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='md21_identities')
    issuer = models.URLField(max_length=255)
    subject = models.CharField(max_length=255)
    active = models.BooleanField(default=True)
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['issuer','subject'], name='md21_unique_issuer_subject'),
            models.UniqueConstraint(fields=['issuer','user'], name='md21_unique_issuer_user'),
        ]
