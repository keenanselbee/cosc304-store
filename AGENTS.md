# Project instructions

## Project scope

Build a laptop-based COSC 304 demo with Flask, SQL Server and plain JavaScript/CSS.
Keep changes understandable to both students. Preserve the shop while developing
the approved account-backed auction flow, using fictional money and data. Add dependencies
or infrastructure only for a concrete need.
Keep new auction database work comparable to Labs 6 and 8: explicit SQL queries,
keys, joins and short transactions. Prefer these over generic frameworks or extra services.
Keep migrations limited to schema changes and necessary one-time data upgrades.
Use the existing catalogue import for item content; do not add migration frameworks
or database versions for artwork, dialogue or display tuning.

## Relevant references

- [README](README.md): setup, demo credentials, commands and features.
- [Architecture](docs/architecture.md): read relevant sections for code, database, security and structural changes.
- [Auction plan](docs/auction-plan.md): read for auction behavior, artwork layers and future scope.
- [Shop content](docs/shop-content.md): consult for character copy and artwork; respect labelled drafts.
- [Hosting](docs/hosting.md): consult for deployment and recovery. Historical lab plans are optional background; explicit user direction and current guidance take precedence.

## Working conventions

- Keep related work on feature branches and verify relevant changes. Leave work uncommitted until the user requests a checkpoint or commit; do not automatically commit or merge every change. Exclude unrelated user changes. Public pushes and deployments require separate authorization; honor authorization already given.
- Put code in `gruk/`, templates in `views/`, browser assets in `static/`, design sources in `assets/design/`, audio masters in `assets/audio/masters/`, and utilities in `scripts/`. Keep `app.py` small.
- Refactors must preserve route contracts and data. Update imports, mock targets, paths and commands together; keep local/production Compose separate.
- Keep `tmp/` disposable. Archive useful iterations, diagnostics and recovery material under `Z:\backup\grukdemo`. Verify copies before removing originals; preserve backups and exclude private archives from Git and deployment.

## Data and security constraints

- Preserve the working database. Use disposable databases for destructive setup, reset, migration and load checks.
- Preserve parameterized SQL, escaped output, decimal arithmetic, saved order prices, transactional rollback, migration order and duplicate/concurrent shipment protection.
- Enforce authorization, ownership, CSRF and input bounds on the server; retain Argon2id hashing.
- Keep private Gruk administrator and regular customer as the two account types. Customers register individual accounts; shared Grog is disabled with its records preserved. Usernames are public display names, never identity keys. SQL customer/event participation owns unlock state and one-time allowances; logout/account switching must not carry another account's auction access.
- Keep secrets out of source, fixtures, logs and deployment images. Use private `GRUK_PASSWORD` consistently locally/live and in marker credentials; apply changes explicitly without resetting data. Never seed a public administrator password.
- Preserve browser limits, larger classroom-network ceilings, the bounded guard before SQL and network limits despite cookie clearing. Avoid account-wide lockouts.
- Preserve HTTPS, private networks, restricted application SQL credentials and privileged setup. Disable public reset; trust proxy headers only through the configured private tunnel.
- Dialogue reset must not delete SQL participation or replenish funds. Future bids/settlement require server-validated identity, eligibility, funds and timing, plus transactional duplicate/concurrency protection.

## Verification

- Documentation-only changes: check accuracy, links and whitespace; application tests are unnecessary.
- Visuals: inspect the browser, assets, keyboard access and relevant motion/audio fallbacks. Cosmetic entrance edits do not require classroom-load testing.
- Arrival timing: review the [single-person baseline](docs/arrival-baseline.json) and [timing guidance](docs/hosting.md#single-person-arrival-reference) when changing entrance choreography, initial assets, admission, room sequencing or delivery/runtime configuration. Remeasure relevant stages with the isolated solo check; preserve prior evidence and review before replacing the reference. Keep classroom stress trials optional and separate from normal release verification.
- Code: run relevant existing tests; structural refactors require the full suite. Packaging/startup changes also require built-image checks. Commands are in README.
- Transactions/security: check relevant rollback, concurrency, authorization, CSRF and ownership behavior. Changes to server-side entrance identity, authentication isolation or request limits require the 35-browser shared-IP scenarios, preserving individual ownership through logout/reconnect and admin access after another browser's failed guesses.
- Report completed checks and limitations. Entrance tests do not validate future bidding. Verify the actual domain/tunnel before claiming deployment tested; distinguish endpoint checks from normal DNS/browser access. Do not claim DDoS immunity.

## Documentation and assets

- Avoid em dashes in project copy and documentation.
- Keep README current and concise: setup, demo credentials, features, walkthrough and useful commands. Preserve what a TA needs without code edits.
- Revise existing guidance instead of appending chronology. Keep archive indexes, retired commands and empty placeholders out of the main reading path. Link to history only for a concrete current decision; use Git for routine history.
- Keep implementation details in architecture; avoid duplicating them here or creating pages for routine checks.
- Keep the general `static/images/` artwork credit in `docs/PROVENANCE.md`. Put individual filenames, prompts, sources and validation in the relevant lab asset log, such as `docs/lab10-asset-prompts.json`. Change the general credit only when source/tool/process changes; credit external and manually created images separately.
