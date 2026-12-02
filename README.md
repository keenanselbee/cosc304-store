# Gruk's Glorious Gear — COSC 304

A fantasy shop built with Python 3.12, Flask and SQL Server by **Mathijs Deelen
and Keenan Selbee**. Shopping, accounts and shipping are implemented. The auction
entrance and animated cellar run locally; multiplayer bidding is still planned.

The live demo at https://gruk.bid has the shop and original entrance. The cellar
awaits deployment; see [hosting](docs/hosting.md) for verification status.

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
| Grog regular customer | `grog` | `ale` |

Regular customers see their own orders. Gruk can review all orders, view sales
reports and use shipping tools.

## Demonstrate the project

1. **Browse:** search or filter the catalogue. Open a product to see its details
   and both file-based and database-stored images.
2. **Buy:** add gear, log in as Grog and check out. Orders use the account's saved
   address; changed prices require confirmation. Review **Orders** and **Account**.
3. **Administer:** log in as Gruk to view sales. Open `/ship?orderId=1` for shipment
   confirmation. With fresh sample data, order **1** ships successfully and order **3** demonstrates
   insufficient stock with rollback. An order can be shipped only once.
4. **Enter the auction:** click the speech bubble beside search, then choose
   **Show me the good stuff. → No → Dozens, Hundreds or Lost count**. Enter a display name
   to descend into the cellar with Gruk, seven NPCs and your seated character.
   This guest identity does not require a customer login; live bidding is not available yet.

JavaScript is required for the dialogue. **Mute**, transition skip and reduced
motion are supported. Rejection closes the shop until reload; all visitors
can use **Tools → Reset Gruk dialogue** to repeat entry without changing store data.
For deliberate database resets or password changes, see
[local maintenance](docs/architecture.md#local-database-maintenance).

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

Based on the [COSC 304 Python starter](https://github.com/rlawrenc/cosc_304/tree/main/labs/lab7/python).
