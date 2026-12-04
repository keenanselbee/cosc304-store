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
has no Gruk or dragon voice layers; the live rehearsal adds them as described below. The four effects share mute and cancellation, and a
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
or blocked audio leaves the visual preview usable. This ordinary preview has no
sheep voice; the live rehearsal adds the approved performances.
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

### Current SQL readiness

The shop expansion is implemented in the catalogue/seed/import code: fifteen
active products and fourteen Past Stock records with icons. It is separate from
the unfinished auction backend; do not repeat that integration or reset shop data.
This describes repository support, not verification of a deployed database.

The rehearsal now includes item-specific NPC bidding, Karr counters, automatic
NPC round funding, private patron recovery, host item grants, crowd throws and
clutter, measured speech timing, and three deed image variants. These are working
simulation/application features, not installed auction SQL. Preserve their current
contracts as the later milestones are implemented; first prove one ordinary
human-only sale with NPC funding and patron recovery disabled for that fixture.

`auction_catalogue.py` validates `deed`, `npc_interest` and `unsold_comment` from
JSON but its SQL importer does not save them; the SQL reader in
`gruk/database/auction.py` does not return them. Extend both after adding the
necessary content fields. Use the existing import for content, and snapshot it
when a round starts. Do not add migrations for individual images or dialogue.

The existing SQL acceptance file has nine core scenarios and no implemented
fixture factory. It does not yet cover the newer funding, patron, Karr, gift,
deed-job or cosmetic-snapshot behavior. Add those checks alongside their SQL
implementation; rehearsal tests and skipped SQL tests are not durability evidence.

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
rate limits or auction bidding deadlines. SQL integration remains Keenan's work.

### Dynamic ownership deeds

All nine collectible items have a `deed` object in `gruk/database/auction-catalogue.json`:
`template`, preserved `artwork`, `title`, `subtitle`, `origin`, `contents`, and `care`.
The catalogue loader validates bounded text and local assets. The rehearsal copies
it into the round's existing item snapshot and issues one `REH-<run>-<round>` deed ID
on a sold result. The winner's saved display name, charge, UTC settlement date,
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
and a 1024 x 1536 quality-90 WebP popup/Loot preview. All three use the same
composition and saved fields. Only the small preview is resized; neither WebP
requires an intermediate PNG encode. Quality 96 is high-quality lossy compression,
not WebP's lossless mode. A local sample encoding check measured roughly 2.1 MB
for this full WebP versus 9 MB for PNG; rendering and transfer time still depend
on the host and connection. Keenan's supplied stationery is copied unchanged, with the
crossed-axes wax seal, "Gruk did fancy bits.", and "Gruk Bargaintusk" signature,
without a proprietor tagline. Three ownership rows leave the unique deed reference
in a small footer; the UTC date reads "December 3, 2026". The PNG and accessible
screen-reader HTML text use the same saved fields. Section paragraphs start a fixed distance
below their ribbons and share their horizontal center; the sword is centered in
its art column. Names
are wrapped and fitted, never truncated. If a name uses glyphs absent from the
bundled font, PNG rendering returns an explicit `deed_font` error instead of
silently substituting boxes; the full Unicode HTML text remains available to assistive technology.

`GET /auction/live/winnings/<round_id>/deed` authorizes the current owner before
showing the full image with screen-reader text. Its top row has a Loot back arrow
and centered Download PNG action, without a visible title, simulation caption or
text disclosure; the simulated-award marking stays on the deed itself.
The `/deed-full.webp` route serves the full-page image; `/deed.png` supplies the export.
`?download=1` changes its disposition, not its content or ownership. Input query
parameters cannot override the name, price, copy, or file paths. The popup uses
`/deed.webp`, with the same owner checks and rendering limits; it stays inline.
Responses remain
`no-store`; a four-entry process-local render cache, keyed by saved fields and
output variant (small WebP, full WebP, or PNG), never bypasses authentication.
The current rehearsal renderer permits two simultaneous jobs **per process**.
Its image-request counters are also process-local: 12 requests per browser and
240 per shared network per minute. Busy rendering returns 503 with Retry-After.
These are not production-wide quotas. Production Compose currently runs two
Gunicorn workers with two threads each; copying this renderer unchanged could
occupy all four request threads, and neither its semaphore nor cache would be
shared. Production still uses the showcase and rejects the unimplemented SQL mode.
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
gallery during those waits, adds a small random delay, and permits four automatic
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
no award, and links from Auction controls. All exports currently say REHEARSAL -
SIMULATED AWARD. All nine collectibles have deeds; historical awards without saved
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

