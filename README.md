# Gruk's Glorious Gear — COSC 304

Fantasy shop and auction house\
Team: **Mathijs Deelen and Keenan Selbee**\
Stack: Python 3.12, Flask, SQL Server and plain JavaScript/CSS\
Local requirement: **Docker Desktop**

Shopping, accounts and shipping are implemented. The auction entrance and
animated cellar run locally; multiplayer bidding is still planned.

The last recorded deployment at https://gruk.bid contains the shop and original
entrance. The account-backed cellar awaits deployment; see
[hosting](docs/hosting.md) for verification status.

**Set up from project root:**

With **Docker Desktop** running, copy `.env.example` to `.env` and set
`GRUK_PASSWORD` to the private password supplied in `login_credentials.md`.
Keep both files private and use the same Gruk password locally and live.

**Start application from project root:**

```powershell
docker compose up -d --build
```

Wait for startup, then open **http://localhost**. Initial setup creates the sample
store automatically; restarting preserves existing data. If startup fails, check
`docker compose logs app`.

**Demo accounts:**

| Account | Username | Password |
| --- | --- | --- |
| Gruk administrator | `gruk` | Supplied separately in `login_credentials.md` |
| Regular customer | Create your username through **Login > Create an account** | Choose a password (4-128 characters) |

Usernames are public auction names (2-24 characters). No email or address is required
to register. Shared Grog login is disabled; its existing orders remain available to Gruk.
Regular customers see their own Loot. Gruk can review all orders, view sales
reports and use shipping tools.

**Feature walkthrough:**

1. **Browse:** search or filter the catalogue. Open a product to see its details
   and both file-based and database-stored images.
2. **Buy:** add gear, register or log in, and check out. Supply fictional shipping
   details when requested; changed prices require confirmation. Review **Loot**
   and download each purchased item's available artwork.
3. **Administer:** log in as Gruk to view sales. Open `/ship?orderId=1` for shipment
   confirmation. With fresh sample data, order **1** ships successfully and order **3** demonstrates
   insufficient stock with rollback. An order can be shipped only once.
4. **Enter the auction:** click the speech bubble beside search, then choose
   **Show me the good stuff. → No → Dozens, Hundreds or Lost count**. Register or sign in
   in the popup; signed-in visitors skip it. Descend into the cellar with Gruk,
   seven NPCs and your seated character. The administrator appears as Gruk at the
   podium instead of taking an audience seat. Returning participants enter directly.
   Gruk's upper-left **Auction controls → Preview item → Show** previews the SQL
   lineup: Thundergrumble, Affectionate Cube, Seven Wish Orbs, Holy Grail, Ronni,
   Unobtainium, Demon Fruit, Necronomicon, Big Friendly Greeting Device and Wabbajack.
   Each has artwork, effects and Gruk dialogue; Ronni and the Necronomicon also speak.
   Try **Preview dragon summon**, **Preview disappearance** and **Preview transformation**
   on their respective items. Their reset/restore controls cancel the effects.
   These previews do not charge anyone or create winnings.
   SQL preserves auction access and starting funds across logins. Live bidding,
   settlement and between-round transitions are still planned; Loot's auction-winnings
   section is currently empty. See the [auction plan](docs/auction-plan.md) for details.

JavaScript is required for the dialogue. **Mute**, transition skip and reduced
motion are supported. Rejection closes the shop until reload; all visitors
can use **Tools → Reset Gruk dialogue** to restart the conversation without removing auction access or replenishing funds.
For deliberate database resets or password changes, see
[local maintenance](docs/architecture.md#local-database-maintenance).

Registration is required for auction entry. Multiple accounts can obtain separate
allowances; there is no self-service password recovery in this class demo.

**Common commands from project root:**

```powershell
docker compose stop        # Stop services
docker compose up -d       # Restart services
docker compose logs -f app # Follow application logs
```

Do not use `docker compose down -v` unless you intend to delete the local database.

**Run tests from project root with services running:**

```powershell
docker compose exec -T app python scripts/test.py
```

Tests use a disposable database and leave the working store untouched.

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
