# Public classroom demo

Run the existing Flask and SQL Server containers on a DigitalOcean Droplet using
`compose.production.yaml`. Cloudflare Tunnel connects `https://gruk.bid` to the app
without publishing app or database ports. The home computer can be switched off.
The normal `docker compose up` setup remains local with a separate database volume.
Workers, D1 and a separately managed database are not used.

The live site is `https://gruk.bid`, running the SQL auction on the 4-vCPU/8-GB
DigitalOcean Droplet. Deployment completed December 5, 2026, with schema **19**,
release `5b282360fe2de32e3fc47f7f974e9167f9baeee7-163c2f04` and image
`sha256:aeb9bafe6dabd198377685c69100ebfb8e331e9ca0a14788ce26d43533dcdac4`.
The ten-item catalogue, nine deed designs and approved rehearsal settings are
installed. The shop catalogue import is also applied: all fifteen active products
appear across five categories, including two Magic & Curios and two Adventuring
Gear items. The seven additions retain zero shipping stock; prices, inventory,
orders and accounts were preserved. The first customer starts the looping auction; the six-second results
interval and normal empty-room sleep/wake behavior remain enabled.

SQL, web, scheduler and renderer are healthy; the tunnel is running. Applied
memory caps are SQL **4,608 MiB** (engine limit **4,096 MiB**), web **768 MiB**,
scheduler **256 MiB**, renderer **768 MiB** and tunnel **128 MiB**. Final inspection
reported roughly 6.1 GiB available RAM and no pending activation. The original
database volume and SQL/tunnel image pins were retained. Deployment used
`--skip-backup`; this presentation update required no migration or database reset.

Normal public DNS/HTTPS and two real Edge customer sessions verified quick signup,
entry, competing bids, one winner charge, private Loot, full deed/PNG download,
cross-account denial and reconnect. The winner WebP decoded about **1.00 second
before popup opening**, with **0 ms observed wait**. The shop and private Gruk
administrator login/report passed with the existing password. The guest winner
added a password, signed out/in and retained the same customer ID, balance and
private deed; the other customer remained denied. All fifteen shop
cards appear in five desktop columns. The winner price is 24px with a 36px ear
icon; classroom captions are absent, and the deed page has Loot at left and PNG
download centered. A real winning sale triggered all four lanterns and both flame
bursts; fire cleared before the result popup while lanterns settle independently.
The public 1280-by-620 browser
check showed Gruk's speech and dialogue choices together, with the entire desktop
signup form fitting the viewport. The first dialogue option pulses and quick-account
headers show their account type, disappearing after password claiming. Live host
controls verified Actual and 25/50/75/100 visual crowd targets without adding extras
to the audio roster. These are two-user
public functional checks; the 100-user capacity result remains local evidence,
and the presentation laptop/classroom network still needs its later check.
Evidence is the completed customer checks in `tmp/release-audience-live-browser-ready.json`,
its winner/Loot/deed screenshots, `tmp/release-audience-live-layout.json`,
`tmp/release-audience-live-host.json`, `tmp/audience-release-deploy.log` and
`tmp/audience-live-status.log`. The combined browser runner timed out only when
its added host check skipped the required entrance dialogue; the separate host
check followed that dialogue and passed. No application change was needed.

SSH is `root@165.227.52.171`, project `/opt/gruk`, with verified ED25519 fingerprint
`SHA256:yxI4/xsr6WvivLZwjmQev/5FIrJd9iBCh0B/OXJcmU8`. The private environment contains
the restricted web/scheduler/renderer credentials. The `gruk-demo` tunnel routes
`gruk.bid` to `http://app:5000`; HTTPS and private networks remain unchanged.

Do not combine the production file with `docker-compose.yml` or expose the local
teaching stack to the Internet.


## Release an update

Class-demo data is disposable. **Database backup, off-server copying and backup
restoration rehearsals are not release requirements.** Use `--skip-backup` for
demo publishing. It skips backup creation and download; it does not delete data.
Normal setup preserves compatible records. If a clean reset becomes necessary,
perform it deliberately during maintenance: it erases accounts, orders, balances
and winnings. Do not reset automatically when activation fails.

The current bundle is `tmp/releases/5b282360fe2de32e3fc47f7f974e9167f9baeee7`.
Its application image passed **443 tests**, packaging checks and the SQL-mode
production startup/HTTP rehearsal. This includes 35-browser shared-network
identity checks and quick-account signup, claiming, rollback and ownership tests.
The existing JavaScript checks passed. Actual Edge checks covered the updated
button styles and keyboard actions, dialogue pulse and reduced motion, four-second
lantern settling over uninterrupted idle sway, and audience previews at 25/50/75/100
seats at widths 1672 and 1280 (the latter at height 620). Preview checks verified
stable real seats through polling and arrivals, no extras in the audio roster,
keyboard Actual reset, reload clearing and preservation of 107 actual attendees
when choosing a smaller target. Displayed nameplates did not overlap; crowded
layouts still hide some idle names after trying nearby offsets.
Race preference remains unchanged. Catalogue checks run before entrance dialogue
because visiting the shop resets an unfinished dialogue.
Evidence is `tmp/audience-release-verify.log` and `tmp/audience-preview-results.json`.
The bundle's `release.json` records
`smoke_checked: true` and `checked_backend: sql`.

