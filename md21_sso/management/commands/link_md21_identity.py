from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from md21_sso.models import IdentityLink

class Command(BaseCommand):
    help='Vincula explicitamente uma identidade central a uma conta local existente. Nao cria usuarios.'
    def add_arguments(self,parser):
        parser.add_argument('--username',required=True)
        parser.add_argument('--subject',required=True)
    def handle(self,*args,**options):
        user=get_user_model().objects.filter(username=options['username'],is_active=True).first()
        if not user:
            raise CommandError('Conta local ativa nao encontrada.')
        with transaction.atomic():
            if IdentityLink.objects.filter(issuer=settings.MD21_ISSUER,subject=options['subject']).exclude(user=user).exists():
                raise CommandError('Identidade ja vinculada a outra conta.')
            link,created=IdentityLink.objects.get_or_create(user=user,issuer=settings.MD21_ISSUER,defaults={'subject':options['subject']})
            if link.subject!=options['subject']:
                raise CommandError('Conta ja vinculada a outra identidade; nenhuma alteracao foi feita.')
        self.stdout.write(self.style.SUCCESS('Vinculo verificado. Permissoes locais preservadas.'))
