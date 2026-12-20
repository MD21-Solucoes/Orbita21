import sqlite3
from contextlib import closing
from pathlib import Path

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import identify_hasher, is_password_usable
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction


class Command(BaseCommand):
    help = 'Cria um acesso local com a credencial protegida de uma conta do Task21 (SQLite, somente leitura).'

    def add_arguments(self, parser):
        parser.add_argument('--database', required=True)
        parser.add_argument('--username', required=True)

    def handle(self, *args, **options):
        source = Path(options['database']).resolve()
        if not source.is_file():
            raise CommandError('Banco do Task21 não encontrado.')
        try:
            with closing(sqlite3.connect(source.as_uri() + '?mode=ro', uri=True)) as connection:
                connection.row_factory = sqlite3.Row
                row = connection.execute(
                    'SELECT username, password, first_name, last_name, email, is_active, is_staff, is_superuser '
                    'FROM accounts_user WHERE username = ?', (options['username'],)
                ).fetchone()
        except sqlite3.Error:
            raise CommandError('Não foi possível ler a conta no banco do Task21.') from None
        if row is None or not row['is_active']:
            raise CommandError('Conta não encontrada ou inativa no Task21.')
        if not is_password_usable(row['password']):
            raise CommandError('A conta não possui senha utilizável.')
        try:
            identify_hasher(row['password'])
        except ValueError:
            raise CommandError('O formato de senha do Task21 não é compatível.') from None
        with transaction.atomic():
            users = get_user_model().objects
            if users.filter(username=row['username']).exists():
                raise CommandError('Esta conta já existe no Órbita 21; nenhuma alteração foi feita.')
            # O valor já é um hash Django: não usar set_password, que aplicaria outro hash.
            users.create(**{key: row[key] for key in row.keys()})
        self.stdout.write(self.style.SUCCESS('Acesso criado com a credencial do Task21. O banco de origem não foi alterado.'))
