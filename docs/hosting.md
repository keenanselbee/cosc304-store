# Public classroom demo

The live site is https://gruk.bid on the 4-vCPU/8-GB DigitalOcean Droplet.
Verified December 7, 2026: schema **19**, application source `59f5ff02e57cabf612231bc870688cb82e77429f`,
release `59f5ff02e57cabf612231bc870688cb82e77429f-baa09bae`,
image `sha256:87370300605b6ed8185e9ddf17e99dac64e5311cb9a1cbe576a76f29e2d4fa4c`.

The first arrival starts the normal ten-item run: Thundergrumble, Cube,
Unobtainium, Demon Fruit, Ronni, Seven Wish Orbs, Necronomicon, Wabbajack,
Holy Grail and Astral Prism. Thundergrumble is visible during the ten-second
gathering countdown. Big Friendly Greeting Device remains disabled.

**Class demo mode** is off by default. Enabling it preserves the current item
and its deadline, then skips forward to Ronni if necessary. At Ronni or later,
it continues without repeats. Demo bidding starts at 15 seconds, with five-second
replies and a 30-second maximum. **Queue next item** is visible directly in
Auction controls and confirms **Next: [item]**; **Gift to yourself** is expandable.
Queueing preserves the current round and then continues from the chosen item's
position. During gathering, selection updates the preview immediately.
Queue Prism during Wabbajack or Grail according to presentation time.

After Prism, sold or unsold, demo mode turns off and saved normal timing returns.
Accounts, balances, Loot and host pauses remain intact. The possessed caster is
the present Necronomicon owner, or **Thrak** when no eligible owner is present.
The Prism winner keeps its crown unless also possessed. The aftermath shows
exhausted Gruk in the damaged shop; four answers, leaving or 45 seconds idle
close the shutter, with speech and hidden tabs pausing that timer. Refresh restores
the ordinary shop. See the [auction plan](auction-plan.md) for presentation behavior
and [architecture](architecture.md) for implementation details.

## Current verification

The deployed checkpoint passed **453 Python/SQL tests**, built-image packaging
and disposable production activation/startup/HTTP checks. These include both
35-session shared-IP scenarios, exact allowances, rollback, pooled-session
isolation, native-memory growth, seat allocation and true capacity checks.
The optional readiness observer passed its focused tests alongside the existing
art/room checks: **14 JavaScript tests**. Runtime JavaScript is unchanged from
the preceding release.

Public DNS/HTTPS Chrome verification matched 15 deployed asset hashes, including
the user's gold border and ten-item lineup preview. The Gruk header/balance,
separate administrator controls and private `no-store` state passed with no
JavaScript errors. Deployment used the verified image, `--skip-backup`, no schema
migration and no reset. Accounts, balances, awards and room settings were preserved.
SQL, web, scheduler and renderer are healthy, with no pending activation.

The first remote 100-customer attempt stopped during preparation with `room_full`.
Read-only diagnostics found 100 assigned customer seats whose highest number was
206. The allocator overlooked unused lower numbers once all assigned seats were
live. The deployed fix allocates a free gap under the existing room lock, keeping
active seats, identity and winnings intact. Tests retain the actual 200-customer
limit, admin access, concurrent uniqueness and rollback. The stopped trial and
its unpaired local observers are excluded from the capacity results below.

### Optional one-minute public capacity checks

**The 50-customer comparison passed; the valid 100-customer retry missed two
targets.** Bulk traffic ran on the repository's GitHub-hosted runner, with two
additional Chrome viewers on the local
connection. The 50-customer trial used the preceding application image; the
100-customer retry used the current seat-allocation fix. Each paired measurement
lasted 60 seconds and started within two seconds across locations.

| Trial | Result | Generator state p95 | Local viewer state p95 | Room reveal, four browsers | Winner deed visible | Media requests |
| --- | --- | --- | --- | --- | --- | --- |
| 50 load + 2 local viewers | Pass | 146 ms | 250 ms | 5.8-6.3 s | 19.4 ms | 14,448, all 200 |
| 100 load + 2 local viewers | Missed targets | 771 ms | 875 ms | 4.0-7.1 s | 18.9 ms | 24,794, all 200 |

All **34/34 observed speech cues** were decoded at their cue. No missing customer
figures, failed game-asset requests, browser JavaScript errors, unexpected auction
HTTP errors or missed poll schedules were recorded. The CSP-blocked external Cloudflare Insights beacon
is recorded separately; the site's CSP was not relaxed. Server/tunnel logs after
deployment and during the final trial showed no counter/connection failures,
worker crashes or origin resets.

The generator downloaded **0.79 GB** at 50 load customers and **1.22 GB** at 100.
Initial requested asset sets finished at **9.3/11.3 seconds p95**, respectively;
these sets include optional preloads and are not all required for the first frame.
No media work remained after the bounded drain. Winner timing runs from receipt
of the results response making the popup due until its decoded image is visible,
against the 500 ms target; it excludes settlement-to-poll latency.