`grant_item` is a rehearsal admin action on the existing CSRF-protected, bounded
action endpoint. It selects an enabled collectible from the server catalogue and
grants it only to the authenticated administrator, ignoring client identity/price.
Unobtainium is rejected. Under the room lock it reserves the next sequence number,
saves a zero-charge sold ownership result with `source=admin_grant`, administrator
and request IDs, and returns `award` in the idempotent receipt. Shared sequence
numbers prevent collisions with later lots; gaps in lot numbering are expected.
The current round, balances, phase deadlines, stage effects, and lineup are unchanged.
The admin gets a separate gift popup, and Winnings/Loot label the gift explicitly.
Room reset preserves it; repeated delivery of the same request cannot grant twice.

**SQL boundary:** the current SQL catalogue importer intentionally does not persist
the optional deed object. Keenan adds the deed content columns/import queries,
includes the content and immutable template/artwork references in the round
snapshot, and saves a stable globally unique deed identity with settlement.
`sql_backend.owned_deed(actor, round_id)` is an unimplemented handoff function:
join authenticated sold ownership to the saved result/snapshot, return the whole
result, or raise `not_owned`/404. No PNG blobs, download-time balance writes, or
new artwork migrations are needed. The renderer can be reused once SQL is enabled;
production output must then use the saved real-award mode rather than removing
the rehearsal footer globally. SQL implementation and permission grants remain
Keenan's work.

#### Planned production deed queue and cache

This design is not implemented. Keep the existing Flask/SQL Server stack; a small
supervised Python renderer is sufficient for the initial demo, without a message
broker or general task framework. Start with one rendering job for the entire
deployment, in a dedicated process separate from Gunicorn and the round scheduler.
Measure before increasing concurrency. A browser's two-request queue alone cannot
coordinate multiple students or reserve request capacity for bids.

- **Keenan's SQL:** save the immutable award/deed identity and a lightweight WebP
  job record in the settlement transaction. The worker can only see committed
  jobs; no Pillow work or image-file I/O occurs while bid/settlement locks are held.
  Use a small explicit job table keyed uniquely by deed ID and output variant,
  referencing the saved award. Store status, attempt count, lease expiry, and a
  bounded diagnostic code. Claim/recover jobs with short transactions. Repeated
  settlement, refreshes, or workers must not create duplicate jobs or charges.
  An authorized first PNG request creates its job idempotently after ownership
  lookup. Do not store image blobs or browser-supplied file paths in this table.
- **Application rendering:** produce the small WebP promptly after a supported human
  award commits, including a host gift. Prepare no private copy for each spectator.
  Generate the full-resolution WebP when the deed page opens and the PNG on explicit
  download request, caching each variant separately. The current rehearsal already
  uses full WebP on its deed and sample pages; the production job queue remains planned.
- **Private shared cache:** write completed files atomically to a dedicated private
  volume readable by both web workers and writable by the renderer. Key artifacts
  by immutable deed identity, saved template/content revision, and format. Preserve
  referenced source assets. Authorize every preview/download before serving a
  cached file; do not publish the directory through static hosting or the CDN.
  Keep responses private. Cache eviction removes only derived files, never award
  history, and requests can rebuild missing artifacts from the saved snapshot.
