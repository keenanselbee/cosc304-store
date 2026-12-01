# Gruk's Glorious Gear - COSC 304

Database-enabled store using Python, Flask, and SQL Server.\
Team Members: Mathijs Deelen, Keenan Selbee\
Python Version: 3.12\
Required Software: Docker Desktop

**Set up from project root:**

Optional: create a local virtual environment for editor tooling using Python 3.12. Docker runs the application separately.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

**Start application from project root:**

With Docker Desktop running:

```powershell
docker compose up -d --build
```

Wait for SQL Server's health check and application startup, then open **http://localhost**.
Startup creates the fantasy store automatically: eight illustrated shop products,
21 past-stock products, five fictional customer profiles, sample orders with saved
addresses, and inventory. Both URL and database images are loaded. No separate
theme command is needed.

Existing stores are adopted as schema version 1 without changing their records.
Restarting does not restore demo passwords, replace edited products or reprice orders.
Setup refuses incomplete/unrecognized schemas or unsupported versions; inspect
`docker compose logs app` if startup stops. It does not automatically convert an
old grocery catalogue. The former converter remains available in Git at `f7ccb40`
for an explicitly reviewed legacy conversion, not as part of normal startup.

**Demo login:** Username: `gruk` Password: `axe` Customer ID: `1`

This login is created on a fresh setup or explicit reset. Existing account credentials
remain unchanged. These are local demo credentials, not production administrator credentials.

**Application routes:**

Base URL: `http://localhost`. GET routes can be opened in the browser; POST routes are submitted through the application's forms.

| Method | Route | Purpose |
| --- | --- | --- |
| GET | `/` | Show the shop with product search and category filters |
| GET | `/listprod` | List products; accepts optional `productName` and `category` query parameters |
| GET | `/product?id=1` | Show one product's details and both image types |
| GET | `/displayImage?id=1` | Return the product's database image as PNG or JPEG |
| GET | `/addcart` | Add an item to the session cart using `id`, `name` and `price` query parameters |
| GET | `/showcart` | Show cart items, quantities and totals |
| GET | `/checkout` | Show the customer-ID checkout form |
| POST | `/order` | Validate checkout, confirm changed prices when needed and save the order |
| GET | `/listorder` | Show saved orders and their items |
| GET | `/login` | Show the login form |
| POST | `/validateLogin` | Check credentials and set the authenticated session identity |
| GET | `/logout` | Log out while preserving the cart |
| GET | `/customer` | Show the logged-in customer's information; requires login |
| GET | `/admin` | Show daily sales totals; requires login |
| GET | `/ship?orderId=1` | Show shipment confirmation; requires login and makes no stock changes |
| POST | `/ship` | Process a shipment from warehouse 1; requires login and a CSRF token |
| GET | `/loaddata` | Check the database connection and show the reset form; requires login |
| POST | `/loaddata` | Delete current store data and restore the themed sample data; requires login and a CSRF token |
| POST | `/tools/reset-gruk` | Reset this visitor's dialogue and auction entry; requires login and a CSRF token |

**Database tables:**

The `orders` database contains 11 store tables plus `schema_version` for migration
tracking. See the [store schema](ddl/store-schema.sql) for store columns and constraints,
[setup code](database_setup.py) for versioning, and [seed data](seed_data.py) for fixtures.

| Table | Purpose | Key columns |
| --- | --- | --- |
| `category` | Product categories | `categoryId`, `categoryName` |
| `customer` | Customer accounts and contact details | `customerId`, `userid`, `password`, `firstName`, `lastName`, `email` |
| `product` | Product details, prices and images | `productId`, `categoryId`, `productName`, `productPrice`, `productDesc`, `productImageURL`, `productImage` |
| `ordersummary` | One record per order | `orderId`, `customerId`, `orderDate`, `totalAmount` |
| `orderproduct` | Items and saved unit prices within an order | `orderId`, `productId`, `quantity`, `price` |
| `productinventory` | Product stock at each warehouse | `productId`, `warehouseId`, `quantity`, `price` |
| `warehouse` | Warehouse details | `warehouseId`, `warehouseName` |
| `shipment` | Shipment records | `shipmentId`, `warehouseId`, `shipmentDate`, `shipmentDesc` |
| `paymentmethod` | Customer payment methods | `paymentMethodId`, `customerId`, `paymentType`, `paymentNumber`, `paymentExpiryDate` |
| `review` | Customer product reviews | `reviewId`, `customerId`, `productId`, `reviewRating`, `reviewComment` |
| `incart` | Cart entries in the supplied schema | `orderId`, `productId`, `quantity`, `price` |
| `schema_version` | Applied database versions | `version`, `applied_at` |

The current shopping cart uses the Flask session rather than `incart`.

**Tests:** With both Docker services running and the lab database loaded, run:

```powershell
docker exec -w /app cosc304-python python -m unittest discover -s tests -v
```

`tests/test_lab7.py` checks search, cart and orders.\
`tests/test_lab8.py` checks images, login, customer information, sales and shipments.\
Shared helpers are in `tests/support.py`.
`tests/test_theme.py` checks category search, past-stock restrictions and preservation on startup.\
`tests/test_database_setup.py` checks fresh seed data, images, migration, concurrent setup and reset rollback in disposable databases.\
`tests/test_auction_entry.py` checks the ordered entry dialogue, CSRF protection, name moderation and signed-session access without database writes.\
`tests/test_tools.py` checks Tools authorization, CSRF protection, safe shipment confirmation and selective Gruk reset.\
Run tests against the local development services. Tests clean up their records;
setup tests create and drop only uniquely named `test_setup_*` databases.

**Useful commands:**

