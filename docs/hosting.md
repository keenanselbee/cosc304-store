# Public classroom demo

The live site is https://gruk.bid on the 4-vCPU/8-GB DigitalOcean Droplet.
Verified December 7, 2026: schema **19**, application source `10987c2cfbf087cffb650d6f27091826cd316e5f`,
release `10987c2cfbf087cffb650d6f27091826cd316e5f-78494d46`,
image `sha256:969601978db4944d6658a8c40bc5e305fcb5aa71025bf369cd8d1f87ea019ec7`.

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

The committed image passed **443 Python/SQL tests**, packaging and disposable
production activation/startup/HTTP checks. **60 JavaScript tests** and focused
browser checks passed. Those checks cover five-column desktop Loot, mobile layout,
Gruk's anchored nameplate, the book-closing scared pose, the tired farewell,
decoded aftermath pose changes, dialogue flow and audio fallbacks.

Live testing exposed two accumulated-seat problems, now corrected. The server
reuses an offline seat when its saved allocation is full, under the existing room
transaction. The browser releases departed visual reservations while retaining
present customers' places. Regression checks cover competing arrivals, rollback,
preserved winnings and 100 visible customers despite 200 departed participants.
The public protocol check confirmed a fresh customer could join and place a bid.

Browser audio now uses **210 MP3 copies totaling 4.50 MiB**, down from **25.17 MiB**
of WAV transfers. All decoded in Chrome with at most **1.75 ms** duration drift.
Editing sources are retained outside the deployment image. The lossless auction
background and full-resolution deed PNG downloads remain unchanged. Essential
crowd beds load first; nearby item art/audio and the Prism bank warm in bounded
queues. The user's updated gold border is deployed and matched byte for byte.

Normal public DNS/HTTPS Chrome checks verified deployed asset hashes, the Gruk
header/balance and queue controls with no JavaScript errors. Public image and MP3
requests returned Cloudflare **HIT** with `public, max-age=14400`; manifests
revalidate and private auction state remains `no-store`. Public WAV requests
return 404 because editing sources are excluded from the image.

Earlier samples did not control unrelated downloads on the development connection;
their timings are end-to-end observations, not isolated server processing times.
Optional **60-second public cold-arrival trials** produced these results:

| Customers | State p95 | Bid p95 | Browser room reveal | Initial ambience wait | Result |
| --- | --- | --- | --- | --- | --- |
| 50 | 948 ms | 1,158 ms | 7.3-7.6 s | 5.5-5.9 s | Missed strict latency/audio targets; 3 skipped poll slots |
| 100 | 3,457 ms | 3,076 ms | 9.1-12.4 s | 4.2-28.0 s | Failed; 9 presence gateway errors and 1,255 skipped poll slots |

Both trials admitted and displayed every customer, plus seven NPCs. All **11,184**
and **23,814** media requests succeeded, respectively, with over 99% recorded
Cloudflare cache hits. Eight and nine HTTP bids were accepted. The 50-person run
had no unexpected HTTP or browser JavaScript errors. The 100-person gateway responses were
HTTP 502; tunnel logs show origin connection resets/broken pipes on presence
requests. The app log showed no worker crash, and services were healthy afterward.
The cause of those origin resets remains unproven. The local candidate extends
origin keepalive from 2 to 120 seconds, beyond the tunnel's default 90-second idle
reuse window. Linux socket tests verify reuse after three idle seconds, but this
configuration has not been activated or compared on live. Do not claim the
100-person cold-arrival target has passed or assume a RAM upgrade fixes it.

These trials used two fresh Chrome observers and 48/98 HTTP clients replaying
their public asset requests, with six streams, 10 Mbps pacing per visitor and
80 ms request delay, through one development connection. Accounts were prepared
before measurement. They are not 100 real browsers or classroom Wi-Fi validation,
and ran during different ordinary items. No observer won an award in these two
samples, so they provide **no new live winner-popup latency measurement**.
They remain separate from the normal release gate. The user will check the laptop.

