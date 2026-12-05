# Gruk's Glorious Gear — COSC 304

Fantasy shop and auction house\
Team: **Mathijs Deelen and Keenan Selbee**\
Stack: Python 3.12, Flask, SQL Server and plain JavaScript/CSS\
Local SQL demo requirements: **Docker Desktop and Node.js**

Shopping, accounts and shipping are implemented. The local SQL demo runs the
same auction backend and service configuration intended for the live site. SQL persists
human and NPC bids, settlement, winnings, host gifts, audited balance grants/resets,
NPC round funding and Karr counters, queued room resets, empty-room recovery,
private patron gifts, shared dialogue and saved crowd/item effects.
Local functional, recovery and the one-minute 100-customer normal workload check
pass. The extreme cold-gallery burst remains an optional diagnostic, separate
from the normal release gate. Results and public release steps are in the
[delivery plan](docs/auction-plan.md#current-verification-evidence).

The shop and account-backed SQL auction are live at https://gruk.bid. Public
two-customer bidding, winner deeds, Loot, reconnect and private Gruk login passed;
see [hosting](docs/hosting.md) for the deployed image and verification limits.

Class-demo data is disposable. Publishing uses `--skip-backup`; database backups
and restoration drills are optional. Normal setup retains records, and a clean
reset is a deliberate maintenance action. See the [release commands](docs/hosting.md#release-an-update).

**Set up from project root:**

With **Docker Desktop** running (at least four logical CPUs and 8 GB assigned),
and Node.js installed, copy `.env.example` to `.env` and set
`GRUK_PASSWORD` to the private password supplied in `login_credentials.md`.
Keep both files private and use the same Gruk password locally and live.

**Start the SQL class demo from project root:**

```powershell
node scripts/rehearse-auction-production.cjs demo
```

This builds the current source, starts an isolated production-mode SQL/web/scheduler/
renderer stack and serves **https://localhost:5443**. Accept its temporary localhost
certificate. Gruk uses the private password from `.env`; customers register normally.
The working shop database is untouched. The terminal prints the generated manifest
path: keep it to reopen this particular demo. Ctrl+C closes browser access while
retaining the services and saved data.

```powershell
# Replace MANIFEST with the generated tmp/gruk-auction-check-.../manifest.json path:
node scripts/rehearse-auction-production.cjs pause MANIFEST   # Stop services, keep data
node scripts/rehearse-auction-production.cjs resume MANIFEST  # Restart the same demo
node scripts/rehearse-auction-production.cjs preview MANIFEST # Open HTTPS access again
node scripts/rehearse-auction-production.cjs remove MANIFEST  # Delete this disposable demo
```

Running `demo` again creates a new isolated demo; use `resume`/`preview` for existing
accounts and winnings. To try an already built release, pass its exact image ID to
`demo`; it uses that image without rebuilding. Publishing is a separate operation;
see [the live release workflow](docs/hosting.md#release-an-update).

**Shop/showcase development only:**

```powershell
docker compose up -d --build
```

Wait for startup, then open **http://localhost**. Initial setup creates the sample
store automatically; restarting preserves existing data. If startup fails, check
`docker compose logs app`.

**Demo accounts:**

Customers can choose a generated first name and character in **A Seat at Gruk’s
Secret Auction**, or register with their own username/password. Quick accounts
keep individual SQL balances and Loot but depend on the current browser session.
Use **My Account → Keep this account** to set a password before signing out;
clearing cookies or session expiry otherwise loses access. Claiming keeps the same
account, race, ears and winnings. Guest signup does not bypass Gruk’s questions.

| Account | Username | Password |
| --- | --- | --- |
| Gruk administrator | `gruk` | Supplied separately in `login_credentials.md` |
| Regular customer | Create your username through **Login > Create an account** | Choose a password (4-128 characters) |

Usernames are public auction names (2-24 characters). No email or address is required
to register. Shared Grog login is disabled; its existing orders remain available to Gruk.
Regular customers see their own Loot. Gruk can review all orders, view sales
reports and use shipping tools.

**Feature walkthrough:**

1. **Browse:** search or filter fifteen products across five categories. Open a product to see its details
   and both file-based and database-stored images.
2. **Buy:** add gear, register or log in, and check out. Supply fictional shipping
   details when requested; changed prices require confirmation. Review **Loot**
   to see purchases with small item previews. Raw item images have no download controls.
3. **Administer:** log in as Gruk to view sales. Open `/ship?orderId=1` for shipment
   confirmation. With fresh sample data, order **1** ships successfully and order **3** demonstrates
   insufficient stock with rollback. An order can be shipped only once.
4. **Enter the auction:** click the speech bubble beside search, then choose
   **Show me the good stuff. → No → Dozens, Hundreds or Lost count**. Register or sign in
   in the popup; signed-in visitors skip it. Descend into the cellar with Gruk,
   seven NPCs and your seated character. The administrator appears as Gruk at the
   podium instead of taking an audience seat. Returning participants enter directly.
   The shared lineup contains Thundergrumble, Affectionate Cube, Seven Wish Orbs, Holy Grail, Ronni,
   Unobtainium, Demon Fruit, Necronomicon, Big Friendly Greeting Device and Wabbajack.
   Each has artwork, effects and Gruk dialogue; Ronni and the Necronomicon also speak.
   In SQL mode, Gruk can pause and select the next item. The shop-only showcase
   also offers **Preview item**, **Preview dragon summon**, **Preview disappearance**
   and **Preview transformation** without charging anyone or creating winnings.
   The SQL class demo starts real shared bidding when the first person joins and
   saves settlement and winnings. The shop-only development command retains the
   item showcase. The optional simulation below keeps auction state in memory.
   See the [auction plan](docs/auction-plan.md).

JavaScript is required for the dialogue. **Mute**, transition skip and reduced
motion are supported. Rejection closes the shop until reload; all visitors
can use **Tools → Reset Gruk dialogue** to restart the conversation without removing auction access or replenishing funds.
For deliberate database resets or password changes, see
[local maintenance](docs/architecture.md#local-database-maintenance).

Registration is required for auction entry. Multiple accounts can obtain separate
allowances; there is no self-service password recovery in this class demo.

**Import the selected shop artwork into an existing store:**

```powershell
docker compose exec -T app python -m gruk.database.shop_catalogue
docker compose exec -T app python -m gruk.database.shop_catalogue --apply
```

The first command validates and rolls back; **--apply** commits the selected content.
It activates seven existing products, gives fourteen retired products historical
artwork, and preserves prices, orders and stock. Fresh setup already includes it.
The seven additions need a separate stock allocation before shipping them.
See [shop content](docs/shop-content.md#catalogue-import-and-stock).

**Optional creative simulation:**

Use this for creative iteration on the earlier simulator. For class-demo and
release checks, use the SQL demo above. With shop development services running:

```powershell
docker compose -f docker-compose.yml -f docker-compose.rehearsal.yml up -d --no-deps auction-rehearsal
```

Open **http://localhost:5080**. This creates a new disposable account database;
register separate customers in two browser profiles, or sign in as `gruk` with the
same private `GRUK_PASSWORD`. Enter through the normal conversation. All auction
bids, balances, grants, and winnings here are labelled **simulated** and held in one
server process. Existing shop accounts/data at http://localhost are untouched.

The first arrival starts a shared 10-second countdown with Gruk hidden behind the
desk. He pops up for the five-second introduction, then bidding opens. Late arrivals
join the current phase. Gruk's own accepted bids highlight and bounce his desk
character and nameplate; other bidders react in their seats. Offers open at five ears and increase
by at least five. Bidding starts with 20 seconds; accepted human bids leave five
seconds to respond, up to a hard cutoff 40 seconds after bidding opens. Bids near
that cutoff can leave less than five seconds. NPCs never extend the timer.
Talking items share shuffled idle lines across viewers, using each line before
repeating the pool and carrying unused lines into later appearances.
Accepted bids use distinct character calls with three shuffled takes; the old tap
is fallback only. The dragon reveal, Unobtainium disappearance, and the book's first
line trigger a brief ripple of disbelief and crowd recoil. Raises of at least
50% and 20 ears also trigger disbelief, at most once every four seconds.
Won-item deed popups
stay open until you close them while the shared auction continues.
Losing bidders occasionally toss boots, vegetables, parchment or mugs across the stage as Gruk ducks.
Their litter and tomato stains remain for the following round, capped at fourteen
static remnants. Unobtainium's apparent winner gets a yellow mind-blown reaction
when it disappears. Fresh rehearsals vary customer appearances; reconnects keep them.
Pause the room, then use **Auction controls > Participants & diagnostics >
Preview crowd throws** to try the effect locally; its next-round toggle is under
**Bidding & timing**. Throws never spend ears or consume items.
**Auction controls > Participants & diagnostics > Audience preview** fills this
browser's room to 25, 50, 75 or 100 seated characters, including actual attendees
and NPCs. Extras are visual only: no accounts, bids or auction-state changes.
Choose **Actual** or reload to clear them. This checks crowd layout/rendering,
not server capacity; crowded views may still hide some idle nameplates.
In the shop, **Talk to Gruk** opens equipment, elf-story and shop-story branches
with short follow-up choices. **Something else...** returns to the main menu;
**Show me the good stuff** remains the first route to the protected auction.
Try bidding from both customers, reconnecting, and opening
Winnings or Loot after a sale. Gruk's **Auction controls** can pause/resume, change
next-round settings, select an item while paused, grant/reset balances, restrict
bidding, and rehearse a settlement failure. Turn NPC difficulty Off for an unsold
round, or try Easy/Normal/Hard with crowd scaling. NPCs also bid when Gruk is the
only person present, for solo admin rehearsal, and outbid each other when they
outnumber humans. Hard is the default: popular items attract stronger competition,
especially the Holy Grail; Cube/Necronomicon draw less interest. Karr can counter
large human raises. **Fund NPCs each round** defaults on and tops up NPC budgets
without changing customer balances; turn it off to test finite funds.
See [NPC tuning](docs/auction-plan.md#npc-difficulty-and-crowd-scaling) for caps,
timing and classroom scaling. Room reset is also in Gruk's store-page **Tools** and preserves rehearsal
balances/winnings. It is separate from database reset and personal dialogue reset.

Below 200 ears after a non-winning round? A private hooded patron may offer 40-400
ears during the last half of intermission. Visit chance rises as your balance
falls, with a three-round cooldown; larger gifts are rarer. The purse counts down above your
balance as it counts up, with a quiet transfer sound. **Auction controls >
Bidding & timing > Patron visits** tunes the threshold, maximum chance, gift range and cooldown,
and can queue a test visit for Gruk's next non-winning intermission. The test
grants ears in the active backend and bypasses the ordinary balance/chance/cooldown
checks, but still requires a non-winning round. See
[patron rules](docs/auction-plan.md#private-low-balance-patron) for probabilities
and gift weights. SQL saves each decision and credits it once through the scheduler;
refreshing cannot replenish funds. Leaving before delivery cancels the visit.
For repeatable NPC price tuning, run
`docker compose exec -e PYTHONPATH=/app app python scripts/simulate-auction-npcs.py --runs 200`.

Rehearsal and SQL presentation use the prepared voices: Gruk, Ronni, the Necronomicon,
sheep and the approved deeper Elder dragon, with cube, Grail and roster-based crowd
sounds. Click in the room to enable audio; the speaker button beside **Bidders**
controls mute. Admin **Auction controls > Voice review** auditions all performances and
two review-only gasp alternatives locally. Captions remain available if audio fails.
The five newly completed Ronni lines and the overall mix still need Keenan's listening
review. See [audio behavior and review](docs/architecture.md#rehearsal-voices-and-crowd).

Shop dialogue uses the same Delay Orc Gruk voice, including product pitches,
conversation and personalized auction-entry replies. Interact with the shop to
enable sound; its existing mute button also mutes speech. No speech service is required.

All nine collectible auction items show a private deed popup during the between-round result,
with a small WebP preview and **Download PNG deed** at full resolution.
The full deed page displays a full-resolution quality-96 WebP, with **Loot** navigation
and a centered **Download PNG** button for the original lossless export;
the deed text remains available to screen readers.
Loot puts winnings above purchases, with clickable WebP deeds in rows of up to four.
The Winnings popup keeps **View deed**.
Dates read **December 3, 2026**; the deed reference sits in the footer.
Compact items use centred titles/ownership boxes and lower-left artwork;
Thundergrumble, Wabbajack and the wishing orbs keep their original layouts.
Saved awards retain their selected template when the catalogue changes.
To test immediately, open **Auction controls → Gift to yourself**, select
any collectible, and click **Grant item**. In rehearsal or local SQL mode, this saves one free
gift to the signed-in administrator and opens its deed without changing the live lot.
**Sample deed** creates no award. Bidding/timing, next-item selection, balances,
and participant/diagnostic controls expand separately; extra timers sit under
**Bidding & timing → More timing**. The wish-orb deed records ownership and Gruk's
pending retrieval/delivery promise. Unobtainium remains an uncharged vanished
receipt without a deed; only deeds offer downloads. Rebuild the app image after
pulling the deed changes (`docker compose build app`) before starting a new
rehearsal; Pillow and the bundled fonts are included in that image.

When everyone leaves, finish the current lot, hold the next, wait 30 seconds, then
sleep for one minute before resetting the lineup. Returning during sleep preserves
the position and gives a three-second wake countdown. A missing departure signal
can take 15 seconds to detect. Manual pause overrides automatic starts.

Stop cleanly to remove this run's disposable database:

```powershell
docker compose -f docker-compose.yml -f docker-compose.rehearsal.yml stop auction-rehearsal
```

The startup log names its generated `rehearsal_...` database; a forced kill can leave
that disposable database behind. Do not reset the working `orders` database to
recover it. Rehearsal history disappears on shutdown. Production rejects this
backend. Development SQL uses its dedicated local launcher and never falls back
to simulation. A disposable production stack now supports SQL with restricted
web/scheduler/renderer roles; public release still requires complete acceptance.
[SQL implementation and acceptance checks](docs/architecture.md#auction-implementation-and-sql-contracts)
describe the implementation and remaining classroom-release checks. The
[SQL demo walkthrough](docs/architecture.md#sql-demo-walkthrough) connects the
visible behavior to keys, joins and transactions for the class explanation.
The deed gallery loads up to two nearby previews at a time and retries temporary
busy responses, retaining clickable deeds and manual retry on failure. The
[production rendering handoff](docs/architecture.md#production-deed-queue-and-cache)
covers background jobs, a private shared cache, and classroom-load verification;
background jobs and the cache are deployed and publicly checked. Classroom-load
evidence remains local; presentation-device acceptance is still separate.

**Shop/showcase service commands:**

```powershell
docker compose stop        # Stop services
docker compose up -d       # Restart services
docker compose logs -f app # Follow application logs
```

Do not use `docker compose down -v` unless you intend to delete the local database.

**Run tests against a saved local SQL demo:**

```powershell
node scripts/rehearse-auction-production.cjs check MANIFEST
node --test tests/test-auction-bid-plan.cjs tests/test-auction-audio-cache.cjs
node --test tests/test-auction-recovery.cjs tests/test-loot-notice.cjs
node --test tests/test-auction-throws.cjs
```

Replace `MANIFEST` with the path printed by `demo`. Python tests use a new
disposable database and leave saved demo and working-store data untouched.
The JavaScript checks require local Node.js and exercise bid voices, audio caching,
account-scoped Loot notices and browser reconnect/presence recovery.

For browser/recovery checks, five-minute capacity measurements and lower-level
diagnostics, use the [local verification commands](docs/architecture.md#local-verification-commands).
For a committed release, follow the single SQL verification command in
[hosting](docs/hosting.md#release-an-update). Keep current results and limitations
in the [auction plan](docs/auction-plan.md#current-verification-evidence).

**Project structure:**

```text
root/
├── gruk/
│   ├── routes/ (Shop, account, auction and credits endpoints)
│   ├── database/ (SQL access, setup and migrations)
│   │   ├── store-schema.sql (Database tables and constraints)
│   │   └── auction-catalogue.json (Auction item data and dialogue)
│   ├── security/ (Authentication, validation and request limits)
│   ├── presentation.py (Shared page rendering and formatting)
│   └── deployment.py (Deployment configuration checks)
├── app.py (Flask application entry point)
├── views/ (Jinja page templates)
├── static/
│   ├── css/ (Styles and animations)
│   ├── js/ (Browser interactions and auction effects)
│   ├── images/ (Shop and auction artwork)
│   └── audio/ (Browser-ready sound effects)
├── assets/
│   ├── design/ (Artwork sources)
│   └── audio/ (Source manifests and audio masters)
├── docs/
│   ├── architecture.md (Code, database and security guide)
│   ├── auction-plan.md (Auction design and remaining work)
│   ├── shop-content.md (Character copy and artwork guidance)
│   ├── hosting.md (Deployment and recovery)
│   ├── PROVENANCE.md (Sources, inspirations and AI credits)
│   └── lab10-asset-prompts.json (Individual asset records)
├── scripts/ (Test, release and asset utilities)
├── tests/ (Automated checks)
├── .env.example (Local configuration template)
├── .env.production.example (Live configuration template)
├── docker-compose.yml (Local application and SQL Server)
├── compose.production.yaml (Live deployment services)
├── Dockerfile (Application image)
├── requirements.txt (Python dependencies)
├── requirements.lock (Pinned dependency versions)
├── AGENTS.md (Project working conventions)
└── README.md
```

**Supporting guides:**

- [Architecture](docs/architecture.md): code locations, data rules and focused tests.
- [Auction plan](docs/auction-plan.md): current behavior, approved design and next work.
- [Hosting](docs/hosting.md): release, maintenance and recovery commands.
- [Provenance](docs/PROVENANCE.md): source, artwork, audio and AI credits.

**Art & Credits:**

The shared footer links to `/credits`, with item inspirations
and AI assistance. This is an unofficial, noncommercial educational project;
referenced characters and designs belong to their respective rights holders,
who do not endorse the project. Fan-inspired artwork was generated and adapted
using AI tools. Referenced material is used for education and creative commentary,
with the intention of qualifying under applicable fair dealing or fair use provisions.

Based on the [COSC 304 Python starter](https://github.com/rlawrenc/cosc_304/tree/main/labs/lab7/python).
