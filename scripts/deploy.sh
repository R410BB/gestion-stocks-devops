#!/usr/bin/env sh
# Exécution manuelle sur l'hôte choisi, après validation des images et de la migration.
set -eu
: "${BACKEND_IMAGE:?Image backend immuable requise}"
: "${FRONTEND_IMAGE:?Image frontend immuable requise}"
case "$BACKEND_IMAGE$FRONTEND_IMAGE" in *:latest*) echo "Utiliser des tags SHA ou des digests, pas latest." >&2; exit 1;; esac
docker compose config --quiet
mkdir -p backups
chmod 700 backups
stamp=$(date -u +%Y%m%dT%H%M%SZ)
# La base doit déjà exister : pour une première installation, suivre le README.
docker compose exec -T postgres sh -c 'PGPASSWORD="$POSTGRES_PASSWORD" pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom --no-owner' > "backups/$stamp.dump"
chmod 600 "backups/$stamp.dump"
test -s "backups/$stamp.dump"
docker compose exec -T postgres pg_restore --list < "backups/$stamp.dump" > /dev/null
docker compose pull backend frontend
docker compose up -d --no-build --wait --wait-timeout 300
echo "Déploiement vérifié. Sauvegarde : backups/$stamp.dump"