- **Recovery and pressure:** bound queue admission and retries, prioritize winner
  WebP preparation over old PNG requests, and recover expired leases after restart.
  An award remains won even if rendering fails. Report preparing/failed status with
  a retry action; never postpone the next round or re-run settlement. Choose the
  queue cap and cache disk quota from the actual host budget before enabling this.
- **Browser loading:** fetch only visible/nearby previews, with at most two in
  flight per browser. Handle pending responses and transient 503/429 using
  Retry-After plus a small random delay; cap automatic attempts and offer manual
  retry. Stop work on navigation and pause offscreen loading. Do not retry ownership
  failures (401/403/404), and retain an accessible deed link if an image fails.
- **Request guards:** keep cheap cached-file requests distinct from admission to
  expensive new rendering work. Production quotas must coordinate across workers,
  preserve browser limits and classroom-sized shared-IP ceilings, and count
  retries. Select numeric quotas from the load checks below; the rehearsal's
  12/240 counters are not a validated production setting.

Before enabling the queue, wire its schema/permissions, supervised startup,
private volume, and recovery checks together. These are pending implementation
choices, not authorization to change deployment or the working database. Follow
the [classroom acceptance checks](auction-plan.md#classroom-traffic-and-acceptance)
with both cold and warm caches; browser layout fixtures do not establish capacity.

If host gifts are retained for SQL, add an explicit authorized grant operation with
an atomic unique request receipt and immutable award snapshot, separate from bid
settlement. Preserve the saved gift source and zero charge. This rehearsal action
does not implement that SQL operation or authorize gifts in production.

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
| `place_bid(actor, data)` | Same bid payload: generation, round_id, request_id, explicit amount | Same accepted receipt/state shape as the dispatcher; lock/recheck identity, presence, eligibility, generation, round, DB deadline, increment, and funds. Never increase the submitted amount. Atomically save any eligible human-bid extension with the bid and receipt. |
| `settle_round(round_id, operation_id)` | Internal scheduler identity, not HTTP JSON | Return the saved result. Charge and outcome commit together once; repeated calls return that outcome. |
| `advance_round(generation, round_id, operation_id)` | Internal expected generation/current round and operation identity | Return authoritative state after an idempotent transition or no-op; never advance through unresolved settlement or queued operations. |
| `adjust_auction_balances(actor, data)` | Same adjustment payload as the dispatcher | Same queued/applied/failed receipt/state; snapshot recipients and apply one complete batch after settlement. |
| `tick()` | No browser inputs | Run due persisted lifecycle/NPC work and recover missed transitions; callers ignore its return. Use DB UTC and unique operation identities across workers. |
| `get_winnings(actor)` | Trusted actor | At most 100 own saved result dictionaries, including labelled vanished receipts. |
| `owned_image(actor, round_id)` | Trusted actor and requested round | Saved item dictionary for this actor's sold outcome, otherwise `not_owned`/404. Never accept a client path or grant vanished ownership. |
| `owned_deed(actor, round_id)` | Trusted actor and requested award | Complete saved sold result with deed identity/content for its owner, otherwise `not_owned`/404. Authorize before cached output or job creation. |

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

The current dispatcher also accepts admin-only `grant_item` (`slug`) and
`patron_test` (no client recipient or amount). Keep them explicitly unavailable
in SQL until their durable operations are implemented. A retained host grant
needs one zero-charge award and actor-bound receipt without altering the current
round. A retained patron test needs one saved queued flag for that administrator.
Neither action may fall back to the rehearsal or trust client-supplied identity.

State keys are `simulation`, `server_time`, `generation`, `revision`, `phase`,
nullable `deadline`/`empty_deadline`, `paused`, nullable `round`/`result`, `settings`,
`settings_revision`, `me`, `roster`, `juice`, `appearance_seed`, `stage_clutter`,
nullable caller-only `patron`, and the last ten `bids`. SQL must set
`simulation=false`; the rehearsal adapter's hard-coded simulation label on the
winnings response must also be updated when SQL is connected. `me` contains only
the current actor's id/name/balance/eligible/is_admin. Public roster rows contain
id/name/kind/seat/present/leading; balances and eligibility plus pending operations,
adjustment audit rows, and fault diagnostics are admin-only. Keep NPC scheduling
internals private. Return copied dictionaries, not mutable shared state.

SQL routing requires more than changing `runtime.py`: remove rehearsal-only route
gates in the live and Loot adapters, replace the `deed_namespace` dependency used
by Loot notices with a stable event/account scope, and supply saved real-award
rendering mode. State reads must not enroll or fund the host: the current adapter's
synthetic host allowance is simulation support, not SQL balance authority.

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
validation. It has no economic effect. Future SQL settlement must preserve this
cosmetic snapshot rather than rolling again on state reads or retries.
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
width and flip). `stage_clutter` exposes only the previous and current round's
residues, with shared `visible_at` timestamps: at most fourteen old entries and
fourteen pending landings. The renderer takes the latest fourteen eligible
remnants and removes evicted nodes before inserting new ones. Older clutter
therefore survives until the replacement lands, and displayed clutter never
exceeds fourteen even during a full-room volley.
New rounds rotate the two lists even after unsold rounds; reset empties both.
Free host gifts never add clutter. Future SQL settlement must preserve these
cosmetic fields with the result; no artwork migration is needed.
The browser reconciles static nodes by ID rather than rebuilding them per poll.
Live impacts reveal their residue on landing; missed or cancelled flights restore
their residue under the result fade rather than appearing during the item gag.
Reconnect/reduced-motion views restore by shared time. There
is at most one pending visibility timer, no resting animation loop and no physics
simulation. Separate wall and floor layers preserve character and item ordering.
The six props/stain WebPs plus the mind-blown reaction total about 86 KiB.

