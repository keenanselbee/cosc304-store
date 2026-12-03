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

## Database and transactions

Use `get_connection()` and close connections in `finally`. Bind input values with
SQL `?` placeholders; validate any identifiers before interpolation. Escape text
in generated HTML and keep currency formatting in the presentation helper.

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
Big Friendly Greeting Device and Wabbajack.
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
Ronni's two head poses are presentation assets: the lower 70% always comes from
the same base sprite so hands, dress and legs never jump. Automatic pose changes
follow her lines and respect reduced motion; administrators can compare either
pose manually. Her stable SQL slug remains `ronni-the-witch` despite the display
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
shorter flights; all effects stop before the closing line. No Gruk or dragon
voice layers are included. The four effects share mute and cancellation, and a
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
or blocked audio leaves the visual preview usable. No sheep voice is included.
Missing required artwork disables the preview. No mutation requests are sent.
Future confirmed sale playback must deduplicate by round and leave normal staff
ownership/charges unchanged; the preview does not implement settlement.

The seven-orb set is one `auction_item` and one event-lineup entry. Its transparent
catalogue image also supplies seven CSS sprite crops: the four-star orb stays in
the centre while six wrappers orbit, counter-rotating the artwork to keep the
stars upright. This slug-specific presentation needs no additional SQL columns.
Orbiting and sparkles pause with the room and stop for reduced-motion preferences.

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

## Planned auction implementation and SQL handoff

