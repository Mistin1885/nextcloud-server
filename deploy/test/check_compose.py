#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Nextcloud contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Daemon-free acceptance checks for the standalone test Compose definition."""
import json
import os
from pathlib import Path
import secrets
import subprocess

ROOT = Path(__file__).resolve().parents[2]
ENV_KEYS = ('NC_DATA_ROOT', 'NC_HTTP_PORT', 'POSTGRES_DB', 'POSTGRES_USER',
            'POSTGRES_PASSWORD', 'NC_ADMIN_USER', 'NC_ADMIN_PASSWORD')


def example_environment():
    env = {k: v for k, v in os.environ.items() if k not in ENV_KEYS}
    env.update(POSTGRES_PASSWORD=secrets.token_hex(24), NC_ADMIN_PASSWORD=secrets.token_hex(24))
    return env


def render(env):
    return subprocess.run(
        ['docker', 'compose', '--env-file', '.env.example', '-f', 'compose.test.yaml',
         'config', '--format', 'json'], cwd=ROOT, env=env, text=True, capture_output=True)


def validate(config, data_root):
    services = config['services']
    assert set(services) == {'app', 'db'}, 'Only the application and database belong in this setup'
    expected_mounts = {
        'app': {'/var/www/html/config': 'config', '/var/www/nextcloud-data': 'data',
                '/var/www/html/custom_apps': 'custom_apps'},
        'db': {'/var/lib/postgresql/data': 'postgres'},
    }
    for name, service in services.items():
        assert not service.get('privileged', False), f'{name}: privileged mode is prohibited'
        assert 'network_mode' not in service, f'{name}: network_mode is prohibited'
        for port in service.get('ports', []):
            assert name == 'app' and port['host_ip'] == '127.0.0.1', 'Only localhost web publishing is allowed'
        mounts = service.get('volumes', [])
        assert len(mounts) == len(expected_mounts[name]), f'{name}: unexpected mounts'
        for mount in mounts:
            assert 'docker.sock' not in json.dumps(mount).lower(), 'Docker socket mount is prohibited'
            assert mount['type'] == 'bind', 'Persistence must have explicit host paths'
            suffix = expected_mounts[name].get(mount['target'])
            assert suffix, f'{name}: unexpected mount target'
            assert Path(mount['source']) == data_root / suffix, f'{name}: source must stay under NC_DATA_ROOT'
    assert not services['db'].get('ports'), 'Database must not publish ports'
    assert set(services['db']['networks']) == {'database'}, 'Database must use only its internal network'
    assert config['networks']['database']['internal'] is True, 'Database network must be internal'
    assert all(n['driver'] == 'bridge' for n in config['networks'].values()), 'Use bridge networks only'
    app = services['app']
    assert app['build']['context'] == str(ROOT), 'Build the current checkout'
    assert app['build']['dockerfile'] == 'deploy/test/Dockerfile', 'Use the dedicated Dockerfile'
    assert app['command'] == ['apache2-foreground'], 'Use the documented web command'
    assert services['db']['command'] == ['postgres'], 'Use the documented database command'
    assert len(app['ports']) == 1 and app['ports'][0]['target'] == 80, 'Expose only HTTP'
    assert app['environment']['POSTGRES_HOST'] == 'db', 'Use service DNS for the database'
    for key in ('POSTGRES_DB', 'POSTGRES_USER', 'POSTGRES_PASSWORD'):
        assert app['environment'][key] == services['db']['environment'][key], 'Database credentials must agree'


def main():
    result = render(example_environment())
    if result.returncode:
        raise SystemExit(result.stderr)
    validate(json.loads(result.stdout), ROOT / '.nextcloud-test')
    print('PASS: documented example environment renders with docker compose config')
    print('PASS: localhost-only web port, internal-only database and explicit persistence')
    print('PASS: no Docker socket, privileged mode, host/service network namespace or checkout mount')


if __name__ == '__main__':
    main()
