<?php
/**
 * SPDX-FileCopyrightText: 2026 Nextcloud contributors
 * SPDX-License-Identifier: AGPL-3.0-or-later
 */
$CONFIG = [
	'trusted_domains' => ['localhost', '127.0.0.1'],
	'overwrite.cli.url' => getenv('NEXTCLOUD_URL'),
	'datadirectory' => '/var/www/nextcloud-data',
	'memcache.local' => '\\OC\\Memcache\\APCu',
	'appstoreenabled' => false,
	'upgrade.disable-web' => true,
	'apps_paths' => [
		['path' => '/var/www/html/apps', 'url' => '/apps', 'writable' => false],
		['path' => '/var/www/html/custom_apps', 'url' => '/custom_apps', 'writable' => true],
	],
];
