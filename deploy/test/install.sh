#!/bin/sh
# SPDX-FileCopyrightText: 2026 Nextcloud contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
set -eu

: "${POSTGRES_HOST:?}" "${POSTGRES_DB:?}" "${POSTGRES_USER:?}" "${POSTGRES_PASSWORD:?}"
: "${NC_ADMIN_USER:?}" "${NC_ADMIN_PASSWORD:?}"
if [ "$(id -u)" = 0 ]; then
    echo 'Run with docker compose exec --user www-data app nextcloud-test-install.' >&2
    exit 1
fi
exec php occ maintenance:install --database=pgsql \
    --database-host="$POSTGRES_HOST" --database-name="$POSTGRES_DB" \
    --database-user="$POSTGRES_USER" --database-pass="$POSTGRES_PASSWORD" \
    --admin-user="$NC_ADMIN_USER" --admin-pass="$NC_ADMIN_PASSWORD" \
    --data-dir=/var/www/nextcloud-data
