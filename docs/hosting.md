# Public classroom demo

Run the existing Flask and SQL Server containers on a DigitalOcean Droplet using
`compose.production.yaml`. Cloudflare Tunnel connects `https://gruk.bid` to the app
without publishing app or database ports. The home computer can be switched off.
The normal `docker compose up` setup remains local with a separate database volume.
Workers, D1 and a separately managed database are not used.

The demo Droplet was upgraded to 4 vCPUs and 8 GB RAM on December 4, 2026.
The user verified four CPUs, 7.8 GiB usable RAM and healthy app/SQL containers
in the server console. A read-only request through normal DNS/HTTPS returned the
shop page with HTTP 200 on December 4 after the resize. These checks do not verify
live login or the new auction's capacity. Production Compose budgets SQL at 4,608 MiB
(with a 4,096-MiB SQL memory limit), web at 768 MiB, scheduler at 256 MiB,
renderer at 768 MiB and tunnel at 128 MiB: 6,528 MiB total. The new Compose
limits require the approved release; resizing the host does not apply them.
The live SQL container currently has no Docker memory cap. App activation does
not recreate SQL or the tunnel, so their resource settings need a deliberate
one-time update as part of the approved maintenance window. Preserve their
existing volumes and image identities, take the verified backup first, and
inspect the resulting limits before the live load check. Do not assume that
copying the new Compose file applies those limits.
Measure the complete stack under the [classroom scenarios](auction-plan.md#classroom-traffic-and-acceptance).

Read-only SSH preflight on December 4 verified the console-provided ED25519
fingerprint `SHA256:yxI4/xsr6WvivLZwjmQev/5FIrJd9iBCh0B/OXJcmU8` for
`root@165.227.52.171`. The running app image is
`sha256:7aab9151397e519cc33bb4e35655834d3bc3fa4797c9cb1c0271ac71c7eb3282`,
the project directory is `/opt/gruk`, and the live database is schema **4** with
showcase mode. The latest check reported about 6.5 GiB available RAM and 70.9 GiB free disk;
app and SQL containers were healthy. No migration or service change was performed.
The schema-18 auction therefore needs an explicitly approved 4-to-18 upgrade and
new restricted scheduler/renderer credentials. Disposable 4-to-current migration
preservation is covered by `test_checkout_migration_preserves_orders_and_enforces_unique_requests`;
this does not substitute for the live backup and final release rehearsal.
Production Compose pins SQL to the existing live engine digest
`sha256:05644dad1266ca3d445d1e8f6d2ebb9a6a03df9a39376e0f7b48917356dca9d9`.
The local release checks use that same engine; no SQL engine upgrade is intended.

The deployed version contains the shop and original auction entrance; the newer
auction room remains local. The `gruk-demo` tunnel routes `gruk.bid` to
`http://app:5000`, and Always Use HTTPS redirects unencrypted requests.
Before the demonstration, verify normal browser access, marker logins and the
deployed features.

Do not combine the production file with `docker-compose.yml` or expose the local
teaching stack to the Internet.

## Release an update

The prepared auction bundle is
`tmp/releases/025e5872a154d6b7e13dd3b914ee2d8bfc80e560`, image
`sha256:847ddaaf01cdca8846d3a78370cb070a7cccf2edadbae12f3f6ad711f71dd1a2`.
It already passed image tests, SQL startup and full recovery rehearsal. Test-tool
and documentation edits do not require rebuilding it. Before its first live use:

1. Preserve the existing server configuration and capture the currently installed
   showcase release before switching backend settings. Prepare private restricted
   scheduler/renderer credentials and retain the existing private Gruk password.
2. In the approved maintenance window, stop public access and writers, take and
   verify the SQL backup, and preserve a checksum-verified off-server copy. Apply
   the one-time SQL/tunnel resource limits while preserving volumes and image pins.
3. Deploy this exact bundle with the schema-4-to-18 migration. Verify actual
   `gruk.bid` HTTPS with two customer accounts: entry, competing bids, one winner
   charge, private Loot/deeds and reconnect; also check the shop and worker health.

The normal one-minute capacity check is the release workload. The extreme cold
gallery burst is optional diagnostics; its marginal timing does not require
another optimization cycle before the normal class demo. Keep the existing
correctness, ownership and recovery checks. A failed schema-changing activation
keeps access closed for a forward fix or deliberate recovery; never automatically
restore over accepted activity.

Use the release tool for updates to an already configured server. It needs Python
3.12+, Git, Docker and OpenSSH locally, and Python 3.11+ with Docker Compose on the
server. Keep the existing SSH host-key verification and firewall restrictions.
Verification and rehearsal run locally. `deploy` and `rollback` change the live app;
`status` only inspects it.

```powershell
python scripts/release.py verify --revision HEAD --auction --recovery
```

Replace `COMMIT` with the full commit printed by verification. Commit intended
changes first: verification uses a Git archive and ignores uncommitted work. It
builds for Linux/amd64, tests the actual image with disposable SQL, checks packaged
files, then performs one SQL-mode production rehearsal with restricted credentials,
scheduler and renderer. That same rehearsal verifies startup/HTTP, failed-release
recovery, explicit rollback, saved bids/awards, abandoned render jobs and a real
backup restoration with matching table digests. No public domain, tunnel token
or production secrets are needed. The resulting `release.json` records the exact
commit/image, checksums, `checked_backend: sql`, `smoke_checked` and `rehearsed`.

The command above includes recovery; do not immediately repeat the same drill.
To rerun only recovery against an existing verified bundle:

```powershell
python scripts/rehearse-release.py tmp/releases/COMMIT --auction
```

That explicitly exercises a broken release, recovery, rollback and a backup restore
in disposable containers. Routine application or artwork releases do not need to
repeat this drill. The tool requires successful image/startup checks for every
bundle; the person preparing the release selects the recovery drill when relevant.

For a routine application-only check, omit `--recovery` but retain `--auction`;
this performs SQL-mode startup/HTTP only. `--check-only` is the image/test-only CI
path and cannot be combined with `--recovery`. Showcase-only verification cannot
authorize a SQL auction deployment. SQL mode requires
`AUCTION_BACKEND=sql`, private `DB_SCHEDULER_PASSWORD` and `DB_RENDERER_PASSWORD`;
keep the live default as showcase until acceptance and release approval. Release
records pin all three services to one image and stop them before backup/migration
or failed-release recovery. Changing the worker set/grants requires explicit
`--migrate` setup authorization even if the schema version already matches.
The private deed-cache volume is derived, rebuildable data; SQL backups preserve
awards and jobs. The existing working-image recovery helper supplies the SQL
fixture and digest checks to the committed-bundle rehearsal, keeping both checks
consistent. A first managed release captures the workers actually installed in
the old release, and rollback restores that release's recorded backend even if
the environment now requests SQL mode.

When that exact release is approved to go live:

```powershell
python scripts/release.py deploy tmp/releases/COMMIT --host root@SERVER_IP --migrate
python scripts/release.py status --host root@SERVER_IP
```

The first schema-4-to-18 SQL release needs `--migrate`; omit it on later releases
that change neither schema nor worker grants. The server directory defaults to `/opt/gruk`; use `--root` if the existing
installation is elsewhere. Its `.env.production` stays private on the server with
mode 600. The release process loads the tested image, records the existing release
on first use, stops the tunnel/app, takes a SQL checksum backup and runs
`RESTORE VERIFYONLY`, then starts the candidate and waits for health. It checks
real SQL-backed HTTP pages, guarded guest entry and room assets before reopening
the tunnel and checking the normal public HTTPS hostname from the server. Still
review the audiovisual flow in a browser from the classroom network. SQL Server and the
tunnel image are not upgraded by app releases. Expect a short maintenance outage.

Application-only releases do not rerun account provisioning. If the new image
requires a newer database schema, deployment stops unless `--migrate` is supplied.
Review the migration and backup before using that flag. Setup never resets store
data. The normal health check reads the catalogue so a database outage is visible.

Backups and checksums stay in `/opt/gruk/backups`; after deployment or failure the
local tool copies them into `tmp/release-backups/backups` and checks their hashes.
Preserve them under `Z:\backup\grukdemo` before clearing temporary files. A failed
copy is reported separately from whether the server switched releases; use
`status` to inspect the recorded and running image. Never delete the database volume.

For an explicit rollback, use a recorded release ID shown by `status`:

```powershell
python scripts/release.py rollback --host root@SERVER_IP --to RELEASE_ID
```

The tool permits code rollback only with a matching schema. A failed activation
automatically returns to the previous image when the schema is still compatible.
The first captured live release is checked using its existing guest entrance;
it is not required to contain the new atmospheric-room assets.
It never restores SQL automatically. A failure after a schema upgrade leaves
access stopped and a pending record in `/opt/gruk/release-state.json`; inspect it
and choose a forward fix or deliberate backup recovery. An interrupted process
may also leave `release.lock`: confirm no release is running before removing the
lock, and inspect any pending state before retrying. Keep recorded release
directories and images until their rollback window ends.

## Automated checks

`.github/workflows/verify-release.yaml` builds the image and runs its regression
and packaging checks for pull requests and pushes to `main`. Documentation and
design-source-only changes skip that job. These routine runs do not export image
archives or rehearse deployment.

Use a manual workflow run to prepare a release bundle, including the production
startup/HTTP check. Select **rehearse** for the full recovery drill when relevant.
Successful manual runs retain the bundle for 14 days. Download and extract it,
then pass its directory to `deploy`. CI uses no production secrets and never
deploys. The workflow becomes active after an authorized push to GitHub.
Manual builds use `--auction`; selecting **rehearse** adds `--recovery` to that
same command instead of starting a second rehearsal. The artifact also retains
the committed SQL recovery fixture for a deliberate later rerun.

During development, use [focused tests](architecture.md#development-and-deployment). A successful CI
release bundle can be deployed directly; do not rebuild/retest the same source
locally merely to produce another equivalent bundle. Check presentation changes
in a browser, including keyboard access and reduced motion.

`requirements.txt` declares direct dependencies; `requirements.lock` fixes the
tested transitive versions. The Docker base, production SQL and tunnel images are
pinned by digest. Update these deliberately and rerun verification/rehearsal.
APT packages may still change during a rebuild, which is why deployment transfers
the exact tested image instead of rebuilding it on the server.

## Prepare the server for the first installation

Create a Basic Droplet with Ubuntu 24.04 LTS, Intel/AMD x86-64, 8 GB RAM and 4 vCPUs.
Confirm the current price before purchasing; this is the selected demo size to verify under
classroom load. Use SSH-key authentication and keep the private key on your computer.
See [DigitalOcean's creation guide](https://docs.digitalocean.com/products/droplets/how-to/create/).

Attach a [DigitalOcean Cloud Firewall](https://docs.digitalocean.com/products/networking/firewalls/how-to/configure-rules/)
allowing inbound SSH (TCP 22) from your administration IP address only, with outbound
traffic allowed. Update the SSH allowance if your IP changes. Do not add public
80, 443, 5000 or 1433 rules: website traffic enters through the outbound tunnel.
Install Docker Engine and the Compose plugin using the
[official Ubuntu instructions](https://docs.docker.com/engine/install/ubuntu/).
The server commands below assume an SSH Bash session as root; use `sudo` for Docker
and protected paths if using a non-root administrator.

## Upload the reviewed source

Export a committed revision locally in PowerShell. This includes tracked project
files, not your environment file, private marker credentials or external archives.
`.dockerignore` excludes documentation, tests and design/reference artwork from
the runtime image even when they are present in the source archive. Local tests
remain available through the development Compose bind mount.
Replace `SERVER_IP` with the Droplet's address. Verify the SSH host fingerprint
against the server console before accepting it.

```powershell
New-Item -ItemType Directory -Force tmp | Out-Null
git archive --format=tar --output=tmp/gruk-deploy.tar HEAD
scp tmp/gruk-deploy.tar root@SERVER_IP:/root/gruk-deploy.tar
ssh root@SERVER_IP
```

On the server, for the first deployment:

```bash
install -d -m 700 /opt/gruk
tar -xf /root/gruk-deploy.tar -C /opt/gruk
cd /opt/gruk
docker compose version
```

For later releases, use the release tool above. The fixed Compose project name
`gruk-demo` retains the existing production database volume.

## Prepare privately

On the server, create the private configuration:

```bash
cd /opt/gruk
umask 077
cp .env.production.example .env.production
chmod 600 .env.production
nano .env.production
```

Alternatively, transfer a completed private environment file over SSH and set its
permissions to 600. Do not overwrite an existing configured file with the example.
Set `PUBLIC_HOST` to your
domain without `https://`. Replace every password/key placeholder with a private
value, using distinct values for the SQL logins and Flask key. It is excluded from Git and the
Docker image. For example, generate each value with a local Python installation:

```bash
python3 -c "import secrets; print('Gruk!' + secrets.token_urlsafe(32))"
```

`GRUK_PASSWORD` is the private website administrator password (10 to 128 characters).
Use the same value in local `.env` and the server's `.env.production`.
Keep its actual value only in ignored private configuration and provide it privately
to markers. Do not put it in the README, sample configuration or source code.
`DB_ADMIN_PASSWORD`
is used only by SQL Server and the explicit setup job; the running app receives
the restricted `DB_APP_PASSWORD` instead. Keep SQL passwords unchanged after
initial setup unless deliberately rotating the corresponding SQL login.

Run these commands from the project directory in the server Bash session:

```bash
demo() {
    local release_dir
    release_dir=$(python3 - <<'PY'
import json
from pathlib import Path
state = Path('release-state.json')
if state.exists():
    release = json.loads(state.read_text())
    if release.get('pending'):
        raise SystemExit('Inspect the pending release before maintenance.')
    print('releases/' + release['current']['id'])
PY
    ) || return
    if [ -n "$release_dir" ]; then
        docker compose -p gruk-demo --env-file .env.production \
            -f "$release_dir/compose.production.yaml" -f "$release_dir/image.json" "$@"
    else
        docker compose -p gruk-demo --env-file .env.production -f compose.production.yaml "$@"
    fi
}
# First installation only:
demo build
demo --profile setup run --rm setup
demo up -d app
demo ps
demo logs --tail 30 app
```

The `demo` function selects the recorded active image after managed releases;
before the first managed release it uses the original Compose file. Define it in
each SSH session, from `/opt/gruk`. Do not bypass it with the original Compose
file after a managed deployment, and do not rebuild an active managed release.

Wait for the app to be healthy. This starts no public connection. Setup creates
the fantasy store, enables `gruk` with your private password, and disables sample
logins including Grog. Customers register individual accounts.
Supply the shared local/live Gruk credentials privately to markers. The old public
administrator password is not used in either environment.
Visitors can browse without signing in. Auction entry requires registration or
login; SQL participation and balances belong to each customer and event. The
local source includes the account-backed SQL auction, scheduler and deed renderer.
The recorded public release predates this work; the actual live revision/schema
and auction behavior still require verification before claiming it is deployed.

Setup preserves store records when repeated. It applies migrations and updates
the private Gruk password if changed, and keeps the shared Grog login disabled. Normal app restarts neither run setup nor
reset passwords/data. Database reset is unavailable through the public website.

## Configure or recover the domain connection

The published connection is already configured. These steps document setup or
recovery; use them for a new installation or an explicitly approved change:

1. In Cloudflare, create a remotely managed Cloudflare Tunnel for the domain.
   Put its connector token in `TUNNEL_TOKEN` in `.env.production`.
2. Add a published application route for `gruk.bid`, leaving subdomain and path
   blank. In a single **Service URL** field, enter **http://app:5000**, including
   the protocol. If the form separates type and address, select **HTTP** and enter
   **app:5000**. Leave the origin Host header unchanged. The Docker connector
   resolves this private service name.
3. Enable **Always Use HTTPS** for the domain. Keep Cloudflare's standard DDoS
   protection enabled. Do not add a rule that caches application HTML.
4. Start the connector:

   ```bash
   demo --profile public up -d tunnel
   demo logs --tail 30 tunnel
   ```

5. From another network, check HTTPS, customer registration/entry, private Gruk login, admin
   access and logout. Confirm the old shared logins fail, customers can shop and
   download their own Loot, and customers cannot open Admin or reset the database. Check that app
   and SQL ports have no public forwarding. Provide the private admin login only to authorized markers through the separate submission file.

The app accepts Cloudflare's client-IP and HTTPS headers only with explicit tunnel
trust enabled. This is safe only while its ingress network stays private and the
connector is the only external entry point. Other forwarded-IP/host headers are
ignored. Cloudflare reduces direct flooding risk; these measures cannot guarantee
an uninterrupted demo against every denial-of-service attempt.

Before the demonstration, check normal HTTPS access and the audiovisual flow from
another network. Run the 35-browser shared-IP scenarios after authentication or
request-limit changes, and the recovery rehearsal after schema/deployment changes.
These checks do not replace mixed-load or actual-host capacity testing.

Before enabling the SQL auction publicly, verify the
[production deed queue/cache handoff](architecture.md#production-deed-queue-and-cache).
The two Gunicorn processes have independent Python semaphores, caches and guards;
shared action quotas remain in SQL. The candidate packages a separate
supervised renderer and private shared artifact volume,
preserving the web container's read-only filesystem and cached-image authorization.
It defines disk/queue quotas, restricted job permissions and restart recovery.
Exercise cold and cached deed galleries and PNG requests alongside bidding under
the [classroom acceptance workload](auction-plan.md#classroom-traffic-and-acceptance),
including normal classroom DNS/tunnel access. None of this rendering deployment
work is installed or verified by the existing showcase release.

Recorded private-server and public-endpoint checks passed on 2026-12-01 against
the earlier guest-entry/shared-Grog release, including administrator isolation,
CSRF and backup recovery. They do not verify the newer individual-account flow
or item showcase in this branch. Those public checks used a resolved Cloudflare
address while local DNS caches expired; normal classroom DNS/browser access still
needs verification. Detailed past measurements are not a substitute for checking
the current release.

See [architecture](architecture.md#accounts-and-request-protection) for the
current browser/network limits and their scope.

## Stop, restart and recover

The SQL auction scheduler supervises one worker inside its existing container.
A worker crash exits the service; 30 seconds without a completed loop attempt
triggers termination (at most five additional seconds before forced kill) and
the existing Docker restart policy. Transient SQL failures retry with bounded
delays. The separate three-second SQL heartbeat disables auction mutations while
unhealthy; neither process liveness nor Docker's health label authorizes a bid.
Recovery resumes saved auction state and respects manual pause. A normal empty
room is healthy and follows the existing grace/sleep/wake rules; NPCs do not keep
it awake. Invalid persisted state fails safely and needs diagnosis instead of
an automatic financial reset. These protections apply after the new SQL auction
release is deployed, not to the currently live showcase.

```bash
demo stop tunnel             # Immediately disconnect public access
demo restart app             # Restart without changing data
demo start app              # Resume the existing selected app
# Wait for healthy status in `demo ps`, then:
demo --profile public start tunnel
demo stop                    # Stop the private services too
```

Keep the production database volume. Do not use `down -v` unless intentionally
discarding it. Before a classroom session or database changes, take a SQL Server
backup and copy it off the container. For example, while public access is stopped:

```bash
demo --profile setup run --rm -T setup python - <<'PY'
from gruk.database.connection import get_connection
with get_connection('master', autocommit=True) as connection:
    cursor = connection.execute("BACKUP DATABASE [orders] TO DISK='/var/opt/mssql/gruk-demo.bak' WITH INIT,CHECKSUM")
    while cursor.nextset():
        pass
print('Backup saved.')
PY
demo cp sqlserver:/var/opt/mssql/gruk-demo.bak ./gruk-demo.bak
```

Use the active-release-aware `demo` function above for setup and backup jobs too.
Copy the backup to your own computer over SSH as well; a file left on the Droplet
alone does not protect against losing that server. Keep it outside the submission ZIP.
Treat the backup as private. To recover, stop `tunnel` and `app`, copy the backup
back into the SQL container, and use SQL Server `RESTORE DATABASE` from the
privileged setup job, then rerun `setup` and start `app`. Recheck health and login
before restarting the tunnel. Restore replaces newer records; inspect the backup
and target database first. The browser cannot perform backup, restore or reset.

To rotate the website administrator password, stop public access, update
`GRUK_PASSWORD`, rerun `setup`, then restart the app and verify login. Existing
Gruk sessions are invalidated. Ordinary logout affects only the current browser.

For the concrete protection scope and remaining auction work, see
[architecture](architecture.md#accounts-and-request-protection) and [auction plan](auction-plan.md).
