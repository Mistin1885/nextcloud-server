# SPDX-FileCopyrightText: 2026 Nextcloud contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
import copy
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from check_compose import ROOT, example_environment, render, validate


class ComposeAcceptance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        result = render(example_environment())
        if result.returncode:
            raise RuntimeError(result.stderr)
        cls.config = json.loads(result.stdout)

    def test_documented_example(self):
        validate(self.config, ROOT / '.nextcloud-test')

    def test_single_absolute_root_and_custom_port(self):
        env = example_environment() | {'NC_DATA_ROOT': '/data/nextcloud', 'NC_HTTP_PORT': '18881'}
        result = render(env)
        self.assertEqual(result.returncode, 0, result.stderr)
        config = json.loads(result.stdout)
        validate(config, Path('/data/nextcloud'))
        self.assertEqual(str(config['services']['app']['ports'][0]['published']), '18881')
        self.assertEqual(config['services']['app']['environment']['NEXTCLOUD_URL'], 'http://localhost:18881')

    def test_missing_secrets_fail_closed(self):
        for key in ('POSTGRES_PASSWORD', 'NC_ADMIN_PASSWORD'):
            with self.subTest(key=key):
                env = example_environment(); env.pop(key)
                result = render(env)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(key, result.stderr)

    def test_rejects_forbidden_modes_and_mounts(self):
        for mutation in ('privileged', 'host', 'service:db', 'socket', 'checkout', 'public_web', 'public_db', 'db_egress'):
            with self.subTest(mutation=mutation):
                config = copy.deepcopy(self.config)
                app, db = config['services']['app'], config['services']['db']
                if mutation == 'privileged': app['privileged'] = True
                elif mutation in ('host', 'service:db'): app['network_mode'] = mutation
                elif mutation == 'socket': app['volumes'][0]['source'] = '/var/run/docker.sock'
                elif mutation == 'checkout': app['volumes'][0]['source'] = str(ROOT)
                elif mutation == 'public_web': app['ports'][0]['host_ip'] = '0.0.0.0'
                elif mutation == 'public_db': db['ports'] = [{'host_ip':'127.0.0.1', 'target':5432}]
                elif mutation == 'db_egress': config['networks']['database']['internal'] = False
                with self.assertRaises(AssertionError): validate(config, ROOT / '.nextcloud-test')


class InstallCommand(unittest.TestCase):
    def run_install(self, *, root=False, missing=None):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            capture = directory / 'args.json'
            (directory / 'id').write_text('#!/bin/sh\nprintf "%s\\n" ' + ('0' if root else '33') + '\n')
            (directory / 'php').write_text('#!/usr/bin/env python3\nimport json, os, sys\n'
                'open(os.environ["CAPTURE"], "w").write(json.dumps(sys.argv[1:]))\n')
            for name in ('id', 'php'): (directory / name).chmod(0o755)
            env = example_environment() | {
                'PATH': str(directory) + ':' + os.environ['PATH'], 'CAPTURE': str(capture),
                'POSTGRES_HOST':'db', 'POSTGRES_DB':'nextcloud', 'POSTGRES_USER':'nextcloud',
                'POSTGRES_PASSWORD':"db $dollar 'quote space", 'NC_ADMIN_USER':'test-admin',
                'NC_ADMIN_PASSWORD':"admin $dollar 'quote space",
            }
            if missing: env.pop(missing)
            result = subprocess.run(['sh', str(ROOT / 'deploy/test/install.sh')], env=env, capture_output=True, text=True)
            return result, json.loads(capture.read_text()) if capture.exists() else None

    def test_install_preserves_passwords_and_targets_internal_database(self):
        result, args = self.run_install()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(args[:2], ['occ', 'maintenance:install'])
        self.assertIn("--database-pass=db $dollar 'quote space", args)
        self.assertIn("--admin-pass=admin $dollar 'quote space", args)
        self.assertIn('--database-host=db', args)
        self.assertIn('--data-dir=/var/www/nextcloud-data', args)

    def test_root_or_missing_secret_never_calls_installer(self):
        for kwargs in ({'root':True}, {'missing':'POSTGRES_PASSWORD'}, {'missing':'NC_ADMIN_PASSWORD'}):
            with self.subTest(kwargs=kwargs):
                result, args = self.run_install(**kwargs)
                self.assertNotEqual(result.returncode, 0)
                self.assertIsNone(args)

    def test_shell_syntax(self):
        for name in ('install.sh', 'entrypoint.sh'):
            subprocess.run(['sh', '-n', str(ROOT / 'deploy/test' / name)], check=True)


if __name__ == '__main__':
    unittest.main()
