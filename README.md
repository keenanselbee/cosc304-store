# Gruk's Glorious Gear

**Team:** Mathijs Deelen and Keenan Selbee\
**Stack:** Flask, SQL Server and plain JavaScript/CSS\
**Website:** [gruk.bid](https://gruk.bid)

A fantasy shop with browsing, checkout, order history and transactional shipping.
The shared auction stores accounts, bids, balances, settlement and winnings in
SQL Server, with NPC bidders, ownership deeds, dialogue, animation and audio.

## Local demo

1. Install **Docker Desktop** and **Node.js**. Start Docker Desktop with Linux
   containers and at least **4 logical CPUs and 8 GB memory** assigned.
2. For a new checkout, copy `.env.example` to `.env` and set `GRUK_PASSWORD` to the
   private administrator password supplied with the submission. Keep it private
   and consistent with the live administrator password.
3. From this folder, run:

   ```powershell
   node scripts/rehearse-auction-production.cjs demo
   ```

Setup builds the app and creates an isolated database with sample data. No
separate Python or SQL Server installation is needed. Open **https://localhost:5443**,
accept the temporary localhost certificate warning and keep the terminal running.
Save the manifest path printed at startup so you can reopen this demo.

Local setup was checked on Windows with Node.js v26.4.0 and Docker Desktop.

## Accounts

| Account | Sign in |
| --- | --- |
| Gruk administrator | Username `Gruk`; use the private password configured in `.env`. |
| Customer | **Login > Create an account**, then choose a username and password. |

Auction Quick Characters are individual accounts tied to the browser session.
Use **My Account > Keep this account** to set a password before signing out or
clearing cookies. No email or address is required to register.

## Try the features

1. **Browse:** search or filter 15 products across five categories and open their
   details, including file-based and database-stored images.
2. **Buy:** add gear, sign in and check out using fictional shipping details.
   Review purchases and auction winnings in **Loot**.
3. **Administer:** sign in as Gruk to view sales and orders. With fresh sample
   data, `/ship?orderId=1` demonstrates shipping; order **3** demonstrates
   insufficient-stock rollback. An order can be shipped only once.
4. **Auction:** click the speech bubble beside search, then choose **Show me the
   good stuff. > No > Dozens, Hundreds or Lost count**. Register or sign in when
   prompted. Bid with another customer and check the winner's Loot and deed.

Gruk can pause/resume the auction, queue an item and enable **Demo mode**
for a shorter presentation with simulated classmates. Anyone, including a signed-out
visitor, can use shop **Tools > Queue demo** when the room is empty and idle.
The next customer enters normally to begin. Classmates join gradually, growing toward 50 seated characters.
Their finite Dozens/Hundreds/Lost count budgets carry across rounds. Real players
receive a one-time bonus: their usual starting allowance is tripled
when joining a queued or active class demo. Existing spending stays spent.
The demo runs
Thundergrumble, Ronni, Seven Orbs, Necronomicon, Wabbajack and Astral Prism.
The normal ten-item lineup remains available with demo mode off.
In either mode, click for one exact bid or hold to bid again when outbid, at most
once per second. Release to stop; holding never carries into the next round.
The existing 30-attempts-per-minute limit still applies. During Demo mode, the
stranger can help below 400 ears with twice the normal probability curve, capped
at 100%; normal-mode assistance and gift sizes stay unchanged.
Manually queueing Big Friendly Greeting Device instead returns to Thundergrumble
after its round and turns demo mode off, keeping balances and Loot.
See the [auction controls and rotation](docs/auction-plan.md#approved-rotation-and-administrator-preview-order)
for presentation timing and finale details.

**Mute**, transition skip and reduced motion are supported. **Tools > Reset Gruk
dialogue** restarts the conversation without deleting auction access or replenishing
funds. Account-specific winnings and balances stay in SQL Server.

## Stop and reopen

Press Ctrl+C to close browser access. Services keep running until you stop them.
Replace `MANIFEST` with the path printed at startup:

```powershell
node scripts/rehearse-auction-production.cjs pause MANIFEST
```

To restart the same demo and reopen browser access:

```powershell
node scripts/rehearse-auction-production.cjs resume MANIFEST
node scripts/rehearse-auction-production.cjs preview MANIFEST
```

Running `demo` again creates a new database. To delete a disposable demo and its
data permanently, run `node scripts/rehearse-auction-production.cjs remove MANIFEST`.

## Audio workshop

The optional [Delay Orc workshop](delay-orc/README.md) contains the original
voice banks, render scripts and local listening previews. Run
`delay-orc\start-preview.cmd` on Windows to open its local server.
It is not required to run the shop and is excluded from deployment images.

## Tests

With a local SQL demo running, these PowerShell commands run the Python/database
suite and the JavaScript tests:

```powershell
node scripts/rehearse-auction-production.cjs check MANIFEST
node --test (Get-ChildItem tests -Filter '*.cjs' -File).FullName
```

The Python suite creates and removes its own test database, preserving saved demo
data. See [verification commands](docs/architecture.md#local-verification-commands)
for browser, recovery and performance checks.

## Production services

The live site runs five Docker services on one DigitalOcean server:

```text
DigitalOcean server
│
├── app container
│   └── Gunicorn manager process
│       ├── Web worker process 1: up to 64 request threads
│       └── Web worker process 2: up to 64 request threads
│
├── scheduler container
│   ├── Supervisor process
│   └── Auction scheduler worker process
│
├── renderer container
│   ├── Deed-rendering coordinator process
│   └── Up to 3 image-rendering child processes
│
├── sqlserver container
│   └── SQL Server database engine
│
└── tunnel container
    └── Cloudflare Tunnel process
```

Gunicorn runs Flask and handles browser requests. The scheduler advances the
shared auction, with a supervisor that restarts its worker after a stall or
failure. The separate renderer creates deed images without occupying web request
threads. SQL Server stores the shared records; the tunnel provides public access
to the website while the database stays on a private network.

All services share the server's CPU and memory. Threads handle concurrent
requests, not one permanent connection per player. The setup service runs only
when needed for database setup and migrations. The local SQL demo uses the same
core services with a local HTTPS preview instead of the public tunnel.
See [architecture](docs/architecture.md) for implementation details.

## Code and guides

- `gruk/`: Python routes, SQL, authentication and auction logic; `app.py` starts Flask.
- `views/`: HTML templates.
- `static/`: browser code, styles, artwork, fonts and audio.
- `scripts/`: setup, test, release and asset utilities.
- `tests/`: automated checks.

- [Architecture](docs/architecture.md): SQL walkthrough, security and implementation.
- [Auction plan](docs/auction-plan.md): auction behaviour, controls and effects.
- [Shop content](docs/shop-content.md): catalogue content and artwork imports.
- [Hosting](docs/hosting.md): deployment, recovery and current verification limits.
- [Sources and AI assistance](docs/PROVENANCE.md): code, artwork, audio and licences.

For development tasks, see [shop-only startup](docs/architecture.md#shop-and-showcase-development),
[database maintenance](docs/architecture.md#local-database-maintenance) and
[browser artwork](docs/architecture.md#browser-artwork-and-audience-updates).

Based on the [COSC 304 Python starter](https://github.com/rlawrenc/cosc_304/tree/main/labs/lab7/python).
