# Produção — app.orbita21.com.br

Django/Gunicorn e PostgreSQL 16 em containers do projeto `orbita21`, independentes do Task21. Nginx encaminha HTTPS para `127.0.0.1:8022`. O banco não publica portas externas.

Instale em `/opt/orbita21`. Gere `deploy/.env` a partir de `.env.example` com segredos próprios, fora do Git. Crie `shared/staticfiles` com UID 10001. Comandos abaixo usam `docker compose -f deploy/compose.yml --env-file deploy/.env` (abreviado como compose).

1. `compose build` e `compose up -d db`.
2. `compose run --rm web python manage.py migrate --noinput`.
3. Importe a fixture somente no banco novo: `compose run --rm -v /CAMINHO/PRIVADO:/import:ro web python manage.py loaddata /import/data.json`.
4. Confira contagens por modelo e credenciais; execute `sqlsequencereset core auth | dbshell` no container para ajustar sequências após importação com PKs explícitas.
5. `compose run --rm web python manage.py collectstatic --noinput`.
6. `compose run --rm web python manage.py check --deploy`, depois `compose up -d web`.
7. Instale `nginx-http.conf` apenas para o novo domínio. Emita TLS via `certbot certonly --webroot -w /var/www/letsencrypt -d app.orbita21.com.br`, depois instale `nginx.conf`. Valide `nginx -t` antes de `systemctl reload nginx`.

Migração local: faça uma cópia consistente com a API backup do SQLite; exporte usando essa cópia, com `dumpdata --natural-foreign --natural-primary --exclude contenttypes --exclude auth.permission --exclude sessions.session --exclude admin.logentry`. Não coloque exportações, senhas nem bancos no Git. Compare contagens de usuários, empresas, clientes, contatos e pedidos após a carga. Senhas existentes são preservadas como hashes Django.

Execute `sh deploy/backup.sh` diariamente e antes de atualizações. Mantenha uma cópia fora da VPS. Nunca execute `docker compose down -v` nem limpezas globais. Para atualizar use build, migrate, collectstatic e up apenas neste projeto.

O login de produção é próprio do Órbita. O portal MD21 local não é publicado por essa instalação. A seleção de empresas ainda não implementa autorização individual: nesta etapa, disponibilize apenas às contas já confiáveis, sem abrir cadastro público.

Backup schedule: install `deploy/orbita21.cron` as `/etc/cron.d/orbita21` for daily backups at 03:15 server time. Checks W005 and W021 are expected: HSTS is enabled for this host, without includeSubDomains or preload.


## Acesso unico MD21

O receptor OpenID Connect esta em `md21_sso/`. A producao usa `MD21_SSO_ENABLED=True`, `MD21_ISSUER=https://app.md21.com.br/o`, `MD21_PORTAL_URL=https://app.md21.com.br/portal/`, `MD21_CLIENT_ID` e `MD21_CLIENT_SECRET` no ambiente privado do servidor. A conta central e vinculada explicitamente pelo comando `link_md21_identity`; usuarios nao sao criados nem associados por e-mail. O login local e as permissoes existentes permanecem disponiveis.

Instale `deploy/nginx-sso-logging.conf` em `/etc/nginx/conf.d/md21-sso-logging.conf` antes de usar o virtual host atualizado: os callbacks mantem logs sem gravar codigos de autorizacao.
