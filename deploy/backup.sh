#!/bin/sh
set -eu
cd /opt/orbita21
umask 077
mkdir -p backups
stamp=$(date -u +%Y%m%dT%H%M%SZ)
docker compose -f deploy/compose.yml --env-file deploy/.env exec -T db pg_dump -U orbita21 -d orbita21 -Fc > "backups/postgres-$stamp.dump"
test -s "backups/postgres-$stamp.dump"

if [ -d shared/media ]; then
    tar -czf "backups/media-$stamp.tgz" -C shared media
fi

if [ -d shared/private ]; then
    tar -czf "backups/private-$stamp.tgz" -C shared private
fi
