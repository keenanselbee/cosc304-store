# Gruk's Glorious Gear — COSC 304

A fantasy shop built with Python 3.12, Flask and SQL Server by **Mathijs Deelen
and Keenan Selbee**. Shopping, accounts and shipping are implemented. The auction
entrance and animated cellar run locally; multiplayer bidding is still planned.

The last recorded deployment at https://gruk.bid contains the shop and original
entrance. The account-backed cellar awaits deployment; see
[hosting](docs/hosting.md) for verification status.

## Run locally

With **Docker Desktop** running, copy `.env.example` to `.env` and set
`GRUK_PASSWORD` to the private password supplied in `login_credentials.md`.
Keep both files private and use the same Gruk password locally and live.

From the project root:

```powershell
docker compose up -d --build
```

Wait for startup, then open **http://localhost**. Initial setup creates the sample
store automatically; restarting preserves existing data. If startup fails, check
`docker compose logs app`.

## Demo accounts

| Account | Username | Password |
| --- | --- | --- |
| Gruk administrator | `gruk` | Supplied separately in `login_credentials.md` |
| Regular customer | Create your username through **Login > Create an account** | Choose a password (4-128 characters) |

Usernames are public auction names (2-24 characters). No email or address is required
to register. Shared Grog login is disabled; its existing orders remain available to Gruk.
Regular customers see their own Loot. Gruk can review all orders, view sales
reports and use shipping tools.

## Demonstrate the project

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

## Common commands

```powershell
docker compose stop                               # Stop services
docker compose up -d                              # Restart services
docker compose logs -f app                        # Follow application logs
docker compose exec -T app python scripts/test.py # Run tests with services running
```

Tests use a disposable database and leave the working store untouched. Do not use
`docker compose down -v` unless you intend to delete the local database.

## Supporting guides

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
