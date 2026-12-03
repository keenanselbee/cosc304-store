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

The development rehearsal uses `RehearsalRoom` behind the authenticated
`gruk/routes/auction_live.py` adapter. Its shared state, clock, balances, receipts,
and scheduler are process-local simulation. Existing entry/catalogue SQL remains
authoritative for account access and initial allowances; the rehearsal never writes
auction balances to SQL. It proves neither SQL concurrency nor restart durability.
`AUCTION_BACKEND=sql` currently rejects startup, and every function in
`gruk/auction/sql_backend.py` raises `sql_not_implemented`; there is no fallback.
Production rejects rehearsal mode even with its dedicated launcher enabled.

Keenan owns the future DDL, parameterized queries, and short transactions. Preserve
existing participation, the [round rules](auction-plan.md#round-rules-to-settle-before-sql-implementation),
and the following ordinary function/dictionary boundary. No ORM, migration
framework, or queue service is needed. Enabling SQL routing and a durable scheduler
is a later integration change, after these bodies and their acceptance checks work.

### Implemented adapter contracts, future SQL bodies

These signatures exist in `sql_backend.py`; its bodies are deliberately unimplemented.
The adapter constructs `actor = {id: 'customer:<customerId>', name, is_admin,
balance, starting_ears}` from authenticated account/participation reads. SQL must
recheck current authorization, eligibility, and funds under its transaction, rather
than treating the snapshot's balance or role as proof of current authority. JSON
cannot select another actor. Internal NPC IDs use `npc:<id>`, never a login.
Keep auction amounts as integer ears; preserve decimal arithmetic in the shop.

| Operation | Inputs from trusted application code | Required result / SQL responsibility |
| --- | --- | --- |
| `get_room_state(actor)` | Trusted actor | Consistent read-only state; no registration, expiry, bids, or settlement during GET. |
| `update_presence(actor, data, session_id)` | `data`: generation, tab_id, visible; server-derived login/session identity | Upsert/remove one 15-second tab lease and return state; aggregate unique eligible humans, not tabs or NPCs. Serialize arrival/wake with room transitions. |
| `perform_action(actor, data)` | generation, request_id, action, action fields below | Dispatch validated bid/admin action; return `{ok: true, request_id, status, state}` plus `bid_id` for accepted bids or `operation_id` for queued controls. A receipt retry reports its current queued/applied/failed status. |
| `place_bid(actor, data)` | Same bid payload: generation, round_id, request_id, explicit amount | Same accepted receipt/state shape as the dispatcher; lock/recheck identity, presence, eligibility, generation, round, DB deadline, increment, and funds. Never increase the submitted amount or extend the deadline. |
| `settle_round(round_id, operation_id)` | Internal scheduler identity, not HTTP JSON | Return the saved result. Charge and outcome commit together once; repeated calls return that outcome. |
| `advance_round(generation, round_id, operation_id)` | Internal expected generation/current round and operation identity | Return authoritative state after an idempotent transition or no-op; never advance through unresolved settlement or queued operations. |
| `adjust_auction_balances(actor, data)` | Same adjustment payload as the dispatcher | Same queued/applied/failed receipt/state; snapshot recipients and apply one complete batch after settlement. |
| `tick()` | No browser inputs | Run due persisted lifecycle/NPC work and recover missed transitions; callers ignore its return. Use DB UTC and unique operation identities across workers. |
| `get_winnings(actor)` | Trusted actor | At most 100 own saved result dictionaries, including labelled vanished receipts. |
| `owned_image(actor, round_id)` | Trusted actor and requested round | Saved item dictionary for this actor's sold outcome, otherwise `not_owned`/404. Never accept a client path or grant vanished ownership. |

`perform_action` accepts `bid`; admin-only `pause`, `resume`, `reset_room`,
`settings` (`settings_revision`, `settings` dictionary), `select_item` (`slug`, only
paused between rounds), `restrict` (`actor_id`, Boolean `restricted`), and
`adjust_balances`. Adjustment fields are `mode` (`grant`, `reset`, `npc_refill`),
`scope` (`customers`, `npcs`, `all`), Boolean `include_admin` (default false),
trimmed `reason` (1-160 characters), and `amount` (grant only, 1-100000).
NPC refill is only for `scope=npcs`, excludes Gruk, and snapshots the selected
preset allowance. The customers scope includes offline enrolled customers and excludes Gruk.
The rehearsal-only `fault` action injects settlement failure; SQL acceptance uses
test fixtures for rollback injection, never a public production fault switch.

State keys are `simulation`, `server_time`, `generation`, `revision`, `phase`,
nullable `deadline`/`empty_deadline`, `paused`, nullable `round`/`result`, `settings`,
`settings_revision`, `me`, `roster`, `juice`, and the last ten `bids`. SQL must set
`simulation=false`; the rehearsal adapter's hard-coded simulation label on the
winnings response must also be updated when SQL is connected. `me` contains only
the current actor's id/name/balance/eligible/is_admin. Public roster rows contain
id/name/kind/seat/present/leading; balances and eligibility plus pending operations,
adjustment audit rows, and fault diagnostics are admin-only. Keep NPC scheduling
internals private. Return copied dictionaries, not mutable shared state.

A round saves id, item snapshot, settings snapshot, opening/increment, nullable
leader `{id, name}`, amount, nullable result, bid/effect deadlines, and the disclosed
NPC ceiling/budget/policy. Result keys are `round_id`, `item`, `outcome`
(`sold`, `vanished`, `unsold`), nullable `winner_id`/`winner_name`, `offer`, `charge`,
`settled_at`, nullable `post_sale_at`, and stable `cue_id`. Winning outcomes reserve
three seconds for Gruk's complete sale animation before `post_sale_at`; add this
interval to the item's effect/celebration budget before the shared result deadline.
The browser starts item effects only after the pose controller signals completion,
and never before that shared timestamp. Cancellation suppresses delayed reactions.
Unsold has no winner and zero charge; vanished
keeps the offer/winner with zero charge and no downloadable ownership.
All external times are UTC epoch **milliseconds**, including `server_time`, bid
`time`, settlement time, and deadlines; inactive deadlines are null. Use SQL
`datetime2`/`SYSUTCDATETIME()` internally and convert once at serialization.

`contracts.py` is the shared validation source. Defaults and inclusive bounds:

| Setting | Default | Bounds |
| --- | --- | --- |
| opening / increment | 5 / 5 ears | 5-10000 each |
| bid_seconds | 15 | 10-60 |
| gathering_seconds / intro_seconds | 10 / 6 | 3-30 / 3-15 |
| result_seconds / celebration_seconds | 6 / 3 | 3-15 / 3-10 |
| grace_seconds / sleep_seconds | 30 / 60 | 10-120 / 15-300 |
| difficulty | normal | off, easy, normal, hard |
| crowd_scaling / auto_start | true / true | actual Booleans |

Reject Boolean values masquerading as integers. Bids are 5-1000000, balances
0-1000000. Request and tab IDs are 8-80 ASCII alphanumeric/hyphen/underscore
characters. A new round snapshots settings; an edit cannot reprice its accepted
offer or deadline. Grace/sleep timing snapshots the settings at the start of that
idle cycle. NPC presets `(ceiling, offers, refill)` are Off `(0,0,0)`, Easy
`(10,2,60)`, Normal `(20,3,100)`, and Hard `(30,4,150)`; use the plan's account-based
crowd scaling, no empty-room offers, no NPC counterbids, and no offers in the last
five seconds. Rehearsal bounds are 200 humans plus seven NPCs, 512 live tab leases,
and 10000 accepted action receipts. SQL needs bounded reads/leases but must retain
durable receipt history rather than copying the disposable history limit.

Raise `AuctionError(code, message, status=409, retry_after=None)`. The adapter emits
`{error, code, retry_after}` JSON; global early guard errors emit `{error}` JSON,
including GET polls without a JSON content type. Include `Retry-After` seconds for
429. Codes include `unauthenticated`/401; `not_joined`, `forbidden`, `restricted`/403;
`not_owned`/404; `stale_generation`, `stale_round`, `round_closed`, `not_present`,
`already_leading`, `too_low`, `insufficient_funds`, `request_conflict`,
`stale_settings`, `not_paused`, `room_full`/409; `invalid_input`, `invalid_settings`,
`invalid_request`, `invalid_action`, and
`no_recipients`/422; and `too_many_tabs`, `throttled`/429. Malformed/non-dictionary
JSON is `invalid_input`/400, CSRF failures are `http_error`/403, unavailable routes
are `http_error`/404, unimplemented SQL is `sql_not_implemented`/503, rehearsal
history exhaustion is `rehearsal_full`/503, and unexpected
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
at least 20 ears.","retry_after":null}` with HTTP 409. The backend never silently
turns that request into a 20-ear bid. Test actors, examples, and assertions are in
`tests/test_auction_rehearsal.py` and `tests/test_auction_sql_handoff.py`.

### Schema and transaction requirements for Keenan

Proposed shapes below are a DDL handoff, not installed tables. Prefer keeping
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
| `auction_npc_participant` | eventId/npcId PK, fixed name/seat, startingEars/balance bounds, eligibility; seven finite non-login identities. Spend/refill history uses the same rounds and adjustment rows. |
| `auction_presence` | eventId/customerId FK, hashed server session identity, tabId, expiresAt; composite PK across those identities and expiry index. Bounded live leases; expired tab deletion cannot delete participation or another login's tab. |
| `auction_adjustment_batch` | batchId PK, eventId/adminCustomerId FKs, requestId unique for authenticated admin/event, mode/scope/includeAdmin, amount or snapshotted NPC allowance, reason, queued/applied/failed status, createdAt/appliedAt/error. Also queue reset operations in a small ordered control table or equivalent room-operation records. |
| `auction_adjustment_row` | batchId plus customerId/npcId XOR, eventId FKs, beforeBalance/afterBalance and appliedAt; unique batch/actor (filtered indexes). Recipient rows are captured at confirmation; before/after values are recorded when the whole batch applies. |
| `auction_request_receipt` | eventId, customerId/npcId XOR, requestId, canonical exact payload and immutable accepted receipt (bidId/operationId/status), createdAt. Unique event/actor/requestId; queued status is resolved through the saved operation. Internal scheduler receipts need a separate unique operationId namespace, so duplicate workers cannot repeat settlement/advancement/NPC opportunities. |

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
- A sold round records one collectible copy. Save final offer and actual charge
  separately; normal charge equals the offer, vanished charge is zero, unsold has
  no winner. Unobtainium never deducts then refunds. Round results plus starting
  allocations plus admin adjustment records must explain each balance. Persist a
  unique batch request and recipient rows with reason and before/after values.
  Snapshot recipients at confirmation so retries cannot include later arrivals.
  Apply the entire batch and completion status in one short transaction. Pending
  adjustments block the next round; failed settlement blocks their application.
  Validate positive grant amounts, scope, and resulting balance bounds before any
  update. Reset restores saved starting allowances, with no new random allocation.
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

`tests/test_auction_rehearsal.py` and `tests/test_auction_live.py` exercise the
simulation and isolated HTTP adapter. `tests/test_auction_sql_handoff.py` contains
SQL acceptance scenarios with an explicit `AUCTION_SQL_ACCEPTANCE=1` opt-in and
`DB_NAME=test_run_*` gate. Without opt-in, or while the SQL adapter is still stubbed,
they explicitly skip; a skip is not evidence of SQL correctness. Once implemented,
Keenan supplies the documented SQL fixture factory via `AUCTION_SQL_FIXTURE`
(module name with `create_fixture(database_name)`). A missing fixture then fails
rather than reporting a pass. Its fixtures must use real SQL connections and
test-only timing/failure controls, never `RehearsalRoom`. Run through the existing
disposable runner, for example:

```powershell
docker compose exec -T -e AUCTION_SQL_ACCEPTANCE=1 -e AUCTION_SQL_FIXTURE=tests_sql_fixture app python scripts/test.py --pattern test_auction_sql_handoff.py
```

Implement schema/fixture setup first, then snapshot reads and presence, atomic
bids/receipts, atomic settlement/ownership, queued adjustments/settings/lifecycle,
and finally persisted NPC scheduling/recovery. Only then connect SQL routing and
the supervised scheduler. Run the SQL scenarios on disposable databases as each
body is completed. Use real concurrent connections
for competing bids, deadline races, repeated settlement and duplicate scheduler
actions. Inject failures after balance changes but before outcome commit and assert
complete rollback. Test ownership, CSRF, forged identities, stale roles, logout,
reconnect, vanished/unsold outcomes, and previous-win preservation after rotation.
Also cover concurrent first arrivals, expired leases, multi-tab departures,
sleep/wake/reset races, stale generations/settings edits, and duplicate or failed
balance batches competing with settlement. Assert complete batch rollback and
preservation of winnings, original allowances, and offline recipient ownership.

Round/NPC scheduling is server-owned and recovers from persisted SQL state; it does
not depend on GET polls, browser timers or one in-memory timer in each Gunicorn worker.
Choose a small supervised scheduler entry point and verify no-viewer completion,
grace/sleep/reset, restart recovery, and duplicate execution before enabling
automation. Follow the plan's [shared lifecycle](auction-plan.md#shared-settings-and-room-lifecycle),
including the distinction between room reset and balance actions. See the plan's
[classroom acceptance](auction-plan.md#classroom-traffic-and-acceptance) for traffic
settings and measured targets; leave the current limit descriptions below accurate
until implementation changes them.

Update migration ordering, known-table/reset lists, schema validation and production
readiness together. Extend `grant_runtime_permissions` in `gruk/deployment.py` with
only required table/column rights: runtime presently cannot update auction balances
or write future rounds/bids. Proposed grants are SELECT for the new tables;
INSERT for rounds/bids/receipts/batches/rows; UPDATE only for room/lifecycle,
round outcome, NPC budgets, queued operation status, participant balance/eligibility,
and adjustment rows as needed; INSERT/UPDATE/DELETE for bounded presence leases.
Keep starting allowances, DDL/catalogue updates, history deletion, account roles,
and setup credentials outside runtime permissions. Audit the actual queries before
granting; these rights are documentation only and have not been applied.
Verify bid, settlement, scheduler and recovery using
the restricted application SQL login in the built image, not just local privileged
SQL. Schema upgrades preserve existing shop records, allowances and wins. Catalogue
artwork/dialogue and later `delay-orc` speech use asset imports/mappings, not migrations.
Any scheduler startup changes require built-image and release/recovery checks.

### Rehearsal verification and limits

The development launcher creates a uniquely named disposable SQL database for
ordinary account/entry flows and imports the existing catalogue content into the
simulator. Its one HTTP process and scheduler thread share `RehearsalRoom`; normal
showcase startup is unchanged. Graceful shutdown drains HTTP requests, stops the
scheduler, and removes only that generated database. SIGTERM during setup also
enters cleanup. A forced process kill can leave a disposable database for diagnosis.
No working database reset, new auction DDL, or runtime grants are part of this work.

Verification on 2026-12-03: the full 203-test run completed with 194 passes and
nine future SQL acceptance tests explicitly skipped, including passing existing
35-browser shared-IP identity/limit scenarios. Built-image verification passed
43 focused auction checks, four packaging checks, and
actual production imports rejecting rehearsal and unimplemented SQL modes.
Browser rehearsal used two isolated customer sessions and an isolated test host:
shared bidding/outbid state, one charge, private download enforcement, grants,
restriction feedback, room reset preserving awards, uncertain-response retry,
keyboard dialogs, reduced motion/mute, and account-change clearing were checked.
Initial live seats were moved into visible stage rows for short laptop viewports.

The browser creates a fresh presence ID for each document, so duplicating a tab
cannot copy another tab's lease identity. Live presentation emits bubbling
`auction-cue` events for `introduction`, `accepted_bid`, `settled_result`, and `post_sale`, with
stable cue ID, generation, round ID, and item slug. Later `delay-orc` clips can
subscribe without deciding timing or ownership. Restoring a page skips past cues;
mute, hidden tabs, stale connections, and reduced motion cancel relevant effects.
The prepared book dialogue/mouth reaction and wish-orb drinking sequence were also
checked in the browser, including missing-image detection and motion cancellation.
Sale sequencing was checked for ordinary items, Unobtainium, Wabbajack, and the
wish orbs: post-sale effects wait for Gruk's complete return, with reset cancellation,
reduced-motion restoration, and mute preserved.

These checks establish rehearsal behavior, not real auction SQL rollback,
cross-process scheduling, restart durability, or 50-100-person capacity. New SQL
functions intentionally fail closed and require Keenan's implementation and the
real fixture-backed acceptance suite. The existing private Gruk password, working
shop, and public deployment remain unchanged. Rehearsal screenshots/results are
not submission evidence of completed SQL auction features.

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
