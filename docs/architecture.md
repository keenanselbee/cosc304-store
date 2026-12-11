# Application architecture

Gruk's Glorious Gear uses Flask, SQL Server and plain JavaScript/CSS. Keep changes
small enough for both students to understand and demonstrate. Use the existing
stack; introduce libraries or infrastructure only for a concrete requirement.
The [README](../README.md) covers running and demonstrating the app. The
[auction plan](auction-plan.md) describes the current entrance/room and future work.

## Finding the code

| Responsibility | Location |
| --- | --- |
| Flask entry point and blueprint registration | `app.py` |
| HTTP handlers | `gruk/routes/` |
| SQL connections | `gruk/database/connection.py` |
| Schema, setup, migrations and sample data | `gruk/database/store-schema.sql`, `gruk/database/setup.py`, `gruk/database/migrations.py`, `gruk/database/seed.py` |
| Account provisioning | `gruk/database/accounts.py` |
| Authentication, password hashing and request protection | `gruk/security/auth.py`, `gruk/security/passwords.py`, `gruk/security/config.py`, `gruk/security/limits.py` |
| Shared HTML and currency helpers | `gruk/presentation.py` |
| Templates and browser assets | `views/`, `static/` |
| Production setup and readiness checks | `gruk/deployment.py` |
| Regression checks | `tests/` |
| Design sources and development tools | `assets/design/`, `assets/audio/masters/`, `scripts/` |

Routes use Flask blueprints and `url_for()` for links. Preserve existing URLs,
endpoint names, form fields and responses when reorganizing code. Most store
pages use shared HTML helpers and the `page.html` header/frame. The auction room
is a scene fragment inside that same layout. There is no frontend build step or ORM.

The public `/credits` page reads the four-column **Item inspirations** table from
`docs/PROVENANCE.md`, the only documentation file included in the app image.
The route renders its item/inspiration columns as escaped text; adaptation notes,
historical notes and local source paths are not exposed. Keep the table's heading and column order
when editing credits. The normal footer links to this page and the repository
README; the auction keeps its full-height layout without a footer.
Public sound attributions read only title, creator and source/license links from
`assets/audio/auction-notifications-source.json`; download paths and processing notes stay private.

## Browser artwork and audience updates

Class demo mode is an optional boolean in the existing SQL room settings. It
defaults to false for existing records. `auction/demo.py` supplies a Ronni jump
lookup and a 15/5/30-second bidding override for new round snapshots.
`class_crowd.LINEUP` filters automatic demo selection to Thundergrumble, Ronni,
Seven Orbs, Necronomicon, Wabbajack and Prism without rewriting catalogue data. A bounded
`demo_start_pending` presentation flag skips forward to Ronni after an earlier
round finishes; enabling at Ronni or later never rewinds. Disabling cancels the
pending jump and restores saved timing for subsequent rounds. Explicit queues
take priority. The public `next_item_slug` hint keeps browser lookahead aligned
without extra poll queries. Hosts can change mode during any item, preserving
its settings and deadline. Changing mode
also preserves a gathering/waking preview: its slug and effective settings are
saved in the existing presentation snapshot until that round starts. Repeated
toggles cannot replace it; an explicit item selection or queued finale still wins.
Reset and finale completion clear this temporary snapshot. Catalogue order changes
use the existing explicit importer with writers stopped, not schema migrations.
Browser lookahead retargets the next item's art/audio without replaying the fade.
The ordinary settings revision and room transaction protect concurrent changes.
Prism completion clears the flag and increments settingsRevision in the same
transaction that retires the round, whether sold or unsold. Restarting a process
does not lose the mode, and rollback cannot clear it without completing the finale.
Fresh admission then starts the normal lineup with saved balances and winnings.

Shop Tools exposes a minimal `/auction/live/demo` GET/POST endpoint to all visitors.
GET returns only status and queue availability. CSRF-protected POST can queue the
same mode without login; cancellation rechecks the SQL administrator role.
Queueing requires an inactive waiting room with no unfinished lot and no unexpired
human presence lease, including Gruk. The room write lock serializes the check
with arrivals and other queue requests. Repeated queueing is a no-op. Public status
uses 30/browser and 6,000/network requests per minute; queue/cancel uses 6/600,
in addition to the existing bounded burst guard. The menu polls only while open
and visible. The legacy host action keeps the same empty-room requirement;
the durable `class_demo_queued` flag waits for a non-admin eligible customer lease.
Consumption, demo settings and the Thundergrumble position change under the room
lock. This explicit demo request starts even when normal auto-start is disabled;
the saved normal setting stays intact. Account identities remain unchanged.

`auction_participant.classDemoBonus` records a one-time bonus equal to twice the
original `startingEars`, giving a triple allowance per customer/event. New entrants
receive it when class mode is
queued or active; present customers receive it when the host enables the mode or
the scheduler admits the crowd. A conditional SQL UPDATE adds the missing bonus
to the remaining balance and stores the total together. Existing double allowances
receive only one additional base allowance. It never refunds spending and
excludes Gruk and simulated actors. Toggles, room resets, reconnects and guest
claims preserve the marker. An existing balance too close to the 1,000,000 ceiling
defers the bonus until it fits. Entrance reads room mode before acquiring the
customer participation lock, preserving room-before-participant lock ordering.
The entrance response and explicit host allowance resets include the saved bonus.
The balance displays the total without a separate bonus notice or tooltip;
welcome choices, spoken audio and entrance choreography remain unchanged.
Schema 21 expands the bonus constraint to accept both historical double and new
triple allowances. Migration preserves all balances and grants; eligible entrance
or scheduler processing supplies any missing bonus, with the same balance ceiling.

Schema 20 extends the non-login NPC ledger to IDs 8-49, preserving the original
seven ID/name constraints and all money, seat, bid and award foreign keys. The
fixed roster lives in `auction/class_crowd.py`; no classmates' real customer IDs
are used. The scheduler alone initializes these simulated actors' run budgets.
Existing scheduler permissions expand to insert non-login actors and update their
starting allowance/eligibility. Web and scheduler workers can update the customer
bonus column alongside the existing balance column. Ordinary
NPC funding, caps and administrator balance batches remain restricted to IDs 1-7.

The bounded `class_crowd` room snapshot stores a run seed, arrival times, joined
IDs and the next bidding opportunity. It persists across toggles/restarts; room
reset/finale clears it for the next run. Arrival groups unlock with lineup progress,
with one arrival at a time and real customers counted toward 50 seated characters.
No viewers means no automated arrivals or bids; simulated actors never create
presence leases. One shared bidder routine rechecks phase/deadline, eligibility,
arrival delay, current leader and funds under the room lock. It uses the existing
bid ledger, bounded deadline extensions and transactional settlement/award path.
No automatic classmate refills occur between rounds. Historical awards retain
their owner-name and result snapshots when a later demo reuses its fixed actors.
Classmate opportunities are spaced 1.2-1.8 seconds apart. Both fake bidder paths
also consult the same last accepted bid time: in Demo mode they wait a stable
1.2-1.8 seconds after a simulated offer, and in either mode at least 1.5 seconds
after a human offer. Existing slower original-NPC policies still apply. This
shared spacing also exceeds a one-second individual simulated-bidder cooldown.

The Bid button keeps exact displayed prices. `auction-bid-input.js` shares a
one-second browser cadence between clicks and holding, discards extra clicks and
never catches up after delays. Holding waits through pending/leading states and
stops on release, pointer exit/cancel, focus loss, hidden tabs, disconnection or
round/account/generation changes. The server retains its 30-per-browser and
4,000-per-network minute limits, identity/funds/deadline checks and request receipts.
A definitive low offer returns the authoritative minimum in the same response;
the browser refreshes the displayed offer without sending another single-click
bid. Unknown responses retry only the identical request ID and amount.

Demo round snapshots override the stranger threshold to 400. The probability
curve doubles and caps at one while demo mode is active, preserving zero chance
at/above 400, disabled/zero-chance settings, gift bands, cooldowns, pity handling
and private transactional delivery. Saved normal settings remain untouched.

Public state distinguishes `kind: demo` from fixed NPC artwork, supplies preferred
visual seats and at most three pending arrivals for low-priority image warming.
The audience allocator preserves occupied seats and hides newcomers until their
sprites decode. Existing crowd audio, result reactions, throws and the book-owner
Prism spell use the same actor IDs. `check-class-demo-browser.cjs` is an optional
complete disposable-stack rehearsal, separate from normal release and load checks.

Big Friendly Greeting Device remains outside automatic ordering, but is available
through the existing host item queue. It finishes the current round before its
own normal sale. After its result window, one room transaction turns demo mode
off and returns the position to Thundergrumble, preserving presence, generation,
balances, awards and display history. An explicit newer queue still takes
precedence. Pausing or sleeping during its introduction retains the manual choice
for resumption. Prism still ends the session and refuses item queueing once its
round has started; the advertised BFG successor never changes that behavior.

The public `previous_item_slug` comes from the last displayed item saved in the
room presentation snapshot, including a gathering preview replaced before its
auction starts. Queuing a future item does not change Previous until that item
becomes current. Repeats count as another round once bidding has begun. Restarting
an unfinished introduction after sleep or pause retains the prior display history;
reloads retain that history, and room resets clear it. Older rooms begin tracking
from their current display instead of guessing a catalogue predecessor. State
polls remain read-only.

`scripts/optimize-browser-images.py` creates checked-in quality-90 WebP
copies of active shop/auction art, textures, lights, effects and characters.
Textures and most auction item art retain full resolution. Shop product art fits
896 pixels and its Gruk portraits fit 512. Ronni's three poses fit 768, orange-juice
sprites fit 384, and the lightning, Wabbajack magic/blast and Necronomicon smoke
sheets fit 1024. Audience copies fit 768 pixels square, Gruk's auction poses fit
512, lanterns fit 768 and reaction/ear icons fit 256. Lanczos resizing preserves the full canvas and registered placement;
dark finale sprites use the same dimensions. Run with Pillow after changing these
source PNGs; restart the app to reload `static/browser-images.json`. The manifest
records source/output hashes and dimensions. Template static URLs and local shop
image URLs select those copies; the two character loaders use the matching WebP
files directly. The background and desk mask share the same **lossless** WebP at
1672×941, verified pixel-identical. Other copies retain exact alpha from the
full-size or resized source and preserve embedded colour profiles.
Original PNGs, catalogue/database paths, binary product images and saved
deed artwork remain authoritative and unchanged. Encoding is an offline utility,
not startup or request work. `/displayImage` still queries the SQL BLOB; when its
SHA-256 matches a manifest original and the browser accepts WebP, it serves that
prebuilt copy with `Vary: Accept`. Unknown/custom BLOBs and clients without WebP
support receive the original bytes. No database rewrite or request-time encoding
is involved. Asset tests reject stale derivatives, missing files,
unexpected dimensions/alpha changes and any loss in the background.

Gruk's waiting and presenting poses load at high priority and gate his readiness.
Remaining poses warm two at a time at low priority; an action can request its pose
early and uses an already decoded fallback until available. Late image completion
never replays an obsolete action. The server's auction clock remains authoritative.

Audience polls compare presentation state before requesting layout. Unchanged
names, bids, leaders and reactions retain their labels and running idle motion.
Actual changes and resize still run the existing collision/priority placement;
labels are reused and all DOM writes precede size measurements. Idle animations
are retained while their elements and scale match, and stop for reactions, hidden
tabs or reduced motion. SQL polling, ownership, bids and cue timing are unchanged.
The local viewer's name has a warm ivory frame. Bid hover or keyboard focus
calls out that seat. The balance caption names its owner as plain text, without a
separate badge or find-seat action. Only the
name grows 15%; the figure gets a static outline without changing its scale.
Placement reserves that growth and prioritizes the local label. Winner and curse
colours retain priority, and reduced motion removes the size transition.
The disposable browser check covers 25/50/75/100 preview characters, unchanged
polls, changed labels/reactions, departures, resizing and reduced-motion recovery.
`node scripts/check-bidder-nameplates-browser.cjs` is a separate local rendering
check using the class cast and real artwork without SQL or account writes. It
checks each visible active bidder for a correct, unclipped, non-overlapping name
at four laptop/desktop room sizes with normal and reduced motion. It requires
Python and Playwright (or `PYTHON` and `PLAYWRIGHT_MODULE` paths).

Necronomicon mouth frames follow the six recordings' existing word timestamps.
The shared mouth helper starts again at actual voice playback, closes during word
gaps and stops on interruption, clip end or hidden tabs. Muted captions and the
static showcase use timed fallback frames; reduced motion holds a static pose.
The brazier pair warms through the existing bounded audio queue. Each sale impact
plays one copy of each recording at the same audio-clock time, with opposite
moderate stereo pans selected from the cue ID. Two sources are the maximum;
mute, hidden tabs, round changes and the end of the flare cancel them. Cold loads
over 150 ms are skipped rather than playing an impact after the animation. The
burst/rush gains are 0.64/0.56, approximately 6 dB above the initial mix.
Dark sprite contrast is baked offline around a low shadow pivot; no per-character
runtime contrast filters are added. Popup gold uses supersampled rounded edges
and mirrored seamless texture strips in the existing nine-slice image.

## Database and transactions

Use `get_connection()` and close connections in `finally`. If a named cursor
remains in scope, call `close_connection(connection, cursor)` so its statement
handle is released before the connection returns to the pool. Closing only the
connection leaked approximately 41 MiB over 3,000 real room polls even after the
driver update below. The helper still closes the connection if cursor cleanup
fails; commit and rollback remain explicit. Bind input values with
SQL `?` placeholders; validate any identifiers before interpolation. Escape text
in generated HTML and keep currency formatting in the presentation helper.