The optional API-only controls reproduced stalls without media downloads. The
fixed-rate 100-client control recorded state/bid p95 **5,019/6,397 ms**, 22 request
counter HTTP 503s and three presence HTTP 502s. Normal browser pacing reduced
pressure but did not reliably pass: one trial recorded **941/4,851 ms** with four
counter timeouts; the final read-only SQL diagnostic trial recorded
**2,339/5,934 ms** with 15 scheduler-health HTTP 503s. SQL samples show shared and
exclusive key-lock queues; they do not establish that the request counter alone
is the root cause. The deployed services remained healthy afterward. No live
timeouts, SQL permissions, data resets or application code were changed.

An API-only repeat after the user stopped the competing download still failed:
100 customers, normal browser pacing, state/bid p95 **1,219/5,386 ms** and **24
HTTP 503s**. Matching app logs identify request-counter lock timeouts. There were
no HTTP 502s, missed poll slots or expired visits, and services were healthy after
the trial. After the first 15 seconds, state/bid p95 fell to **487/589 ms**.
The added small cached-file control returned HIT throughout: median latency was
**24/21/23 ms** before/during/after load, with during-load p95 **166 ms** and no
control errors. This corroborates a server-side arrival problem even with the
download stopped; it does not prove the home link has enough bandwidth for the
larger media workload or isolate the exact cause of every slow request. Physical
adapter counters averaged about **15 Mbps received** over a 31-second portion of
the API trial. No large media replay or bandwidth saturation test was repeated.

The unpublished candidate prioritizes current speech and essential ambience,
preloads all next-item dialogue, cancels obsolete lookahead work, preserves needed
downloads across round changes and uses a roughly 1-5-second crowd retry backoff.
It also releases the coherent state read lock before Python response formatting.
This shortens the critical section without changing bid/settlement locking,
authorization, counters or server deadlines. Live benefit still needs validation.
The preceding loading/connection candidate passed **446 Python/SQL tests**, built-image packaging and startup
checks, plus **69 JavaScript tests**. The new concurrency regression verifies
that another transaction can update the room during response formatting without
mixing that later update into the copied snapshot.

The subsequent counter candidate bounds SQL counter work to four concurrent
batches per web worker, eight across the production pair. Requests wait at most
three seconds before opening a connection, then fail closed if no slot is free.
The existing SQL transaction, exact browser/network allowances and rollback
semantics are unchanged. All **16 counter/security tests** passed, including both
35-session shared-IP scenarios and new admission/cleanup failure checks.
In an isolated 100-caller diagnostic, the slowest caller's six counter operations
took about **1.97 seconds** with the bound versus **4.27 seconds** without it;
neither run returned counter errors. This is not a public HTTP latency result.
Matching one-minute local API controls used 100 pre-created customers, browser
pacing and hard NPC bidding in the same disposable SQL stack:

| Counter admission | State p95 | Presence p95 | Bid p95 | HTTP errors / missed polls |
| --- | --- | --- | --- | --- |
| Before | 184 ms | 1,106 ms | 125 ms | 0 / 0 |
| Four batches per worker | 51 ms | 195 ms | 127 ms | 0 / 0 |

Both met the state/bid targets locally; the candidate accepted 14 bids. This
comparison supports the bound but does not reproduce or prove resolution of the
public failure. The counter change remains unpublished, with no migration,
limit increase, administrator priority or extra service.

Separate local one-minute trials used 100 customers, two Chrome observers,
98 HTTP media clients and a simulated shared static cache. NPC bidding was
disabled to obtain browser winners; live controls retained the live NPC settings:

| Scenario | Observed media readiness | Capacity limitation |
| --- | --- | --- |
| Quick-account arrivals, API only | 98/100 entered within 8.6 s; two name collisions require rolling again | No browser/media playback in this admission trial |
| Ronni to Orbs | All 11 observed speech cues decoded; both items ready at reveal; winner deed visible in 33 ms | State/bid p95 3,332/1,806 ms, so overall capacity failed |
| Necronomicon to Wabbajack | All 12 observed speech cues decoded; both items ready; winner deed visible in 43 ms | State p95 212 ms; browser bid latency was not recorded, so this is incomplete capacity evidence |
| Grail to manually queued Prism | All 18 observed speech cues decoded; storm playing and 208 dark-image elements decoded in each observer | State p95 2,847 ms; finale reset produced 52 stale-generation rejections from synthetic clients and navigation aborted remaining requests |

