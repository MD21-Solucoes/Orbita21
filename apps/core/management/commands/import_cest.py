from django.core.management.base import BaseCommand, CommandError
from apps.core.models import Company
from apps.core.cest_import import import_cest_workbook,CESTImportError


class Command(BaseCommand):
    help='Importa CEST e preserva as referências NCM/SH da planilha.'
    def add_arguments(self,parser):
        parser.add_argument('file')
        parser.add_argument('--company-id',type=int,help='Compatibilidade: o catálogo é compartilhado por todas as empresas.')
        parser.add_argument('--dry-run',action='store_true')
    def handle(self,*args,**options):
        try:
            if options.get('company_id') is not None:Company.objects.get(pk=options['company_id'])
            result=import_cest_workbook(options['file'],dry_run=options['dry_run'])
        except (Company.DoesNotExist,CESTImportError,OSError) as exc:raise CommandError(str(exc)) from exc
        prefix='Simulação do catálogo compartilhado' if options['dry_run'] else 'Importação no catálogo compartilhado concluída'
        self.stdout.write(f"{prefix}: {result['total']} CESTs; {result['created']} novos; {result['existing']} já existentes; {result['references']} referências NCM/SH; {result['updated_references']} cadastros com referências acrescidas.")
