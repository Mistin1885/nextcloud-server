#!/bin/sh
# SPDX-FileCopyrightText: 2026 Nextcloud contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
set -eu

# Only mount roots are adjusted; existing uploaded files are not recursively changed.
install -d -o www-data -g www-data -m 0750 \
    /var/www/html/config /var/www/nextcloud-data /var/www/html/custom_apps
install -o www-data -g www-data -m 0640 \
    /usr/local/share/nextcloud-test/runtime.config.php \
    /var/www/html/config/zz-checkout-test.config.php
exec docker-php-entrypoint "$@"