Deed timing starts at receipt of the results response that makes the popup due
and ends at the visibly rendered decoded image, including local popup preparation.
It excludes settlement-to-poll delay. The book and Prism samples bypassed browser
cache throughout; the current probe uses fresh contexts with normal cache reuse.
These samples precede the final SQL lock-duration change. They establish measured
media readiness, not a consistently smooth public 100-person arrival or a full
multi-minute demo played by 100 real browsers. Optional diagnostics remain outside
normal release verification.

The final candidate API-only control used 100 pre-created customers, normal
browser pacing and hard NPC bidding for 60 seconds, after the SQL lock-duration
change. State p95 was **131 ms**, bid p95 **1,903 ms** and presence p95 **2,451 ms**,
with 13 accepted bids, no unexpected HTTP errors, expired visits or skipped poll
slots. It still failed the sub-second bid target. Slow requests also occurred
after the first 15 seconds, so arrival-only throttling is not an established fix.
This was local evidence without media or the public tunnel, before the subsequent
counter-admission change and matched comparison above. Public validation of the
candidate is still needed before claiming 100-person readiness.

The prior quiet local **100-customer, 60-second** normal workload passed with
state p95 **124 ms**, bid p95 **34.8 ms**, no API errors or missed polls and a
winner WebP ready when its popup opened (**0 ms wait**). The new asset-arrival
diagnostic exercises a different load and must not be substituted for that result.
The six-second results interval and normal winner readiness gate remain unchanged.

Deployment used `--skip-backup` without schema migration or database reset.
SQL, web, scheduler and renderer are healthy; the tunnel is running, with no
pending activation. Limits remain SQL **4,608 MiB**, web **768 MiB**, scheduler
**256 MiB**, renderer **768 MiB** and tunnel **128 MiB**. No administrator priority
or server upgrade was introduced.

Evidence: `tmp/present-seat-release-verify.log`, `tmp/present-seat-deploy.log`,
`tmp/media-public-result.json`, `tmp/public-media-cache.json`,
`tmp/live-probe-protocol-final.log`, `tmp/media-release-js*.log`, and
`tmp/auction-capacity-media-quiet-*`. Live arrival evidence is
`tmp/arrival-live-50.json`, `tmp/arrival-live-100.json`, their `*-final.log`
and `*-final-server.jsonl` files, `tmp/live-arrivals-tunnel-log.txt` and
`tmp/present-seat-poststress-status.json`. The follow-up controls are
`tmp/arrival-live-100-api-only.json`,
`tmp/arrival-live-100-api-only-browser-paced-before-locks.json`,
`tmp/arrival-live-100-api-only-browser-paced.json` and `tmp/live-sql-waits.log`.
Local cue-readiness results are `tmp/arrival-100-shared-cache-browser-paced-ronni.json`,
`tmp/arrival-100-shared-cache-browser-paced-book.json` and
`tmp/arrival-100-shared-cache-browser-paced-prism.json`.
The final API control is `tmp/arrival-100-api-only-browser-paced-npc-hard.json`;
the full candidate regression log is `tmp/delivery-candidate-suite.log`.
The idle-connection repeat is
`tmp/arrival-live-100-api-only-browser-paced-idle-network.json`, with matching
`tmp/idle-network-app.log` and `tmp/arrival-idle-network-adapters.json`.
Counter checks are `tmp/counter-limit-final-tests.log`,
`tmp/arrival-100-api-only-browser-paced-npc-hard-before-counter.json` and
`tmp/arrival-100-api-only-browser-paced-npc-hard-after-counter.json`.
Temporary evidence is local; repository
helpers reproduce the checks. Historic release details remain in Git.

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
lineup was explicitly applied at an idle opening boundary for this release,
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
