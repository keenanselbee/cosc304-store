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
production. Add future auction administration to the admin Tools menu as those
features are implemented, with server-side administrator checks on every action.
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
shows seven NPCs plus the accepted visitor using approved stylized sprites; other
browsers are not synchronized yet. Fixed seat footprints preserve layout during
artwork edits. Gruk and audience hooks animate accepted events once bidding is
implemented; they never change balances. Scene loading waits for the visible
cutouts and Gruk poses, with the existing three-second fallback.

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