`appearance_seed` is generated once per rehearsal and preserved on room reset.
The audience hashes it with seat IDs to shuffle arrivals within three depth bands;
this avoids repeating the same first-customer goblin across fresh rehearsals while
preserving fixed NPCs, protected silhouettes and stable reconnect assignments.
Persist this seed with the event when implementing SQL-backed participation.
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
count used for crowd scaling. Rehearsal bounds are 200 humans plus seven NPCs, 512 live tab leases,
and 10000 accepted action receipts. SQL needs bounded reads/leases but must retain
durable receipt history rather than copying the disposable history limit.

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
SQL must import `npc_interest` (currently rehearsal-only catalogue content) and
persist the round policy, individual caps, next-at time and consumed opportunities.
Consume each opportunity transactionally once; retries/recovery must not reroll it.

Hard-mode Karr has 150-ear special-counter eligibility and two counters per round,
or one at six-plus affordable customers with scaling on. It is independent of the
ordinary offer budget and remains limited by his saved balance. `_bid` compares
adjacent accepted offers; only a human raise of at least 50% and 20 ears can roll
the interest-based decision once (Low 15%, Moderate 35%, High/Highest 50%).
The pending receipt ID, amount and due time stay in the
locked rehearsal round. The scheduler revalidates presence, funds, the unchanged
latest receipt, an eight-second post-counter cooldown, and the item's final
quiet period before accepting a counter at least 4.5 seconds later. This leaves
the four-second disbelief cooldown free for the second reaction. Any accepted
new bid invalidates the old pending response. Karr never extends the clock
or consumes the shared ordinary offer count. SQL should
persist the decision with the triggering receipt and accept the delayed counter
transactionally, without rolling again on retry or scheduler recovery.

