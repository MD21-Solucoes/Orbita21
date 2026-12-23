from django.core.management.base import BaseCommand, CommandError
from apps.core.models import Company
from apps.core.ncm_import import import_ncm_workbook, NCMImportError


class Command(BaseCommand):
    help='Importa NCM de uma planilha sem substituir códigos já cadastrados.'
    def add_arguments(self,parser):
        parser.add_argument('file')
        parser.add_argument('--company-id',type=int,required=True)
        parser.add_argument('--dry-run',action='store_true')
    def handle(self,*args,**options):
        try:
            company=Company.objects.get(pk=options['company_id'])
            result=import_ncm_workbook(options['file'],company,dry_run=options['dry_run'])
        except (Company.DoesNotExist,NCMImportError,OSError) as exc:raise CommandError(str(exc)) from exc
        prefix='Simulação' if options['dry_run'] else 'Importação concluída'
        self.stdout.write(f"{prefix}: {result['total']} códigos válidos; {result['created']} novos; {result['existing']} já existentes.")