The one-minute 100-customer result belongs to an earlier verified image; it
was not repeated for this presentation update. The current public winner check
observed 0 ms deed wait, and the six-second results interval is unchanged.
Recheck the public winner flow after deployment. The extreme cold-gallery burst is optional diagnostics.
See [acceptance evidence](auction-plan.md#current-verification-evidence).

For a new application build, commit intended runtime changes, then verify once:

```powershell
python scripts/release.py verify --revision HEAD --auction
```

Verification uses the committed Git archive, builds Linux/amd64, runs image and
packaging tests, then checks SQL-mode production activation/HTTP with disposable
data. It does not use the working database or production secrets. For an existing
bundle, use `python scripts/rehearse-release.py tmp/releases/COMMIT --auction --smoke-only`
only when a changed release helper/startup path needs checking. Do not repeat the
capacity trial for a publishing-only change. `--recovery` remains an optional
extended diagnostic; it is not part of normal demo preparation.

For an approved update to a configured server:

```powershell
python scripts/release.py deploy tmp/releases/COMMIT --host root@165.227.52.171 --skip-backup
python scripts/release.py status --host root@165.227.52.171
```

Add `--migrate` only for schema upgrades or changed worker grants. The first
schema-4-to-19 upgrades and resource-limit configuration are complete.
The tool verifies bundle hashes, loads the tested image, records the old image,
stops public access and writers, runs authorized setup, starts the candidate and
checks SQL-backed HTTP before reopening the tunnel. It never rebuilds on the
server. Keep SSH host-key verification, private `.env.production` mode 600 and
the existing private Gruk password. Expect a short maintenance outage.

After publishing, check normal `gruk.bid` HTTPS with two customer accounts:
entry, competing bids, one winner charge, the winner popup, private Loot/deeds
and reconnect. Check the shop, scheduler/renderer health and host resources.
The actual presentation laptop remains a separate graphics/device check.

If activation fails with the old schema still intact, the tool can restart the
compatible old image. If the schema changed, access stays closed for a forward
fix or deliberate demo reset; no database restoration/reset runs automatically.
Inspect status and `/opt/gruk/release-state.json` before retrying an interrupted
release. Remove a stale `release.lock` only after confirming no release is active.
Explicit code rollback requires a matching schema and a recorded release ID:

```powershell
python scripts/release.py rollback --host root@165.227.52.171 --to RELEASE_ID --skip-backup
```

The public release checker identifies itself as `Gruk-Release-Check/1.0`.
Cloudflare rejects Python's default client identification from this Droplet;
the named checker and real browsers pass without relaxing Cloudflare settings.

Setup preserves existing catalogue content and room settings. A schema upgrade
alone does not adopt newer artwork/deed content or rehearsal defaults. For this
first release, the existing catalogue importer and lineup ordering were applied
with writers stopped, and the previously unset room settings were explicitly set
to the approved defaults. Saved accounts, bids and awards were preserved. Future
content changes use `gruk.database.auction_catalogue`, not artwork migrations;
verify settings and winner deeds after publishing rather than relying on health alone.
Shop content uses the separate `gruk.database.shop_catalogue` preview and `--apply`
commands through the active release's privileged setup service. Use that release's
Compose file and image override, not the older bootstrap Compose in `/opt/gruk`.
The current release checker verifies the fifteen approved product IDs on All and
the exact products in every category; an incomplete shop fails the release smoke
check with an import instruction. It does not silently import content or reset SQL.

Backups remain available by omitting `--skip-backup`: SQL checksum backup and
`RESTORE VERIFYONLY` run before migration, then the local tool downloads and
checks copies under `tmp/release-backups/backups`. Preserve any wanted copies
privately before clearing temporary files. This is optional for this project.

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
The deployed SQL auction and its public verification are recorded at the top of
this guide. Recheck affected public behavior after subsequent releases.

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
request-limit changes, and focused activation/startup checks after publishing changes.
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
an automatic financial reset. These protections are part of the deployed SQL auction.

```bash
demo stop tunnel             # Immediately disconnect public access
demo restart app             # Restart without changing data
demo start app              # Resume the existing selected app
# Wait for healthy status in `demo ps`, then:
demo --profile public start tunnel
demo stop                    # Stop the private services too
```

Ordinary restart/setup retains the database volume. Demo data may be deliberately
discarded during maintenance, but `down -v` is destructive and is not a normal
restart command. A fresh database needs privileged setup, the existing private
Gruk password and new customer accounts. Keep reset disabled in the public browser.
Backups are optional; use the release command without `--skip-backup` if wanted.

To rotate the website administrator password, stop public access, update
`GRUK_PASSWORD`, rerun `setup`, then restart the app and verify login. Existing
Gruk sessions are invalidated. Ordinary logout affects only the current browser.

For the concrete protection scope and remaining auction work, see
[architecture](architecture.md#accounts-and-request-protection) and [auction plan](auction-plan.md).