This section describes future work. Existing auction entry/catalogue SQL stays in
place. Keenan will primarily implement the new schema, parameterized queries and
transaction bodies. Codex can prepare the Flask handlers, presentation integration,
scheduler caller, request protection, Python function scaffolding and tests before
those SQL bodies exist. Keep this boundary to ordinary functions and dictionaries;
no ORM, generic repository framework, migration framework or new queue service.
Agree the [round rules](auction-plan.md#round-rules-to-settle-before-sql-implementation)
and result shapes first so the frontend and SQL do not evolve independently.

### Proposed function contracts

Names below are proposed interfaces, not existing callable functions. Derive the
customer/administrator identity from server authentication, never submitted names
or role flags. Keep all auction amounts as integer ears; preserve decimal arithmetic
in the existing shop.

| Operation | Inputs from trusted application code | Required result / SQL responsibility |
| --- | --- | --- |
| `get_room_state` | Event, authenticated customer, optional last revision | Database UTC, revision, current round/item, phase/deadlines, leader/latest accepted bids, bounded public roster and this customer's balance/eligibility. Read a consistent state; no settlement or bid side effects. |
| `place_bid` | Event/round, authenticated customer, explicit amount, request ID | Accepted bid ID and authoritative updated state, or a specific rejection. Lock/recheck participation, round, deadline, increment and funds; persist accepted request identity atomically. |
| `settle_round` | Round and internal scheduler operation identity | Saved outcome, final bidder/offer, actual charge and settlement time. Repeated calls return the same settled result; normal charge and saved ownership outcome commit or roll back together. |
| `advance_round` | Event, expected current round/revision, internal operation identity | Exactly one next round with stored lineup position, item snapshot and fresh phase times, or no transition. Respect pause and unsettled results. |
| `get_winnings` / owned-image lookup | Authenticated customer, bounded page or round ID | Customer-owned normal sold rounds joined to their saved item/artwork, plus separately labelled vanished receipts. No cross-customer downloads or ownership from vanished/unsold outcomes. |
| Presence, NPC actions and host controls | Authenticated actor or internal scheduler action, expected round/revision, request ID | Stable seats, bounded presence updates, persisted NPC schedule/action identities, authorized control/moderation changes and safe retry results. Finalize NPC representation before implementing these SQL bodies. |

Define field types, nullable values and errors alongside the stubs. At minimum,
distinguish unauthenticated/forbidden, stale or closed round, insufficient funds,
too-low offer, throttled and unavailable database. API endpoints must return usable
JSON errors, including guard failures for GET polls; the current limiter uses
`request.is_json`, which alone does not identify a GET JSON API. Include `Retry-After`
when throttled. Clear private browser state on logout/account change; ignore older
responses after a newer revision or a different authenticated session is displayed.

A bid request ID belongs to the authenticated actor and submitted payload. A retry
after a lost response returns the accepted result even if the round has since closed;
reusing that ID with a different amount/round is a conflict. Check current authority
before disclosing any saved result. The client disables repeat clicks while pending
and resolves an ambiguous outcome with the same ID rather than inventing another bid.

### Schema and transaction requirements for Keenan

- Extend the current schema with round and bid records, keys/checks/indexes and only
  the additional state required for seats, schedules and controls. Unique constraints
  must prevent duplicate round sequence numbers, accepted request IDs and scheduled
  actions. Ensure at most one active round per event with a constraint or transaction
  locking that is exercised by tests.
- Snapshot the item's name/artwork reference, opening/increment rules and settlement
  behavior used by the round. Catalogue edits must not rewrite past receipts or
  change an active round's charging behavior. Preserve referenced awarded artwork.
- Lock a round and the affected participant/balance in a consistent order across
  bidding and settlement. Read database time after obtaining the relevant locks.
  No acceptance at/after close, no negative balances, and no duplicate charges.
  The next round cannot open until the previous outcome is committed. With only
  one live lot and no other auction spending, a separate reservation system is
  unnecessary; recheck the actual balance during settlement.
- A sold round records one collectible copy. Save final offer and actual charge
  separately; normal charge equals the offer, vanished charge is zero, unsold has
  no winner. Unobtainium never deducts then refunds. Round results plus starting
  allocations must explain each balance; future adjustments would need their own
  recorded reason rather than an unexplained balance overwrite.
- NPCs need persistent identities that cannot log in, finite event balances and
  the same bid/settlement invariants. Resolve their foreign-key representation and
  receipts explicitly; do not invent an admin account or use a submitted display
  name as identity. Automatic Gruk later reuses the existing private administrator.
  Presence is separate from participation: tab closure never deletes a seat,
  allowance or win. Throttle presence writes rather than updating on every poll.

### Preparation and integration checks

Before the SQL implementation, use a deliberately selected development/test backend
behind the same small functions. It may provide scripted states and failures for
routes and browser rehearsal, but must not write into the working store or be a
fallback after a SQL error. Production must reject its configuration. Keep its
scope small; it cannot validate SQL locking, durability or classroom capacity.
Label simulated results in the rehearsal UI and keep them out of submission claims.

Prepare acceptance tests against the contracts, then run the SQL versions on
disposable databases as Keenan fills in each body. Use real concurrent connections
for competing bids, deadline races, repeated settlement and duplicate scheduler
actions. Inject failures after balance changes but before outcome commit and assert
complete rollback. Test ownership, CSRF, forged identities, stale roles, logout,
reconnect, vanished/unsold outcomes and previous-win preservation after rotation.

Round/NPC scheduling is server-owned and recovers from persisted SQL state; it does
not depend on GET polls, browser timers or one in-memory timer in each Gunicorn worker.
Choose a small supervised scheduler entry point and verify no-viewer progression,
restart recovery and duplicate execution before enabling automation. See the plan's
[classroom acceptance](auction-plan.md#classroom-traffic-and-acceptance) for traffic
settings and measured targets; leave the current limit descriptions below accurate
until implementation changes them.

Update migration ordering, known-table/reset lists, schema validation and production
readiness together. Extend `grant_runtime_permissions` in `gruk/deployment.py` with
only required table/column rights: runtime presently cannot update auction balances
or write future rounds/bids. Verify bid, settlement, scheduler and recovery using
the restricted application SQL login in the built image, not just local privileged
SQL. Schema upgrades preserve existing shop records, allowances and wins. Catalogue
artwork/dialogue and later `delay-orc` speech use asset imports/mappings, not migrations.
Any scheduler startup changes require built-image and release/recovery checks.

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
Changing accounts replaces auction ownership; logging out removes access. Dialogue
reset clears only presentation state. Bidding and settlement remain future work.

Loot retains bounded purchase history and an empty winnings section until settlement.
Purchased artwork downloads check customer ownership; paths are restricted to local
static/images raster files, with PNG/JPEG database-image fallback. Remote URLs are
never fetched. Catalogue images remain public: downloads are a convenience, not DRM.
Checkout collects missing fictional shipping details through a CSRF-protected form.

Read administrator credentials from ignored private configuration. Fresh setup
and reset require `GRUK_PASSWORD`; normal startup preserves credentials. Explicit
credential updates revoke old sessions when account credentials/access change.
Use Argon2id helpers; supported legacy hashes upgrade after successful login.
Never restore a public administrator password or put secrets in source/tests.

Read role, active status and account version from SQL for protected requests.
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

Production uses bounded inputs, host validation, Secure/HttpOnly/SameSite cookies,
no-store HTML and restrictive response headers. Database reset is disabled there.
The name blocker is best-effort moderation, not an authentication boundary.

Production action allowances use SQL transactions and database time, shared across
workers. Browser limits are checked before network limits, with larger ceilings
for a classroom sharing one address. Clearing cookies does not evade network
limits. There is no account-wide login lockout. Counter keys use HMACs and expired
rows are pruned; unavailable counters reject protected actions with 503.

| Action | Browser / network requests per 60 seconds |
| --- | --- |
| Login | 10 / 120 |
| Registration | 5 / 120 |
| Checkout | 10 / 300 |
| Entrance choices | 60 / 600 |
| Cart additions | 120 / 1,200 |

A separate in-memory guard precedes dynamic route/database work: 30 requests per
browser and 600 per IP per 10 seconds, at most 4,096 entries per worker. Static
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
coordinates. Inner page frames sit directly beneath the header, with the hanging sign
painted above their top rail. The bidding bar's decorative iron border uses a
transparent nine-slice image so the riveted corners retain their proportions;
text and controls remain HTML.

The auction audience and Gruk scripts are independent presentation layers. The room
shows seven NPCs plus the accepted customer using approved stylized sprites;
the administrator appears as Gruk at the podium instead of taking a seat. Other
browsers are not synchronized yet. Fixed seat footprints preserve layout during
artwork edits. Gruk and audience hooks animate accepted events once bidding is
implemented; they never change balances. Scene loading waits for the visible
cutouts and Gruk poses, with the existing three-second fallback.

Local Flask development reloads edited templates without enabling the debugger,
so replaced HTML effects do not remain cached alongside newer CSS. Production
keeps normal template caching; deploy matching templates and browser assets together.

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
adds production startup/HTTP checks; reserve the full recovery rehearsal for
deployment/schema changes and pre-demonstration readiness.
Record completed checks in the commit/PR and provenance when relevant; do not
treat old test results as evidence for new code.
