# SPDX-FileCopyrightText: 2026 Nextcloud contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
FROM node:24.23.0-bookworm-slim AS frontend
WORKDIR /src
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates \
    && rm -rf /var/lib/apt/lists/*
COPY . .
RUN test -s 3rdparty/autoload.php || (echo 'Initialize the pinned 3rdparty submodule before building.' >&2; exit 1)
# Upstream asset scripts use git check-ignore; no host Git metadata is copied.
RUN git init --quiet && npm ci && npm run build \
    && find . -type d -name node_modules -prune -exec rm -rf '{}' + \
    && rm -rf .git

FROM composer:2.11.3 AS composer

FROM php:8.4.28-apache-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends \
      libfreetype6-dev libjpeg62-turbo-dev libpng-dev libpq-dev libzip-dev libicu-dev unzip \
    && docker-php-ext-configure gd --with-freetype --with-jpeg \
    && docker-php-ext-install -j2 gd intl zip pdo_pgsql opcache bcmath exif \
    && pecl install apcu-5.1.27 && docker-php-ext-enable apcu \
    && a2enmod rewrite headers env dir mime setenvif \
    && rm -rf /var/lib/apt/lists/* /tmp/pear
COPY --from=composer /usr/bin/composer /usr/local/bin/composer
WORKDIR /var/www/html
COPY --from=frontend /src/ ./
RUN COMPOSER_ALLOW_SUPERUSER=1 composer install --no-dev --no-scripts --no-plugins \
      --prefer-dist --no-interaction --optimize-autoloader \
    && composer check-platform-reqs --no-dev \
    && rm /usr/local/bin/composer
COPY deploy/test/php.ini /usr/local/etc/php/conf.d/nextcloud-test.ini
COPY deploy/test/apache.conf /etc/apache2/conf-enabled/nextcloud-test.conf
COPY deploy/test/runtime.config.php /usr/local/share/nextcloud-test/runtime.config.php
COPY deploy/test/entrypoint.sh /usr/local/bin/nextcloud-test-entrypoint
COPY deploy/test/install.sh /usr/local/bin/nextcloud-test-install
RUN chmod 755 /usr/local/bin/nextcloud-test-entrypoint /usr/local/bin/nextcloud-test-install
ENTRYPOINT ["nextcloud-test-entrypoint"]
CMD ["apache2-foreground"]