Default-on `npc_round_funding` tops eligible NPCs up once at round creation to
their snapshotted personal ordinary cap, or the larger of that and 150 for
Hard-mode Karr. His ordinary Grail bids can exceed the special-counter cap.
No offers means no funding. It never reduces a larger balance,
accumulates an extra allowance, changes saved starting allowances, or touches
customers, Gruk, or past winnings. Switching it off retains finite funds.
Rehearsal records changed balances as a system `npc_round_funding` adjustment
with the round ID. SQL must create the round, top-ups and audit atomically, with
one funding entry per round so retries/recovery cannot fund twice. Room reset
preserves balances; a subsequent new round can perform its configured top-up.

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
| `auction_deed_render` | deedId FK to saved award, variant (`preview`, `display`, `png`), status, attempts, leaseExpiresAt, bounded errorCode, createdAt/updatedAt; unique deedId/variant. Preview and display are different WebP sizes, matching the renderer's variant names. No image blobs or caller-supplied paths. |
| `auction_patron_history` | eventId/customerId PK/FK, pity misses, last granted completed-round number, optional queued host-test flag. Preserve across room resets. |
| `auction_patron_decision` | Unique eventId/roundId/customerId, selected amount, scheduled start/end, status and creditedAt; persist a pass/cancel as well as a grant so repeated scheduler work cannot reroll it. |

Complete these existing table shapes before writing DDL:

- Room state also needs the stable appearance seed, completed-round count, juice
  state, bounded current/previous clutter and saved idle-dialogue pool/cursor.
  These can remain small validated snapshots on the room; do not create tables
  for decorative props or browser animation frames.
- Rounds need the snapshotted NPC interest/personal caps, consumed opportunities,
  next opportunity, pending Karr trigger/amount/time, and saved result presentation
  including bidder IDs, throws/residues and unsold timing. Persist Karr's cooldown
  with event NPC state so it survives rotation. Keep economic/timing authority in
  typed columns and cosmetic snapshots bounded.
- Adjustment batches must distinguish authorized admin operations from internal
  `npc_round_funding` and `patron_gift` sources. Permit a null admin only for those
  system sources, with a checked round/decision reference and unique operation
  identity. Reuse the before/after rows; never invent an administrator for a system
  credit. Round funding and round creation commit together.
- A retained `grant_item` needs a saved award outside the active bidding lifecycle.
  Choose a small award record or explicit grant record during schema design,
  preserve the route's unique award/round identifier, and point deed jobs at an
  actual unique deed key. Do not fabricate a bid or advance the active round.
  Snapshot source, owner name, item/deed content and real-award mode for all awards.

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
- Private patron recovery is implemented in rehearsal's scheduler, not in a client
  mutation endpoint. `state.patron` exposes only the caller's scheduled/granted
  event; other accounts' events are removed from the round snapshot. The room
  lock protects the midpoint credit and `patron_gift` before/after audit row.
  `completed_rounds` and per-account miss/last-grant history survive room resets;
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
  For SQL, persist event/account history and one unique `(eventId, roundId,
  customerId)` decision with amount, scheduled times and status. Record misses
  once at the results transition. At the midpoint, lock the decision and recipient,
  recheck current presence/eligibility/balance and window, then atomically credit,
  record before/after adjustment, mark granted and update cooldown. Roll back all
  changes on failure; multiple scheduler workers must not grant twice. Keep the
  account's starting allowance and ownership untouched. The admin test request
  needs its existing authenticated request receipt and a single queued flag;
  ignore client recipient/amount fields. No SQL migration was added for this work.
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
then persisted NPC scheduling/funding, patron recovery and deed jobs. Prove the
ordinary-item path before adding these later behaviors. Only connect SQL routing
and the supervised scheduler after the required backend checks pass; keep
unfinished optional actions explicitly unavailable. Run the SQL scenarios on disposable databases as each
body is completed. Use real concurrent connections
for competing bids, deadline races, repeated settlement and duplicate scheduler
actions. Inject failures after balance changes but before outcome commit and assert
complete rollback. Test ownership, CSRF, forged identities, stale roles, logout,
reconnect, vanished/unsold outcomes, and previous-win preservation after rotation.
Also cover concurrent first arrivals, expired leases, multi-tab departures,
sleep/wake/reset races, stale generations/settings edits, and duplicate or failed
balance batches competing with settlement. Assert complete batch rollback and
preservation of winnings, original allowances, and offline recipient ownership.