```powershell
docker compose ps                # Check running services
docker compose logs -f app       # View application logs
docker compose stop              # Stop services
docker compose up -d             # Restart services
docker compose down              # Remove containers and preserve database
```

Do not use `docker compose down -v` unless you intend to delete the stored database.

**Explicit local reset:** Tools → Database setup/reset calls the same transactional
seed routine as fresh startup. A failed reset rolls back the entire operation.
The equivalent command below deletes current store records, so use it only when
you intend to restore the original fantasy fixtures:

```powershell
docker exec -w /app cosc304-python python database_setup.py --reset --confirm-reset orders
```

`DB_NAME` selects the store database (default `orders`); `--database NAME` can select
an isolated setup target. The reset confirmation must match the target name.

**Project structure:**

```text
root/
|-- routes/               Store routes and database operations
|   |-- listprod.py        Product search and category filters
|   |-- auction.py         Trust dialogue, name checks and auction placeholder access
|   |-- product.py         Product details
|   |-- display_image.py   Database image response
|   |-- listorder.py       Order listing
|   |-- order.py           Save purchases
|   |-- addcart.py         Cart handling
|   |-- showcart.py        Cart display
|   |-- checkout.py        Customer ID form
|   |-- login.py           Login form
|   |-- validate_login.py  Check credentials
|   |-- logout.py          End login session
|   |-- auth.py            Login requirement helper
|   |-- customer.py        Logged-in customer details
|   |-- admin.py           Daily sales report
|   |-- ship.py            Shipment transaction
|   |-- loaddata.py        Database check and reset
|   `-- __init__.py        Routes package
|-- views/                Shared page, shop and product templates
|-- static/
|   |-- css/               Shared shop styling
|   |-- js/                Gruk dialogue animation
|   |-- images/            Theme artwork and product image pairs
|   `-- audio/             Browser sound effects
|-- images/mockups/       Selected design references
|-- tests/                Lab 7, Lab 8 and theme integration tests
|-- ddl/                  Store schema (no grocery seed data)
|-- docs/                 Current Lab 10 plan, historical design decisions and provenance
|-- app.py                Flask application
|-- db.py                 Database connection helper
|-- html_utils.py         HTML and currency formatting
|-- database_setup.py     Transactional setup, versioning and explicit reset
|-- seed_data.py          Authoritative fantasy catalogue and demo fixtures
|-- requirements.txt      Python dependencies
|-- Dockerfile            Application environment
|-- docker-compose.yml    Application and database services
|-- .gitignore
`-- README.md
```

**Lab 10 auction entrance preview:** On the shop page, click **Talk to Gruk** at the
right of the search/category bar. The products temporarily become preset
questions, and Gruk answers in his existing speech bubble. **Just browsing**,
**Back to products**, Escape, or the toolbar button restores the current products.
The button gently pulses until first clicked, remembered in this browser; reduced
motion uses a static highlight. Search and category filters remain usable. A wooden padlock board covers **Auction**;
clicking it before acceptance gives Gruk's locked-entrance hint.

To preview entry, select **Show me the good stuff.**, **No**, and any count except
**None**. A centered name popup opens below Gruk's visible speech bubble. Enter a
display name of 2–24 characters using letters, numbers, spaces, apostrophes or
hyphens. Gruk's lines remain in his original bubble. Acceptance drops the lock
board and highlights **Auction**. Two seconds after the board falls away, the
shutter closes automatically and you descend to a plain placeholder showing your
name. Clicking **Auction** starts entry sooner. The transition supports skip, mute and
reduced motion; loading failures offer retry or return.

Answering **Yes**, choosing **None**, or submitting a name caught by the
best-effort profanity filter closes the shop until reload. Ordinary format errors
can be corrected; cancelling the popup leaves entry locked. Acceptance survives
reload in the signed Flask session. Use a fresh browser session to repeat the
first-time flow after acceptance, or use **Tools → Reset Gruk dialogue** when logged
in. Direct `/auction` requests require acceptance.

**Tools** appears at the bottom right, immediately left of **Mute sound** on the
shop page, only while logged in. It offers Gruk reset, database setup/reset and
shipment confirmation. Gruk reset clears your accepted name and auction access,
reopens the shop and restores the first-click invitation; it preserves your login,
cart, mute preference and database records. Database reset is a separate destructive
action with confirmation. Tool actions also enforce login on the server and require
CSRF tokens for changes. These are local lab tools available to any logged-in
account; administrator-only deployment controls remain future work.

The room, live bidding, SQL participant records, duplicate-name checks and admin
moderation remain planned in [Lab 10 Design Decisions](docs/lab10-design-decisions.md).
The dialogue controls require JavaScript; ordinary browsing still works without it.

The shutter uses Keenan's combined wooden-door sound, with the descent aligned to
the impact at 1.915 seconds. **Mute sound** is available before closure and persists
across reloads. Reduced motion uses immediate closure with only the impact and tail.
The unmodified mixdown is in `assets/audio/masters/shutter-close.wav`; regenerate
the browser WAV with `node scripts/export-shutter-audio.cjs`. Original recordings,
creators, license links and editing credits are documented in
[Sound effects](docs/PROVENANCE.md#sound-effects).

**Sources and assistance:**

Based on the [COSC 304 Python starter](https://github.com/rlawrenc/cosc_304/tree/main/labs/lab7/python).
See [Provenance](docs/PROVENANCE.md) for AI assistance and validation.

The root README is the current setup guide. [Lab 10 Design Decisions](docs/lab10-design-decisions.md)
tracks current milestones; the Lab 7/8 decisions and asset prompts remain as design
history. Removed starter instructions, teaching examples and unrelated exercise
schemas remain recoverable in Git at entrance checkpoint `f7ccb40`.