The 100-customer retry failed its strict acceptance targets:

- Demon Fruit finished decoding **0.26-1.60 seconds after first table visibility**
  across all four browsers. The three-second `prepareLotArt` fallback releases
  the stage while decode is pending. Ronni was ready at reveal in all four.
- Bid p95 was **2.14 seconds** across **11 attempts**, all in the opening
  15 seconds. Three bids were accepted and eight correctly rejected as too low.
  This misses the one-second target; it is not a steady-state bidding sample.
  State/presence p95 improved from **1,395/3,056 ms** in the first 15 seconds to
  **630/1,004 ms** afterward. There were no expired visits or missed polls.

Next, give the current table image explicit high fetch priority, promote any
existing low-priority lookahead, and keep its reveal gated until decode with a
bounded failure escape. Then measure opening-burst bidding separately from the
winner test, which stops synthetic bidding after securing its browser winner.
Do not call the 100-customer presentation fully verified yet.

The separate 100-client API trial provides broader bidding evidence:
**73 attempts, 14 accepted**, no unexpected HTTP errors, and state/presence/bid
p95 **685/1,640/846 ms**. That trial uses the same
four-per-worker SQL checkout gate and unchanged bidding/counter code. It does not
prove 100 simultaneous bidders. Bounding cold native SQL checkout previously
removed 50 opening-burst counter-admission failures without changing allowances.

The earlier single-connection 100-client media trial congested the development
path: cached-file median latency rose from 21 to 126 ms, state p95 reached 2.53 s,
one room reveal took 12.9 s and one Demon Fruit download took 12.5 s. The separate
generator comparisons remove local bulk traffic from the viewing link and provide
stronger capacity evidence. Different rounds and CDN locations mean this is not
an isolated measurement of one variable or a guarantee for classroom Wi-Fi.

The readiness observer now checks actual stage visibility, including loading and
blackout ancestors, and retains late decode times without erasing deadline misses.
A quiet two-browser baseline also passed Demon Fruit readiness in both browsers.

Each trial had **four real browsers**, with the remaining load customers replaying
public asset requests and API traffic. Accounts were prepared before measurement;
these are not simultaneous quick-registration tests. Observed ordinary transitions
and Prism entrance do not establish a complete multi-minute demo or its full
queued finale. The presentation laptop and classroom network remain manual checks.
Keep these optional stress trials separate from normal release verification.

Detailed remote evidence: [50-customer run](https://github.com/keenanselbee/cosc304-store/actions/runs/47783121420)
and [100-customer retry](https://github.com/keenanselbee/cosc304-store/actions/runs/47787776694).
See [architecture](architecture.md) for the manual workflow and paired-observer
commands. Detailed local evidence is retained in the private project archive.

Browser audio uses **210 MP3 copies totaling 4.50 MiB**, down from **25.17 MiB**
of WAV transfers, with at most **1.75 ms** measured Chrome decode-duration drift.
Editing sources are excluded from deployment. The lossless auction background
and full-resolution deed PNG downloads remain unchanged. Current speech and
essential ambience take priority, next-item dialogue preloads, obsolete lookahead
is cancelled and essential crowd retries use roughly 1-5 seconds. The lineup
preview adds no API requests or periodic timers.

Production retains two web workers, 64 threads and 512 connections each,
120-second origin keepalive and four concurrent SQL counter batches per worker.
Memory limits remain SQL **4,608 MiB**, web **768 MiB**, scheduler **256 MiB**,
renderer **768 MiB** and tunnel **128 MiB**. No administrator priority, extra
service or server upgrade was introduced.

Local auction demos use the same production SQL topology with separate disposable
data. The old in-memory rehearsal engine and simulation-only controls are retired;
shop/showcase development and the small NPC-policy sampler remain available.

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

Verified bundles are stored under `tmp/releases/COMMIT`. Before deployment, the
release manifest must record `smoke_checked: true` and `checked_backend: sql`.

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

Setup preserves existing catalogue content and room settings. During auction
activation, the release helper runs the existing privileged catalogue importer
with `--current-event`, while writers are stopped. This brings current item art
and dialogue into the open event without changing saved rounds, awards, balances,
settings or existing lineup order/enabled flags. The approved shared ten-item
lineup was previously applied at an idle opening boundary,
preserving the current position and queued overrides. Future deliberate lineup changes
use `--current-event --apply-lineup` through privileged setup with writers stopped.
No schema migration or reset is needed for content updates. Verify
settings and winner deeds after publishing rather than relying on health alone.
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

The deployed [production deed queue/cache](architecture.md#production-deed-queue-and-cache)
uses two Gunicorn processes and a separate supervised renderer with a private
shared artifact volume, disk/queue quotas, restricted job permissions and restart
recovery. Web filesystems remain read-only and cached deeds retain ownership checks.
Use the [classroom acceptance workload](auction-plan.md#classroom-traffic-and-acceptance)
for later capacity changes, including normal classroom DNS/tunnel access.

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