Extend the SQL scenarios for one funding batch per round, Karr trigger/cooldown
recovery, patron decision/midpoint rollback and privacy, retained host-grant
receipts, immutable deed content and three distinct render-job variants. Check
that settlement retries preserve throws/unsold timing, state reads consume no
dialogue or random decisions, and appearance assignments survive reconnect/reset.
At patron delivery recheck eligibility as required here: the current rehearsal
checks presence, time and balance but does not explicitly recheck its restriction
flag at that midpoint. Do not copy that omission into the SQL transaction.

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
For deed jobs, the web application needs bounded reads and idempotent INSERTs;
the renderer needs award/source reads and job claim/status UPDATEs, without
balance, account-role, or catalogue-edit rights. Audit eviction/rebuild transitions
and grant only the extra job-column writes they actually require.
Verify bid, settlement, scheduler and recovery using
the restricted application SQL login in the built image, not just local privileged
SQL. Schema upgrades preserve existing shop records, allowances and wins. Catalogue
artwork/dialogue and `delay-orc` speech use asset imports/mappings, not migrations.
Any scheduler startup changes require built-image and release/recovery checks.

### Rehearsal verification and limits

The development launcher creates a uniquely named disposable SQL database for
ordinary account/entry flows and imports the existing catalogue content into the
simulator. Its one HTTP process and scheduler thread share `RehearsalRoom`; normal
showcase startup is unchanged. Graceful shutdown drains HTTP requests, stops the
scheduler, and removes only that generated database. SIGTERM during setup also
enters cleanup. A forced process kill can leave a disposable database for diagnosis.
No working database reset, new auction DDL, or runtime grants are part of this work.

Verification on 2026-12-03: the full built-image 214-test run completed with 205 passes and
nine future SQL acceptance tests explicitly skipped, including passing existing
35-browser shared-IP identity/limit scenarios, deed ownership, and concurrent
admin-grant retries. Packaging checks passed. Production imports rejected
rehearsal and unimplemented SQL modes.
Browser rehearsal used two isolated customer sessions and an isolated test host:
shared bidding/outbid state, one charge, private download enforcement, grants,
restriction feedback, room reset preserving awards, uncertain-response retry,
keyboard dialogs, reduced motion/mute, and account-change clearing were checked.
Initial live seats were moved into visible stage rows for short laptop viewports.
Nameplates and text receive a further 15% enlargement. Outcome labels show the
deed-inspired crown for the winner and one of four painted sad/angry faces for
actual losing bidders, including NPCs and the host. A hash of the shared result
cue and actor ID chooses the face once, consistently across clients and polls.
Icons participate in label collision bounds and clear with the next round;
Unobtainium's apparent crown disappears with the item. During the wish-orb scene,
a non-host winner's crown is replaced by a centred annoyed face when Gruk speaks his
orange-juice wish. Their continuous 450ms rocking/bouncing cycle follows the
remaining scene deadline; results, cancellation, hiding, or reduced motion stop
the movement. Reduced motion and reconnects can restore the static annoyed face.
Karr's artwork alone has a 1.10 seated-scale multiplier; Dragonborn names use warm
red, with the winner's gold style taking precedence. The wish-orb deed's left-column
stamp and both delivery paragraphs sit 40 template pixels higher beneath its art.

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
Audience and host nameplates use 15% larger type, padding and width limits
(13.8px standard type, 12.65px goblins). Layout measures their actual dimensions
for collision avoidance rather than enlarging them with a transform.
The nameplate also follows his entrance and sale duck/peek/return, using the
same animation start time and scene-scaled displacement. Cancelling a pose or
enabling reduced motion restores the nameplate to its resting position.
While his head is lowered behind the desktop, the nameplate stays hidden; it
reappears at the clearance point during his rise, without fading over the desk.
This presentation works with rehearsal state
and does not depend on the future SQL bidding implementation.
The entrance/default timing and host presentation were checked with 26 rehearsal
tests and 17 account/Loot tests. Two browser sessions verified the hidden gathering
period, entrance and introduction text, shared host highlight, customer outbid
clearing, late arrival without replay, and reduced-motion entrance/bid poses.

