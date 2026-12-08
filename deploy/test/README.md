<!--
SPDX-FileCopyrightText: 2026 Nextcloud contributors
SPDX-License-Identifier: AGPL-3.0-or-later
-->
# Standalone checkout test — non-production only

This setup runs the source on `deploy-35.0.3`, initially based on Nextcloud 35.0.3
commit `7764ef4927e5f85071e495ce7602ccd247bb6b30`. It is a **test/development setup**,
not a production installation, upgrade system, or backup solution. Use disposable
test accounts and data. It has local HTTP only, no TLS, no Redis, no scheduled cron
service and no mail catcher or database admin UI. Do not publish it via a tunnel
or use real department files here.

`compose.test.yaml` is independent of `.devcontainer/docker-compose.yml`. Source is
copied into the image, not mounted from the host. Only persistent state is mounted.
No Docker socket, privileged container, host networking or shared service network
namespace is used. The app serves HTTP through `apache2-foreground`; the database
runs `postgres` on an internal bridge network with no host port.

## Prerequisites and source

Use a Linux Docker Engine with Compose v2.20+ (or v5), Git and Python 3. Allow several
GiB of memory and disk space for both frontend builds. The build downloads the
documented base images, Debian packages, Composer packages, locked npm dependencies
and APCu from PECL. Runtime does not download or replace the Nextcloud source.

From the checkout root:

```sh
git switch deploy-35.0.3
git submodule update --init --recursive
git submodule status --recursive
```

The `3rdparty` submodule must match the gitlink recorded in your checkout. On the
baseline commit above it is `8d85b94d76506730b13deac503e12ed79234ee22`. Do not use
`git submodule update --remote`. An archive download alone does not include this
dependency. The build fails early if `3rdparty/autoload.php` is missing.

The Dockerfile uses PHP `8.4.28-apache-bookworm`, Node `24.23.0-bookworm-slim`,
Composer `2.11.3`, APCu `5.1.27` and PostgreSQL `16.16-bookworm`. It runs the existing
`npm ci` / `npm run build` scripts (including both frontend directories), then
`composer install --no-dev --no-scripts --no-plugins --prefer-dist --no-interaction
--optimize-autoloader` and `composer check-platform-reqs --no-dev`. It retains valid
repository symlinks. Image tags and lockfiles make versions explicit; mutable
registries and Debian package repositories mean builds are not byte-for-byte
reproducible. Record image digests if an immutable test environment is needed.

## Environment and persistence

Create a private `.env` once, using the checked-in example and generated credentials.
This command refuses to overwrite an existing file and does not print passwords:

```sh
python3 - <<'PY'
import os
from pathlib import Path
import secrets
text = Path('.env.example').read_text()
for key in ('POSTGRES_PASSWORD', 'NC_ADMIN_PASSWORD'):
    text = text.replace(key + '=\n', key + '=' + secrets.token_hex(24) + '\n')
fd = os.open('.env', os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
with os.fdopen(fd, 'w') as stream:
    stream.write(text)
PY
```

Edit `.env` to select the storage root and port. All configurable variables are:

| Variable | Example/default | Meaning |
| --- | --- | --- |
| `NC_DATA_ROOT` | `./.nextcloud-test` | One host storage root; use `/data/nextcloud` for that layout. Relative paths resolve from the repository root. |
| `NC_HTTP_PORT` | `18880` | Free host HTTP port; the bind address remains `127.0.0.1`. |
| `POSTGRES_DB` | `nextcloud` | Database created on an empty database directory. |
| `POSTGRES_USER` | `nextcloud` | Database bootstrap/application account for this isolated test instance. |
| `POSTGRES_PASSWORD` | Required; no default | Database password shared by app and db; generate before `config` or `up`. |
| `NC_ADMIN_USER` | `admin` | Initial Nextcloud administrator created by the first-run command. |
| `NC_ADMIN_PASSWORD` | Required; no default | Initial administrator password; generate before `config` or `up`. |

Shell variables override `.env`; unset stale exports before changing this file.
The template deliberately has empty password fields. For disposable config-only
checks, exporting generated `POSTGRES_PASSWORD` and `NC_ADMIN_PASSWORD` also allows
`docker compose --env-file .env.example -f compose.test.yaml config --quiet` to pass.
`check_compose.py` does this without saving credentials or creating data directories.

