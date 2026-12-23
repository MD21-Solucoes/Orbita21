from django.core.management.base import BaseCommand, CommandError
from apps.core.models import Company
from apps.core.cest_import import import_cest_workbook,CESTImportError


class Command(BaseCommand):
    help='Importa CEST e preserva as referências NCM/SH da planilha.'
    def add_arguments(self,parser):
        parser.add_argument('file')
        parser.add_argument('--company-id',type=int,required=True)
        parser.add_argument('--dry-run',action='store_true')
    def handle(self,*args,**options):
        try:
            company=Company.objects.get(pk=options['company_id'])
            result=import_cest_workbook(options['file'],company,dry_run=options['dry_run'])
        except (Company.DoesNotExist,CESTImportError,OSError) as exc:raise CommandError(str(exc)) from exc
        prefix='Simulação' if options['dry_run'] else 'Importação concluída'
        self.stdout.write(f"{prefix}: {result['total']} CESTs; {result['created']} novos; {result['existing']} já existentes; {result['references']} referências NCM/SH; {result['updated_references']} cadastros com referências acrescidas.")