### Rehearsal voices and crowd

The live rehearsal loads `auction-audio.js` after the audience renderer. Its
[manifest](../static/audio/auction/manifest.json) maps 51 exact caption lines to
rendered WAV performances: 36 Gruk, eight Ronni, five Necronomicon and two sheep.
Gruk uses the approved lower bank with six intentions at 60%. Ronni uses feminine-v2
spectral; three original performances are unchanged and five have been completed
from that bank for review. Book and sheep recordings are unchanged. The approved
deeper Elder dragon supplies the authored arrival excerpt; its full performance
is also available in admin Voice review. Wish-orb closing copy matches the current
caption. The existing Solar torrent remains selected.

`node scripts/import-auction-audio.cjs [path-to-delay-orc]` reproduces the imports
and new rendered lines without modifying the workshop or its plugin takes. Runtime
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
Current-item and fallback lines preload through four concurrent requests, ten-second
request timeouts and a 96-buffer LRU cache. This accommodates all bidder profiles,
Ronni's lines and shared cues without repeatedly evicting the current lot's audio
on state polls. Failed URLs back off for fifteen seconds;
intentional cancellation is not treated as a failed asset.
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
clears, the crowd reacts with surprise, and Gruk's shocked pose and line follow.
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
the optional manifest is unavailable. Keenan's SQL dialogue scheduler must use the
same measured budget when testing whether a line fits before the deadline. Speech
completion never extends bidding or advances a phase. Normal sales reserve their
complete line; the authored special-item sequences keep their existing budgets.

Crowd assignment follows the visible roster's creature, seating position and depth.
A stable fictional voice selection uses about 20% feminine voices without inferring
anything about a user's identity. Sixty-two clips load with four workers; decoded
crowd audio is about 39 MiB. The mixer limits foreground voices to four, with three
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
not verification of future SQL bidding or public deployment. Packaging changes
also require checking artwork and voice timings in a built image without mounts.

**Review checklist:** use admin **Auction controls > Voice review** for Ronni's five
new lines, the Elder dragon and gasp alternatives. Listen on the demo laptop at
7, 25, 50 and 100 attendees to approve the normal/uproar balance; automated source
limits do not establish subjective loudness. Then run a normal win, Wabbajack,
Unobtainium and wish-orb sale, followed by mute, tab hiding and reconnect. The current
technical checks cover timing, cancellation and fallback; the final performance
and mix choices remain Keenan's listening review. Live auction SQL remains a stub.

The browser creates a fresh presence ID for each document, so duplicating a tab
cannot copy another tab's lease identity. Live presentation emits bubbling
`auction-cue` events for `introduction`, `accepted_bid`, `settled_result`, `sale_impact`, `post_sale`, and `dialogue`, with
stable cue ID, generation, round ID, and item slug. The rehearsal voice adapter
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
(rounded up, with two seconds for poll/pose handoff, trimmed to 1.5 seconds for
Ronni's closing line), or six/eight/15 seconds for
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
localStorage, keyed by account ID and the disposable rehearsal namespace. Page
rendering supplies the latest owned sold award. In the live room, the Loot pulse
waits until the recipient closes the owned result or gift popup;
refreshing an active result also waits for its popup. If a round advances before
a popup can open, announce its saved award at that boundary. Repeated results do
not replay, and storage events synchronize
open tabs. Reduced motion uses a brief static highlight. Blocked storage falls
back to page memory. This is a browser preference, never ownership or access state;
the SQL handoff needs a stable account scope and an owned latest-award query when
connected. No auction SQL is implemented by this presentation feature.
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
