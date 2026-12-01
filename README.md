# Gruk's Glorious Gear - COSC 304

A fantasy shop built with Python 3.12, Flask and SQL Server. Browse gear, place
orders and talk to Gruk to discover the hidden auction entrance.

**Team:** Mathijs Deelen and Keenan Selbee\
**Required software:** Docker Desktop\
**Local website:** http://localhost

**Run the project**

From the project root, with Docker Desktop running, copy `.env.example` to `.env`
and set `GRUK_PASSWORD` to the private password in the supplied `login_credentials.md`.
Use the same Gruk password locally and on the live website. Keep `.env` private.

```powershell
docker compose up -d --build
```

Wait for the services to start, then open **http://localhost**. The database is set
up automatically with fantasy products, fictional customers, sample orders and
inventory. Product pages demonstrate both file-based and database-stored images.
Existing store data is preserved when restarting.

If startup fails, check `docker compose logs app`.

**Demo login**

| Account | Username | Password |
| --- | --- | --- |
| Gruk administrator | `gruk` | See private credentials file |
| Grog regular customer | `grog` | `ale` |

See `login_credentials.md`, included separately with the submission, for Gruk's
local and live website credentials. Keep that file out of Git and the deployed website.

Both accounts use the same credentials locally and on the live demo. There are two
account types: administrator and regular user. Regular users can access their own
orders; Gruk can also access sales reports, shipping and local database tools.

To apply a changed private password to an existing local database without resetting
store data, update `.env`, then run:

```powershell
docker compose up -d app
docker compose exec app python database_setup.py --configure-admin
```

Fresh setup and database reset use the configured password. Normal restarts preserve
existing credentials. See the hosting guide to apply password changes on the server too.

**Live website:** https://gruk.bid hosts the shop and original entrance on
DigitalOcean through Cloudflare Tunnel. The atmospheric room is available locally
and awaits deployment. See the [hosting guide](docs/hosting.md) for endpoint-test
scope, normal DNS/browser follow-up, server setup and recovery.

**Feature walkthrough**

1. **Shop:** search by product name or filter Weapons, Armour and Potions. Open a
   product to see its description and both image types.
2. **Cart and checkout:** add gear, review quantities and totals, then log in to
   place an order. Orders use the signed-in account's saved address. Changed prices
   require confirmation before purchase.
3. **Orders and account:** view saved order details, customer information and
   spending totals. Regular users see their own orders; Gruk can review all orders.
4. **Admin:** log in as Gruk and open the daily sales report. Use **Tools** for
   shipment confirmations. On fresh sample data, order 1 demonstrates successful
   shipping and order 3 demonstrates insufficient stock with rollback.
5. **Talk to Gruk:** click the speech-bubble button beside the search controls.
   Dialogue choices replace the products, and Gruk replies through his speech bubble.
   **Back to products** or Escape returns to shopping.
6. **Auction entrance:** choose **Show me the good stuff.**, **No**, and any count
   except **None**. Enter a display name to unlock Auction and trigger the shutter
   and staircase transition into the cellar, with gently swinging lanterns and
   animated brazier flames. The room has pause/resume and reduced-motion support;
   attendees, Gruk, auction items and live bidding are not implemented yet.

Answering **Yes**, choosing **None**, or entering a name caught by the best-effort
language filter closes the shop until reload. The accepted name identifies a guest
visit; it does not create a customer account. **Mute sound**, transition skip and
reduced-motion support are available. Gruk dialogue requires JavaScript.

**Tools and resets**

The **Tools** button appears at the bottom right while logged in.

- **Reset Gruk dialogue:** restarts your entrance walkthrough while preserving your
  login, cart, mute preference and database records.
- **Shipment confirmation:** available to Gruk. Confirming processes the shipment
  as a transaction; failures roll back its changes. Each order can be shipped once;
  repeat submissions leave inventory unchanged.
- **Database setup/reset:** available to Gruk in local development. Reset deletes
  current store data and restores the sample catalogue, accounts, orders and stock.

The equivalent database reset command is:

```powershell
docker exec -w /app cosc304-python python database_setup.py --reset --confirm-reset orders
```

Use this only when you intend to discard current store data. A failed reset rolls
back the operation.

**Useful commands**

```powershell
docker compose ps                # Check services
docker compose logs -f app       # View application logs
docker compose stop              # Stop services
docker compose up -d             # Restart services
docker compose down              # Remove containers, keeping the database
```

Adding `-v` to `docker compose down` also deletes the database volume.

**Run tests**

With the local services running:

```powershell
docker exec -w /app cosc304-python python -m unittest discover -s tests -v
```

Tests cover shopping, order and shipment transactions, database setup, account
permissions, request protection and the auction entrance. They clean up their test
records; database setup tests use separate temporary databases.

**Project reference**

- [Lab 10 design decisions](docs/lab10-design-decisions.md): scope, architecture,
  security review and planned auction features.
- [Store schema](ddl/store-schema.sql), [database setup](database_setup.py) and
  [sample data](seed_data.py): database structure and initialization.
- `routes/`, `views/` and `static/`: application behavior, templates and visual/audio assets.
- [History and archive map](docs/history/README.md): selected design evidence and
  locations of older assets and recovery material.
- [Course references](docs/course/README.md): where original lab instructions belong.
- [Source and AI credits](docs/PROVENANCE.md): external resources, artwork, sound
  recordings and AI assistance.

Based on the [COSC 304 Python starter](https://github.com/rlawrenc/cosc_304/tree/main/labs/lab7/python).