Container-only values are fixed by Compose: `POSTGRES_HOST=db`,
`PGDATA=/var/lib/postgresql/data/pgdata`, and
`NEXTCLOUD_URL=http://localhost:<NC_HTTP_PORT>`. There are no other required app
environment variables. Only `localhost` and `127.0.0.1` are trusted web hostnames.
Passwords are environment-based for this test setup; users with Docker access can
inspect them. Plain `docker compose config` prints resolved passwords, so use
`config --quiet` for routine validation and do not paste expanded output into logs.

| Host path under `NC_DATA_ROOT` | Container path | Contents |
| --- | --- | --- |
| `config/` | `/var/www/html/config` | Installed config, instance identity, DB credentials, test configuration fragment |
| `data/` | `/var/www/nextcloud-data` | User files, appdata, Nextcloud logs; outside the web root |
| `custom_apps/` | `/var/www/html/custom_apps` | Optional manually installed compatible apps |
| `postgres/` | `/var/lib/postgresql/data` | PostgreSQL data in its `pgdata/` subdirectory |

For `/data/nextcloud`, create that parent on the Docker host if needed:
`sudo install -d -m 0750 /data/nextcloud`. Use a **new, dedicated directory**;
never point this setup at an existing production instance. Docker creates missing
bind directories. The app entrypoint sets the three app mount roots to UID/GID
33 (`www-data`), mode 0750, without recursively changing existing files. The official
PostgreSQL entrypoint manages its own directory permissions. Rootless Docker or
user namespaces may require host-side ownership mapping. Do not solve permission
errors with `chmod 777`.

`.env`, `.nextcloud-test/`, local config and custom apps are excluded from Git and
the build context. If using another storage root, place it outside the checkout.
Application code stays in the image: rebuild after source changes. The app store
and web updater are disabled; bundled apps come from the checkout. The entrypoint
refreshes only `config/zz-checkout-test.config.php`; it preserves `config.php` and
existing data. Do not edit that generated fragment directly.

## Build, start and first run

Run each command from the repository root using the same `.env`:

```sh
docker compose -f compose.test.yaml config --quiet
python3 deploy/test/check_compose.py
python3 -m unittest discover -s deploy/test -p 'test_*.py' -v
docker compose -f compose.test.yaml build app
docker compose -f compose.test.yaml up -d --wait --wait-timeout 180
docker compose -f compose.test.yaml exec --user www-data app nextcloud-test-install
docker compose -f compose.test.yaml exec --user www-data app php occ background:ajax
```

The app starts after PostgreSQL is healthy. HTTP health means `status.php` responds;
it does **not** mean Nextcloud is installed. `nextcloud-test-install` invokes the
checkout's documented `php occ maintenance:install` command with PostgreSQL service
DNS, the configured credentials and `/var/www/nextcloud-data`. Run it only for the
first installation. A later `up`/restart reuses the instance; do not reinstall.

Changing password environment variables after installation does not rotate database
or administrator passwords. PostgreSQL bootstrap values only initialize an empty
database directory. Use the application's supported password-change procedures
and keep persisted config consistent. Preserve all four state directories together.

## Verification and shutdown

With the default port (substitute your configured port if changed):

```sh
docker compose -f compose.test.yaml ps
docker compose -f compose.test.yaml exec --user www-data app php occ status --output=json
curl --fail http://127.0.0.1:18880/status.php
docker compose -f compose.test.yaml exec --user www-data app php -f cron.php
```

Expect `installed: true`, `maintenance: false`, `needsDbUpgrade: false`, and version
35.0.3 for the baseline. Open <http://localhost:18880>, sign in using the configured
admin credentials, upload a disposable file, download it and verify its contents.
Create a second test account and verify authenticated sharing and a public test
share on localhost. Confirm that an unauthenticated request to
`/config/config.php` is denied (403/404). Public-share means unauthenticated access
on this local test server; it does not open the localhost port to the internet.

Run `docker compose -f compose.test.yaml down`, then `up -d --wait` with the same
file and environment. Sign in again and verify the uploaded file and accounts
persist without rerunning the installer. `down` removes containers and networks,
not these bind-mounted directories. Never delete state as an automatic repair.
Inspect failures with `docker compose -f compose.test.yaml logs --tail=100 app db`;
avoid sharing logs or configuration containing credentials or test file names.

Before submitting upstream, manually perform these live checks yourself. The
daemon-free acceptance tests cannot prove image build, installation or browser
behavior. Configuration changes here do not implement a Nextcloud upgrade path.

References: [source development setup](https://docs.nextcloud.com/server/stable/developer_manual/getting_started/devenv.html),
[occ commands](https://docs.nextcloud.com/server/stable/admin_manual/occ_command.html),
[official PHP image](https://hub.docker.com/_/php),
[official PostgreSQL image](https://hub.docker.com/_/postgres).