The Docker image uses Debian 13's unixODBC 2.3.12 and enables connection pooling
with a ten-minute idle timeout. Debian 12's 2.3.11 accumulated approximately 48 MiB
of native memory over 5,000 explicitly closed connections in an isolated check;
the updated image grew by 0.27 MiB with the same check. A built-image regression
requires actual session reuse and less than 8 MiB growth over 3,000 warmed
checkouts. This guards against the worker OOM failures found during sustained
classroom measurement. Debian's [package version](https://packages.debian.org/trixie/unixodbc)
and Microsoft's [Debian 13 installation instructions](https://learn.microsoft.com/en-us/sql/connect/odbc/linux-mac/installing-the-microsoft-odbc-driver-for-sql-server)
describe the distribution packages used here; application dependencies remain locked.
Each `get_connection()` call returns its own handle and resets the SQL
session through `SQL_ATTR_RESET_CONNECTION`, then explicitly restores READ
COMMITTED isolation and the requested autocommit mode. Reset failure closes the
handle and fails the checkout; it never returns a potentially contaminated
session. Commit/rollback and `finally: close()` remain mandatory. The reset API
does not authenticate a different principal; connection credentials still select
the pool. See Microsoft's [ODBC reset guidance](https://learn.microsoft.com/en-us/sql/connect/odbc/linux-mac/using-integrated-authentication)
and [connection pooling caveats](https://learn.microsoft.com/en-us/sql/odbc/reference/develop-app/driver-manager-connection-pooling).
Tests require actual session reuse when `REQUIRE_ODBC_POOL=1`, including temporary
tables, session context, SET options, rollback, database selection and committed
data. Test-only `EXECUTE AS` fixtures must `REVERT` before closing; production
connects directly using restricted runtime credentials.

Driver checkout and session reset admit four concurrent calls per process, with
a three-second admission deadline. The slot is released before the caller runs
queries, so this does not cap open connections or serialize transactions. Cold
TLS/login bursts otherwise delay both polling and the SQL counter's separate
admission slots. Connection or reset failure releases the slot; failed reset also
closes the handle. Pool reuse, account isolation and transaction semantics remain
unchanged. Tests cover bounded setup, independent checked-out handles and failure
cleanup. Read-only Droplet diagnostics measured 100 simultaneous cold checkouts
at 4.64 seconds p95 without the bound, versus 0.60-0.84 seconds with four/eight
setup slots in a separate process. See hosting for the full application result.

Production uses two web workers with 64 threads each, capped at 512 connections
per worker. Production uses a 120-second origin keepalive, longer than
the tunnel's default 90-second idle reuse window. See the [Gunicorn keepalive guidance](https://gunicorn.org/reference/settings/#keepalive)
and [Cloudflare origin settings](https://developers.cloudflare.com/tunnel/reference/origin-parameters/).
Increasing threads/processes and
connection reuse alone did not meet mixed-load targets. The transaction helper batches transaction
settings, the room-lock read and the server clock into one driver call. These
remain separate SQL statements: the clock is evaluated after acquiring the lock,
never before a bid's lock wait. A real blocking-transaction regression checks this
ordering. Public state copies all SQL rows, ownership checks and administrator
extras under the existing shared room lock, then releases it before Python
response formatting. A concurrent-writer regression verifies both lock release
and preservation of the copied revision. No state is cached across accounts.
Active-tab renewals extend only their existing lease under a shared
room lock, retaining generation, identity and scheduler-health checks. They do
not change roster membership or room revision. Arrivals, departures, expired
leases and seat assignment retain the exclusive path. Financial writes still
take the exclusive room lock. The web role can update only the `expiresAt`
column directly; production startup checks this grant and rejects broader tab-ID
update access. Apply runtime grants through the existing privileged setup step.

The browser renders the complete state returned by a successful heartbeat. Its
next routine GET waits until that accepted snapshot is one second old, avoiding
a redundant read within the normal polling interval. Heartbeat scheduling and
the 15-second lease are unchanged. Failed or rejected snapshots do not defer
polls; reconnection and uncertain-bid confirmation bypass the freshness delay.
No state is shared between accounts and no server check or limit is skipped.
Evaluate this against the full mixed workload;
API-only results do not establish media delivery or browser rendering capacity.
The browser's HTTPS connection terminates at Cloudflare; these flags govern HTTP
connections to the application origin. See [hosting](hosting.md#current-verification) for completed
measurements and remaining acceptance; local probes do not establish Droplet or
classroom-network capacity.

The production HTTP path avoids a second entrance lookup: SQL backend operations
recheck participation under their transaction, while current account/version
authentication remains checked on every request. State polling determines each
roster member's current presence with the roster query itself, rather than
fetching the same human IDs again in a separate result set. These changes target
the measured 100-customer polling cost without caching authorization or balances.

The cart lives in `session['productList']`, with `id`, `name`, `price` and `quantity`.
Cart mutations use CSRF-protected POST requests. Product IDs and quantities are
the inputs; names, eligibility and prices come from SQL. Allow at most 20 distinct
items and 99 units per item. Past-stock products cannot be purchased.

Checkout requires login and uses that account's saved address. Recheck current
products and prices, reject an invalid cart without discarding it, and request
confirmation when prices change. Use decimal arithmetic. Save the order, lines,
unit prices and total in one transaction; clear the cart only after commit.
History and sales use saved order prices, never today's catalogue prices.
Each cart revision carries a checkout request ID preserved through login/logout.
A transaction lock serializes matching requests and a unique SQL index prevents
duplicate orders for that customer/request. Retrying an accepted request returns
the existing order; a failed transaction keeps the cart and request ID for retry.
Opening Checkout initializes older carts that do not yet have a request ID.

Shipping locks the order and checks stock before deducting inventory. A shipment
and all deductions commit together or roll back together. Each order can have
one linked shipment; a unique filtered index and row locking prevent duplicate
or concurrent submissions. Failed shipments can be retried after fixing stock.
Existing migration order and historical records must be preserved.

Fresh setup seeds the fantasy catalogue, fictional customers, saved orders and
inventory, including URL and binary product images. Startup preserves an existing
store. SQL application locks serialize creation/setup. Unknown tables, incomplete
schemas and unsupported versions stop setup rather than silently replacing data.
An explicit reset recreates known tables and seeds data in one transaction.
Exercise destructive setup and migration checks only in disposable databases.

## Shop content import

[shop_catalogue.py](../gruk/database/shop_catalogue.py) defines the five sellable
categories shared by browsing, cart eligibility and checkout SQL. Its JSON manifest
covers existing products 9-29; only 13, 14, 15, 18, 22, 24 and 25 become active.
Fresh seed overlays this content while preserving original IDs and seed prices.
Active items require both standalone and Gruk images; retired items require only
the standalone PNG. Product-page Gruk pitches come from the same manifest.

The explicit `python -m gruk.database.shop_catalogue` command defaults to rollback;
`--apply` commits. It validates files before SQL, checks the complete ID/name mapping
under update/serializable locks, resolves categories, and updates only category,
description, image URL and image BLOB. The caller owns one short transaction with
rollback on failure. It never changes current prices, purchases, stock or shipments.
No migration/version is added for content. See [shop content](shop-content.md) for
the approved selection and separate stock-allocation decision.

## Auction item catalogue

Keep auction SQL comparable to Labs 6 and 8: explicit parameterized queries,
ordinary joins, primary/foreign keys and short commit/rollback transactions.
No ORM, generic content engine or additional service is needed. Item artwork stays
in files; SQL stores its local path, as with the lab's productImageURL example.

| Table | Responsibility |
| --- | --- |
| `auction_item` | Stable item ID, unique slug, name, kind, description, image path, supported effect, floating/seated presentation, display height, speaker name and Gruk's two lines. |
| `auction_event_item` | Event/item foreign keys, unique position within the event and enabled flag. One catalogue item can be included in different events. |
| `auction_item_line` | Item foreign key and ordered character lines, with a cue of reply, idle, bid or sold. |

The room joins these tables to the open `auction_event` and displays the first
enabled entry, or an enabled item selected by an administrator with the read-only
**Preview item** control (`/auction?item=<slug>`). The collapsible controls sit at
the room's upper left. The server rejects item-preview parameters from non-admins,
including stale sessions whose SQL role has changed. This selects only the admin's
own preview; it does not change the item for other browsers.
Unknown/disabled administrator selections fall back to the first
enabled entry. This is a showcase, not a running lot: no countdown, bid or award is
implied. SQL failures remain visible as an unavailable response; an empty lineup
shows the waiting state. Text is escaped, local raster paths are restricted and
effect names select only supported presentation code. Ordinary web requests have
read-only access to these new tables under production SQL credentials.

To add an item, place a transparent PNG/WebP under `static/images/auction/items/`
and add an entry to `gruk/database/auction-catalogue.json`. Use a unique lowercase
slug, one of Weapon/Grimoire/Reagent/Relic, effect `none` or `lightning`, and a
display height of 100-260 source-room pixels. Optional `presentation` is `floating`
(default) or `seated`; optional `speaker` and `lines` hold the collectible's own
dialogue. Each line has `cue` and `text`; at most 20 lines of 240 characters.
Then explicitly import locally:

```powershell
docker compose exec -T app python -m gruk.database.auction_catalogue --event 1
```

Use the intended SQL event ID if it differs from the seeded event 1. The command
validates every entry before writing, updates matching slugs without changing IDs,
and appends new event entries in file order. It preserves existing positions,
enabled flags, unlisted items, accounts and balances. The whole import commits or
rolls back. It is a developer/setup command, not a public or customer action;
production imports require the privileged setup connection. Normal restarts never
overwrite catalogue edits. Initial setup follows the approved catalogue order:
Thundergrumble, Suspiciously Affectionate Cube, Seven Orbs of Questionable Wishes,
The Holy Grail, Ronni, Unobtainium, Demon Fruit, Necronomicon,
Wabbajack and Astral Prism. Big Friendly Greeting Device remains in the catalogue
with `enabled: false`; its art and existing awards are preserved. New event entries
use the optional boolean `enabled` field (default true). Existing flags are preserved
unless `--apply-lineup` explicitly adopts file order and enabled flags in the same
transaction as the import. Use `--current-event --apply-lineup` through privileged
setup to update an existing event without resetting data; ordinary imports do not
silently replace operator choices.
Astral Prism is the tenth active and final item. Automatic selection never wraps.
Accepted viewers receive its presentation template so an administrator can queue
it using the existing action endpoint. `queue_finale`/`cancel_finale` use the room
lock, CSRF, administrator check and request receipts; one saved presentation flag
is consumed by the next round, bringing the ending forward.
Reset clears the queue. Unsold prisms use the ordinary result path. A sold prism
uses normal exactly-once settlement and an immutable **Astral Prism** deed, then
publishes a 3.2-second spell lead-in after the three-second sale, followed by the
existing 15-second destruction. Under the settlement lock, one parameterized query
finds the latest settled Necronomicon round in this event/generation. A sold book
uses its present customer or NPC owner; unsold, skipped, absent-owner and previous-run
cases possess Thrak (`npc:2`, fixed by the NPC schema). His bidding eligibility
and balance do not remove him from the audience. An actual present buyer,
including Gruk, still takes priority. All origins use the approved Necronomicon Command voice;
Gruk's ordinary reactions keep his own voice. The result freezes `spell` (origin ID, caster name, voice and word times),
`collapse_at` and `finale_ends_at`. No schema or ownership changes are needed.
The browser arms the spell clock from the sale snapshot, before `post_sale_at`,
so a subsequent state poll cannot skip BREAK. Both recordings take priority in
the bounded Prism preload queue. UNMAKE lets a slightly delayed BREAK finish
only when both fit their scene windows; stale audio is skipped without moving
the authoritative destruction timeline.
The possessed character receives scarlet glow and the curse rune 250 ms after
settlement, before BREAK. The existing quarter-second presentation clock updates
this styling without waiting for a state poll or rescheduling either spell word.
The Prism winner retains gold and a crown unless also possessed; scarlet styling
overrides gold during both the sale and dark finale. These independent
presentation roles do not change ownership, payment or the deed.
The rune's centering uses a separate CSS translate so pulse and shudder transforms
cannot move it off the nameplate. Spell captions reuse the existing parchment
bubbles with Necronomicon colours: Gruk's right-tail shape beside the desk, or the
book's bubble beside its audience owner. Both use room-relative coordinates and
reposition on resize, outside the decorative scene's accessibility-hidden layer.
`auction-finale.js` seeks that server timeline on reconnect: cracks/plates, display
name change to **Sphere of Annihilation**, unlit room/lamps, hiding Gruk and crowd
evacuation. It uses bounded generated sprite effects and at most 100
transform-animated audience copies; no per-frame geometry reads. Reduced motion
uses static beats. Navigation, reset and visibility changes cancel animations and
wind audio. A one-use session marker opens the shuttered shop; refresh consumes
that presentation state and restores normal access, without changing SQL identity,
funds or unlocks. At the sold Prism cinematic deadline (or after an unsold result),
SQL atomically retires the round, clears every presence lease and stage clutter,
increments the generation and resets the lineup position. It retains one bounded
`completed_finale` marker in `presentationState`, including through later room
resets/runs. The empty room waits for fresh admission; any explicit host pause and
auto-start setting remain respected. Reaching the end of a custom lineup without
Prism still pauses instead of wrapping. No new schema or worker is needed.

Each auction document receives the latest completion ID once on entry. Its
`auction-visit.js` admission is fixed across polls and stored per tab/account/event
through reloads. A shop visit clears that tab's admission. State updates redirect
expired visits to `/listprod#renovations` before sending presence, even after another
run has begun. SQL checks the same completion ID on presence and new bids, so stale
heartbeats cannot repopulate the cleared room. Identity, CSRF, eligibility, timing
and funds checks still apply; this marker is not an authentication credential.
With browser storage blocked, the current document remains protected, but a full
reload cannot retain its earlier visit marker. The shop closure is presentation-only;
refreshing the shop allows deliberate re-entry without resetting balances or awards.

Finale character lighting is baked into sibling `dark/*.webp` files by
`scripts/build-finale-character-art.py`, using the original PNGs, a shared cool
colour matrix, a 1.28 contrast curve around an 8/255 shadow pivot, and the lit browser
copies' dimensions and exact resized alpha. The curve lifts costume and face highlights
against the room while retaining dark shadows. No image processing runs on the
server or during animation. `auction-finale-art.js` starts low-priority loading
when the Prism round appears, with four concurrent decodes and one cached copy per
unique sprite. It loads the seated audience and Gruk's finale poses, then applies
decoded variants at lights-out to both seated and escaping characters. Pose changes
and arriving audience members use the same path. Late/failed loads retain a dimmed
original; they never block the server timeline. Cleanup restores original sources
and filters, and rejects stale asynchronous swaps. Room/lantern replacements also
wait for decoding, with dim originals as fallbacks.

The Prism shell remains at 40% of its original height above the table. SQL's latest
accepted leader maps through the existing audience `sideFor` lookup to a maximum
18% of the small shell's width left or right, keeping its entire hover above the
pedestal. One 1.3-second CSS translate transition retargets from its current
position; the independent inner hover never restarts. Gruk/unknown seats stay
central. Settlement recentres it before opening. Reduced motion keeps it central.
Its fine seam overlay follows the shell at full opacity with an 80-100% pulse.
The restored electricity atlas overlays it at 95%. Seams, electricity and plate
tendrils share one static scarlet CSS tint, retaining their texture and alpha.
BREAK and UNMAKE brighten the tinted layers without washing them white; the existing opening
then fades the electricity as the shell separates. Spell words use one red bubble
anchored to the book owner's head or the desk, with short transform-only shudders.
Audio uses the approved Necronomicon command bank and the shared word deadlines; late clients
skip expired words. Reduced motion keeps static readable text.

Five generated 4-by-4 WebP atlases and a single registered seam overlay supply a deforming opaque black mass with torn
blue edges, tapered dust ribbons, snaking tendrils tinted scarlet in the room, and eight dimensional shell
plates plus eight textured scraps. `scripts/build-prism-art.py` registers frames,
adds transparent gutters and prepares the browser copies offline. The atlas budget
is 16.25 MiB decoded RGBA; sources and prompts are under `assets/design/prism-vfx/`.
The sphere's changing silhouette and internal turbulence replace the rigid CSS
disc and spinning ring. Finite stepped transform animations seek the server clock.
The eight plates open to authored unequal distances clear of Gruk and the braziers,
with scarlet tethers behind them, then spiral inward at 4.6 seconds under the existing
450-ms pale flash. A single small canvas bends the existing energy atlas along eight
independently phased curves. Each plate and its tether share a server-time position,
so both ends remain attached while the strands tighten and the plates are swallowed.
Drawing is capped at 30 fps, uses no per-frame layout reads, ends at 4.65 seconds,
and stops on cleanup, hidden tabs or reduced motion. Its backing store is at most
480 by 480 pixels; no new artwork downloads are needed. The energy atlas is resolved
by filename rather than a numeric index. The final contraction and accelerating surge retain the same
15-second deadline. Hidden/reduced-motion fallbacks remain static and readable.

Four lanterns lean toward the sphere; both flames bend before lights-out. One
420-ms room translation supplies the impact without moving the HUD. Twenty animated
dust ribbons follow staggered, curved, accelerating paths; seventy-two textured scraps and at most eight existing loose floor/desk
props use precomputed transform/opacity paths, independent of audience size. The
props are cloned and their originals hidden only locally; wall stains stay fixed,
and cleanup restores visibility. SQL still owns clutter lifetime. There is no
particle simulation or animated blur. Extra ribbons and scraps
arrive late to sustain the devouring surge; scraps are darkened and desaturated
to match the room. Ordinary nameplates hide at destruction entry. The winner and
possessed labels retain their separate gold/crown and scarlet/rune treatments until evacuation.
All loops end before the final blackout; reduced motion omits
the moving effects, shake and flash.

Escaping characters recoil, lift slightly, bob toward four nearby aisle lanes and
accelerate out. Foreground characters leave first; lower sprite edges stay clipped
until reaching the aisle. Deterministic timing varies from 3.18 to 3.62 seconds; twelve-person
cohorts start at 6.5 seconds with small individual delays. Sprites and debris are
removed when their animations finish, and late arrivals skip completed paths.
All hundred characters finish before 13 seconds. Cleanup cancels animations and
restores the room; the base auction background remains unchanged and lossless.
Gruk says “Oh, that bad. EVERY ORC FOR THEMSELF! Gruk outta here!”
as one performance with two 350-ms pauses, now starting at 5.8 seconds. He ducks at 9.8 seconds, leaving time for the departure line
to finish without delaying the audience or the server's 15-second finale.
Both normal flare layers and the Prism-bent flame bed use cell-wrapper edge masks.
The stronger lower fade reaches transparency before the crop boundary while the
hot base remains anchored to the bowl. The mask never moves with the atlas.

`render-prism-audio.py` builds the 15-second stereo storm bed, then calls
`render-prism-roar-previews.cjs --apply` to mix a rising, stereo-moving wind howl
and the approved Reality ripper ending into the same file, with no extra runtime source.
The ending starts at 10.7 seconds and stays audible until the final 80-ms fade.
It contains no dialogue, seal strain or shutter sound. The browser preloads it
only for Prism, decodes once through the existing AudioContext and seeks the
server elapsed time. Its independent gain is not ducked by speech. Muting and
hidden tabs stop it; resuming seeks rather than replaying the impact. Audio is
independent of reduced-motion preference. The existing voice importer prepares
caption-matched opening/panic lines separately.

Normal completion and stale visits share a full-viewport black handoff before
navigation; cleanup never exposes the lit room during that handoff. The aftermath
reveal waits until at least two seconds from navigation start, with document and
artwork loading counted toward that quiet beat rather than followed by it. The shop's
early head script covers first paint, decodes `shop-aftermath.webp` with a bounded
four-second wait, then reveals the damaged unlit room and two aligned 768px Gruk
poses. `shop-aftermath.js` owns this local epilogue: subtle breathing, an exhausted
rest pose and a cheerful speaking face switch instantly on the same continuously
breathing wrapper. Both images decode before a swap and retain their own opacity
layers; a slow decode keeps the current face rather than showing an empty frame.
The original title stays hidden;
the default shop counter keeps its artwork, size and shadow in front of Gruk.
Normal shop Gruk and the aftermath pose share a 5.6-second CSS breathing cycle.
Independent scale preserves normal Gruk's responsive framing and keeps the body
and foreground hands synchronized. The closed shutter pauses normal breathing;
reduced motion disables both versions.
In desktop/laptop windows, each shop speech bubble follows its portrait's displayed
scale. Compact title widths and a 220px minimum normal-shop scene keep the plaque
above the counter. The normal and seated poses use separate offsets, with up to
32px of extra leftward clearance around Gruk's face in compact layouts. The bubble
may overlap blank parchment at its right edge while leaving title and tagline
lettering clear. The shared tail overlaps the oval proportionally
so its join stays filled when the bubble changes size.
After the opening, four questions and an exit appear automatically. The menu stays
visible during replies and farewell; answered questions remain dimmed and disabled.
Four answers, explicit exit or 45 seconds idle trigger the farewell. Speech and
hidden tabs suspend the idle timer. "What happened?" is one answer in three beats:
the existing event/paperwork joke, the explanation naming the possessed character,
then the separate no-cursed-books punchline. A one-use, cue-matched session handoff carries the frozen caster name
from the result, including late visits; textContent and the local shop voice handle
it without HTML interpolation or a new audio service. The existing
`shop-shutter.js` then supplies the same 1.915-second descent, landing shake and
recording, followed by the notice. The unchanged "Somewhere else. Not today."
caption uses exactly one sound per word from the existing voice bank. Lower,
softer held notes and a longer sentence break retain its roughly 4.2-second tired
delivery. Farewell timing uses that same voice plan's duration. Page exit stops
voice and invalidates callbacks.
The shared controller respects mute, primes audio on the first shop interaction
and attempts to restore this tab's audio unlock. Closure allows up to one second
for decoding and audio-context resume, then schedules the unchanged animation
and recording together. Missing or blocked audio falls back to silent closure;
returning to the tab restores the unmuted gain without replaying a missed slam.
Reduced motion uses a shorter
dissolve and instant closure with only the recording's impact and tail after a brief view.
The shutter notice says shopping is suspended following **the event**. The
parchment retains normal search/category controls, plus Talk to Gruk until closure. Fifteen damaged
stock cards use artwork from `gruk/shop_aftermath.py` and authoritative SQL names,
categories and prices, with the usual responsive grid and disabled red Not for sale buttons.
Their inert HTML template is mounted only on aftermath visits, so normal visits
download no damaged artwork. Below-fold WebPs load lazily. Cards have no product
links or purchase forms; inventory and cart data remain unchanged. Search/category
filters operate locally in this one-visit view, so filtering never reopens the shop
or replays its shutter. There is no extra Loot callout or damage caption.
Refresh consumes the one-visit marker as before.

The finale holds Gruk's shocked pose through his departure speech until the hide
cue, including late arrivals. Ordinary shocked reactions still return to idle.
Sale-flare glow uses explicit radial bounds with transparent edges, avoiding the
bottom cutoff of the old off-centre gradient; the flame atlas masks remain intact.

Auction releases refresh content using `--current-event` through privileged setup
with writers stopped. This requires exactly one open event and preserves existing
lineup flags and order. Rollback does not call the new importer in an older image.
Character lines are replaced together with their item in the same import transaction.
Migration 8 adds presentation fields and the dialogue table, seeding missing items
without overwriting existing catalogue entries or participation.

To apply the file order to an existing event without changing item content:

```sh
docker compose exec -T app python -m gruk.database.auction_catalogue --event 1 --reorder-only
```

Every listed item must already belong to that event. Unlisted entries retain
their relative order after the listed items; IDs and enabled flags stay intact.
The transaction moves positions above the occupied range before assigning the
final order, avoiding collisions with the unique event/position constraint.
Failure rolls back both steps. This explicit developer command requires no
schema migration and does not run on restart. The administrator preview and
future live rotation share these SQL positions rather than separate browser lists.

Presentation runs Gruk's introduction, then his pitch after 8.5 seconds. A talking
collectible replies 6.5 seconds later and cycles its reply/idle lines every 11
seconds in a separate bubble, hiding Gruk's bubble to keep the stage readable.
Talking-item bubbles anchor their lower-left pointer beside a registered mouth
position on the resting sprite. Replies grow upward as text wraps; resizing
recalculates the mouth position without changing Gruk's separate bubble layout.
Hidden tabs suspend this timer; returning resumes it. Bid/sold lines do not play
in the idle cycle; the explicit Wabbajack and dragon previews use their sold lines
without creating a sale. SQL remains the source of dialogue; browser code
uses textContent and does not interpret lines as HTML or grant funds.
Ronni's three head poses share the lower 70% of the left sprite, keeping her hands,
dress, porcelain feet and tabletop-fitting fur stationary. `auction-ronni.js`
turns through the angled middle pose in two 140ms steps in both showcase and live
rooms. New requests cancel unfinished turns; missing images retain a loaded pose.
Reduced motion keeps automatic poses still and manual selections immediate.
Administrators can compare all three poses. Her stable SQL slug remains
`ronni-the-witch` despite the display
name **Ronni, Talking Doll**.

The seven-orb summon is an administrator-only local presentation preview using
the same cancellable timer as the item dialogue. Its two `sold` lines come from
the catalogue's existing dialogue table; it never runs in the ordinary idle
cycle. `wish-summon-backdrop` sits after the room background and before Gruk's
injected layer and desk mask. The transparent dragon is masked to the rear stage,
with a separate golden pulse and dim background. Orb animations pause while
charged. At 2s Gruk looks shocked; at 4s he wishes for orange juice. At 6s a
glass with a paper umbrella appears in a golden puff at desktop (724,300), the
dragon softens and drifts upward into three fading smoke wisps, and the orbs
flare gold. The wisps reuse the Necronomicon's sixteen-frame atlas behind the
host and props, disappearing within 2.2 seconds. At 6.5s seven temporary atlas
copies rebound rapidly within the visible room for about 2.75 seconds, leaving
delayed golden light trails and brief impact sparks. Constant-speed paths are
precomputed for Web Animations; no physics loop or dependency is needed.
During scattering, seated NPCs and customers sink behind their bench fronts,
with a short stagger and paired nameplate fade. One shared animation start time
survives roster/label updates; it suppresses idle, cheer and annoyed-winner motion
until the 2.75-second flight window ends, then restores everyone over 300ms.
Gruk remains at his desk. Reset, hiding, navigation and reduced motion cancel
the duck, and reconnect never replays it. Both live sales and the preview use it.
At 7s Gruk reaches left, holds his drink at 7.45s, and returns it at 9.25s.
Two registered poses and the three-quarters-full prop variant provide the sip;
the desk glass and its shadow are hidden while he holds it. At 9.25s temporary
effects are removed and Gruk delivers his dismissive delivery line. At 12.25s the
preview is complete: the partly filled drink and final line remain, and the
original orbs stay hidden until reset. The prop persists only within this page;
future event-wide persistence belongs with confirmed live settlement. Reset, page
exit, tab hiding and motion-preference changes cancel the timer and audio.
Reset also cancels Web Animations and removes all temporary orb copies.
Reduced motion keeps short static fades without scattering or puff particles.
Four isolated effects from `delay-orc` play at their visual cues: charging at
0s, a non-vocal arrival rumble at 2s, juice puff at 6s, and Solar torrent with
crashes at 6.5s. The 2.8s scatter recording plays at 2.8/2.75 speed to fit the
shorter flights; all effects stop before the closing line. This ordinary showcase
has no Gruk or dragon voice layers; the live SQL auction adds them as described below. The four effects share mute and cancellation, and a
missing or blocked clip leaves the visuals running. Source hashes and settings
are in `assets/audio/wish-dragon-source.json`.
Missing dragon, glass or drinking-pose artwork, or missing
catalogue dialogue disables the preview with a status message; blocked audio
does not prevent the visuals. No sale API, settlement or replay tracking is
implemented here; future confirmed sales need event-ID deduplication separately.

Demon Fruit keeps the stable SQL slug `devil-fruit` so imports preserve its item ID
and event links. Its artwork is `demon-fruit.png`; existing installations apply
this catalogue update explicitly with the import command above.
It uses the seated presentation with a contact shadow, displayed at 57.75%
of its 100-source-pixel catalogue height while retaining its tabletop contact. Its `Gruk` speaker lines reuse his existing bubble: introduction,
pitch, then idle. Other speaking items retain their separate bubbles. Only `reply`
and `idle` cues cycle automatically; the fruit's `sold` line remains reserved for
confirmed settlement. Explicit gag previews can rehearse other items' sold lines
without recording a sale. Catalogue additions use the existing transactional import.

Necronomicon reuses the floating item and ordered dialogue flow at 57.5% of its
110-source-pixel catalogue height, anchored just above the table. A square artwork
wrapper tilts the book five degrees while the existing outer layer handles its
gentle hover. Only a feathered mouth region from the speaking sprite overlays
the resting artwork, keeping the outline fixed. A transparent sixteen-frame black
smoke atlas curls behind the cover at 2.4s per loop. A second mirrored use of the
same atlas softly favours the right side at 0.3 opacity, with a 3.1s loop and -1.2s
phase offset. Explicit layer ordering keeps both cover and mouth above the smoke.
Halfway through the closing tomb threat's recording, Gruk holds the existing
`duck-a` frightened pose above the desk. Clearing or replacing the line releases
the pose; cancelled speech never triggers a late reaction.
It shares the book's hover/tilt, pauses with
the room and shows a dim static frame for reduced motion. Each reply starts a three-second
speaking burst; reduced motion holds a static speaking expression and hidden
tabs pause the animation. Its item bubble uses deep dusty-red parchment and dark burgundy
text with the same tail geometry. A missing speaking sprite leaves the base
book and dialogue usable. The bid taunt is stored but reserved for a future
server-confirmed low bid; it is not part of the idle preview. No schema change.

Wabbajack uses the same floating catalogue presentation, with a five-degree
tilt and a transparent sixteen-frame violet magic atlas, using the fire sprite
playback pattern. Its admin-only preview charges the staff, then plays a large
purple explosion directly over Gruk. The sheep swap occurs 400ms into the 1.2s
blast, under its dense middle frames. Sheep hooves register to source y=300,
centred on the shared desk anchor x=783 and rendered in front of the desk mask.
A feathered mouth patch animates for 1.5s on each sheep line, preserving the
body and hoof positions. The return uses the same explosion and covered swap.
The sheep layer hides Gruk's normal layer temporarily; his name and speech anchor
follow the sheep. Its two `sold` lines are stored with speaker `Gruk` and delivered
through his existing bubble, not a second item bubble. One cancellable timer
sequences all stages and suspends the ordinary pitch. Restore, tab hiding, page
exit or a motion-preference change cancels the preview and restores Gruk.
Reduced motion uses static swaps and speaking poses with no explosion.
The isolated Void hiccup misfire and return clips from `delay-orc` play at 65%
gain through Web Audio, unlocked by the preview click. Their .45s/.12s impact
offsets align to the swaps at .85s/5.9s. Reduced motion skips the suction and
plays the impact at each static swap. The existing persistent mute control,
cancel and hidden-tab handling stop both playing and scheduled sounds. Missing
or blocked audio leaves the visual preview usable. This ordinary preview has no
sheep voice; the live SQL auction adds the approved performances.
Missing required artwork disables the preview. No mutation requests are sent.
Future confirmed sale playback must deduplicate by round and leave normal staff
ownership/charges unchanged; the preview does not implement settlement.

The seven-orb set is one `auction_item` and one event-lineup entry. Its transparent
catalogue image also supplies seven CSS sprite crops: the four-star orb stays in
the centre while six wrappers orbit, counter-rotating the artwork to keep the
stars upright. This slug-specific presentation needs no additional SQL columns.
Orbiting and sparkles pause with the room and stop for reduced-motion preferences.
In a live wish-orb sale, Gruk points toward the winner's seated side during
"Gruk get those to you. Eventually." The pointing pose starts one second into
the closing line, after "Mmmm, tasty", and lasts through its reading budget.
Host wins or winners without a present seat keep his waiting pose. These timers
cancel with the surrounding sequence; reconnect and reduced motion do not replay it.

The Holy Grail reuses seated presentation to stay stationary on the table. A shallow
view into the bowl reveals the inner back rim, matching the tabletop angle. Its
sprite's foot registers at 96% of its height. CSS scales it to 85% of the catalogue
height and anchors it at source (946,318), on the tabletop oval. An ivory-gold halo
gently pulses behind the cup, with luminous edges and four rising motes. Hidden
tabs pause these effects; reduced motion keeps a static glow and hides the motes.
The existing catalogue import adds it without a schema change.

Suspiciously Affectionate Cube uses the same seated presentation and catalogue
import. CSS scales it to 80% of its catalogue height, leaving cloth visible around
the base. Its sprite base registers at 92% of the image height to the tabletop
at source (946,317), slightly back from the cloth's front edge. Its nearly eye-level
view keeps the right side visible with minimal top; a soft CSS contact shadow grounds
the base. A square CSS overlay pulses softly over the front and right heart
panels and moves with the artwork. Every five seconds a shared CSS wrapper rocks
three degrees, hops 6% of its height, then settles with a small wobble. Its shadow
stays on the cloth and softens during the hop. Hidden tabs pause these animations;
reduced motion keeps the cube and glow static. It has no separate speaker or
special ownership rules.

Big Friendly Greeting Device uses floating presentation at 120 source-room
pixels scaled to 85% in CSS, reusing Thundergrumble's gentle levitation. The horizontal sprite's
transparent lower margin leaves it hovering above the table. A square CSS overlay
registers to the green muzzle and side strip, moving with the artwork. Both hover
and glow pause with the room and become static for reduced motion. Its metadata
and Gruk lines use the existing catalogue; no schema change is needed.

Unobtainium uses the same floating presentation at 120 source-room pixels scaled
to 60% in CSS, with a blue shimmer and a low hover just above the tablecloth.
The BFG retains its original centre; Unobtainium sits lower over the table.
Its admin-only disappearance/restore control changes local
artwork classes and preview dialogue, suspending the ordinary pitch timer while
vanished. At the .60-second disappearance, the shared Gruk controller shows
the registered shocked sprite for 2.6 seconds, then returns to waiting. The speech
bubble remains visible during the buildup, hides when the ore vanishes, and stays
hidden through shock; a pose-change event reveals
the reaction line when he returns to waiting. Reduced
motion uses an immediate static pose; restore or tab hiding cancels pending
reactions. It sends no mutation request and writes no bids, balances, awards or catalogue
state. Reduced motion hides the item immediately; restore resumes the introduction
and pitch. No settlement fields are added before live rounds exist. The auction
plan specifies the future server-owned vanished outcome with zero charged.
The original synthesized `unobtainium-vanish.wav` starts on the preview click;
its .60-second electrical crack aligns with a bright white flash as the ore
disappears, followed by a brief crackling tail. Reduced motion suppresses the flash and starts audio at the impact. The
preview sound button shares `gruk-auction-muted` with the shop; restore, mute,
page exit or tab hiding stops the sound. Missing/blocked audio leaves the effect
usable. Regenerate the WAV with `node scripts/generate-unobtainium-audio.cjs`.

For live bidding, add an `auction_round` referencing event/item and an `auction_bid`
referencing round/participant. Each repeated appearance gets a new round ID. Store
the final bidder, offer, actual charge and outcome on the round; Loot can join
normal sold outcomes to the item rather than maintaining a second winnings copy.
Unobtainium's vanished receipt grants no ownership. A short settlement
transaction must check the deadline/status, apply the item's settlement behavior
(normally deduct the winner's balance) and save the final outcome exactly once,
rolling back together on failure. Bid concurrency,
NPC identity, item snapshots and round control must be implemented and tested
before enabling bidding. These auction collectibles do not use shop shipment stock.

## Auction implementation and SQL contracts

The SQL auction is the only bidding engine, behind `gruk/routes/auction_live.py`.
The local class demo runs the production SQL/web/scheduler/renderer topology with
restricted `gruk_app`, `gruk_scheduler` and `gruk_renderer` logins in an isolated
database. Use `node scripts/rehearse-auction-production.cjs demo`; the same backend
runs at gruk.bid. The basic `scripts/run-sql-auction.py` server is retained for
development and HTTP/restart tests, with an in-process scheduler and inline deeds.
Shop/showcase mode remains available for shop and artwork development. Unsupported
backend values fail at startup; SQL failures never select another engine.

Preserve existing participation, the [round rules](auction-plan.md#round-rules-for-sql-completion),
and the following ordinary function/dictionary boundary. Keep explicit SQL and
short transactions; no ORM, new migration framework or external queue is needed.
The [live SQL delivery plan](auction-plan.md#live-sql-goal-and-completion-boundary)
defines implementation order, schema decisions, production supervision, acceptance
and authorized activation. The contracts below describe the implemented SQL backend. Contribution attribution
is maintained in [Provenance](PROVENANCE.md).

Keenan owns and reviews the auction SQL; Codex assisted with implementation and
verification. Retain accurate contribution attribution. The SQL backend is deployed;
current verification and classroom capacity limitations are recorded in [hosting](hosting.md#current-verification).

### Current SQL readiness

The shop expansion is implemented in the catalogue/seed/import code: fifteen
active products and fourteen Past Stock records with icons. It is separate from
auction delivery; do not repeat that integration or reset shop data.
This describes repository support, not verification of a deployed database.

SQL implements NPC bidding/funding, Karr counters, host grants, private patron
recovery, durable shared presentation and background deed jobs. Keep focused
human-only fixtures alongside NPC tests to isolate transaction failures.

Schema 11 and `auction_catalogue.py` persist `deed`, `npc_interest` and
`unsold_comment`. The showcase reader returns them when the columns exist and
keeps older showcase databases usable until their explicitly approved upgrade.
Live SQL requires the current schema and snapshots the content when a round
starts. Sold ownership is saved atomically with the charge in `auction_award`;
legacy sales are backfilled without another debit. Private deed HTML and the
existing image renderer work locally; production uses the separate SQL job queue.
Existing databases require an explicit catalogue import for
new content fields; setup never overwrites their edits. Do not add migrations for
individual images or dialogue.

Schema 14 adds typed `auction_npc_round` policy/timing/counter state and
`auction_npc_cap` personal limits. Round leaders and bids distinguish customer and
NPC foreign keys with exclusive-owner checks. No NPC has a customer account or
login. A sold NPC award records its owner and charge but creates no private deed
or customer Loot. Snapshot policy and actual funding adjustments commit with
round creation; higher balances and original allowances remain unchanged.
Fresh setup selects Hard difficulty, crowd scaling and round funding. Existing
room settings remain unchanged; an already open legacy round finishes without
inventing NPC opportunities during migration.

`sql_npcs.py` reuses `npc_policy.py` under the shared room write lock. Every due
opportunity advances its saved attempt/next time even on a pass. An opportunity
older than its response interval is skipped; recovery never catches up in a burst.
Karr's single chance commits with the accepted human bid/receipt, stores its
trigger/amount/due time, and expires one second after that due time. Any newer
accepted offer cancels the pending counter. Accepted counters save the eight-second
event cooldown and never extend bidding. Every offer rechecks human presence,
NPC eligibility/funds, the quiet interval and the live NPC/human rivalry ratio.

`tests/test_auction_sql.py` exercises disposable SQL,
including real HTTP/scheduler process termination and restart, response loss
after commit, roster privacy, event/account Loot notice isolation, immutable
catalogue/award snapshots and atomic rollback when award insertion fails. The
broader `test_auction_sql_handoff.py` runs against a concrete fixture
factory. `test_auction_gifts.py` covers gift concurrency,
rollback, immutable content, explicit award/round namespaces, HTTP ownership and
restart recovery. `test_auction_npcs.py` covers funding, ordinary
offers, Karr, crowd policy, finite funds, restrictions and actual process recovery.
`test_auction_patron_sql.py` covers private decisions, concurrent
delivery, rollback, eligibility, pity/cooldown, reset and retry-safe host tests.
`test_auction_presentation_sql.py` covers shared speech, rollback,
bounded crowd state, all ten sold/unsold outcomes, finale closure/re-entry and juice
after human/NPC wins. Deed-job checks additionally cover private ownership, queue
bounds, atomic award rollback, duplicate claims, expired leases, retries and cache
recovery. Skipped tests and simulation results are not durability evidence. See the delivery plan's
[current evidence](auction-plan.md#current-verification-evidence) for the verified
baseline and remaining production blockers.

### SQL demo walkthrough

Use two customer browser profiles and the private Gruk account on the same SQL
auction. Turn NPC difficulty Off for the first sale so its money trail is easy to
explain, then restore Hard to demonstrate NPC competition. Use fictional ears.

1. **Identity and joins:** `customer.customerId` owns the event's
   `auction_participant` row. The public username is display text. Room reads join
   participation to the account and active presence; only the current customer
   receives their balance unless the server verifies Gruk's administrator role.
2. **Concurrent bids:** in `sql_backend.py`, every writer acquires the room lock
   first. A bid checks the active round, SQL UTC deadline, identity, eligibility,
   balance and minimum offer inside that transaction. Have both customers raise
   the same offer: only one can become the new leader at that price.
3. **Retries:** `auction_request_receipt` ties a request ID and payload to its
   original result. Retrying that request returns the saved result; changing its
   payload is rejected. The bid, leader update and receipt commit together.
4. **Settlement:** the scheduler's short transaction debits the winning balance,
   saves the round result and inserts one immutable `auction_award`. A failure
   rolls everything back. Read the winning customer's Loot, reload and reconnect:
   the same award remains and the balance is not debited again. Unobtainium saves
   a vanished outcome with no charge or collectible deed.
5. **Ownership:** award IDs and round IDs are separate namespaces. Private Loot
   and deed routes check the signed-in customer against the award's owner, even
   when the image is already cached. Changing a username or catalogue description
   does not rewrite the saved award snapshot.
6. **Background work:** SQL stores scheduler health, NPC opportunities, patron
   decisions and deed jobs. A separate renderer claims up to three leased jobs and writes
   a derived image. Its SQL role cannot change balances or ownership. Bidding
   does not wait for image rendering; saved deed text remains available.
7. **Recovery:** stop writers before maintenance and restart the exact image with
   both background workers. Demo publishing uses `--skip-backup`; database backup
   and restoration drills are optional. Restoring an older image does not restore
   an older schema. A deliberate maintenance reset can discard demo records;
   worker recovery never resets balances or ownership automatically.

The deadline is checked when SQL validates the bid under the lock. Clicking just
before zero does not reserve acceptance while a request waits in transit or for
another transaction. Keep that limitation in the spoken demo.

### Storefront Gruk speech

`scripts/import-shop-voice.cjs` copies the sixteen approved Delay Orc samples and
its shared planner, verifying their hashes against the selected auction Gruk bank.
The workshop is not needed at runtime. `shop-voice.js` preloads samples through
four bounded requests, unlocks Web Audio on user interaction, and assembles one
24 kHz mono buffer for the current caption using the same 60% intention settings,
interpolation and peak bound as the auction exporter. Public names stay local;
the planner bounds text to 240 characters. All idle lines, product pitches,
conversation and server-provided entrance replies use this path without separate
audio exports for every possible name.

The storefront bubble stays hidden until 500 ms after a pointer press or Enter/Space activation;
hover, focus and idle timers cannot start it. Navigation/search/category actions
skip the opening; submitting, hiding or leaving the page cancels pending startup.
Talk to Gruk and other deliberate replies cancel the delay and respond immediately.
An ordinary gesture then reveals and voices the
initial greeting (or the return-to-auction hint). Reserve at least five seconds,
or the planned greeting duration plus one second, before product pitches may
replace it. Product pitches also wait while any current voice is playing.
Deliberate conversation and entrance replies retain priority. Without JavaScript,
the initial caption remains visible through a noscript fallback.

New dialogue replaces the previous voice. Mute, a hidden page, navigation and
shutter closure cancel it. Unmuting does not replay an old line. A first gesture
waits for its AudioContext unlock, but a load more than 700 ms late is skipped.
Shop and live-auction speaker buttons show a red slash until audio unlocks or
while explicitly muted. Only explicit mute/unmute choices are saved; an ordinary
gesture never clears a saved mute. Clicking a slashed button enables sound, and
context-state events keep the icon, tooltip and accessible label synchronized.
Successful audio unlock is remembered in sessionStorage for this tab. Shop and
auction pages try to resume it on subsequent navigation or reload, while honoring
the saved mute preference. The browser may still require a new gesture; a pending
or blocked resume keeps the slashed icon until the context is running.
Legacy `#gruk-quote` links return to the top of the shop, including same-page links;
ordinary Back/Forward navigation retains the browser's scroll restoration.
Missing audio preserves captions and controls. Reduced motion keeps deliberate
speech while suppressing decorative quote cycling. The existing entrance reading
pause includes the planned welcome/rejection duration plus 300 ms, capped at
12 seconds, before the shutter closes. This changes no server identity, allowance,
rate limits or auction bidding deadlines. SQL integration remains part of the
remaining implementation scope.

### Dynamic ownership deeds

All ten collectible items have a `deed` object in `gruk/database/auction-catalogue.json`:
`template`, preserved `artwork`, `title`, `subtitle`, `origin`, `contents`, and `care`.
The catalogue loader validates bounded text and local assets. SQL saves that
content in the round and award snapshots, with a unique `GRUK-` deed identity. The winner's saved display name, charge, UTC settlement date,
and round number supply the variable fields. Retries and room resets keep that
result; later catalogue or account-name edits do not rewrite it. Dedicated artwork,
fonts, and template files must be retained unchanged once used by saved awards.
Unobtainium has no deed because its vanished result never transfers ownership.
The wish-orb deed also snapshots an optional bounded `delivery` object (`status`,
`stamp`, `arrangement`, `note`). Its art is raised to leave room for a hand-drawn
dark, four-pixel ink loop around the retrieval assurance and Gruk's delivery promise.
The former "Retrieval pending" label is omitted from rendered and accessible views;
saved delivery metadata remains compatible. These details appear in the PNG,
both WebP sizes and accessible page text; they are souvenir copy, not shipment state.
Compact-template artwork is centered below the ownership panel, in the left
column beside WHAT YOU GET. Narrow weapons
(Thundergrumble and Wabbajack) retain their full-height art-column placement.

`gruk/auction/deeds.py` uses Pillow and bundled OFL-licensed EB Garamond to render
a 2048 x 3072 PNG download, a full-resolution quality-96 WebP for the deed page,
and a 512 x 768 quality-90 WebP popup/Loot preview. All three use the same
composition and saved fields. Only the small preview is resized; neither WebP
requires an intermediate PNG encode. Quality 96 is high-quality lossy compression,
not WebP's lossless mode. A local sample encoding check measured roughly 2.1 MB
for this full WebP versus 9 MB for PNG; rendering and transfer time still depend
on the host and connection. Keenan's supplied stationery is copied unchanged, with the
crossed-axes wax seal, "Gruk did fancy bits.", and "Gruk Bargaintusk" signature,
without a proprietor tagline. Three ownership rows leave the unique deed reference
centered in the full live deed footer, with larger type fitted to the complete
reference; the UTC date reads "December 3, 2026". The PNG and accessible
screen-reader HTML text use the same saved fields. Section paragraphs start a fixed distance
below their ribbons and share their horizontal center; the sword is centered in
its art column. Names
are wrapped and fitted, never truncated. If a name uses glyphs absent from the
bundled font, PNG rendering returns an explicit `deed_font` error instead of
silently substituting boxes; the full Unicode HTML text remains available to assistive technology.

`GET /auction/live/winnings/<round_id>/deed` authorizes the current owner before
showing the full image with screen-reader text. Its top row has a Loot back arrow
and centered Download PNG action, without a visible title, simulation caption or
text disclosure. Only explicit host samples carry a SAMPLE - NOT AN AWARD watermark. Live results, Winnings
and deeds omit classroom/fictional-currency captions. Renderer source hashing
invalidates derived deed images when this copy changes; saved awards are intact.
The `/deed-full.webp` route serves the full-page image; `/deed.png` supplies the export.
`?download=1` changes its disposition, not its content or ownership. Input query
parameters cannot override the name, price, copy, or file paths. The popup uses
`/deed.webp`, with the same owner checks and rendering limits; it stays inline.
Responses remain
`no-store`; a two-entry process-local render cache, keyed by saved fields and
output variant (small WebP, full WebP, or PNG), never bypasses authentication.
Basic local SQL rendering permits two simultaneous jobs **per process**.
Production SQL always uses the separate renderer below; Gunicorn never runs
Pillow. Production image-request counters are SQL-shared: full-page images and
PNG exports share 12 per browser and 1,200 per network per minute; small previews
have a separate 60/6,000 allowance. Both count retries and retain the general
guard before SQL. Pending jobs return 503 with Retry-After: one second for up to
three queued jobs, otherwise three seconds for previews or four for exports.
This expected preparation response is distinguished in capacity reports
from unexpected API failures. Current release evidence and its classroom/device limits are recorded in the auction plan.
Rendering failures never change settlement or create another charge.

The saved `deed.template` selects one of two allowlisted renderer layouts and
versioned PNG backgrounds. `royal-parchment-v1` retains its original placement,
including the wish-orb delivery notes. `royal-parchment-compact-v1` centres the
title/subtitle and ownership frame across the page. Both layouts share reference
baselines at y=365 for one-line titles and y=453 for subtitles; descenders no longer
shift the whole heading upward. Font fitting remains bounded, with wrapped text
centred in its frame. Its visible-alpha artwork
normally fits a 260 by 340 reference-pixel box centred at (230, 960), beside WHAT YOU GET.
Artwork-specific display tuning enlarges Ronni by 12% and rotates the BFG a lossless
90 degrees clockwise, then mirrors it horizontally so its handle faces right,
inside a 280 by 400 box. Thundergrumble and Wabbajack use 92%
of their original artwork bounds, retaining their centres. Source item PNGs and
parchment detail stay intact.
It removes the margin note and rejects delivery-note content. The six compact
collectibles opt in explicitly in the catalogue; aspect ratio does not choose
their template. Original-template compact awards still render with the legacy
placement. Both layouts share the same saved copy, font fitting, WebP/PNG output,
authorization and cache key. The original source PNG remains untouched; the compact
background is a separate generated edit recorded in the asset log.

`deed-previews.js` queues visible/nearby Loot images, with at most two requests in
flight per browser. It honors numeric/date Retry-After on 503/429, pauses the whole
gallery during those waits, adds a small random delay, and permits six automatic
attempts before offering manual retry. Ownership failures are not retried. Deed
links remain accessible while images are unavailable. Hidden tabs pause loading;
navigation aborts requests and clears private image data from page memory. Fetched
WebP bytes use in-memory data images permitted by the existing CSP, not persistent
browser storage. No server limit or security policy is weakened.
Four real cold previews were checked with all responses 200 and maximum concurrency
two; browser checks also covered busy/rate-limit retries, authentication failure,
manual retry, and navigation cleanup. This resolves the four-image gallery defect,
but is not a server-wide queue or classroom-capacity verification.
The host-only `/auction/live/deeds/sample` page uses explicit sample data, creates
no award, and links from Auction controls. Sample exports say SAMPLE - NOT AN AWARD; saved awards use their durable ownership. All ten collectibles have deeds; historical awards without saved
deed content retain inline image previews. Vanished/unsold outcomes never receive
ownership deeds. PDF export remains optional future work.

The winner's result popup displays the private WebP during the existing shared
result interval, with a PNG download and an Open full deed link opening a new tab.
During the preceding celebration, the winner's browser schedules that WebP request
for one second before the server's results deadline, after ownership is settled.
It decodes a detached image and moves that same element into the popup, avoiding
a second request despite `no-store`. The popup still opens on its normal state
update; slow or failed rendering retains the loading/failure message and deed links.
Only the winner preloads, with at most two page-local previews (result and host
gift), a ten-second image timeout, and cleanup on popup close, identity
change and navigation. Generation changes and hidden pages discard detached preloads
while preserving an attached award preview. Immediate host
gifts and arrivals already in results retain the ordinary loading fallback.
An owned sold-item popup stays open until its recipient closes it, including across
round changes. The auction keeps its shared schedule behind the dialog; the
countdown is omitted from the owned popup. Its download and full-deed links share
one row, and all auction dialog buttons use the brown-and-gold control theme. Later
result dialogs cannot replace the open award. Observer, unsold, and vanished
popups still close when their result interval ends. Loot's attention pulse
waits for popup closure, including host gifts. The first lasting
glow clears on a Loot visit; subsequent awards only pulse. Failed previews retain
the deed/download links and saved ownership.
Observers see the ordinary item result. Account-change handling clears private
award content and closes dialogs.

`grant_item` is a SQL admin action on the existing CSRF-protected, bounded
action endpoint. It selects an enabled collectible from the server catalogue and
grants it only to the authenticated administrator, ignoring client identity/price.
Unobtainium is rejected. It saves a zero-charge ownership result with
`source=admin_grant`, administrator and request IDs, and returns `award` in the
idempotent receipt. SQL inserts a separate award with a null round ID in the same
transaction as the receipt.
SQL award URLs use the award ID; legacy lot URLs retain their round-to-award mapping.
The current round, balances, phase deadlines, stage effects and lineup are unchanged.
The administrator gets a separate gift popup, labelled in Winnings and Loot.
Room resets preserve gifts; retrying the same request cannot grant twice.

**SQL boundary:** the catalogue importer now persists optional deed content;
rounds and awards save that content with immutable template/artwork references.
Settlement assigns a unique deed identity. `sql_backend.owned_deed(actor, round_id)`
joins authenticated ownership to the saved award, returning the complete result
or `not_owned`/404. Saved awards have no sample watermark. Explicit samples use `sample=true`,
which participates in the renderer cache key. Production SQL uses durable jobs and restricted renderer
grants; local teaching mode retains inline rendering. No PNG blobs or
download-time balance writes are needed.

#### Production deed queue and cache

Schema 18 adds `auction_deed_render`, referencing the immutable award with unique
award/variant rows. A separate filtered index permits one host-only sample job
per variant, without a fake award. Jobs contain status, attempts, lease token and
expiry, derived render key, byte count, bounded error code and timestamps; never
image blobs or browser-supplied paths. The forward migration creates an empty
table and preserves balances, awards, room state and catalogue content.

Human settlement and host gifts admit a preview in their existing transaction.
No rendering or file I/O occurs there. A transaction-owned SQL application lock
serializes admission and claims. Admission uses zero wait; a full/busy queue never
postpones settlement. The renderer recovers missed preview admissions from committed human
awards every five seconds when idle and every quarter-second during a burst.
At most 192 jobs are pending/working, enough for the 144-preview/36-download
classroom burst without repeated overflow admission. Rendering concurrency stays
at three; retained terminal metadata is at most three rows per award plus three
sample rows. Automatic recovery
does not repeatedly render evicted terminal jobs. An authorized image request
requeues a missing/stale artifact or admits display/PNG work on demand.
Retries for an existing pending/working job use a read-only lookup, leaving
admission available to new requests and the renderer. Claims may wait up to
250 ms for admission traffic, preventing idle children during a burst; financial
admission still uses zero wait. Each claim batch expires leases, checks the three-job
ceiling and assigns distinct tokens to available children in one SQL batch. It
returns immutable award snapshots with the jobs, avoiding a second connection per
render. Preview recovery also batches
its capacity check and insertion.

SQL permits three active leases across all workers, including accidental duplicate
renderer services. Claims prefer previews over display/PNG, expire after 30 seconds
and stop after three failed attempts. Three reusable child processes have a
20-second per-job timeout and environments stripped of SQL/app credentials.
A failed/timed-out child is replaced; each child is recycled after 256 jobs.
Unsupported name glyphs remain a permanent image error
with accessible saved text; other terminal failures require a request after a
60-second cooldown. Every publish checks the current unexpired lease token.
Late workers cannot publish, complete a replacement job, or change money.
Completion locks only the claimed job row while checking its lease and publishing.
It does not compete for the nonblocking admission lock: gallery requests previously
could make a completed render discard its output and leave the slot occupied until
the 30-second lease expired. Admission and settlement still never wait for that lock.

The renderer writes to a private named volume; web workers mount it read-only.
Keys hash saved deed fields, variant, renderer source, preserved artwork/fonts
and the dependency lock. Source/style changes invalidate images without schema
versions for artwork. Files are written to a token-specific temporary name and
atomically renamed before readiness is committed. Crashes leave either a complete
unreferenced artifact or a recoverable job, never a partially served image.
Each file is limited to 16 MiB; eviction reserves three maximum-sized in-flight
files within a 512 MiB/256-file cache and removes expired temporary files.
Only derived filenames are removed.
Award/source history remains intact. Every image response rechecks current
ownership (or administrator status for the sample), including cache hits, and
retains `Cache-Control: no-store`. Open file handles survive Linux cache eviction.
Saved-award image authorization joins the active customer directly to their
immutable award. It does not acquire the current room lock or require current
event participation; foreign ownership and deactivated accounts still fail.

Production Compose runs `gruk.auction.deed_worker run` as non-root with restricted
`gruk_renderer` SQL credentials. It can read saved human awards and manage jobs;
it cannot read passwords or change accounts, bids, balances, ownership or catalogue.
Its health check combines a worker heartbeat with SQL access. Renderer failure
degrades images/text fallback without shutting down bidding. Release records pin
web, scheduler and renderer images and stop all three before backup/migration.
The supervisor waits for child completion, waking at least every 250 ms, rather
than polling SQL every 20 ms while other children render.

The image build compiles the nine public deed layouts at full and preview sizes
as uncompressed BMP backgrounds, avoiding repeated PNG decompression during a burst.
No account names or awards enter these layers. Each child keeps two layouts and
two personalized outputs in memory; custom saved content is painted on demand.
Only ownership/date/price/deed-ID regions are redrawn and resampled. PNG pixels
and metadata remain unchanged with faster lossless encoding; preview WebP retains
quality 90 at thumbnail resolution with the faster encoder setting. Full-page
WebP remains 2048 x 3072 at quality 96.

Production and the disposable topology allocate 768 MiB each to web and renderer.
Current SQL/web/scheduler/renderer/tunnel ceilings total 6,528 MiB.
Local capacity checks share logical CPUs 0-3, matching the upgraded four-CPU/8-GB
host budget. Container limits and local results do not establish actual host capacity.

The origin uses Gunicorn 27.0.1 with two workers, 64 threads each, 512 connections
per worker. The 120-second keepalive passes a same-socket reuse check
after three idle seconds. This verifies configuration behavior, not the cause of
live resets or a capacity improvement. Version 23 could stop reading accepted sockets when
a burst reached the connection cap, leaving a worker spinning despite low SQL
latency. The capped-connection regression sends delayed headers to every accepted
socket; it fails on 23 and passes on 27.0.1. Keep this regression and the mixed
gallery/bidding check when changing the server version or connection settings.
The optional Gunicorn control socket is disabled; Docker handles service control
and the non-root runtime filesystem remains read-only.
Before accepting traffic, each SQL-mode web worker primes its existing ODBC pool
with one session per request thread and hashes the public deed revision once.
This moves initial SQL login cost and duplicate concurrent artwork hashing out of
the first gallery burst. Sessions remain idle-pooled for ten minutes; a later
pool expiry or SQL restart still requires fresh logins. Authentication strength
and connection/session reset behavior are unchanged.
Loot closes its shop-order connection before reading auction winnings and rendering
the page, so simultaneous galleries do not hold one SQL session while borrowing another.

Loot retains its two-request visible-gallery loader. Previews and PNG downloads
allow six attempts; full-page images allow four. These private requests honor Retry-After
on 503/429, pause new attempts while hidden and cancel on navigation. Full-page
failure reveals the saved deed text and a retry button. PNG links use the same
bounded preparation flow before downloading; no persistent browser image cache
is introduced. Authentication/ownership failures are never automatically retried.
Queued or working full-size images return a four-second retry delay. PNG downloads
allow enough bounded attempts to survive short initial delays followed by a busy
cold queue; duplicate requests still share one render job and the export rate limit.
Pending previews retry after two seconds and working previews after one second,
so a ready thumbnail does not wait through a longer export-oriented retry delay.

Disposable SQL checks cover atomic award/job rollback, concurrent requests and
claims, expired lease fencing, timeout exhaustion/cooldown, cache eviction and
style invalidation, queue pressure, restricted roles and cached account isolation.
Three production browsers verify pending work across renderer/web restarts,
customer bidding and one charge, prepared winner/Loot previews, cold full-size
and PNG retries, sample rendering and cross-account cache denial. Complete
[classroom acceptance](auction-plan.md#classroom-traffic-and-acceptance) and the
live release remain separate gates. Backup restoration is not a demo requirement.

### Adapter contracts

The table specifies the full backend target. Local SQL implements human/NPC
bidding, funding/Karr, private deeds, persisted room lifecycle and audited balance batches;
advancement currently uses the internal `advance` helper rather than the proposed
`advance_round` entry point. Keep fixtures, routes and this contract aligned as
the implementation evolves.
State polls pass the signed session's customer ID and auth version; other requests
pass the authenticated account ID, name and role. SQL rechecks current authorization,
eligibility and funds in the transaction. The adapter supplies no synthetic balance. JSON
cannot select another actor. Internal NPC IDs use `npc:<id>`, never a login.
Keep auction amounts as integer ears; preserve decimal arithmetic in the shop.

| Operation | Inputs from trusted application code | Required result / SQL responsibility |
| --- | --- | --- |
| `get_room_state(actor)` | Trusted actor | Consistent read-only state; no registration, expiry, bids, or settlement during GET. |
| `update_presence(actor, data, session_id)` | `data`: generation, tab_id, visible; server-derived login/session identity | Upsert/remove one 15-second tab lease and return state; aggregate unique eligible humans, not tabs or NPCs. Serialize arrival/wake with room transitions. |
| `perform_action(actor, data)` | generation, request_id, action, action fields below | Dispatch validated bid/admin action; return `{ok: true, request_id, status, state}` plus `bid_id` for accepted bids or `operation_id` for queued controls. A receipt retry reports its current queued/applied/failed status. |
| `place_bid(actor, data)` | Same bid payload: generation, round_id, request_id, explicit amount | Same accepted receipt/state shape as the dispatcher; lock/recheck identity, presence, eligibility, generation, round, DB deadline, increment, and funds. Never increase the submitted amount. Atomically save any eligible human-bid extension with the bid and receipt. |
| `settle_round(round_id, operation_id)` | Internal scheduler identity, not HTTP JSON | Return the saved result. Charge and outcome commit together once; repeated calls return that outcome. |
| `advance_round(generation, round_id, operation_id)` | Internal expected generation/current round and operation identity | Return authoritative state after an idempotent transition or no-op; never advance through unresolved settlement or queued operations. |
| `adjust_auction_balances(actor, data)` | Same adjustment payload as the dispatcher | Same queued/applied/failed receipt/state; snapshot recipients and apply one complete batch after settlement. |
| `tick()` | No browser inputs | Run due persisted lifecycle/NPC work and recover missed transitions; callers ignore its return. Use DB UTC and unique operation identities across workers. |
| `get_winnings(actor)` | Trusted actor | At most 100 own saved result dictionaries, including labelled vanished receipts. |
| `get_loot_notice(actor)` | Trusted actor | Read-only `{actor_id, scope, latest}` for the current event's latest owned sold award; SQL scope is `sql:<eventId>` and the browser key also includes account ID. No enrollment, funding or loading of complete winnings history. |
| `owned_image(actor, round_id)` | Trusted actor and requested round | Saved item dictionary for this actor's sold outcome, otherwise `not_owned`/404. Never accept a client path or grant vanished ownership. |
| `owned_deed(actor, round_id)` | Trusted actor and requested award | Complete saved sold result with deed identity/content for its owner, otherwise `not_owned`/404. Authorize before cached output or job creation. |

`perform_action` accepts `bid`; admin-only `pause`, `resume`, `reset_room`,
`settings` (`settings_revision`, `settings` dictionary), `select_item` (`slug`, queues
during ordinary rounds and updates gathering previews immediately), `restrict` (`actor_id`, Boolean `restricted`), and
`adjust_balances`. Adjustment fields are `mode` (`grant`, `reset`, `npc_refill`),
`scope` (`customers`, `npcs`, `all`), Boolean `include_admin` (default false),
trimmed `reason` (1-160 characters), and `amount` (grant only, 1-100000).
SQL also requires `recipient_token` from the host-only `admin.balance_preview`
entry for that scope and optional `_admin` suffix. A changed identity/allowance
set rejects confirmation with `recipients_changed`; successful acceptance saves
the recipients independently of later arrivals. State polls return compact recent
operation summaries and counts; full before/after values remain in the SQL audit.
NPC refill is only for `scope=npcs`, excludes Gruk, and snapshots the selected
preset allowance. The customers scope includes offline enrolled customers and excludes Gruk.
Item selection persists one `next_item` slug in the existing room presentation JSON.
The current round and its deadlines stay unchanged. Round creation consumes the slug
and resolves its shared catalogue position, ahead of automatic
restarts. Selection and an early finale replace each other; receipt retries cannot
re-arm a consumed or superseded choice. Reset clears it. An active Prism rejects
further selection. Host state exposes the selected name beside the dropdown.
SQL acceptance uses disposable test fixtures for rollback injection; there is no
public fault-injection control.

The dispatcher accepts admin-only `grant_item` (`slug`) without trusting client
recipient or price. SQL saves one zero-charge award and actor-bound receipt
without altering the current round. `patron_test` saves one queued flag for that
administrator in SQL, protected by the same authenticated request receipt.
Neither action trusts client-supplied identity.

State keys are `simulation`, `server_time`, `generation`, `revision`, `phase`,
nullable `deadline`/`empty_deadline`, `paused`, nullable `round`/`result`/`upcoming_item`, `settings`,
`settings_revision`, `me`, `roster`, `juice`, `appearance_seed`, `stage_clutter`,
nullable caller-only `patron`, and the last ten `bids`. The compatibility response field `simulation` is always false. `me` contains only
the current actor's id/name/balance/eligible/is_admin. Public roster rows contain
id/name/kind/seat/present/leading; balances and eligibility plus pending operations,
and adjustment audit rows are admin-only. Keep NPC scheduling
internals private. Return copied dictionaries, not mutable shared state.

SQL routing is connected in the live and Loot adapters, including the disposable
production stack and live release. SQL Loot notices use a stable event/account scope and an owned latest-sale
query. Other participants' balances and eligibility are exposed only to the
SQL-verified administrator; a caller's submitted role cannot change that view.
State reads do not enroll or fund the host; SQL reads persisted balances.
During gathering or waking without a current round, one catalogue lookup returns
`upcoming_item` with only slug, name and kind. It follows the same lineup position
and queued-Prism priority used to create the next round. Host selection is allowed
during this countdown or paused waiting, only with no current round. A valid item
selection clears an early-Prism override without resetting the countdown. Once a
round exists its saved item remains authoritative; previews cannot open bidding.

The read-only three-item preview is shared by customers and administrators,
centred immediately above the bidding bar. A raised gold tile marks the current
lot, with the previous catalogue item dimmed on the left and softer ivory for
the next lot on the right, including a host queue or pending demo jump. The
host's collapsible controls stay separate at the top left. Gathering
already displays the selected lot, so its queue is not mistaken for a repeat.
The empty previous slot is hidden at the start, keeping the current item centred
while showing only current and next. The empty next slot is also hidden at the
end, showing previous and current without wrapping or shifting the current tile.
Prism instead advertises Big Friendly Greeting Device as Next, a deliberately
unreachable successor during the finale. If BFG is manually queued earlier, its
Next slot shows Thundergrumble unless the host explicitly queues something else.
Small labels
identify Previous, Current and Next (or Queued next); full names are available on
hover, keyboard focus and tap. A deliberate repeat can occupy both current and
next slots.
`auction-lineup.js` combines the existing page's SQL-ordered catalogue positions
with `lineup_position`, `upcoming_item` and existing queue/demo fields from state.
This adds no database query or polling request. The eleven icons share one 89,316-byte
lossless WebP atlas built by `scripts/build-lineup-icons.py`. The original ten
decoded icon cells are copied exactly; the approved whole-device BFG crop uses
the original PNG. The builder checks pixel equality and updates the stylesheet's
image content version so a cached ten-cell sheet cannot appear with eleven-cell
coordinates. Prism's existing preload guard prevents loading BFG art/audio merely
because it is advertised. Unchanged preview selections
perform no DOM writes. The strip has no continuous animation or full-size image
loads. A page reload picks up catalogue imports, as with the existing lot templates.

A round saves id, item snapshot, settings snapshot, opening/increment, nullable
leader `{id, name}`, amount, nullable result, `intro_started_at`, fixed
`bid_started_at`/`hard_deadline`, current `bid_deadline`, effect deadline, shared
`dialogue` cue (nullable), and the disclosed
NPC ceiling/budget/policy, plus `karr_ceiling`, `karr_budget` and `karr_counters`.
The queued Karr response remains server-private. Result keys are `round_id`, `item`, `outcome`
(`sold`, `vanished`, `unsold`), nullable `winner_id`/`winner_name`, `offer`, `charge`,
`settled_at`, nullable `post_sale_at`, stable `cue_id`, and unique `bidder_ids` for
all accepted bidders in that round (not just the ten recent receipts). Winning outcomes reserve
three seconds for Gruk's complete sale animation before `post_sale_at`; add this
interval to the item's effect/celebration budget before the shared result deadline.
The browser starts item effects only after the pose controller signals completion,
and never before that shared timestamp. Cancellation suppresses delayed reactions.
The result also snapshots a bounded `crowd_throws` list from `crowd_throws.py`:
at most fourteen distinct losing `actor_id`s, allowlisted `prop`, launch `delay_ms`
relative to the desk impact, `flight_ms`, percentage `target_x`/`target_y` and
spin direction. Selection happens once under the existing room lock after funds
validation. It has no economic effect. SQL settlement preserves this cosmetic snapshot; reads and retries do not reroll it.
Thrower selection uses weighted sampling without replacement: sad/teary/angry/
furious weights are 1/1/4/7, matching the browser's cue-and-actor icon hash.
`auction-throws.js` predecodes six 192px WebPs, launches from each seated figure's
current position, and keeps trajectories in the scene's coordinate system.
Its foreground layer does not change the existing dragon/Gruk/desk ordering.
All animations and pending launch/impact cues are cancelled on reset, navigation,
hidden tabs or reduced motion. Flights use the 2450ms remaining in Gruk's local
sale pose after its desk impact, bounded by the shared result deadline. A late
state poll therefore does not discard a volley merely because the server's
post-sale timestamp is approaching. Each throw's independent short sound source respects
mute and cancellation; it cannot stop speech, result sounds or crowd voices.
Larger volleys reduce each sound's gain, with a fourteen-source ceiling. Floor
targets use measured stage patches at 38-38.5% height or the central aisle
(49-51% across, 43.5-48% down), keeping complete rotated props off the first bench.
Tomatoes have a 65% wall/curtain-hit chance, cycling through four clear panels
before repeating one within a volley. Other hits use the floor patches; there
are no new desk stains. Groups launch 25ms apart, with two throwers per group above seven,
keeping fourteen throws inside the same sale window. The eligible-loser thresholds
are 1-7: cap seven, 8-14: cap ten, 15+: cap fourteen. Quiet individual gains scale
down through the full fourteen-person range; the audio source ceiling stays fourteen.
Each throw snapshots a `residue` (stable ID, cue, prop, surface, position, rotation,
width and flip). `stage_clutter` exposes current and previous round residues,
plus debris from the round before that, with shared `visible_at` timestamps.
All floor debris and wall stains last through two following rounds.
The renderer removes expired nodes before inserting new ones and retains at
most 42 remnants, including pending landings. New volleys do not evict
debris before its round-based expiry. Older saved rooms default the additional
`older` list to empty; no schema migration is needed.
New rounds rotate the two lists even after unsold rounds; reset empties both.
Free host gifts never add clutter. SQL settlement preserves these
cosmetic fields with the result; no artwork migration is needed.
The browser reconciles static nodes by ID rather than rebuilding them per poll.
Live impacts reveal their residue on landing; missed or cancelled flights restore
their residue under the result fade rather than appearing during the item gag.
Reconnect/reduced-motion views restore by shared time. There
is at most one pending visibility timer, no resting animation loop and no physics
simulation. Separate wall and floor layers preserve character and item ordering.
The six props/stain WebPs plus the mind-blown reaction total about 86 KiB.

`appearance_seed` is saved once per SQL event and preserved on room reset.
The audience uses it for small deterministic variations within a farthest-spaced
arrival order across all depths, with a modest featured-armour preference. Seats
directly obscuring prominent NPCs fill later. Selected race still takes precedence;
fixed NPCs, protected silhouettes and reconnect assignments remain stable. Visual
preview extras use this same order rather than filling the rear rows first.
The seed is retained with the saved room presentation state.
Unsold has no winner and zero charge. Reserve three seconds for the 1.83-second
unclaimed cue plus polling slack, then the saved item's optional `unsold_comment`.
The result publishes `unsold_comment_at` and `unsold_comment_ms`; the shared deadline
includes the measured voice/caption budget rounded up to a second (currently six
seconds total). The browser waits at least two seconds after observing settlement
and skips a comment that cannot finish before the deadline. Gruk stays waiting,
with no sale animation or crowd celebration. Reduced motion retains the comment;
reconnect does not replay it. The SQL handoff must snapshot this presentation field
and publish the same timing regardless of mute; no SQL column or migration was added.
Items without a comment retain the three-second fallback. Vanished
keeps the offer/winner with zero charge and no downloadable ownership.
All external times are UTC epoch **milliseconds**, including `server_time`, bid
`time`, settlement time, and deadlines; inactive deadlines are null. Use SQL
`datetime2`/`SYSUTCDATETIME()` internally and convert once at serialization.

The bottom control bar reserves consistent text space for item names and bid
guidance, with a fixed-height wrapping bid button. The highest-bid summary stays
on one line with an ellipsis and full-text tooltip; its complete text remains in
the accessibility tree. Responsive grid changes occur at viewport breakpoints,
not when a bid message changes. Small screens place the bid button below the
timer and balance so text remains readable without horizontal overflow.
The balance shows its numeric value beside the elf-ear icon; the accessible label
retains the full amount and currency, including the unavailable state on logout.
The room's Auction controls disclosure is rendered only for the administrator;
host actions remain authorized on the server. The bottom bar has Winnings,
Bidders and the sound toggle. Minus/plus beside Bid adjust offers by five ears.
Round/connection status sits above Bid, styled like the hint below it. Matching
two-line text slots centre the button and its complete group vertically without
shifting as normal messages change; the previous floating room badge is removed.
An explicit choice stays fixed as the minimum rises; the client disables submission
until the visitor raises it. Steps obey the current minimum, balance and bid cap,
and are disabled while bidding is unavailable or a request is pending. An accepted
bid or new round returns to following the minimum. Requests still submit the exact
displayed amount and the server validates it. The neighboring Delay Orc workshop
retains the synthesized bid-cue candidates (`bids.html`) and character auditions
(`bid-voices.html`). Live bids use the character calls; the separately credited
Pixabay "place" clip is the fallback when a voice is unavailable.

`contracts.py` is the shared validation source. Defaults and inclusive bounds:

| Setting | Default | Bounds |
| --- | --- | --- |
| opening / increment | 5 / 5 ears | 5-10000 each |
| bid_seconds | 20 | 10-60 |
| bid_extension_seconds | 5 | 0-10; zero disables extensions |
| bid_max_seconds | 40 | 10-120; at least bid_seconds |
| gathering_seconds / intro_seconds | 10 / 5 | 3-30 / 3-15 |
| result_seconds / celebration_seconds | 6 / 3 | 3-15 / 3-10 |
| grace_seconds / sleep_seconds | 30 / 60 | 10-120 / 15-300 |
| difficulty | hard | off, easy, normal, hard |
| crowd_scaling / auto_start | true / true | actual Booleans |
| npc_round_funding | true | actual Boolean; applies at next round creation |
| crowd_throws | true | actual Boolean; cosmetic losing-bidder throws, next round |
| patron_enabled / patron_chance | true / 95 | actual Boolean / integer 0-100, maximum chance at zero ears |
| patron_threshold | 200 | integer 10-1000; no visits at or above this balance |
| patron_min / patron_max | 40 / 400 | ordered multiples of five, each 5-500 |
| patron_cooldown | 3 | integer 1-20 completed rounds between grants |

Reject Boolean values masquerading as integers. Bids are 5-1000000, balances
0-1000000. Request and tab IDs are 8-80 ASCII alphanumeric/hyphen/underscore
characters. A new round snapshots settings; an edit cannot reprice its accepted
offer or deadline. Grace/sleep timing snapshots the settings at the start of that
idle cycle. `npc_policy.py` combines catalogue `npc_interest` with difficulty;
Hard item ceiling/opportunity pairs are Low `(30,4)`, Moderate `(90,8)`, High
`(170,11)`, Highest `(250,15)`. Manual refill allowances remain 60/100/150 for
Easy/Normal/Hard. Use the plan's account-based crowd scaling and no offers in the last
two seconds for Grail, five for other items (`npc_quiet_ms`). A present host enables full selected NPC difficulty when there are
no customers able to afford the opening bid; the host does not add to the customer
count used for crowd scaling. SQL presence admission and request limits remain bounded; see the classroom
limits and SQL presence checks below.

Snapshot `npc_interest`, price-band chances, delay and individual ordinary caps
when creating the round. Individual Hard caps are Low 25-30, Moderate 60-90,
High 120-170 and Grail 180-250, scaled with difficulty and rounded up to five ears.
Keep individual caps and chances server-private. Each due
opportunity consumes its count and schedules the next time before rolling, even
on a pass, so neither polls nor repeated ticks retry the same decision. Rotate
through eligible non-leading NPCs with enough funds; ordinary raises remain bounded.
NPC-to-NPC bids require strictly more eligible NPCs than distinct present eligible
humans, counting the host. Recheck live presence/restrictions each attempt. An empty
room always stops automation. Six humans with seven NPCs retain reduced rivalry;
six customers plus Gruk use the crowded policy: up to four full-cap Grail
opportunities, or one opening-only offer on other items. Changing crowd scaling
does not bypass the headcount rule. The admin summary shows interest/cap/opportunities.
The catalogue importer saves `npc_interest`; SQL persists the round policy,
individual caps, next-at time and consumed opportunities.
Consume each opportunity transactionally once; retries/recovery must not reroll it.

Hard-mode Karr has 150-ear special-counter eligibility and two counters per round,
or one at six-plus affordable customers with scaling on. It is independent of the
ordinary offer budget and remains limited by his saved balance. `_bid` compares
adjacent accepted offers; only a human raise of at least 50% and 20 ears can roll
the interest-based decision once (Low 15%, Moderate 35%, High/Highest 50%).
The pending receipt ID, amount and due time stay in the
SQL NPC-round record. The scheduler revalidates presence, funds, the unchanged
latest receipt, an eight-second post-counter cooldown, and the item's final
quiet period before accepting a counter at least 4.5 seconds later. This leaves
the four-second disbelief cooldown free for the second reaction. Any accepted
new bid invalidates the old pending response. Karr never extends the clock
or consumes the shared ordinary offer count. SQL persists the decision with the triggering receipt and accepts the delayed
counter transactionally, without rerolling on retry or scheduler recovery.
Counters more than one second late expire; stale ordinary opportunities are skipped.

Default-on `npc_round_funding` tops eligible NPCs up once at round creation to
their snapshotted personal ordinary cap, or the larger of that and 150 for
Hard-mode Karr. His ordinary Grail bids can exceed the special-counter cap.
No offers means no funding. It never reduces a larger balance,
accumulates an extra allowance, changes saved starting allowances, or touches
customers, Gruk, or past winnings. Switching it off retains finite funds.
SQL records changed balances as an `npc_funding` adjustment tied to the round.
It creates the round, top-ups and audit atomically, with
one funding entry per round so retries/recovery cannot fund twice. Room reset
preserves balances; a subsequent new round can perform its configured top-up.

Raise `AuctionError(code, message, status=409, retry_after=None, minimum=None)`. The adapter emits
`{error, code, retry_after}` JSON, plus `minimum` on a price rejection; global early guard errors emit `{error}` JSON,
including GET polls without a JSON content type. Include `Retry-After` seconds for
429. Codes include `unauthenticated`/401; `not_joined`, `forbidden`, `restricted`/403;
`not_owned`/404; `stale_generation`, `stale_round`, `round_closed`, `not_present`,
`already_leading`, `too_low`, `insufficient_funds`, `request_conflict`,
`stale_settings`, `not_paused`, `room_full`, `finale_complete`/409; `invalid_input`, `invalid_settings`,
`invalid_request`, `invalid_action`, and
`no_recipients`/422; and `too_many_tabs`, `throttled`/429. Malformed/non-dictionary
JSON is `invalid_input`/400, CSRF failures are `http_error`/403, unavailable routes
are `http_error`/404, unsupported basic-SQL controls are `unsupported_action`/422,
unavailable operations use `unavailable`/503; unowned deeds return 404. Unexpected
exceptions become generic `unavailable`/503 without internal details.
Clear private browser state on logout/account change; ignore older
responses after a newer revision or a different authenticated session is displayed.

A bid request ID belongs to the authenticated actor and submitted payload. A retry
after a lost response returns the accepted result even if the round has since closed;
reusing that ID with a different amount/round is a conflict. Check current authority
before disclosing any saved result. The client disables repeat clicks while pending
and resolves an ambiguous outcome with the same ID rather than inventing another bid.

For example, an authenticated customer's bid request is:

```json
{"action":"bid","request_id":"bid-demo-001","generation":1,"round_id":1,"amount":15}
```

An accepted response includes `{"ok":true,"request_id":"bid-demo-001",
"status":"accepted","bid_id":1}` plus the complete authoritative `state` above.
A competing stale amount receives `{"code":"too_low","error":"The next bid is
at least 20 ears.","retry_after":null,"minimum":20}` with HTTP 409. The backend never silently
turns that request into a 20-ear bid. Test actors, examples, and assertions are in
`tests/test_auction_sql.py` and `tests/test_auction_sql_handoff.py`.
Shared SQL setup lives in `tests/auction_sql_fixture.py`; pure policy/render tests
use ordinary dictionaries and do not construct another auction engine.

### Schema and transaction requirements

Schema 13 extends `auction_host_operation` to balance adjustments and a terminal
failed status with a bounded error. Reset and adjustment requests share its
ordered event queue. `auction_adjustment_batch` has an identity key, event FK,
unique event/source/operation key, optional same-event host-operation and round
FKs, source (`admin`, `npc_funding`, `patron`), mode, amount, reason and typed
queued/applied/failed status and timestamps. Administrator batches reference a
real administrator operation; future system credits reference a real round and
have no fabricated administrator. Schema 16 links each granted patron decision
to its same-event adjustment batch, with one unique batch per decision.
`auction_adjustment_row` references its batch and exactly one same-event customer
or NPC, using filtered unique indexes to prevent duplicate recipients. Reset and
refill target balances are captured at acceptance; before/after balances remain
null until application. Grants compute the new balance after settlement. Validate
the entire batch before writing any balances; overflow records a failed batch
without crediting anyone, while SQL faults roll back and leave it queued for retry.
Rows, balances and operation completion commit together under the room lock.
The host-only preview includes every enrolled participant, including unseated or
offline customers, and counts plus identity tokens for the six scope/admin choices.
Confirmation sends that token; a changed recipient set requires another review.
Acceptance stores those identities, so later entrants cannot receive old grants.

Schema 12 adds typed `hasStarted`, `emptyDeadline` and `idleSleepSeconds` to
`auction_room` and permits sleeping and waking phases. Grace starts when the scheduler
observes no eligible human leases; its deadline and sleep duration are captured
once, so settings changes and process restarts cannot extend that episode.
`auction_host_operation` records reset requests with an identity key, event and
administrator FKs, unique `(eventId, adminCustomerId, requestId)`, queued/applied
status and accepted/applied timestamps. The existing request receipt preserves
the exact payload; retries return the operation's current status. A reset during
bidding or the result interval waits until that result finishes. Applying it and
marking its operation complete share the room transaction. Reset preserves
participation, balances, awards, settings, manual pause and valid presence leases.
Restrictions use the same administrator/receipt boundary and never cancel an
already accepted leading offer. Schema 13 adds financial adjustment batches to
the ordered operation queue; a room reset never changes money.

Schema 11 keeps migration 10 unchanged. `auction_item` gains
nullable validated deed content, a checked NPC-interest tier and an optional
unsold comment. Fresh setup imports the catalogue after schema creation; upgrading
an existing database does not replace its catalogue copy. The explicit catalogue
import remains the only content update path. Round snapshots copy these fields;
later imports cannot change an open round or a saved award.

`auction_award` uses a separate positive identity `awardId`, with event/item FKs,
exactly one customer or NPC owner, saved owner name, typed charge/time/source,
an immutable result snapshot and an optional unique deed ID. An auction sale has
one unique `(eventId, roundId)` reference; a host gift has no round and costs zero.
Backfill historical sold rows with `awardId=roundId`, preserving their snapshots
and charges without another debit. Vanished results remain non-owning receipts.
Canonical award routes use `/auction/live/awards/<awardId>/...`; existing
`/auction/live/winnings/<roundId>/...` routes resolve the round-to-award relation.
Never guess which identity a number represents or fabricate a round for a gift.
Winnings keep the real nullable `round_id` and add `award_id`; Loot notice sequence
uses `awardId`. Legacy backfill preserves the existing sold notice numbers.

Host gifts use the existing award schema: a null round, zero charge, saved SQL
owner/granting administrator, immutable item/deed content and a unique deed ID.
The same room transaction inserts the award and actor-bound request receipt;
the receipt contains its award ID and original response, so retries cannot create
another gift. Only the authenticated SQL administrator may grant to themself,
and they must already have event participation. This action never enrolls or funds
an account, changes the active round or advances the lineup. Canonical award URLs
use explicit award IDs; legacy round URLs keep their separate mapping. Deed text
labels a gift's award ID rather than inventing a lot number. No schema migration
is needed for this behavior because schema 11 already defined these award fields.
Owned award reads authorize the current account independently of participation
in the currently open event; viewing an older award never enrolls or funds its
owner in a later event. Current-event state and bidding still require entry.

NPC ownership references `auction_npc_participant(eventId,npcId)`, with IDs 1–7,
fixed seats 0–6, checked finite balances and no customer/login records. Names and
seats use the approved mapping (Morg, Thrak, Vesh, Durn, Nix, Karr, Zug).
Human ownership continues to reference `auction_participant(eventId,customerId)`.
These keys allow the later NPC bidding/adjustment upgrade without changing award
URLs or replacing customer identity. Runtime grants will permit award INSERT and
SELECT, not UPDATE/DELETE; rendering cannot change ownership or saved content.

Proposed shapes below describe the full target, beyond the current schema-11
room/presence/round/bid/receipt tables already implemented. Prefer keeping
`auction_participant(eventId, customerId)` and its one-time allowance intact.
Add its stable seat/eligibility fields, and a parallel `auction_npc_participant`
with `(eventId, npcId)`, name, seat, startingEars, and balance. NPCs have no customer
row or password. On actor-bearing records, use nullable `customerId` and `npcId`
with an XOR check (exactly one set) and composite FKs through eventId to these two
participation tables. Final-winner columns are both null for unsold/unsettled
rounds, otherwise exactly one is set. This avoids a generic identity framework
and preserves the current customer/event key. Use filtered unique indexes for
nullable identity columns; SQL Server's ordinary UNIQUE null handling is unsuitable
for independent actor request keys. Enforce that every referenced round, actor,
and batch belongs to the same event.

| Table | Proposed essential columns and constraints |
| --- | --- |
| `auction_room` | eventId PK/FK, generation/revision/settingsRevision, phase, paused, lineupPosition, hasStarted, currentRoundId nullable, phaseDeadline/emptyDeadline nullable, validated settings and idle-cycle snapshot. One row per event is the serialization point; currentRoundId and unique event/sequence protect one active lot. |
| `auction_round` | roundId PK, eventId FK, generation, sequence (unique per event across resets), itemId FK plus immutable item/artwork/settlement and settings snapshots, opening/increment, phase times, leader and final winner nullable customer/NPC FKs, offer/charge/outcome/settledAt/cueId, NPC opportunity count/next deadline/policy. CHECK outcome/winner/charge consistency; persist settlement and transition operation receipts. |
| `auction_bid` | bidId PK, eventId/roundId FK, customerId/npcId XOR, amount, acceptedAt, requestId; actor/request uniqueness and round/time index. Preserve exact submitted amount. |
| `auction_npc_participant` | eventId/npcId PK, fixed seat, startingEars/balance bounds, eligibility; seven regular NPCs and up to 42 class-demo actors. Spend history uses the same rounds/awards; ordinary refill batches exclude classmates. |
| `auction_presence` | eventId/customerId FK, hashed server session identity, tabId, expiresAt; composite PK across those identities and expiry index. Bounded live leases; expired tab deletion cannot delete participation or another login's tab. |
| `auction_adjustment_batch` | batchId PK, eventId/adminCustomerId FKs, requestId unique for authenticated admin/event, mode/scope/includeAdmin, amount or snapshotted NPC allowance, reason, queued/applied/failed status, createdAt/appliedAt/error. Also queue reset operations in a small ordered control table or equivalent room-operation records. |
| `auction_adjustment_row` | batchId plus customerId/npcId XOR, eventId FKs, beforeBalance/afterBalance and appliedAt; unique batch/actor (filtered indexes). Recipient rows are captured at confirmation; before/after values are recorded when the whole batch applies. |
| `auction_request_receipt` | eventId, customerId/npcId XOR, requestId, canonical exact payload and immutable accepted receipt (bidId/operationId/status), createdAt. Unique event/actor/requestId; queued status is resolved through the saved operation. Internal scheduler receipts need a separate unique operationId namespace, so duplicate workers cannot repeat settlement/advancement/NPC opportunities. |
| `auction_deed_render` | awardId FK, variant (`preview`, `display`, `png`), status, attempts, leaseToken/leaseExpiresAt, renderKey, byteCount, bounded errorCode, createdAt/updatedAt; unique award/variant and separate sample/variant uniqueness. Preview and display are different WebP sizes. No image blobs or caller-supplied paths. |
| `auction_patron_history` | eventId/customerId PK/FK, pity misses, last granted completed-round number, optional queued host-test flag. Preserve across room resets. |
| `auction_patron_decision` | Unique eventId/roundId/customerId, selected amount, scheduled start/end, status and creditedAt; persist a pass/cancel as well as a grant so repeated scheduler work cannot reroll it. |

Current schema decisions and the remaining render-job extension:

- Schema 17 adds `auction_room.presentationState`: a JSON snapshot bounded to
  65,536 UTF-16 code units, containing juice, current/previous/older clutter and idle
  dialogue pools. Pools retain unused lines across resets and catalogue cycles;
  retired item pools are removed when a new round starts. At most fourteen throws
  per round and three rounds of residue are exposed. The appearance seed remains
  `sql-{eventId}`, preserving existing deterministic assignments across upgrades,
  resets, process restarts and restore. Settled SQL rounds supply the patron's
  completed-round count. No extra decorative tables or animation-frame writes.
- `auction_round.dialogueState` is bounded to 16,384 UTF-16 code units and stores
  the current cue and internal reply/idle/bid-response cursor. `dialogueNextAt`
  is a typed SQL deadline. Scheduler selection and pool consumption commit under
  the room lock; state reads expose only the saved public cue. A skipped line is
  not consumed, a line cannot repeat within a round, and speech never extends
  bidding. Production web credentials cannot update either round field.
- NPC policy, caps, opportunities and Karr timing now live in typed round tables;
  event NPC state retains Karr's cooldown across rotation. Saved result presentation
  now includes every distinct bidder ID, the selected throws/residues and unsold
  timing before the immutable award is saved. Cue IDs remain stable on retries.
  Sale windows retain authored voice duration and special effects; unsold remarks
  finish before intermission. Juice diminishes over the next three rounds and
  disappears at the fourth subsequent round start;
  reset clears juice/clutter while retaining dialogue rotation and appearance.
- Adjustment batches distinguish admin operations from `npc_funding` and `patron`
  system sources. NPC funding uses the round as its unique operation identity,
  with null administrator and actual before/after rows; it commits with round
  creation. Schema 16 links patron decisions to their adjustment batches;
  the unique round/customer operation key prevents duplicate credits.
- Host gifts already use `auction_award` outside the active bidding lifecycle.
  Preserve explicit award/round identifiers and point future deed jobs at the
  saved unique deed key. Source, owner name, item/deed content and real-award mode
  are immutable snapshots for both normal sales and gifts.

Small validated JSON snapshots are acceptable for immutable item/settings/payload
copies; use ordinary typed columns, keys, checks, and joins for identity, amounts,
timing, outcomes, and transaction decisions. Do not place balance authority only
inside JSON. Room reset preserves sequence, seats, balances, snapshots, receipts,
awards, and adjustment history while restarting the lineup and generation.

- Extend the current schema with round and bid records, keys/checks/indexes and only
  the additional state required for seats, schedules and controls. Unique constraints
  must prevent duplicate round sequence numbers, accepted request IDs and scheduled
  actions. Ensure at most one active round per event with a constraint or transaction
  locking that is exercised by tests.
- Persist room status, generation, settings revision, empty/sleep deadlines, and
  pending admin operations alongside the event. A room reset increments generation
  without creating a newly funded event, reusing round IDs, or deleting history.
  Serialize arrival, expiry, reset, and round advancement against that room state;
  at a wake/reset race exactly one ordering wins. An accepted bid retry can still
  return its historical result; a new request for an old generation is rejected.
- Snapshot the item's name/artwork reference, opening/increment rules and settlement
  behavior used by the round, together with its timing settings. Catalogue edits
  must not rewrite past receipts or change an active round's charging behavior.
  Preserve referenced awarded artwork.
- Lock the room, round, and affected participant/balance in a consistent order across
  bidding and settlement. Read database time after obtaining the relevant locks.
  No acceptance at/after close, no negative balances, and no duplicate charges.
  The next round cannot open until the previous outcome is committed. With only
  one live lot and balance adjustments restricted to the boundary after settlement,
  a separate reservation system is unnecessary; recheck the actual balance during
  settlement. All mutation paths must follow a consistent room/round/participant
  lock order, including grants, resets, and automatic bids.
- At bidding start, persist immutable `bid_started_at` and `hard_deadline`, plus
  the initial `bid_deadline`. Inside the accepted human-bid transaction set the
  current deadline to `min(hard_deadline, max(bid_deadline, DB now + response interval))`.
  Save the room deadline, bid and receipt atomically. NPCs and rejected or duplicate
  requests never extend it. A bid must validate strictly before the current deadline;
  at the hard cutoff no further time is granted. Extensions never move bidding start.
- Persist each item's shuffled idle-line order/cursor and last published line,
  preserving them through lineup cycles and room resets. Refill only when exhausted
  and avoid repeating the last line at the pool boundary. A line already used in
  this round waits for a later appearance. In the scheduler's short
  transaction, consume a line only when publishing a speaking turn that fits with
  humans present. Save cue ID, kind, line index, text/speaker snapshot and start/end
  times together; duplicate scheduler execution must not consume another line.
  State GETs never select or consume dialogue. This records a room speaking turn,
  not acknowledgement that every browser heard it. Hidden or late clients skip old
  cues. No new service or client speech acknowledgement is needed.
- A sold round records one collectible copy. Save final offer and actual charge
  separately; normal charge equals the offer, vanished charge is zero, unsold has
  no winner. Unobtainium never deducts then refunds. Round results plus starting
  allocations plus admin and system adjustment records must explain each balance. Persist a
  unique batch request and recipient rows with reason and before/after values.
  Snapshot recipients at confirmation so retries cannot include later arrivals.
  Apply the entire batch and completion status in one short transaction. Pending
  adjustments block the next round; failed settlement blocks their application.
  Validate positive grant amounts, scope, and resulting balance bounds before any
  update. Reset restores saved starting allowances, with no new random allocation.
- Private patron recovery is implemented in the SQL scheduler, not in a client
  mutation endpoint. `state.patron` exposes only the caller's scheduled/granted
  event; other accounts' events are removed from the round snapshot. The room
  lock protects the midpoint credit and before/after audit row. SQL uses
  `auction_adjustment_batch`/`auction_adjustment_row` with source `patron`.
  Completed rounds and per-account miss/last-grant history survive room resets;
  admin grants do not count as completed rounds. Settings are snapshotted per lot.
  The private decision uses `patron_chance / 100 * max(0, 1 - balance /
  patron_threshold)`. Only balances at twenty or fewer accrue pity misses; higher
  balances clear them. Midpoint delivery cancels if the current balance has
  reached the threshold, without rolling again. Cooldown also gates pity visits.
  `patron.py` selects the amount once: weighted bands 58/24/12/6 for up-to-80,
  85-150, 155-250 and 255-plus ears, clipped to the validated admin bounds.
  Choose uniformly in five-ear steps inside the selected band. SQL persists the
  selected amount with the decision; neither settings edits nor retries reroll it.
  See [patron behavior](auction-plan.md#private-low-balance-patron) for defaults.
  Schema 16 adds `auction_patron_history` and one unique `(eventId, roundId,
  customerId)` decision with amount, scheduled times and status. `sql_patron.py`
  records misses once with the results transition and derives the completed count
  from settled rounds, so gifts/resets cannot advance cooldown. At the midpoint,
  the room transaction rechecks presence, eligibility, active account, current
  balance and window, then credits, audits, marks granted and updates cooldown
  atomically. Failure rolls everything back. The account's starting allowance
  and ownership remain untouched. The host test uses its authenticated request
  receipt and a single queued flag; client recipient/amount fields are ignored.
  Delivery also rejects a demoted host or balance overflow. Web workers may queue
  tests but cannot change saved decisions or pity history. The forward migration
  creates empty tables without changing existing balances or room settings.
  `auction-patron.js` anchors the dark popup-style note to the actual HUD balance, uses the
  server timestamps within the existing result interval, and animates only after
  confirmed credit. Session storage suppresses same-tab replay; it is not an
  authority for money. Hidden, reduced-motion and competing-dialog cases retain
  the true balance. The decorative figure is an absolute child at z-index -2 inside
  the HUD's existing isolated stack, beneath its wood at -1 and iron frame.
  The note and falling-ear overlay remain separate above the HUD; the
  note's bottom sits twelve pixels above its top edge. `auction-audio.js` synthesizes at most 28 short triangle ticks
  through the existing ambience bus; mute/page hide tears them down.
- NPCs need persistent identities that cannot log in, finite event balances and
  the same bid/settlement invariants. Resolve their foreign-key representation and
  receipts explicitly; do not invent an admin account or use a submitted display
  name as identity. Gruk bids manually through the existing private administrator.
  Presence is separate from participation: tab closure never deletes a seat,
  allowance or win. Throttle presence writes rather than updating on every poll.

### Preparation and integration checks

For local visual review, use the disposable production SQL demo and its host
controls. Pure policy and renderer tests remain database-free; lifecycle tests
use disposable SQL. `scripts/sample-npc-policy.py` samples the shared NPC policy
without simulating auction state or claiming production sale-price predictions.

`tests/test_auction_live.py` checks the SQL HTTP adapter with isolated mocks.
`tests/test_auction_sql_handoff.py` runs real committed SQL acceptance scenarios
using the guarded disposable database and `tests/auction_sql_fixture.py`.
Pure rendering, gift-distribution and crowd-plan tests need no auction engine.
`AUCTION_SQL_FIXTURE` can select another test factory; missing factories fail.
Run them alone through the existing disposable runner:

```powershell
docker compose exec -T app python scripts/test.py --pattern test_auction_sql_handoff.py
```

The complete SQL implementation has disposable coverage for lifecycle, adjustments,
NPC funding/scheduling, patron recovery and deed jobs. Production routing uses
the supervised scheduler and renderer. Retain real concurrent connections
for competing bids, deadline races, repeated settlement and duplicate scheduler
actions. Inject failures after balance changes but before outcome commit and assert
complete rollback. Test ownership, CSRF, forged identities, stale roles, logout,
reconnect, vanished/unsold outcomes, and previous-win preservation after rotation.
Also cover concurrent first arrivals, expired leases, multi-tab departures,
sleep/wake/reset races, stale generations/settings edits, and duplicate or failed
balance batches competing with settlement. Assert complete batch rollback and
preservation of winnings, original allowances, and offline recipient ownership.

SQL scenarios also cover one funding batch per round, Karr trigger/cooldown
recovery, patron decision/midpoint rollback and privacy, retained host-grant
receipts, immutable deed content and three distinct render-job variants. Check
that settlement retries preserve throws/unsold timing, state reads consume no
dialogue or random decisions, and appearance assignments survive reconnect/reset.
Patron delivery rechecks presence, current eligibility, active account, balance
and the saved delivery window inside the SQL transaction.

Round/NPC scheduling is server-owned and recovers from persisted SQL state; it does
not depend on GET polls, browser timers or one in-memory timer in each Gunicorn worker.
The supervised scheduler entry point is `python -m gruk.auction.scheduler run`.
Checks cover no-viewer completion, grace/sleep/reset, restart recovery and duplicate
execution. Follow the plan's [shared lifecycle](auction-plan.md#shared-settings-and-room-lifecycle),
including the distinction between room reset and balance actions. See the plan's
[classroom acceptance](auction-plan.md#classroom-traffic-and-acceptance) for traffic
settings and measured targets; leave the current limit descriptions below accurate
until implementation changes them.

Update migration ordering, known-table/reset lists, schema validation and production
readiness together. Extend `grant_runtime_permissions` in `gruk/deployment.py` with
only required table/column rights. `auction/permissions.py` now separates web,
scheduler and renderer grants. The web handles authenticated bids/host operations;
the scheduler advances rounds, outcomes, NPC budgets and patron decisions. Only
the renderer claims and publishes image work in normal operation; web admission
can insert/reset job state but its cache mount is read-only.
Keep starting allowances, DDL/catalogue updates, history deletion, account roles,
and setup credentials outside runtime permissions. These grants have been checked
on disposable SQL; applying them to the live server requires release authorization.
For deed jobs, the web application needs bounded reads and idempotent INSERTs;
the renderer needs award/source reads and job claim/status UPDATEs, without
balance, account-role, or catalogue-edit rights. Audit eviction/rebuild transitions
and grant only the extra job-column writes they actually require.
Verify bid, settlement, scheduler and recovery using
the restricted application SQL login in the built image, not just local privileged
SQL. Schema upgrades preserve existing shop records, allowances and wins. Catalogue
artwork/dialogue and `delay-orc` speech use asset imports/mappings, not migrations.
Any scheduler startup changes require built-image and release/recovery checks.

### Local SQL verification and presentation

Use the production SQL demo for manual checks. The full suite uses disposable
SQL, including process restarts, ownership, rollback and request-limit checks.
The built-image check validates packaging and runs that suite against the shipped
application. See the delivery plan for current release evidence and limitations.

Initial live seats were moved into visible stage rows for short laptop viewports.
Nameplates and text receive a further 15% enlargement. Outcome labels show the
deed-inspired crown for the winner and one of four painted sad/angry faces for
actual losing bidders, including NPCs but excluding the host. A hash of the shared result
cue and actor ID chooses the face once, consistently across clients and polls.
Icons participate in label collision bounds and clear with the next round.
The first 100 visible places, including seven NPCs, exclude 18 inner overflow
seats around Gruk and the pedestal. New arrivals balance row/bank occupancy,
spacing and featured armour. A soft NPC sightline penalty avoids leaving whole
foreground sections empty. Race preference applies within safe seats before
overflow. The wider stage reservation also excludes labels; overflow labels are
placed last. Existing occupied seats remain stable across presence changes.
Unobtainium's apparent crown disappears with the item. During the wish-orb scene,
a non-host winner's crown is replaced by a centred annoyed face when Gruk speaks his
orange-juice wish. Their continuous 450ms rocking/bouncing cycle follows the
remaining scene deadline; results, cancellation, hiding, or reduced motion stop
the movement. Reduced motion and reconnects can restore the static annoyed face.
Karr's artwork alone has a 1.10 seated-scale multiplier; Dragonborn names use warm
red, with the winner's gold style taking precedence. The wish-orb deed's left-column
stamp and both delivery paragraphs sit 40 template pixels higher beneath its art.

The live room waits for its first accepted state and current lot's table artwork
before the initial reveal; the visible table follows SQL rather than a placeholder.
Initial scenery, Gruk's entrance pair and the currently mounted audience images
also finish decoding before the fade starts. Initial audience images receive high
fetch priority; later arrivals do not restart the reveal. Once the room is ready,
each new audience figure stays outside the displayed scene until its image decodes;
its name is laid out only after the figure is mounted. Pending figures survive
roster updates without duplicate requests, use the latest name/bid, and cannot
reappear after departure or replacement. Existing figures remain available. A real
image failure still exposes the existing seated fallback and name. The delayed
arrival browser fixture covers normal/reduced motion, departure while loading,
and failed artwork during the initial fade. The previous three-second
fallback exposed a late background and seated placeholders. Eight seconds now
shows a recovery message while loading continues, without exposing unfinished
scenery. A failed background keeps the scene hidden with its existing error.
For a customer's first arrival into an unpaused auto-start room, a no-item
waiting/gathering/sleeping/waking snapshot does not release the initial reveal. Presence
and the scheduler may need another state update before publishing the opening
item. Paused rooms, disabled auto-start and administrator views still open empty;
later transitions do not restart the initial fade. The room emits
`auction-room-ready` once, when the first reveal starts. Optional result-reaction
images and Gruk's spare poses warm after that event; requested poses/decorations
still load on demand. Throw props use low fetch priority. This keeps optional
early requests behind initial scenery and table art without reducing quality.
After successful signup, one low-priority image load warms and decodes the unchanged
public background during the welcome/shutter sequence. The header supplies its
mapped browser URL. The existing access preflight uses HEAD to avoid downloading
HTML that navigation would immediately cancel; normal navigation still fetches
and authorizes fresh HTML.
Joining during results waits for the next lot. An update during the first fade
does not restart it. After results, the blackout also covers SQL's brief
no-current-round waiting tick, until the next authoritative lot is mounted and
decoded. Repeated waiting responses retain that hold while auto-start and human
presence remain active. Pausing, an empty room, disabling auto-start or a generation
reset releases it to an empty table. Live waiting never substitutes Thundergrumble
for an unknown next lot. During gathering, SQL's upcoming item is shown instead:
Thundergrumble for the default opening, or the host's selected item/queued Prism.
The preview changes on the next accepted state without restarting the room fade.
The intermission hold transfers to the artwork gate before fading in.
The room decodes each lot's table artwork before starting its reveal and
preloads the effective next lot's table artwork at low priority, including
Ronni's heads and the wish-orb sprite. After that artwork loads, optional images
inside the next lot's template warm two at a time; hidden tabs or a changed lot
stop further batches. Queue changes update this lookahead, but still wait for
current table decoding before starting next-item art or audio. Superseded queue
selections cannot start another batch after that wait. The final Prism does
not wrap it to the opening lot. Current art receives high fetch priority, including
an existing in-flight lookahead without a duplicate request. A failed lookahead
gets a fresh attempt when its lot becomes current.
Optional effects and audio never gate reveal. Current artwork has an eight-second
bounded hold, then the room opens with a small preparing/unavailable message and
the undecoded artwork hidden. Successful late decode replaces that message only
for its own lot. This escape cannot bypass the initial state wait. Stale image callbacks cannot reveal a newer lot. This affects
presentation only, leaving server phase deadlines unchanged, and also applies
with reduced motion.
`check-lot-transition-browser.cjs`, included in the SQL browser check, replays
results → waiting → introduction with delayed state delivery and image decoding,
samples every reveal frame, and covers normal/reduced motion and pause recovery.

Gruk's live entrance follows the server phases: hidden during waiting/gathering,
with Thundergrumble already on the table, then a 700ms rise from below the desk
at each new round's default five-second introduction. After a result blackout,
he stays hidden until the 2.2-second scene reveal finishes, then jumps and presents.
His introduction line appears as he lands and may finish during bidding to preserve
its reading time. Short admin timings that expire during the fade restore him
without a late jump. The server's deadline
continues independently; a late join or reconnect skips an already-started entrance.
Reduced motion reveals the presenting pose immediately. The audience excludes the
administrator from seated figures, so accepted host bids have an explicit desk
reaction: Gruk and his nameplate bounce together and retain the leader highlight
until outbid or the round changes. His own bid retains the current waiting pose
(or restores his last waiting variant); it never selects a pointing pose.
Gruk keeps his crown when he wins, but never receives the audience's sad, teary,
angry or furious losing-bid icons. Bid history and settlement remain unchanged.
Audience and host nameplates use 15% larger type, padding and width limits
(13.8px standard type, 12.65px goblins). Layout measures their actual dimensions
for collision avoidance rather than enlarging them with a transform.
The nameplate also follows his entrance and sale duck/peek/return, using the
same animation start time and scene-scaled displacement while preserving its
horizontal centre and bottom anchor. Cancelling a pose or
enabling reduced motion restores the nameplate to its resting position.
While his head is lowered behind the desktop, the nameplate stays hidden; it
reappears at the clearance point during his rise, without fading over the desk.
Presentation consumes the SQL room state. Browser checks cover shared host
highlight, outbid clearing, late arrival without replay, keyboard access and
reduced-motion behavior.

### Auction voices and crowd

The live SQL auction loads `auction-audio.js` after the audience renderer. The
[authored manifest](../static/audio/auction/manifest.json) retains caption timing
and WAV source references. Its generated `browser-manifest.json` has identical
metadata and points to MP3 playback copies. Shop speech uses the same arrangement.
Run `python scripts/optimize-browser-audio.py --ffmpeg PATH` after any WAV or
manifest edit. It uses libmp3lame VBR quality 2, the Context Suite preset, directly
from WAV once. It preserves sources, records hashes in `static/browser-audio.json`,
and checks decoded timing within 5 ms. Existing MP3 notifications are unchanged.
The current 210 exports total 4.50 MiB versus 25.17 MiB of WAV sources. All 210
also decode in Chrome with at most 1.75 ms duration drift. WAV sources stay in the
checkout for editing and source validation, but are excluded from the runtime image.
Compression reduces transfer bytes; decoded Web Audio memory is essentially unchanged.

Gruk uses the approved lower bank with six intentions at 60%. Ronni uses feminine-v2
spectral; three original performances are unchanged and five have been completed
from that bank for review. Book and sheep recordings are unchanged. The approved
deeper Elder dragon supplies the authored arrival excerpt; its full performance
is also available in admin Voice review. Wish-orb closing copy matches the current
caption. The existing Solar torrent remains selected.

`node scripts/import-auction-audio.cjs [path-to-delay-orc]` reproduces the imports
and new rendered lines without modifying the workshop or its plugin takes. The
default source is the repository-local `delay-orc/` directory; an explicit path
still overrides it. Runtime
clips live in `static/audio/auction/`, newly rendered masters in
`assets/audio/masters/auction/`, and sources/hashes in
[auction-voices-source.json](../assets/audio/auction-voices-source.json).
The workshop is needed only to regenerate assets, not to run the shop. No speech
API, plugin or new service runs in the application.
Use `node scripts/import-auction-audio.cjs --unsold-only` to refresh just the ten
Gruk unsold comments, preserving existing performances and effects. Catalogue
`unsold_comment` is always Gruk's line, even when the item has its own speaker.
Use `--ronni-only` to refresh her catalogue lines from the existing approved
spectral bank, preserving other performances and the manifest order. Her four-hands
line is now "Four hands. Not one raised in approval." with a matching new take.
At the post-sale handoff the crowd stops scheduling cheers but lets active voices
finish while its cheering bed fades into idle. Result transitions fade the crowd
over 350ms; mute, hiding and reset retain prompt cancellation.

Audio unlocks on a pointer/keyboard gesture and shares the saved mute preference
and AudioContext with existing effects. One dialogue source plays at a time.
Accepted bids use character calls outside speech/crowd ducking and the shared
item-effect source. Eight named profiles cover Gruk and the seven NPCs. Customer
profiles cover masculine and feminine presentations of all seven races, using
stable fictional ID-based voice/pitch assignment, never a guess about the user.
The 48 short WAVs include three takes for each of 16 profiles. Per-participant
shuffled bags use every take and avoid consecutive repeats across bag boundaries;
small bounded playback-rate variations preserve each character's identity.
Vesh uses the approved exaggerated feminine disguise, with three preserved masters
and source hashes/settings in `assets/audio/vesh-bid-selection.json`. The bid importer
verifies those masters; her NPC-only profile cannot be selected for customers.
Her former call remains the masculine elf customer bank, preserving both customer
presentations. `node scripts/render-vesh-auditions.cjs` uses the adjacent Delay Orc
checkout (or a supplied path) to reproduce the three disguise strengths as a
standalone comparison in `tmp/vesh-auditions/index.html`, without installing them.
At most two calls overlap on a separate compressor bus at 0.8 gain. The oldest
fades in 12ms before a replacement starts. The unchanged 0.21-second "place" clip
at gain 1.5 is fallback only for an unavailable voice or unassigned appearance.
Character-call gain scales with the percentage increase over the immediately
preceding accepted bid: 0.8 times base gain for an opening bid, rising linearly to 1.35 times
base at a 100% increase, then capped. This uses the same adjacent receipt as the
large-bid reaction, without sharing its cooldown; the fallback tap stays at 1.5.
Preload the present cast's calls, wait at most 220ms for a missing call, skip
sounds over 250ms late, and cancel on mute, reset,
lot change, hidden tabs or navigation. Duplicate cues and reconnect state stay silent.
Each live poll cues the newest accepted receipt, including a leader A -> B -> A
change between polls; multiple bids within that poll produce one accent, not a backlog.
Current-item and fallback lines preload through up to four concurrent requests, ten-second
request timeouts and a 96-buffer LRU cache. This accommodates all bidder profiles,
Ronni's lines and shared cues without repeatedly evicting the current lot's audio
on state polls. Essential failed URLs back off for one second; optional failures
back off for five seconds. Crowd startup retries after roughly 1, 2, 4 and then
5 seconds, with small jitter. Intentional cancellation does not poison retries.
Before a round, the authoritative upcoming item selects its lines. Once current
table art is ready, all dialogue for the effective next lot joins the
same bounded audio queue, following manual queues and demo jumps. Wabbajack's two magic clips prepare during its preceding
or current lot. When Prism is next, its full speech/spell set, storm and dark
art prepare before the finale. Actual cues promote queued audio ahead of
preloads. Optional clips use at most three fetch slots, leaving a lane for a new
current cue. Shared speech waits until the first item is known, and its introduction
leads the preload queue. Current speech and essential crowd beds precede the next lot, which
precedes optional bidder/reaction voices. Changed queues cancel obsolete audio
and stop scheduling obsolete image batches. Round transitions stop playback while
preserving still-needed downloads; mute, hidden tabs and teardown cancel them.
These decodes require unlocked, unmuted audio and a visible page;
preparation never starts playback or changes SQL timing.
A live line fetched more than 700ms late is skipped. Duplicated or restored cues
never replay speech. New lots, fades, reset, hidden tabs, stale connections, identity
changes and navigation cancel the relevant sources. Missing manifest/clip or blocked
audio preserves captions and all server bidding/settlement deadlines.

Five separately credited MP3 notifications preload through that same bounded
loader. A confirmed `sold` result plays the sale ding for connected viewers.
An `unsold` settlement plays UI Drop Success during its shared pre-popup interval.
`item_received` plays only when the recipient's result or admin-gift popup opens;
`item_other_winner` uses the user's Badge Coin Win Copy variant when another
customer or NPC wins; `item_unsold` uses Copy (2) when a no-bids or vanished popup opens.
Unobtainium displays "It got away." and "Unobtainium vanished before delivery.
No ears were spent." Gruk's matched voice says "Oh, so that's why it's called that.
Keep your ears." A winning Unobtainium offer begins with the normal sale ding,
winner glow, desk animation, and hand-impact crowd outburst. After the complete
sale animation, its disappearance effect begins. At the 600ms collapse the glow
clears, the crowd reacts with surprise, and Gruk holds his shocked pose for
1.5 seconds before returning to waiting and delivering his line.
This is presentation only: the committed outcome remains vanished, with zero
charge and no deed or received-item cue.
The separately credited Door Knock MP3 preloads with notifications and plays on
`desk_impact`, at actual hand contact, through the independent effect source at
85% gain. The hand-impact cue and short crowd celebration include winning offers
that subsequently vanish. No knock replays on reconnect or without the impact animation.
One notification source can play
alongside speech/effects, without interrupting their sequences. Cue IDs deduplicate
polls and grant retries; initial/reconnected state skips past sounds. Closing a
popup manually, mute, reset, hiding or navigation cancels its notification and pending load.
The stranger's automatic popup handoff lets the active result notification finish
alongside the quieter purse ticks; the close exception is consumed once.
Late/missing clips never delay the popup or shared auction.

`gruk.auction.audio.reading_ms` shares measured durations with the server dialogue
scheduler and browser reading budgets. It falls back to ordinary reading time if
the optional manifest is unavailable. The SQL dialogue scheduler must use the
same measured budget when testing whether a line fits before the deadline. Speech
completion never extends bidding or advances a phase. Normal sales reserve their
complete line; the authored special-item sequences keep their existing budgets.

Crowd assignment follows the visible roster's creature, seating position and depth.
A stable fictional voice selection uses about 20% feminine voices without inferring
anything about a user's identity. Three idle beds load first so the room can start
without all 62 clips. One optional request at a time warms celebration beds and
voices, yielding while the main speech/effect queue is busy or audio is not permitted.
A failed optional clip gets one later retry without cancelling other requests.
An online event or a later mixer restart retries still-missing clips.
Unready voices are skipped; a missing celebration bed uses its ready idle bed.
Decoded crowd audio is still about 39 MiB once all clips are loaded. The mixer limits foreground voices to four, with three
steady ambience beds and up to three retiring beds during a crossfade (ten sources
maximum). Logarithmic density and a compressor bound growth at large attendance.
Default volume is 65%; normal crowd ducks to 35% during speech. Sale uproar is the
brief exception: it begins at hand impact, lasts at most 2.45 seconds/remaining
sale time, and stops scheduling new cheers before the special event. Existing
short calls finish naturally while the background cheering fades. Unobtainium follows that initial
outburst with the selected ripple of disbelief. That ripple also accompanies the
dragon's reveal and the Necronomicon's first spoken line per round. Accepted bids
also trigger it when the increase over the immediately preceding receipt is at
least 50% and at least 20 ears, with a four-second cooldown measured from accepted
bid timestamps. Opening bids, reconnects and ordinary raises bundled into one poll
do not trigger it. The bid cooldown resets each round and does not suppress story
events. It uses at most
three prerecorded layers, weighted by the actual crowd's voice groups and bounded
attendance gain. A separate source group lets it overlap dialogue and item effects.
All seated characters make one exaggerated recoil/rocking motion, staggered across
the room and complete within 950ms. It never grants a winner glow. Repeated cues,
reconnects, and later book lines do not replay it; reduced motion suppresses the
movement. Mute, phase cancellation, and tab hiding cancel the sound. Collective
gasp remains an admin audition.

The Grail loops at 15%, without speech ducking, fading in over two seconds and out
over 1.25 seconds. Cube landing sounds follow the actual CSS hop with a cooldown;
tiny rocking and reduced-motion hops are silent. Every fourth landing uses the
soft settle, while an accepted bid can trigger a curious response. Both cube
effects can play alongside Gruk's voice on their separate effect source; the
existing cooldown, mute and visibility rules still apply. Accepted bids also cue
bounded crowd interest. Reduced motion retains captions and voiced static
closing lines without replaying vigorous crowd motion.

**Verification scope:** automated checks cover catalogue imports, checkout and
ownership, audio source hashes, caption timing and missing-audio fallback. The
JavaScript cache check exercises every bidder voice profile across lot changes.
Browser review covers desktop/390px shop layouts, storefront artwork, sheep and
wish-orb cues, mute without replay, delayed audition cancellation and crowd source
limits at 7/25/50/100 synthetic attendees. These are local presentation checks,
not substitutes for SQL transaction tests or public deployment checks. Packaging changes
also require checking artwork and voice timings in a built image without mounts.

**Review checklist:** use admin **Auction controls > Voice review** for Ronni's five
new lines, the Elder dragon and gasp alternatives. Listen on the demo laptop at
7, 25, 50 and 100 attendees to approve the normal/uproar balance; automated source
limits do not establish subjective loudness. Then run a normal win, Wabbajack,
Unobtainium and wish-orb sale, followed by mute, tab hiding and reconnect. The current
technical checks cover timing, cancellation and fallback; the final performance
and mix choices remain Keenan's listening review. Basic human SQL is implemented;
the complete shared dialogue/audio schedule still needs SQL integration.

The browser creates a fresh presence ID for each document, so duplicating a tab
cannot copy another tab's lease identity. Live presentation emits bubbling
`auction-cue` events for `introduction`, `accepted_bid`, `settled_result`, `sale_impact`, `post_sale`, and `dialogue`, with
stable cue ID, generation, round ID, and item slug. The auction voice adapter
subscribes without deciding timing or ownership. Restoring a page skips past cues;
mute, hidden tabs, stale connections, and reduced motion cancel relevant effects.
Live dialogue has one active line with a stable per-round cue ID, priority and
reading deadline. Reading starts after the room fade and entrance, with 4-6 seconds
based on word count, extended to the measured voice duration plus 250ms when longer. The pitch waits for the introduction, even after bidding opens.
The browser also consults its loaded audio manifest for local closing lines, so
a refreshed voice file cannot be cut short by an older server duration cache.
The server publishes the opening reply first, then an idle line, followed by an
eligible bid reaction before more idle lines. Turns yield to the introduction and
pitch, are at least five seconds apart, and reserve the larger of the reading
budget or measured voice duration, plus one polling second. They never start in the last five seconds or overrun the current deadline.
Idle lines use a shared shuffled pool per item; unused lines carry into later
appearances. Public `dialogue` has `id`, `kind`, `line_index`, `text`, `speaker`,
`starts_at`, `ends_at` and `duration_ms`. Private pool/scheduler fields are omitted.
Missed turns and duplicate cues are skipped; extensions do not reset the dialogue
clock or replay a cue. Hiding a bubble
does not restart its fade. Authored gag beats can interrupt at their animation
cues; cleanup never restores the item introduction. Ordinary sales use the item's
first sold line, or Gruk's fallback; reduced motion shows a static closing line.
Dialogue events include text, speaker and `duration_ms` consumed by the voice adapter.
The sold-pose controller signals hand impact 550ms into its sequence. Only that
callback starts the crowd's outburst for a winning offer, including Unobtainium;
state polling sets the
winner glow without starting motion. The outburst ends at server `post_sale_at`,
independent of the item's gag duration or admin celebration setting. Repeated
updates retain the same animation timeline; reconnects, hidden tabs and reduced
motion do not replay it. Unsold outcomes have no victory outburst. Vanished outcomes
use the same initial outburst, clearing the apparent winner at the disappearance;
reconnect restores the current appearance without replaying the celebration.
The server reserves the complete three-second sale plus the closing reading time
(rounded up, with two seconds for poll/pose handoff, trimmed to one second for
Ronni's closing line), or 7.5/eight/15 seconds for
Unobtainium/Wabbajack/orbs, respectively. Admin celebration settings can extend
these budgets; client speech never changes the shared deadlines.
The prepared book dialogue/mouth reaction and wish-orb drinking sequence were also
checked in the browser, including missing-image detection and motion cancellation.
Sale sequencing was checked for ordinary items, Unobtainium, Wabbajack, and the
wish orbs: post-sale effects wait for Gruk's complete return, with reset cancellation,
reduced-motion restoration, and mute preserved.
The Thundergrumble deed was won for five ears, displayed in the result popup, and
downloaded with the saved name and price. A host gift opened its separate popup
and downloaded successfully; customer pages omitted the grant control. Anonymous
requests returned 401 and another account's download returned 404. Desktop and
390-pixel popup layouts, keyboard text expansion, preview-failure fallback, and
automatic result dismissal at the next lot were checked. The Winnings counter
refresh was also checked after the final browser-code adjustment. Test browser
sessions and disposable databases were cleaned up.

Presentation review is separate from SQL rollback, cross-process scheduling,
restart durability and classroom capacity. See the
[current verification record](auction-plan.md#current-verification-evidence).

## Shop and showcase development

For shop work without the full SQL auction, use the local development services:

```powershell
docker compose up -d --build
```

Open **http://localhost** after startup. Initial setup creates the sample store;
restarting preserves its data. Use the [README](../README.md#local-demo) for the
complete SQL auction demo.

```powershell
docker compose stop        # Stop services
docker compose up -d       # Restart services
docker compose logs -f app # Inspect startup or application errors
```

Do not use `docker compose down -v` unless you intend to delete the local database.

## Local database maintenance

To apply a changed private Gruk password without resetting store data, update
`GRUK_PASSWORD` in `.env`, then run:

```powershell
docker compose up -d app
docker compose exec app python -m gruk.database.setup --configure-admin
```

Fresh setup and reset use that configured password; ordinary restarts preserve
existing credentials. Use [hosting](hosting.md) to apply the same change live.

Only when deliberately discarding the local store and restoring sample data:

```powershell
docker compose exec app python -m gruk.database.setup --reset --confirm-reset orders
```

Reset removes current store records. Its table recreation and seed writes share
one transaction, so a failure rolls the reset back.

## Accounts and request protection

There are two customer account types: private Gruk administrator and regular
customer. Customers register individual accounts through /register or Gruk's popup, using the
same registration service. A case-insensitive unique SQL username is also the public
display name (2-24 normalized characters); relationships use customerId. Passwords
are 4-128 characters and always Argon2id-hashed. Registration fixes isAdmin=0,
isActive=1 and authVersion=1 regardless of client fields. No email/address is required.
Grog's login is disabled and historical records are preserved.

auction_event permits one open event. auction_participant has a composite primary
key (eventId,customerId), elf-count answer, initial allocation, current balance and
join time. A transaction-owned per-participant application lock and the primary key
prevent duplicate allowances. SQL, not the old guest cookie, authorizes room access.
Regular customers receive the answer-dependent 40-1000-ear allowance; the
administrator receives 56,723 once per event. Migration 9 permits that exact host
allowance and adjusts existing administrators in the open event once, preserving
ears already spent. Rejoining, dialogue resets and later restarts never refill it.
After a returning customer requests the back room, "Gruk remembers you" uses the
same automatic entrance transition as a new customer or the host, after the
welcome finishes. This navigation response does not renew the allowance.
Changing accounts replaces auction ownership; logging out removes access. Dialogue
reset clears only presentation state. Bidding and settlement use SQL locally and
on the live site. Public two-customer checks pass; the local 100-customer result
does not establish classroom-network or presentation-device performance.

Loot retains bounded purchase history and an empty winnings section until settlement.
Purchased artwork previews check customer ownership; paths are restricted to local
static/images raster files, with PNG/JPEG database-image fallback. Remote URLs are
never fetched. The administrator's all-customer order view uses the existing public
catalogue images for other customers' purchases; personal Loot preview authorization
remains ownership-restricted. Purchased products use 84-pixel thumbnails, with no raw-image download
controls. Loot places auction winnings before purchases. Owned deeds appear as
linked WebP previews without captions, in a responsive gallery capped at four
columns; the bounded browser loader uses the existing ownership-checked preview route.
Wins without deeds and vanished receipts remain compact text rows below it.
The winnings popup uses compact name/price rows with View deed when available,
without small item thumbnails.
The retired `/loot/items/<id>/download` endpoint returns 410 after login; `/image`
remains an authorized inline preview. Auction `/winnings/<id>/image` also serves
inline artwork; winnings responses provide `image_url` and retain a null
`download_url` compatibility key. Deed PNG downloads remain available. Public
catalogue images remain public; this removes the site's download feature, not the
browser's ability to save a displayed image.
The Loot navigation link reuses the Auction unlock pulse on an owned sold award
(including host gifts). Its first glow persists until a Loot visit after an award;
later awards pulse briefly without a lasting glow. Vanished outcomes do not notify.
`loot-notice.js` stores only the latest award sequence and first-visit preference in
localStorage, keyed by account ID and the SQL event scope. `get_loot_notice` supplies the latest owned sold award
without loading complete winnings history. In the live room, the Loot pulse
waits until the recipient closes the owned result or gift popup;
refreshing an active result also waits for its popup. If a round advances before
a popup can open, announce its saved award at that boundary. Repeated results do
not replay, and storage events synchronize
open tabs. Reduced motion uses a brief static highlight. Blocked storage falls
back to page memory. This is a browser preference, never ownership or access state.
SQL notices consider the current event, while personal winnings retain historical
ownership across events. Neither notice reads nor browser preferences grant funds.
Checkout collects missing fictional shipping details through a CSRF-protected form.

Read administrator credentials from ignored private configuration. Fresh setup
and reset require `GRUK_PASSWORD`; normal startup preserves credentials. Explicit
credential updates revoke old sessions when account credentials/access change.
Use Argon2id helpers; supported legacy hashes upgrade after successful login.
Each process permits at most two concurrent password hash/verification operations,
including legacy scrypt, so additional web threads do not multiply the 64-MiB
Argon2 memory cost. Excess hash calls wait; password strength and login allowances
are unchanged.
Never restore a public administrator password or put secrets in source/tests.

Read role, active status and account version from SQL for protected requests.
SQL auction state polls pass only the signed session's customer ID and account
version into the backend. Its existing participant query checks that version,
active status and current role inside the state transaction, removing a duplicate
authentication connection. It never trusts the session's display name or role;
revoked or malformed identities return 401 and clear the obsolete login keys.
Require administrator access for sales, shipping and database tools; regular
customers see only their own orders. Both order history and the account's recent
orders are bounded to 25 entries. Tools is available to every visitor on store
pages and is currently omitted from the auction room; personal
Gruk reset requires a CSRF-protected POST and affects only that browser's dialogue
but never SQL participation or funds. Database tools remain administrator-only and disabled in
production. Add future auction administration to the room's upper-left
**Auction controls**, with server-side administrator checks on every action.
Login/logout and mutations require CSRF tokens.
Login/logout rotate tokens while preserving the cart and browser allowance. Only
successful authentication within the entry popup preserves the pending dialogue. Ordinary
logout does not revoke another browser; a copied cookie remains usable until
expiry or explicit account revocation.
Quick customers use the same customer role and SQL ownership. Migration 19 adds
`isGuest`, nullable `characterRace` and a unique nullable `guestKey`. Six signed,
browser-bound character offers carry moderated first names and one of goblin,
orc, troll, ogre, tiefling or dragonborn. They expire after four hours. Suggesting
names creates no customers. Two random middle syllables enlarge the name pool;
one bounded SQL lookup filters existing names from each offered set. Generation
and occupied-name retries are bounded. A concurrent collision returns 422 with
`quick_name_taken`, fresh signed offers and the previously selected race. The
browser displays and selects that race's replacement name, focuses its Join
button and requires explicit confirmation. It does not silently rename, submit
again or claim the occupied account. This removes the extra roll request and
reselection from recovery, without reserving names or creating customers while
offering them. A second collision can use the same bounded response; ordinary
entry/registration limits still apply to every confirmation. If bounded fresh
generation fails, the original manual roll-again option remains available.
Invalid, expired or another browser's tokens do not receive this recovery response.
Signup checks its signed visit's existing guest and known name conflicts before
opening the insert transaction. Each worker creates one random Argon2id
placeholder at startup for new unclaimed customers' unused password field.
Sharing that field does not establish a shared credential: password login excludes
`isGuest=1`, while customer IDs and signed visits still own accounts and allowances.
This removes per-arrival password hashing from Quick Character signup. Claiming
atomically writes a fresh, individually salted Argon2id password before clearing
`isGuest`; its parameters and hashing limits are unchanged. Existing rows need
no update or migration.
Signup takes a short transaction lock on the hashed
visit nonce, so concurrent/retried submissions return the same customer; the
existing event participation key continues to enforce one allowance. A random
Argon2id placeholder is unusable for guest login, which explicitly excludes
unclaimed customers. Registration/entry limits and CSRF checks remain in force.

`/customer/keep` accepts only the currently authenticated customer's new password
and confirmation. An atomic conditional update claims an active non-admin guest
once, clears the retry key and increments `authVersion`; the issuing browser gets
a renewed session. It never accepts a target username/customer ID or changes
participation, balance, race or awards. My Account and Loot link to this flow.
Guest logout warns before discarding access, then clears the retry key and revokes
old guest sessions; database records remain. No recovery by public name, account
merge, email recovery or persistent guest-token service is implemented.

The signup uses six front-facing portraits in one WebP atlas. SQL publishes the
saved race with the roster; all browsers assign customers, including absent ones,
in stable SQL seat order to available matching-race appearances. When one race
fills its available seats, the largest remaining footprint gets that race's art
with a bounded width. NPC positions and identity ownership remain unchanged.
The locked navigation board opens the existing dialogue menu and speaks the
distrust line without resetting active questions. Only its lock SVG shakes at
random three-to-six-second idle intervals; unlock, hidden tabs and reduced motion
cancel it. Account and auction dialogs share the parchment/gold frame.
`popups.css` applies one 384-pixel lossless WebP nine-slice frame to broad popup
borders. Action buttons, quick-character cards, categories and utility panels
use smooth brass CSS borders with subtle inset highlights; shrinking the distressed
texture to these thin edges produces jagged detail. The popup's 80-pixel corner slices remain fixed
while straight edges repeat; border painting does not change control dimensions
or require JavaScript. `scripts/build-gold-frame.py` builds the 61,462-byte asset
from the preserved generated source. Portrait circles use matching simple gold
rims. Inputs, product cards, audience nameplates, deed artwork and structural
timber/iron keep their existing borders. Focus and selection outlines remain
independent; disabled buttons stay muted and forced-colour mode uses plain borders.
Explicit primary, secondary and warning button classes in `popups.css` keep
account actions green, retry/close actions brass and sign-out/reset warnings
rust-red across links, buttons and submit inputs. Dialogue and navigation retain
their existing treatments; the back-room question is first in DOM/tab order.
The shop's twelve preset conversation nodes live in `gruk.js`, with delegated
button handling for dynamically rendered follow-ups. `gruk-dialogue-options.html`
supplies the main menu, reusable button template and inline SVG symbols. Text uses
`textContent`; icons and next-node IDs come only from the fixed table. A shared
font keeps the auction option's stationary text identical in size to other choices.
Only its trailing unlocked-padlock SVG pulses (100–115%); reduced motion disables
the pulse, and hover/focus pauses it. The existing entrance controller owns the protected
elf/count/signup steps; ordinary conversation adds no API calls or saved state.
My Account and Loot use the same guest reminder above their headings; claiming
the account removes it. Desktop/laptop windows share the normal menu height and
responsive sign sizing across all pages. Conversation hides shop filters and reduces scene
height and menu spacing; the auction keeps its stage visible with compact bidding
controls. Signup remains bounded by the viewport and scrollable when necessary.

Host audience previews are local additions inside `auction-audience.js`, after
real seat assignment. The 25/50/75/100 targets include existing seated attendees;
no real attendee is removed. Preview entries never enter the shared roster or
audio roster, and disappear on Actual/reload. Label placement reserves Gruk's authored stage footprint, his nameplate and the
current item (with hover margins). It measures once per layout and searches a bounded list of nearby positions in stable priority/seat
order; it does not run a per-frame collision simulation. The active bidder reserves
space first, followed by self, winner/curse and previous bidders. Bidding/reaction
names can try wider horizontal offsets beside the podium, with pointers to their
heads. Partially cropped figures keep an edge-clamped label anchor. Labels that
still cannot fit are hidden. Item decode schedules a fresh layout. Idle labels in front of large NPCs with conflicting default
positions get the last choice, with pointers connecting displaced labels.

`auction-room-effects.js` consumes the existing deduplicated `sale_impact` cue.
Four lanterns add a damped four-second rotation over their uninterrupted idle
sway, easing at each reversal and settling to zero extra rotation. Two clipped
flame-burst layers and two local glows run for at most 2,450 ms, bounded by the
cue's remaining outburst time. The ordinary fire beds briefly grow too. Burst
layers reuse the existing atlases and pause outside the effect. A feathered mask
on the enlarged cell wrappers blends their glow before the crop edges; the idle
fire bed stays unchanged. Post-sale cues
end the fire burst while lanterns finish settling independently. Live-controller
cancellation, hidden tabs, page exit and reduced motion cancel all effect animations. No new database state,
server timing, image download or per-frame lighting calculation is involved.

Separate browsers may log into the same account concurrently, including Gruk.
They share one SQL participant, balance, winnings and permissions; login does not
take over or revoke another session. A failed login in a separate browser also
leaves the existing host signed in. Auction presence permits four active tabs per
account across sessions, aggregates them as one participant, and isolates each
session/tab's departure. An active host auction tab counts toward room activity;
the shop or admin page alone does not keep the auction awake. Keep the private
host credentials with the presenter; students use individual customer accounts.
Read-only responses do not refresh the signed session cookie. This prevents
delayed assets or polls from overwriting newer dialogue or authentication state.
Session changes issue a new cookie with the existing four-hour lifetime.

Production uses bounded inputs, host validation, Secure/HttpOnly/SameSite cookies,
no-store HTML and restrictive response headers. Database reset is disabled there.
The name blocker is best-effort moderation, not an authentication boundary.

Production action allowances use SQL transactions and database time, shared across
workers. Browser limits are checked before network limits, with larger ceilings
for a classroom sharing one address. Clearing cookies does not evade network
limits. There is no account-wide login lockout. Counter keys use HMACs and expired
rows are pruned; unavailable counters reject protected actions with 503.
Browser and network counters share one short transaction in a single parameterized
SQL batch, including commit. Each timestamp is taken after acquiring its counter
lock. Browser rejection stops before the network counter; a network
rejection retains the browser attempt, while a database failure rolls back the
pair and fails closed. The batch uses repeated bound statements instead of a
temporary SQL table. Both 35-browser shared-IP scenarios and concurrent allowance checks
remain required regression coverage.
Each web worker admits at most four SQL counter batches at once, using a small
semaphore before opening the database connection. With two production workers,
at most eight batches compete for the classroom counter. Waiting requests have
three seconds to obtain a slot, then fail closed with the existing 503 response.
The slot is returned even when connection creation or cleanup fails. This bounds
SQL contention; it does not cache allowances, change limits, bypass the browser
check or replace the database transaction. State polling does not use this gate.

| Action | Browser / network requests per 60 seconds |
| --- | --- |
| Login | 10 / 120 |
| Registration | 5 / 120 |
| Checkout | 10 / 300 |
| Entrance choices | 60 / 600 |
| Cart additions | 120 / 1,200 |
| SQL auction bids | 30 / 4,000 |
| SQL auction presence | 240 / 24,000 |
| SQL auction host actions | 60 / 600 |
| SQL auction deed images | 12 / 1200 |
| SQL auction deed previews | 60 / 6000 |

SQL auction mode raises the login and registration network ceilings to 300;
their browser ceilings stay unchanged. Auction action counters use the same SQL
table across web workers. These settings still require the complete capacity run.

A separate in-memory guard precedes dynamic route/database work: 30 requests per
browser and 600 per IP per 10 seconds, at most 4,096 entries per worker. SQL auction
mode raises that network ceiling to 1,200 and counts state polls separately at
20 per browser / 2,000 per network per ten seconds. Static
assets are excluded. Its allowances are per worker and reset on restart; these
are classroom abuse controls, not denial-of-service protection guarantees.
Development disables limits for repeated demonstrations; dedicated tests enable them.

## Presentation and assets

Preserve the desktop timber-shop direction, parchment controls, green/gold accents
and elf-ear currency. Keep text and controls in HTML. Retain URL and database
images on product pages. [Shop content](shop-content.md) holds character copy and
labelled drafts; seed data is authoritative for initial products and prices.

Idle quotes and product pitches must yield to explicit dialogue and transaction
feedback. Support keyboard controls, visible focus, reduced motion and hidden-tab
pausing. Audio failure must not block navigation. The auction scene fits the
space below the shared header and above the bidding bar by scaling proportionally
to fill the frame, with excess foreground cropped. Its layers share percentage
coordinates. The auction uses the available dynamic viewport height; the bidding
bar's iron border closes its lower edge, without an extra bottom timber rail or
page gutter. Only scrolling pages reserve a stable scrollbar gutter; the auction
uses the full viewport width, while still allowing real overflow on unusually
short windows. This preserves room space on short or display-scaled laptop windows
without reducing text or control sizes. Desktop/laptop rules apply from 900 CSS
pixels wide. A shared, bounded `--layout-growth` value stays compact until both
width exceeds 1400px and usable height exceeds 800px, then restores the original
desktop dimensions gradually, completing at 1600px wide and 1000px high. Sign sizing,
shop framing and live controls share this value rather than switching whole
layouts at adjacent viewport sizes. All framed pages share a compact header
below 1000 CSS pixels of viewport height, with a 90px minimum while retaining
navigation text sizes. The sign keeps its intended size and hangs below the beam;
links spread across the remaining width with at least 18px gaps. Only a real
width shortage shrinks the sign, with a 300px minimum. A larger sign can increase
the header above 90px. The full desktop proportions remain unchanged. Between 900 and 999px
wide, the navigation moves below the sign instead of squeezing links. Below 900
CSS pixels wide, existing mobile navigation layouts apply.
Compact framed pages also omit the decorative upper beam. The content panel's
top border and the auction panel's top padding follow the same `--frame-rail-height`
allowance, leaving no empty strip when the beam disappears. As the beam shrinks,
the side timber artwork extends upward by up to 48px beneath the header to hide
its transparent ends; content positions and header height do not change. Shop and aftermath
have no separate upper beam. The shared beam grows from zero to 32px only as both
width increases from 1500 to 1600px and usable height
increases from 900 to 1000px, using the smaller available allowance.
Bid targets remain at least 48px high, with 44px increment controls; narrow laptop
windows reserve extra padding so wrapped
item names clear the iron frame. Inner page frames sit directly beneath the
header, with the hanging sign painted above their top rail. The bidding bar's
decorative iron border uses a transparent nine-slice image so the riveted corners
retain their proportions; text and controls remain HTML.

The auction audience and Gruk scripts are independent presentation layers. The room
shows seven NPCs plus the accepted customer using approved stylized sprites;
the administrator appears as Gruk at the podium instead of taking a seat. Other
browsers consume the same authoritative SQL room state. Fixed seat footprints
preserve layout during artwork edits. Gruk and audience hooks animate accepted
events; they never change balances. Initial scene loading waits for decoded
scenery, entrance poses and audience artwork; slow loading shows a message after
eight seconds instead of revealing partially loaded artwork.

Local Flask development reloads edited templates without enabling the debugger,
so replaced HTML effects do not remain cached alongside newer CSS. Production
keeps normal template caching; deploy matching templates and browser assets together.
Local CSS and JavaScript URLs include a content hash, so changed files receive new
URLs without disabling browser or CDN caching. Production hashes once per worker
at startup; development refreshes the hash after a file edit. Images and audio
retain their existing URLs. Successful public static media/code responses use
`public, max-age=300`; manifests revalidate. Private HTML, SQL state and owned
deeds retain their route-specific policies. Verify CDN response headers after a
release; local origin checks alone do not prove an edge-cache hit.

Serve only runtime files from `static/`. Keep design sources and audio masters
outside it. Record image prompts and source relationships in the lab asset logs;
keep the general artwork credit in [provenance](PROVENANCE.md). Do not generate
new documentation pages for routine checks or expose archive history in the main
README. Original assignment handouts can be retained when actually supplied.

## Development and deployment

Keep related work on feature branches, verify it, and leave changes uncommitted
until the user requests a checkpoint or commit. Public pushes and deployment
require separate authorization. The local and production Compose files
remain separate: local setup runs before Flask; production uses privileged explicit
setup followed by restricted application readiness checks and Gunicorn.

Schema 15 adds `auction_scheduler_state`. Successful ticks commit their heartbeat
with the auction transaction; a failed tick cannot publish a healthy heartbeat.
Every production auction mutation checks shared SQL health under the room lock
and returns 503 when it is stale (three seconds) or failed. State and private
ownership reads remain available, with bidding visibly disabled during recovery.
The scheduler uses its own SQL login, with no password reads or account-role
writes. Web workers cannot update scheduler health or settle a round. Transient
SQL errors use bounded retry delays; unexpected scheduler failures exit for
Docker restart. The scheduler container runs one parent and one spawned worker.
The worker reports each completed attempt, including a handled transient SQL
failure, through a private pipe. If no attempt completes within 30 monotonic
seconds (including startup), the parent terminates the worker, allows five seconds
for shutdown, then kills it if necessary and exits. The existing Docker restart
policy starts a fresh service; the parent never starts a second concurrent worker.
This progress signal cannot publish SQL health or bypass the three-second gate.
Production checks and SQL access run inside the child, so a blocked native driver
cannot block the parent's clock. Manual service stops clean up the child too.

Waiting legitimately has no deadline. Other phases require one; invalid phase or
deadline state fails the tick instead of committing a misleading healthy heartbeat.
Recovery resumes durable deadlines, bids and idempotent settlement. It does not
reset financial records, ignore manual pause, or infer failure merely because a
room is empty or a phase has not changed. Persistent invalid data or unavailable
SQL still requires diagnosis; restarting cannot repair arbitrary corruption.
Release handling stops web, scheduler and renderer before migration and
pins all three to the verified image. Rendering remains a separate supervised
service with its existing job deadline and recovery rules.

The browser keeps presence retries alive even if its first state poll fails.
One visible renewal owns the next five-second timer; hidden tabs stop renewing,
and duplicate visibility events do not create parallel renewal loops. The
eight-second HTTP abort deadline covers both response headers and JSON body
consumption. An interrupted action remains uncertain and retains its request ID.

Production publishes no app/database ports, uses private Docker networks and
Cloudflare Tunnel, and trusts proxy headers only through that configured path.
Secrets, backups and development/design files are excluded from deployment images.
See [hosting](hosting.md) for current deployment status and operational commands.

Use `docker compose exec -T app python scripts/test.py` for disposable-database
checks; add `--pattern test_checkout.py` for focused work. Do not run integration
tests directly against the working store. Run the full suite after structural changes. For transaction,
security or limiter changes, retain rollback/concurrency/ownership checks and
the 35-browser shared-IP scenarios. Use disposable records/databases. Check the
actual browser for presentation changes and the built image for packaging changes.
Routine CI checks the image once without exporting it. Manual release preparation
adds production activation/startup/HTTP checks without taking a database backup.
The normal demo deploy command uses `--skip-backup`; omission retains the optional
backup/download behavior. Failures never trigger automatic database restoration
or reset. The full backup/recovery rehearsal remains optional diagnostics.
Record completed checks in the commit/PR and provenance when relevant; do not
treat old test results as evidence for new code.

## Local verification commands

For an early SQL contention measurement, run
`docker compose exec -T app python scripts/probe-auction-sql.py --customers 100 --seconds 30 --host --npcs`.
Add `--history-batches 30` to include a full recent
adjustment history. These short probes do not establish classroom capacity.
It creates/removes its own database and measures state reads, presence, bids and
scheduler work, including queue delay. It defaults to two threads in one process;
use `--profile` for connection/query timings. Pooling settings come from the
running image, so an older container will not test the new image configuration.
This bypasses HTTP, production limits and browser graphics; it
does not establish classroom capacity on the 4-CPU/8-GB Droplet.

For disposable production integration, build the current image and start its
isolated SQL/web/scheduler/renderer stack:

```powershell
docker build -t gruk-auction-production .
node scripts/rehearse-auction-production.cjs start
# Use the generated manifest path printed by start:
node scripts/rehearse-auction-production.cjs check tmp/gruk-auction-check-ID/manifest.json
node scripts/preview-auction-production.cjs tmp/gruk-auction-check-ID/manifest.json
# In another terminal, for an HTTP diagnostic:
node scripts/probe-auction-http.cjs tmp/gruk-auction-check-ID/manifest.json 20 60
node scripts/rehearse-auction-production.cjs remove tmp/gruk-auction-check-ID/manifest.json
```

The harness creates private synthetic credentials, its own SQL volume and an
automatically assigned loopback port. It verifies a per-stack endpoint marker
before any HTTP account writes. The optional browser bridge serves
`https://localhost:5443` with a temporary self-signed localhost certificate. Accept
that local certificate only for this rehearsal. Use separate browser profiles for
two customers and Gruk; find the generated private `GRUK_PASSWORD` in this run's
`.env.production`. Ctrl+C stops the bridge while retaining its SQL data. Removing
the rehearsal stack deletes that disposable data. The `demo` command above wraps
these same services with your private local Gruk password. This is also a local demo
fallback while public hosting is unavailable; it does not provide remote class
access or prove the public tunnel.
After restarting its web container, run
`node scripts/rehearse-auction-production.cjs refresh <manifest>` to verify and
save Docker's possibly changed port before another probe.
The probe uses production limits and restricted
roles, but excludes browser graphics and the actual public tunnel. Its current
resource limits total 6,528 MiB including the renderer and tunnel reservation,
with all services sharing four CPUs. This is an integration check, not the complete
classroom acceptance run. `remove` deletes only that generated stack, its database
and derived-image volumes, and temporary credentials.

For the repeatable browser check (requires Microsoft Edge), install its pinned
test dependency into ignored temporary storage, then use a fresh stack manifest:

```powershell
npm install --prefix tmp/browser-tools --no-save --package-lock=false playwright@1.58.2
node scripts/auction-renderer-browser.cjs tmp/gruk-auction-check-ID/manifest.json
```

The Prism finale has a separate focused browser check (Chrome by default;
`BROWSER_CHANNEL=msedge` selects Edge). Run it only on a disposable stack:

```powershell
node scripts/auction-finale-browser.cjs tmp/gruk-auction-check-ID/manifest.json
node scripts/auction-finale-browser.cjs tmp/gruk-auction-check-ID/manifest.json --gathering
```

It verifies a real sale, 100 preview audience characters, lights-out, unchanged
deed title, late arrival, reduced motion, reload seeking, one-visit shop closure,
fresh re-entry, stale heartbeat rejection and two offline tabs returning after
the next run starts (including one reloaded tab).
Preview characters exercise graphics; they are not 100 concurrent SQL customers.

Use `--gathering` for the shorter opening-preview regression instead: default
Thundergrumble, queued Prism, a fresh joining tab, switching both tabs to the
Cube without changing the ten-second deadline, closed bidding before the round,
and the next intermission without a stale sword. It uses the same disposable
SQL harness and records `tmp/gathering-browser-result.json`.

Add `--media` for a cold browser media check with 100 visual characters and
simulated 10 Mbps/80 ms networking. It records room reveal, crowd ambience startup,
asset bytes, errors and public origin cache headers in `tmp/media-cold-browser.json`.
This is one browser, not 100 simultaneous media downloads. Use
`node scripts/check-browser-audio.cjs` to decode every generated MP3 in Chrome and
verify channels and duration before a release.

Cold-arrival stress diagnostics are optional and are not called by release
verification. Run them only when investigating delivery capacity:

```powershell
node scripts/probe-auction-arrivals.cjs MANIFEST 50
node scripts/probe-auction-arrivals.cjs MANIFEST 100 --shared-cache
node scripts/probe-auction-arrivals.cjs MANIFEST 100 --api-only --quick-accounts --browser-pacing
node scripts/probe-auction-arrivals.cjs MANIFEST 50 --shared-cache --browser-pacing --reuse-presence-state --quick-accounts --first-arrivals --ui-entry
node scripts/probe-auction-arrivals.cjs MANIFEST 100 --shared-cache --quick-accounts --bidding-burst --browser-pacing
node scripts/probe-auction-arrivals.cjs MANIFEST 100 --shared-cache --bidding-burst --browser-pacing
node scripts/probe-auction-arrivals.cjs MANIFEST 100 --api-only --browser-pacing --npc-hard
node scripts/probe-auction-arrivals.cjs MANIFEST 100 --shared-cache --browser-pacing --scenario=ronni
node scripts/probe-auction-arrivals.cjs MANIFEST 100 --shared-cache --browser-pacing --scenario=book
node scripts/probe-auction-arrivals.cjs MANIFEST 100 --shared-cache --browser-pacing --scenario=prism
node scripts/check-public-media-cache.cjs
# Explicitly authorized live stress test only: creates customers and places bids.
node scripts/probe-auction-arrivals.cjs --live-gruk-bid 50
node scripts/probe-auction-arrivals.cjs --live-gruk-bid 100
node scripts/probe-auction-arrivals.cjs --live-gruk-bid 100 --api-only --browser-pacing
node scripts/probe-auction-arrivals.cjs --live-gruk-bid 100 --api-only --browser-pacing --network-control --tag=idle-network
```

Each arrival sample lasts one minute, with two real Chrome observers and the
remaining clients replaying public asset URLs, polling and sending presence.
Live HTTP clients multiplex these requests over one HTTP/2 TLS session per
visitor. They use the document's fixed finale acknowledgement for presence and
bids, and validate seat admission before measuring. Missing customer figures and
unexpected 409 responses fail the probe instead of being counted as normal bids.
Media uses six streams and 10 Mbps/80 ms pacing per visitor. Normally accounts
are prepared before measurement. `--quick-accounts` instead includes simultaneous
quick-account API entrance flows inside the measured minute. With media enabled,
the observers download the shop concurrently, then receive their own newly created
session and enter the auction; this does not replace testing the actual signup UI.
`--api-only --quick-accounts` excludes media and real browsers. Both report name
collisions rather than silently retrying them. Per-visitor polling starts as each
visitor is admitted, rather than waiting for the slowest signup.
Add `--first-arrivals` to `--quick-accounts` for a separate arrival trial with no
bids or winner target. It retains the complete-admission, sub-second state,
ten-second room reveal and image/audio deadline checks. Stage timings separate
the shop, questions, signup and room request; they exclude human choices, welcome
speech and the shutter animation. The simulator uses the count response's offers,
matching the UI, and applies the browser's eight-second dynamic-request deadline.
For local first arrivals, add `--ui-entry` to measure the two observers through
the actual shop controls, signup, welcome speech, shutter and room navigation.
The remaining HTTP customers synchronize signup with those browsers. Journey
marks distinguish accepted signup, room navigation, decoded background, first
visible scene and completed fade with all current audience artwork. Initial
visible gaps remain failures even after the artwork arrives. `uiEntry.visualReady`
requires both complete scenes and zero initial gaps; it does not override the
existing ten-second aggregate reveal target or any API/media failure. The full
authored welcome/shutter alone lasts about 10.8 seconds, so report that aggregate
failure separately from room-load duration rather than calling the trial a pass.
Optional `--ui-retry-once` lets a failed UI observer press the ordinary signup
button once more to continue visual observation; the initial error remains a
failure and `firstAttemptAdmitted` excludes recovered admissions. This is not an
automatic production retry. The local shared-cache proxy forwards origin cache
headers so cross-navigation browser caching can be measured.

The single-person timing reference uses the same UI and browser pacing with
exactly one visitor. Add `--single-baseline` and use count `1`; the administrator
only prepares the disposable room before measurement. Old visitor presence must
expire first. There are no synthetic clients, bids or administrator polls during
the measured minute. The page still polls and renews presence normally. The
local proxy records dynamic request-to-header time separately from browser
navigation/fetch timing; neither is a pure CPU or SQL measurement.

```powershell
node scripts/probe-auction-arrivals.cjs MANIFEST 1 --single-baseline --shared-cache --browser-pacing --reuse-presence-state --quick-accounts --first-arrivals --ui-entry --tag=solo-1
# Repeat sequentially with fresh contexts and distinct tags solo-2 and solo-3.
node scripts/record-arrival-baseline.cjs tmp/proposed-arrival-baseline.json SOLO_REPORT_1.json SOLO_REPORT_2.json SOLO_REPORT_3.json
node scripts/compare-arrival-timing.cjs docs/arrival-baseline.json LOAD_REPORT.json
```

The recorder refuses to overwrite a reference and retains all raw failures. Its
stage totals partition the measured journey; missing stages remain missing rather
than becoming zero. The comparator reports signed differences from the solo median
and flags a changed runtime fingerprint/image for review. The fingerprint covers
runtime source/assets and root production configuration, excluding private files;
browser, operating system and delivery changes also require explicit review.
The [reference](arrival-baseline.json) records conditions, sample ranges, known
failures and refresh triggers. See [hosting](hosting.md#single-person-arrival-reference)
for the user-facing interpretation. These are optional diagnostics, not added
stress workloads in the normal release command.

Synthetic state cannot regress its generation/revision or change account identity.
Polling and presence recheck visit expiry after sleeping. Reset responses remain
failures, with subsequent generation recovery recorded in `resetResponses`; they
are never silently counted as successful heartbeats.
For a sold Prism, the simulator also leaves at `finale_ends_at` using the latest
server-clock sample, matching the browser's finale controller rather than waiting
for a reset poll. `visitExits` records that deadline or completion-state exit.
`--bidding-burst` sends groups of up to ten ordinary bids every two seconds across
all eligible simulated customers, without a forced browser winner. It requires
at least 30 attempts from ten distinct bidders and reports accepted/rejected
timings plus the first 15 seconds separately. Those opening seconds need at least
ten attempts and sub-second bid/state p95, so later fast requests cannot conceal
an opening miss. Winner/deed timing remains a separate
trial. The browser uses default autoplay policy and a trusted click, with no bypass.
Use `--reuse-presence-state` with `--browser-pacing` to model the current browser's
one-second heartbeat freshness rule. Omitting it retains the older independent
poll loop as a comparison workload; the report records the choice and deferred
poll count. Preparation heartbeats never suppress a fresh document's first poll.
The optional local `--shared-cache --warm-static-from=REPORT.json` control primes
recorded public static URLs from the exact same image before measurement. Both
observers still start with cold browser caches. Newly requested assets can still
miss, and JSON still goes to the origin. This is a local comparison, not a CDN
configuration or release step.

For focused profiling only, `scripts/auction_burst_timing.py` can be mounted on
the disposable app's Python path and selected as `auction_burst_timing:app` in
place of `app:app`. It refuses an image without the rehearsal identity file and
is excluded from runtime images with the other scripts. Its duration-only
`Server-Timing` headers report application handling, SQL checkout, driver calls,
the room-lock batch, rate-limit handling and authentication. Entrance profiling
also separates hashing-slot wait, actual hashing, guest creation and event join.
Duration-only `signup-timing` log entries retain server completion after a client
timeout; they contain no names, credentials, cookies, SQL text or parameters.
Components overlap;
SQL durations include waits and are not database CPU measurements. Application
time ends at response headers and excludes Gunicorn queueing and body transfer.
The probe records matching request/first-byte timings and cache-origin timings,
without SQL text, parameters or credentials. Restore the ordinary startup command
after profiling; never enable this wrapper on the public server.

`--api-only` isolates API work from media traffic. `--browser-pacing` waits
after each response and keeps one request outstanding per loop, matching browser
poll/presence pacing; the default fixed-rate pressure mode allows two outstanding
requests and records missed slots. Do not compare those workloads as equivalent.
For a live API or media comparison, `--network-control` samples a small public favicon
over a separate HTTP/2 connection five times before and after load, and about once
per second during the same measured minute. It records cache status, first-byte
time, complete response time and errors separately from auction requests. Compare
cached HIT samples; this checks latency/jitter, not available download bandwidth
or origin processing time. `--tag=NAME` preserves prior result files when repeating
a comparison. Pause unrelated downloads and record that condition in the results.

Evidence in `tmp/arrival-*.json` includes request failures and aborts, decoded
dialogue at cues, decoded table art at reveal, and Prism dark-art/storm readiness.
Table reveal checks inspect the actual stage visibility and blackout/loading
ancestors, rather than using the speech-ready class alone. They retain each
mounted lot's first visible readiness result and record when a late image finally
decodes; a later success never erases a missed deadline. Showing the bounded
artwork placeholder is also a failed readiness target, even if it later recovers.
Failed requests include
their origin. Only CSP-blocked Cloudflare Insights telemetry is reported separately
from game assets; no site CSP policy is weakened.
Explicit obsolete-preload or presentation-pause aborts are treated as intentional.
Finale navigation also permits aborted room requests only when the observer saw
the finale, recorded its leaving state at pagehide, and reached the expected
aftermath URL within one second of the abort. Other aborts and timeouts remain
failures. The quick-account observer separately identifies obsolete shop product
images and shop speech cancelled by entry: the originating request must belong to
the shop, pagehide and room navigation must coincide within one second, and the
room's account must match the newly admitted customer. These cancellations remain
in the report with their evidence; room assets and HTTP/timeouts get no exemption.
Browser winner checks require an
accepted browser bid and an owned award. The 500 ms timer starts when the browser
receives the results response that makes the popup due, ending when its decoded
deed is visibly rendered. It includes local popup preparation, but does not measure
server settlement-to-poll latency. No observed winner means unverified, not a pass.
Prism suppresses its normal popup, so that scenario measures finale readiness and
the separate Ronni/book trials measure deeds. Live runs use normal DNS/HTTPS,
make no admin setting changes and never reset data. Generated test accounts and
their fictional bids/awards remain in SQL. The two browsers and all HTTP clients
share the development machine's Internet connection, not classroom Wi-Fi.
Per-visitor pacing is a ceiling, not provisioned bandwidth: 100 visitors paced at
10 Mbps can collectively demand up to 1 Gbps through that one connection. A large
media burst can saturate the generator's link even with no other downloads.
Separate API and media results, inspect cached-file latency and server evidence,
and do not attribute an end-to-end slowdown to the backend without corroboration.
Stable tiny-file latency does not prove enough capacity for the full media burst.

Optional native-browser smoke checks use the same verified disposable manifest:

```powershell
node scripts/check-browser-compatibility.cjs MANIFEST --engines=chrome,firefox,webkit
node scripts/auction-renderer-browser.cjs MANIFEST --arrival-only
node scripts/auction-renderer-browser.cjs MANIFEST --transitions-only
```

Install the selected Playwright engines first. Chrome/Edge use installed browser
channels; `GRUK_FIREFOX_EXECUTABLE` and `GRUK_WEBKIT_EXECUTABLE` optionally select
local Playwright browser executables. The compatibility check uses real quick-account
controls, deliberately exercises a recoverable name collision, unlocks audio with
a trusted click, and checks keyboard preview navigation, identity and a 1280x620
viewport. Engine availability and unsupported Web Audio are recorded explicitly.
After verifying the disposable endpoint, its private administrator stages an
ordinary room with current and next previews. The keyboard assertion requires
multiple enabled slots and cannot depend on a preceding test leaving a lot active.
Windows WebKit is not native macOS Safari certification. Results are in
`tmp/browser-compatibility.json` with per-engine screenshots.
The arrival check delays the background for five seconds and rejects any visible
scene frame before background decoding. It also runs in the full browser fixture.
It additionally isolates the first visitor's empty waiting state, then a gathering
preview with delayed table art. Both states and the delayed request must occur;
any visible room frame before the opening item decodes fails the check.
The sleep-to-wake variant repeats that assertion with reduced motion.
The transition-only check holds current image decoding for 3.4 seconds and checks
every sampled reveal frame for Cube (normal/reduced motion) and Demon Fruit.
It skips the broader audience/deed tests; it is not a replacement for those checks.
The broader audience fixture holds state and presence delivery while supplying
synthetic renderer results. It isolates the live clock and explicitly exercises
the actual curse update at 249 and 250 ms after settlement, then restores it.
The browser runner closes incoming and upstream proxy connections, follows the
refreshed disposable port after restart, and records cleanup before reporting
success. Assertion and cleanup failures remain in its report.

For a separate generator connection, manually dispatch **Optional public arrival
check** in GitHub Actions. It creates the same disposable live accounts and bids,
uses the existing hosted runner and uploads timings/screenshots, even on failure.
It never runs on push/PR and is not a release gate. Begin with 50 load customers.
Set a shared UTC start roughly six minutes ahead (at most 15 minutes), allowing
browser setup and account preparation, and launch the local observers:

```powershell
node scripts/probe-auction-arrivals.cjs --live-gruk-bid 2 --observe-only --network-control --start-at=YYYY-MM-DDTHH:MM:SSZ --tag=separate-viewers
```

Observer-only mode creates two customer browsers, sends no bids or synthetic
asset traffic, and leaves the winner target unverified. The runner's usual two
Chrome browsers still test the winner. Compare actual `startedUtc` and measured
windows, not merely requested start times. The combined trial has 52 or 102
customers, with four real browsers across two connections. It is neither 100
independent rendered browsers nor proof of classroom Wi-Fi or the whole demo.
Early preparation failure or a missed synchronized start invalidates the pairing.
Keep the runner and viewing-network evidence together; CDN geography can differ.

Local mode verifies the generated disposable identity before writes and uses
shortened gathering/intro timings and normal demo 15/30-second bidding to include
a transition. NPC bidding defaults to off to obtain an observed browser winner;
use `--npc-hard` for the separate local backend control with ordinary NPC bidding.
Live mode never changes NPC difficulty. The queued-Prism trial starts late in the preceding round and queues
Prism through the real admin action. Separate minutes do not prove a complete
multi-minute demo. Its optional shared-cache proxy is
only a diagnostic comparison, not evidence that Cloudflare is configured correctly.
Start with 50 live clients and inspect results before escalating to 100. Keep these
stress trials separate from the mandatory normal winner-popup release check.

Customer seat assignments are retained for reconnects. At the highest saved seat
number, a new arrival can reclaim an offline customer's
seat under the existing exclusive room transaction. A live presence lease protects
its seat. Reassignment clears only the old seat number, preserving identity,
balances and awards; failure to admit the new tab rolls both assignments back.
If every assigned seat is live, allocation checks unused numbers from 7 through
206 before rejecting the arrival. Sparse saved numbering must not shrink the
200-customer capacity. The same lock prevents concurrent arrivals claiming a gap.
The limit therefore bounds simultaneous occupancy rather than historical signups.

The browser reserves visual places only for present customers. It retains each
visible customer's placement while others arrive or leave, and releases departed
places for reuse. The existing spaced, race-aware appearance order still chooses
new places. A fresh browser can have a different visual seating history; SQL
identity, ownership and bidding never depend on these presentation positions.

Add `--art` to that command for a short artwork diagnostic instead of the finale:
it measures cold-cache shop/auction image bytes, room readiness and a ten-second
100-character frame sample, then captures the shop, crowd and a 1280×720 viewport
at 150% display scaling. Set `ART_CHECK_LABEL=before` or `after` to keep separate
`tmp/art-*-metrics.json` and screenshot files. These local headless measurements
are comparative diagnostics, not presentation-laptop or network capacity guarantees.

This check uses three isolated sessions, controlled short rounds, real customer
bids, private deeds and worker restarts. It changes only that disposable room's
settings. After it finishes (and after other checks using that SQL server finish),
test automatic scheduler recovery on the same disposable stack:

```powershell
node scripts/check-auction-watchdog.cjs tmp/gruk-auction-check-ID/manifest.json
```

This freezes the actual scheduler child, checks Docker's automatic restart and
exactly-once settlement of a saved bid, then pauses SQL for 15 seconds and checks
recovery with balances and manual pause preserved. It writes
`tmp/auction-watchdog-recovery.json`. Stop the stack afterward; use fresh stacks
for capacity measurement.

For one-minute backend checkpoint checks, obtain the exact built image ID and run:

```powershell
docker image inspect gruk-auction-production --format '{{.Id}}'
# Replace sha256:IMAGE with the complete ID printed above:
$env:GRUK_CHECK_PREFIX = 'auction-capacity-4cpu'
$env:GRUK_PROBE_DEEDS = 'normal' # Default: three staggered Loot visits and actual winner preview
node scripts/run-auction-capacity-cycles.cjs sha256:IMAGE
node scripts/summarize-auction-capacity.cjs auction-capacity-4cpu
Remove-Item Env:GRUK_PROBE_DEEDS
```

The runner defaults to one 100-customer, one-minute check; pass `50` after the
image ID when a smaller check is useful. It creates and removes its disposable
stack, verifies the approved auction defaults without changing them, and retains
HTTP/resource/SQL/scheduler evidence under `tmp/`. Helpers are
`run-renderer-load.cjs`, `measure-auction-scheduler.py`,
`observe-auction-capacity.py` and `finish-auction-capacity.py` in `scripts/`.
Normal mode seeds four existing deeds for each of three customers, staggers their
Loot visits by 15 seconds and downloads one PNG each. One of the 100 customer
accounts uses a real Edge browser in place of a simulated polling client. It bids
through the actual controls and wins a new award without artificial funding or
changed round timings. No HTTP helper fetches that winner's new preview first.

The mandatory winner-popup test uses the same pinned Playwright installation as
the browser check above. It records the native image decode completion and samples
popup/image visibility at animation frames. The result must be decoded and visible
at popup opening or within **500 ms**; missing popups/images, browser errors and
slower delivery fail the command. The six-second results setting stays unchanged.
The JSON report contains `winner_popup` timing, readiness-at-opening and pass/fail;
`tmp/auction-capacity-winner-*.json` and `.png` retain the detailed sample and
screenshot. This is one observed win, not a p95 or public-network guarantee.
Unchanged correctness, ownership, rate-limit and recovery tests remain mandatory.

The 35-gallery/144-cold-deed burst, duplicate exports and noisy downloader are
an optional diagnostic, not the routine release gate. Use it after renderer,
cache, queue or server-resource changes, or for a specific performance problem:

```powershell
$env:GRUK_PROBE_DEEDS = 'stress'
$env:GRUK_CHECK_PREFIX = 'auction-capacity-stress'
node scripts/run-auction-capacity-cycles.cjs sha256:IMAGE 100 60
node scripts/summarize-auction-capacity.cjs auction-capacity-stress
Remove-Item Env:GRUK_PROBE_DEEDS
```

The legacy value `1` still selects stress mode. `none` disables deed traffic for
isolated HTTP diagnostics; it does not satisfy the normal release check. Reports
record the selected mode so stress results cannot be mistaken for ordinary load.
The HTTP client permits up to four connections per customer and honours the
server's connection-close policy. Set `GRUK_PROBE_FRESH_CONNECTIONS=1` only
for a separate connection-churn stress diagnostic; its results are labelled.
To isolate Docker Desktop port forwarding, set `GRUK_PROBE_NETWORK=linux` and
`GRUK_PROBE_DEEDS=none` before
running the same command. This uses the pinned Node 26.4.0 helper image in the
verified disposable app's network namespace, with the generator on CPUs 4-5 and
the backend still on CPUs 0-3. It requires at least six Docker logical CPUs;
the helper's 256-MiB limit is external load-generator overhead, not server capacity.
Only scripts and generated fixture files are mounted; endpoint identity is checked
before account writes. Remove the environment variable to return to the host path.
Avoid concurrent load tests on this machine. A nonzero exit preserves the failed
result; the report is backend evidence, not laptop graphics or public-network
acceptance. One minute does not cover a complete ten-item cycle or prove
long-duration stability. For an explicitly requested longer soak, run
`run-renderer-load.cjs <manifest> <customers> <seconds>` on a fresh stack.
Current results and remaining gates belong in the
[auction plan](auction-plan.md#current-verification-evidence).
