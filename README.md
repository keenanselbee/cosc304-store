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
   item showcase. Bidding uses SQL in both local demos and production.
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

**Auction controls and local testing:**

The SQL demo and live site use the same auction engine. The first participant
starts a ten-item run ending with Astral Prism. Approved defaults are Hard NPCs, crowd scaling and
round funding, five-second introductions, 20-second initial bidding, five-second
human extensions capped at 40 seconds, and six-second intermissions. Empty rooms
drain the current lot before sleeping. Settings apply to the next round.

Gruk can **Queue next item** during an ordinary round without interrupting it.
The selected item runs next, then the shared lineup continues from
that position. **Next: [item]** confirms the choice beside the dropdown. During
the ten-second gathering countdown, the table preview updates immediately for
everyone; Thundergrumble is the default. He can preview 25/50/75/100 audience characters,
review voices, and grant a collectible to himself without replacing the live lot.
**Queue Astral Prism finale** brings the ending forward to the next round.
The shared order is Thundergrumble, Cube, Unobtainium, Demon Fruit, Ronni,
Seven Wish Orbs, Necronomicon, Wabbajack, Holy Grail and Astral Prism.
**Class demo mode**, off by default, skips forward to Ronni after the current
round if it is earlier in that order. From Ronni onward it continues without
repeating items. Bidding starts at 15 seconds, with five-second late-bid replies
capped at 30 seconds. An item already displayed during gathering also keeps its
turn and original timing. Turning demo mode off cancels a pending jump without
rewinding. Explicit item choices take priority. Queue Prism
during Wabbajack or Grail according to remaining time; the
current round finishes first. After Prism, sold or unsold, demo mode switches off
and the saved normal timing/order return. Ears and Loot remain saved.
Big Friendly Greeting Device is temporarily disabled, keeping ten active items.
If the prism sells, the Necronomicon casts BREAK / UNMAKE from its current-run
buyer, or possesses Gruk if the book has no present owner. Both use Necro's
approved Command voice. The possessed character glows scarlet with a curse rune;
the Prism winner keeps the gold glow and crown unless also possessed.
Its plates open into the Sphere of Annihilation, the lights go out and everyone flees. The winner keeps an
**Astral Prism** deed. Continuous vortex sound and a blackout lead to the damaged,
unlit shop. Exhausted Gruk forces a cheerful farewell and offers four questions
through **Talk to Gruk**. The menu stays visible during replies. "What happened?"
starts with his paperwork joke, then names the possessed character and explains
the Necronomicon. Four answers, leaving or 45 seconds idle ends the conversation
with the familiar shutter; speech and hidden tabs suspend the idle timer. The parchment
retains search/categories, prices and 15 damaged items marked **Not for sale**. Refreshing restores the normal shop and purchasing.
The early finale can be cancelled before its lot starts; the regular last lot stays.
An unsold prism has no cinematic. Either outcome ends the run, sends viewers to
the aftermath shop and clears room presence. Refresh the shop and enter again to
start at Thundergrumble, preserving balances and Loot. Old tabs cannot restart it;
an explicit administrator pause still requires **Resume**.
**Sample deed** creates no award. Room resets preserve balances and Loot;
balance changes are separate reviewed actions. Use the disposable SQL demo for
these checks and resume its manifest to retain the same accounts and winnings.

For lightweight NPC tuning without SQL, sample the shared production policy:

```powershell
docker compose exec -T app python scripts/sample-npc-policy.py --samples 200
```

This reports caps, delays, price-band interest and raise distributions. It does
not simulate rounds or predict class sale prices. SQL tests cover actual bidding,
funding, recovery and settlement. The basic `scripts/run-sql-auction.py` launcher
remains an internal development/test tool used by HTTP/restart checks; use the
production SQL demo above for presentation and release verification.

The [SQL walkthrough](docs/architecture.md#sql-demo-walkthrough) explains the
database operations. See [audio behavior](docs/architecture.md#auction-voices-and-crowd)
and [background deed rendering](docs/architecture.md#production-deed-queue-and-cache)
for implementation details. The old in-memory browser rehearsal is retired;
its source remains in Git history.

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
node --test tests/test-auction-bid-plan.cjs tests/test-auction-audio-cache.cjs tests/test-auction-crowd-loading.cjs
node --test tests/test-auction-recovery.cjs tests/test-loot-notice.cjs
node --test tests/test-auction-throws.cjs
node --test tests/test-auction-finale-art.cjs
node --test tests/test-auction-finale-timing.cjs
node --test tests/test-auction-mouth.cjs
node --test tests/test-auction-visit.cjs
node --test tests/test-auction-gruk-loading.cjs
```

Replace `MANIFEST` with the path printed by `demo`. Python tests use a new
disposable database and leave saved demo and working-store data untouched.
The JavaScript checks require local Node.js and exercise bid voices, audio caching,
account-scoped Loot notices and browser reconnect/presence recovery.

After editing source artwork, regenerate the browser copies with
`python scripts/optimize-browser-images.py` using the project's Python dependencies
(Pillow 13, matching the built-image asset checks rather than an older global install).
Rebuild the Prism finale's dark character copies with
`python scripts/build-finale-character-art.py`; originals and transparency stay intact.
Rebuild the selected storm effect with `python scripts/render-prism-audio.py`.
After editing WAV audio or its manifests, run
`python scripts/optimize-browser-audio.py --ffmpeg PATH_TO_FFMPEG` (libmp3lame required),
then `node scripts/check-browser-audio.cjs` to verify Chrome decoding/timing.
This creates MP3 browser copies directly from the preserved WAV sources using
LAME VBR quality 2. Do not recompress existing MP3s. WAV sources and design
mockups are excluded from the deployment image.
See [browser artwork](docs/architecture.md#browser-artwork-and-audience-updates)
for the lossless background rule and source preservation.

For browser/recovery checks, one-minute capacity measurements and lower-level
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
