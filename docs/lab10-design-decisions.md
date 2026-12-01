# Lab 10 Auction House

Extend Gruk's Glorious Gear with a hidden, laptop-only multiplayer auction house while retaining Flask, SQL Server, Docker and the existing shop artwork. Classmates will join the public website and bid against each other with fictional elf ears. Preserve the working catalogue, search, cart, checkout, customer information/history, sales reporting and transactional shipping.

The primary classroom flow is guest entry: most classmates choose a name through Gruk and enter without signing in or creating a customer account. Public `grog / ale` is an optional shared shopping login that the whole class can use if desired. Signing in must preserve each browser's separate auction identity; future bids belong to the individual auction participant, not the shared Grog customer record.

This document records the agreed design as of 2026-12-01 and separates implemented behavior from planned work. The entrance milestone is checkpoint `f7ccb40`, renamed to `feature/auction-entrance` and merged into local `main`. These Lab 10 decisions supersede earlier Lab 8 limits on dialogue, starter-file preservation, setup and authentication where explicitly described below.

## Repository milestones and cleanup

Continue from the working atmospheric room. Use short branches from `main`, verify each milestone, then merge locally. Subsequent public releases require separate authorization; the local room has not been deployed.

**Security review:** Keenan approved the reviewed security branch for local merge on 2026-12-01, together with DigitalOcean documentation and a separate duplicate-shipping fix. Preserve the two security/hosting commits. The Workers/D1 migration is not proceeding. Server provisioning and public HTTPS endpoint checks were subsequently completed; their scope and remaining DNS/browser follow-up are recorded in [hosting](hosting.md).

| Branch | Outcome | Completion evidence |
| --- | --- | --- |
| `feature/auction-entrance` | Gruk dialogue, moderated name, unlock and audiovisual transition to a placeholder | Completed as `f7ccb40`; 43 tests pass, with prior browser checks of entry, rejection, accessibility and effects |
| `chore/project-cleanup` | Removed unrelated teaching routes, exercise schemas and obsolete starter instructions; kept one current setup guide | Completed: no example routes registered (404); all 43 tests pass; Docker setup references only the store schema |
| `refactor/database-setup` | Creates the fantasy store directly, with no separate theme conversion command | 51 tests pass; disposable fresh container serves the fantasy store and both images; all 11 existing store tables preserved after startup |
| `security/demo-hardening` | Protect administration and customer data and prepare the app for a public classroom demo | Negative authorization/CSRF tests, secure production configuration, abuse-limit checks and recovery walkthrough |
| `fix/duplicate-shipping` | Prevent repeat and simultaneous shipment submissions from deducting inventory twice | Unique order-to-shipment link, transactional locking, migration and regression checks |
| Atmospheric room (local) | Approved rectangular background, four swinging lanterns and two brazier flames | 12 entrance tests and browser layout/motion/fallback checks passed; not publicly deployed |
| `feature/live-auction` (future milestone) | Characters, SQL participants, bids, balances and settlement | Concurrent bidding, idempotency, moderation, reconnect and classroom-load checks, plus browser walkthrough |

Keep the Lab 7/8 design documents, asset prompts, selected mockups, tests and provenance as useful history. The root README is authoritative for running the current version. Removed starter files remain recoverable at the entrance checkpoint; do not maintain a second runnable legacy application. Remove obsolete TODO labels only where the behavior is already implemented. Keep course test names where they help marking.

**Current room scope (Keenan, 2026-12-01):** the selected `static/images/auction/backgrounds/auction-room.png` is approved for implementation with four gently swinging lanterns and two animated brazier flames. This atmospheric room replaces the placeholder. Characters, auction items, bidding UI and multiplayer behavior remain future scope.

The grocery seed script and its six unused images were removed with the database milestone. Superseded generated artwork can be removed from deployment after checking runtime references, while retaining its prompt/source record and Git checkpoint.

## Default store database setup

- `ddl/store-schema.sql` defines store tables, `seed_data.py` holds authoritative fantasy fixtures and image loading, and `database_setup.py` owns transactions and schema versioning. Fresh setup and explicit local reset call the same seed path.
- Create fantasy categories, products, fictional customers, orders, saved addresses and inventory directly. Include both URL images and database image bytes. Preserve useful past-stock relationships and the shipment success/rollback demonstration cases.
- `docker compose up -d --build` waits for SQL Server's health check; the default app command runs setup before Flask. The separate `theme.py` converter is retired. SQL Server no longer runs grocery DDL or relies on a volume marker file.
- Migration 1 validates the existing store schema and records adoption without updating any store data. It preserves catalogue changes, credentials, saved prices, orders and inventory. Startup never reseeds a nonempty store. Older grocery conversion is a separate manual operation using the historical converter at `f7ccb40`, with its original precondition checks and transaction; it is not part of startup.
- Setup serializes database creation and migration/seeding with SQL Server application locks. Reset drops/recreates the known store tables and seeds them within one transaction, rolling back all changes on failure. Unknown tables, partial schemas and unsupported versions stop normal startup; unsupported versions also block reset. CLI reset requires the exact database name as confirmation.
- Test fresh setup, explicit reset and migration in disposable databases. Preserve the current development database. Startup must fail clearly on migration failure rather than serve a partly initialized store.

Verified on 2026-12-01: all 51 tests passed, including nine disposable-database checks for setup/reset, seed images and totals, migration preservation, failure rollback, concurrency and invalid targets. An isolated container using the default command created and served a fresh store with functional URL/binary images and Gruk login. Rebuilding the normal services preserved the recorded contents of all 11 existing store tables. Security was completed and reviewed in the subsequent milestone below.

## Public-demo security

The security branch and DigitalOcean documentation were fast-forward merged into
local `main` after Keenan's approval on 2026-12-01. The private DigitalOcean deployment
is verified. The Cloudflare tunnel and public HTTPS endpoint checks were subsequently
completed. Those checks used the resolved Cloudflare address with hostname/TLS
verification; normal DNS access and an audiovisual browser walkthrough remain
separate follow-up checks. See [hosting](hosting.md).

**Scope clarification:** keep this proportionate to a classroom demo. There are exactly two account types: the **Gruk administrator** and **regular users**, represented by the existing `isAdmin` flag. Do not introduce a role hierarchy, permission-management interface, external identity service, MFA or a password-recovery system for this milestone. Multiple regular-user accounts may exist; the two types do not require classmates to share one account or order history.

Local and live logins use the same private **gruk** administrator password and public **grog / ale** regular-customer credentials. `GRUK_PASSWORD` comes from ignored `.env` locally and `.env.production` on the server; markers receive it privately. Grog Stonefist uses the second sample customer record and its existing order relationships. Store the passwords as Argon2id hashes. Production keeps **grog / ale** public as a regular customer and provisions Gruk with a private password supplied privately to markers. Shared Grog sessions have separate browser carts, logout and action limits, but share the profile and order history. Larger network ceilings still apply to everyone on the same IP. Auction guest names remain independent of customer login; no third account type is needed.

**Review notes:** accepted auction names currently create only a UUID/display name in the signed browser session, not a customer account or SQL participant. Guest entrance grants no store-login or administrator permission. Password hashing applies to actual customer accounts. Keenan requested Argon2 on 2026-12-01: `passwords.py` uses argon2-cffi's Argon2id RFC 9106 low-memory profile (64 MiB, three passes, four lanes, random 16-byte salt and 32-byte hash). Fresh setup/reset writes Argon2id hashes. Existing scrypt credentials are verified and replaced with Argon2id only after a successful active-account login; plaintext cannot be recovered from existing hashes for a bulk conversion. Failed logins and disabled accounts do not upgrade credentials. Changed Argon2 parameters also trigger rehashing after successful login. This follows the library's [password hashing guidance](https://argon2-cffi.readthedocs.io/en/stable/howto.html). The security implementation was reviewed before the local merge approval.

Keep password hashing through argon2-cffi's standard helpers; it does not add steps to the login experience. Gruk uses one private password locally and live; no public administrator password is seeded. Fresh setup and explicit reset require the configured password. `database_setup.py --configure-admin` applies it to an existing local account transactionally, revoking old sessions only when credentials or account access change. Ordinary startup preserves existing credentials and business data. Prioritize server-side administrator checks, users accessing only their own orders, CSRF protection, input limits, basic abuse limits and safe hosting settings. Auction-specific moderation controls, bid limits and participant management belong to the deferred live-auction implementation.

The account-security portion is implemented on `security/demo-hardening`: migration 2 replaces plaintext passwords with salted Argon2id hashes and adds `isAdmin`, `isActive` and `authVersion`. Earlier branch builds wrote scrypt hashes, which the login upgrade handles. Permissions and account status are read from SQL each request; cookie-supplied role/username claims are not authority. Login and POST logout require CSRF and rotate tokens, preserving the cart and auction visit. Logout clears only the current browser login and form tokens. Account-version checks remain available for explicit credential changes or revocation; ordinary logout does not revoke other browsers. A copied signed cookie remains usable until expiration or explicit revocation. Admin/reporting, shipment and database tools require administrator permission; personal Gruk reset requires only login. Browser database tools are disabled in production.

Development uses the same private Gruk and public Grog credentials as production. Production setup enables private Gruk and public regular Grog, and disables unused sample accounts and extra administrators, including on an already initialized store. It repairs disabled or incorrectly privileged Grog accounts; startup refuses a disabled, ambiguous or administrator Grog login. Production configuration rejects placeholder/short secrets and missing host allowlists, uses Secure/HttpOnly/SameSite cookies and bounds request sizes. The profanity filter is moderation convenience, not an identity or abuse-control boundary.

The standalone `compose.production.yaml` runs Gunicorn as a non-root user with two workers and two threads each. It publishes no app or SQL ports and keeps SQL Server on an internal Docker network. The app uses a restricted `gruk_app` SQL login; privileged setup credentials are kept out of the app container. Explicit setup applies migrations and provisions the private Gruk password; normal startup checks readiness without reseeding. The optional Cloudflare connector is the only public entry point, and starts only with the `public` profile. Explicit tunnel mode trusts Cloudflare's client IP and HTTPS headers; other forwarded headers are ignored. Secrets and backups are excluded from Git and Docker images. See the [hosting and recovery guide](hosting.md).

Shop requests now use CSRF-protected POST forms for cart changes and checkout. Cart additions take only a product ID as authority and read names/prices from SQL. Carts allow at most 20 different items and 99 units of an item; checkout enforces these limits and rechecks catalogue eligibility and prices. Inventory is checked and deducted by the shipment transaction. Checkout requires login and always places the order for that account, including when Gruk is signed in. Regular users can read only their own order history; Gruk can review all orders. History pages contain at most 25 orders, and My Account shows the latest 25 with lifetime totals and a link to full history. HTML responses are not cacheable; response headers block framing and inline/external scripts while retaining the existing artwork, CSS animation and audio.

Migration 3 adds a small SQL `request_limit` table. Production enables 60-second windows: login 10 per browser / 120 per network address; checkout 10 per browser / 300 per network; entry choices 60 per visitor / 600 per network; cart additions 120 per visitor / 1,200 per network. A signed browser identifier survives login, logout and token rotation. No username/account-wide lockout is used. Browser allowances are checked first, so rejected browser attempts do not drain the classroom network allowance. Clearing cookies starts a new browser allowance, while network ceilings remain. SQL transaction-owned application locks serialize each counter across workers; database time controls expiry. Keys are HMACs rather than stored raw names/IPs, and bounded cleanup prunes counters expired for more than a day. Full counters return 429 with `Retry-After`; unavailable counters reject the action with 503. Development leaves limits off for repeated lab walkthroughs; dedicated tests enable them. Proxy headers are not trusted by default.

A thread-safe in-memory burst guard runs before route/database work for all matched dynamic routes, including reads, HEAD and mutations. Each worker permits 30 requests per browser and 600 per IP in a 10-second window, stores at most 4,096 counter entries, and rejects excess requests with 429/Retry-After without SQL. Static assets are excluded. These short-window counters are independent per worker and reset on worker restart; the existing two-worker deployment can admit up to twice those allowances. SQL action counters remain authoritative across workers. These are classroom abuse controls, not a guarantee against deliberate denial-of-service attacks.

Validation on 2026-12-01: all 93 regression tests passed, including 35 browsers sharing one regular account/IP through checkout and Gruk dialogue. An isolated two-worker Gunicorn run completed 35 shared-Grog checkouts, verified valid administrator login despite guesses from another browser, and rejected catalogue bursts while another browser stayed usable. A disposable production stack verified real Gunicorn HTTP requests for private login, secure cookies, proxy/host validation, CSRF rejection, administrator access, blocked default Gruk login and database reset, checkout, shipping, logout and SQL rate limits. The restricted SQL login could not change administrator privileges. Repeating production setup preserved account and business checksums. SQL backup verification, an explicit reset and a restore recovered identical account/business records in the disposable database. The normal local database was not reset. At that security checkpoint, public deployment had not yet occurred. Subsequent tunnel/HTTPS endpoint checks are recorded in the hosting guide; they do not establish normal DNS/browser behavior or validate live bidding.

1. **Configuration and access:** separate development and production settings; require strong environment-provided secrets in production and reject known demo values. Add server-enforced administrator authorization for reports, shipping and auction management. Keep personal Gruk reset separate from destructive database reset. Disable browser database reset in production; provide an explicit operator command instead.
2. **Accounts and customer data:** hash passwords, identify customers by authenticated identity, restrict order history and checkout to their owner (with explicit administrator access), and rotate authentication-related session state at login/logout. Retain public Grog for convenient testing and private Gruk for administration in both environments.
3. **Requests:** protect all state-changing forms/API requests against CSRF; use POST for cart mutations and logout. Bound request size, cart quantities and pagination. Continue parameter binding and output escaping; add security headers compatible with the shop's scripts, images and audio.
4. **Abuse controls:** current SQL limits cover login, checkout, entry/name choices and cart additions. Bid limits, bounded polling, administrator pause/resume, close joining and participant removal belong to the deferred live-auction milestone.
5. **Deployment and recovery:** use a production WSGI server with HTTPS, secure cookies and correctly scoped proxy trust. Keep SQL Server private, use a restricted application DB account, and separate privileged migration/reset credentials. Verify backups/restores and a controlled demo reset before hosting. Do not expose the current development server or use cloud deployment as proof of security.

Auction participant identity, eligibility and balances must ultimately be validated from SQL on each mutation. A signed cookie alone cannot support administrator revocation. The room's open/closed state, time limits and accepted bids must remain authoritative on the server even when a visitor modifies JavaScript, replays requests or clears cookies.

## Implemented conversation

- Place a compact parchment speech-bubble button labelled **Talk to Gruk** at the far right of the search/category bar.
- Until its first click, gently pulse the button with a gold glow. Remember that click in browser local storage. Reduced-motion users see a static highlight. Resetting Gruk through Tools clears the remembered click.
- Opening conversation temporarily replaces the product area, including an empty search result, with centered text-only question buttons. Keep the welcome title, Gruk, counter and existing speech bubble in place. Ordinary conversation has no modal or separate background box; name entry is the only popup.
- Gruk answers only through his existing speech bubble, using the existing typewriter effect when motion is allowed. Pause idle quote rotation and product pitches until conversation closes. Reduced-motion mode shows the complete answer immediately.
- Preserve the current products and filter values when returning to browsing. Search/category submission returns to the corresponding catalogue results.
- Support keyboard activation, Escape to close, visible focus, a selected-question indicator and a polite announcement of explicit replies. Decorative idle quotes remain unannounced.
- A wooden board with a closed padlock covers **Auction**, replacing the earlier seven-question-mark teaser. Clicking it gives the exact reply **Not sure Gruk trust you yet.** Links from other pages return to the shop with the same message.
- The trust sequence grants access to the atmospheric room locally. The last recorded public release has the original entrance destination. Live bidding remains future work.

| Prompt | Gruk's reply |
| --- | --- |
| Open conversation | What you want to know? |
| What gear do you recommend? | Axe for problems. Shield for problems with friends. |
| Why do you hate elves? | Elf called Gruk uncultured. Then asked for discount. |
| Show me the good stuff. | You not an elf, are you? |
| Just browsing / Back to products / close | Browse away. Gruk will be here counting ears. |

## Implemented trust dialogue

All preset choices use the existing conversation area in place of the products. This includes the Yes/No question and the elf-count answers. Gruk continues to speak through his existing bubble. **Only name entry opens a popup dialog.** Center it horizontally and as close to the viewport center as possible while keeping the entire speech bubble visible above it. The backdrop is lightly shaded. The popup contains neutral form labels and validation feedback; all visible Gruk dialogue stays in his original bubble. Focus is contained in the popup, with an invisible live announcement of Gruk's line for screen readers.

| Step | Gruk and the visitor | Result |
| --- | --- | --- |
| Request | Visitor selects **Show me the good stuff.** | Gruk asks **You not an elf, are you?** Show **Yes** and **No** in the product-area dialogue menu. |
| Elf answer | Visitor selects **Yes**. | Gruk shutters the shop until reload. Do not grant entry. |
| Elf answer | Visitor selects **No**. | Gruk asks how many elves the visitor has killed. Replace the choices with several preset count answers. |
| Elf count | Visitor selects **None**. | Gruk shutters the shop until reload. **None is the rejection option**, not a statement that all choices are safe. |
| Elf count | Visitor selects any of the other offered count answers. | Gruk asks for the visitor's name and opens the name-entry popup. |
| Name submission | Server detects prohibited language. | Reject the name and shutter the shop until reload. Never publish the rejected name. |
| Name submission | Server accepts the name. | Save the participant identity, then Gruk says the visitor looks trustworthy. Remove the navigation lock board and reveal **Auction**. Two seconds after the board falls away, automatically start the shutter and entrance sequence. |

Implemented count choices run from highest to lowest: **Lost count**, **Hundreds**, **Dozens**, **A few**, then **None**. This is fantasy character dialogue, not a real-world profile statistic. Each positive answer opens the name popup and delivers a different reply through Gruk's original bubble:

| Answer | Gruk's reply |
| --- | --- |
| Lost count | Amazing! What's your name? |
| Hundreds | Gruk impressed! What's your name? |
| Dozens | Good work! What's your name? |
| A few | Respectable. What's your name? |

**None** retains its existing rejection and shutter closure.

Closing or cancelling the name popup does not grant entry; return to the dialogue. Empty, overlong or unsupported names receive correction feedback. Prohibited names close the shop. Request failures keep access locked and allow retry. Duplicate-name checks require the future SQL participant registry and are not implemented yet.

The Flask entry endpoint checks a CSRF token and ordered dialogue steps before issuing an accepted UUID/display name in the existing signed session cookie. Reload permits another attempt after rejection; an accepted identity survives reload. Direct `/auction` requests require acceptance. This phase performs no participant/bid database writes and provides no bidding API; production requests do update the separate abuse counters.

## Display name and participant identity

The floating **Tools** button is available only to logged-in visitors and sits directly left of **Mute sound**. Every signed-in user can **Reset Gruk dialogue**; Gruk's administrator menu additionally offers shipment confirmation and, in local development only, database setup/reset. Gruk reset is a CSRF-protected POST that clears only this visitor's auction identity and dialogue state, then reloads the shop and restores the first-visit pulse. Preserve login, cart and mute. Tools stays accessible over the rejection shutter. Database and shipment routes enforce administrator access on the server; mutations require CSRF protection. Shipment GET requests only show confirmation. Browser database reset is disabled in production.

- Label the field as an auction/display name and explain that other bidders will see it.
- Validate and moderate names on the server with a **best-effort** local blocker for slurs and inappropriate language. Normalize Unicode and whitespace; allow 2–24 characters consisting of letters, numbers, spaces, apostrophes or hyphens, with at least one letter. Moderation checks common separators, repeated letters, lookalikes and number substitutions. It is intentionally incomplete.
- Do not claim that the blocker catches every inappropriate name. Planned administration must allow renaming or removing an inappropriate participant.
- The expanded blocker checks explicit common spellings such as `fack`/`fuk`/`phuck`, selected inflections, and recognizable compound insults such as `fackface` and `shithead`. It handles separators, added repeated letters, common lookalikes and numeric handle decorations. Short roots are not blocked indiscriminately inside ordinary names, and no fuzzy or phonetic similarity matching is used. Checks apply when a name is submitted; previously accepted sessions are not retroactively renamed or revoked. Tools → Reset Gruk dialogue allows testing a fresh submission.
- The future SQL participant registry must prevent confusing duplicate names within the same auction session. Use a stable internal participant ID for relationships; the display name is not an authentication credential.
- The entry prototype associates the accepted name and entry state with a server-verified, signed Flask session. Direct auction-page requests enforce access independently of the visual lock. Future bidding requests must check the SQL participant record and session independently too.
- Use the accepted name consistently above the participant's crowd position, beside their bids, and in results. Show their latest accepted bid at their position only after they have placed one. Distinguish that personal latest bid from the current leading bid.
- Preserve participant identity and assigned position on reconnect. Render names as escaped text, never executable markup.

## Locked navigation and shutter behavior

- Cover the **Auction** navigation item with a small wooden board bearing a **closed-padlock icon**. This replaces the question-mark design.
- Clicking the board before acceptance makes Gruk say **Not sure Gruk trust you yet.** Preserve the return-to-shop behavior for links from other pages.
- Only after the server accepts the display name does the board **fall away**, revealing **Auction**. Use a noticeable short pulse, slight scale/pop and gold glow to draw attention to the revealed link. Reduced-motion mode reveals it directly with a strong static highlight.
- Successful name submission automatically starts entry two seconds after the 850 ms board reveal (2.85 seconds total). Reduced motion reveals the link immediately and waits two seconds. Clicking **Auction** can start entry sooner; cancel the pending timer to avoid duplicate transitions. Reloading an already-unlocked shop does not automatically enter. Pause dialogue choices during the pending entry; Tools and mute remain available.
- **Rejection shutter:** close the wooden shop shutter and prevent further shop interaction for that visit, including activating controls beneath the shutter. Keep a clear reload instruction. Reload restores the shop and permits a fresh attempt; rejection is not a permanent account ban and never grants auction access.
- **Entry shutter:** after the automatic entry delay or an accepted visitor's **Auction** click, close the shutter, fade the screen to black, play heavy footsteps descending stairs, and load/reveal the auction page.
- The shutter is a rigid sliding timber panel: plain, square-ended iron bands reinforce it, and the top retracts behind the header. Build the bands and bolts in CSS using the same top origin and 64 px pitch as the board seams, with one bolt centered on each board. Use dark metal, subdued highlights and tight contact shadows. The bands extend beneath the thick timber bottom rail; the forged pull handle sits above it. Both pivot hinges and pointed strap artwork are superseded. Visible side guide rails were removed to keep the open storefront clear; the wooden posts frame the opening. The header slot stays fixed while the panel moves.
- Include keyboard-accessible dialogs and controls, a transition skip/reduced-motion path, captions and mute controls. Audio and animation must not decide access or delay committed auction state. Handle navigation/loading failures with a usable retry or return path.

Both shutter paths and the lock-board reveal are implemented. The entrance ends at the atmospheric `/auction` room, with a return link and motion control. The accepted name remains in the signed session and accessible page description. Footsteps are synthesized with Web Audio, with mute preference saved locally; Gruk voice lines remain future work.

Shutter closure uses Keenan's combined Pixabay sound effect, credited separately in [Provenance](PROVENANCE.md). Preload the sound and unlock Web Audio within a user gesture. Use one closure routine for rejection and entry: descend for 1.915 seconds to meet the measured impact onset, then let the recording decay. Preserve the 1.7-second reading pause before a rejection closure. Auction entry holds the closed shutter briefly before fading to black; footsteps start after the shutter recording ends. A persistent sound control is available before closure and during rejection, with the same mute preference as the transition control. Reduced motion closes instantly and plays only the impact and tail. Missing or blocked audio never prevents closure or navigation; skipping stops the remaining sound.

## Auction room and items

- Use a **rectangular** room with clearly defined attendee positions, a central aisle and Gruk's auction stage. Circular amphitheatre concepts are superseded.
- The room should feel like a large, secret high-fantasy black market. Gruk is the announcer. Attendees are shady cloaked trolls, ogres, orcs and humanoid dragonborn. The distinctive elf wears a black hood with only a small purple ear tip visible.
- Each occupied participant position shows its accepted display name and, when present, latest accepted bid. Highlight the leading bidder and provide readable chronological bid history. Positions must be distinct and stable rather than an anonymous decorative crowd.
- Auction high-fantasy rarities, including powerful grimoires and nightmare gem hearts. Keep ordinary shop products and the rare auction catalogue distinct in presentation.
- Target laptops. A mobile layout is outside the agreed scope.

## Multiplayer and database behavior

- Real classmates are the primary bidders. Start with **one lot at a time** and equal fictional elf-ear allowances. NPC bidders or a practice mode are optional later additions.
- Store auction sessions, participants, bids, balances, auction events and results in SQL Server. Reuse existing product, inventory and order relationships where appropriate.
- Validate the auction deadline using server time, the required bid increment, participant eligibility and available funds. Resolve simultaneous bids with transactions and appropriate locking; browsers display accepted server state.
- Reserve auction stock against ordinary shop sales. Settle each auction exactly once, charging the winner and recording the result/order atomically. Release reservations when appropriate; avoid deducting inventory again during shipping.
- Keep bid and balance history so results can be explained and checked. Duplicate requests, late bids, refreshes and reconnects must not create duplicate bids, charges or orders.
- Start with automatic browser updates approximately every second; adopt server-pushed updates if justified by testing. Presentation timing must not determine the winner.
- Provide administrator controls for sessions, lots, participants and results. Enforce administrator authorization on the server.
- Real payments and multiple simultaneous auctions are outside the initial scope.

## Shipment correctness before live auctions

Each order can have one linked shipment. Migration 4 adds nullable `shipment.orderId`,
an order foreign key and a unique filtered index. Existing warehouse-1 shipments
with the exact legacy description `Order <id>` are linked to their order. When old
duplicates exist, the first shipment is linked; all historical rows and inventory
values are preserved. Unrelated legacy shipments stay unlinked. This prevents new
duplicate shipments; it does not try to reverse historical inventory deductions.

Shipping locks the order row until the existing inventory/shipment transaction
commits or rolls back. A repeat request returns HTTP 409 without changes, including
when two requests arrive together. Failed shipments can be retried after correcting
stock. Production's existing shipment INSERT permission covers the new column.

Validation on 2026-12-01: all 98 regression tests passed against a disposable database,
including simultaneous and repeated shipping, rollback/retry, legacy-shipment
migration and database constraints. A separate restricted-user route check returned
200 for the first shipment and 409 for its repeat without extra SQL permissions.
The local database was backed up with checksum verification, upgraded to schema 4
and compared before/after: existing account and business records were preserved.
No local reset, public deployment or auction-room implementation was performed.

## Voice and hosting

- Add Gruk's voice after the conversation and multiplayer flow work. Use dialogue state and committed auction events to trigger speech and character reactions. Provide captions and mute controls; cache reusable generated lines if that approach is selected.
- Published domain: **gruk.bid**, with **gruk.bid/auction** as the guarded destination. The tunnel and HTTPS endpoint were checked on 2026-12-01; normal DNS/browser follow-up and deployment of the new room remain separate.
- Run Flask and SQL Server on a DigitalOcean Basic Droplet using the standalone production Docker configuration behind Cloudflare Tunnel. Start with Ubuntu 24.04 LTS on Intel/AMD x86-64, 4 GB RAM and 2 CPUs; verify memory and classroom load on the actual server. No paid Workers subscription or separate managed database is needed. Keep the existing local Docker setup; defer configuration consolidation unless deployment demonstrates a concrete need.
- The previously agreed starting budget is approximately US$24/month for the VM, plus domain costs and applicable taxes. Confirm pricing and capacity when provisioning. Keep the site available through marking.
- Before public deployment, protect admin/reset/shipping actions, configure secrets outside source code, use a production application server, and keep database access private to the application and authorized administration.

Private server validation on 2026-12-01: deployed revision `8516c36` on the selected
SFO2 Ubuntu 24.04 x86-64 Droplet with 4 GB RAM and two CPUs. The ED25519 host key was
verified against the user's DigitalOcean Web Console. Docker and Compose were
installed using Docker's official Ubuntu repository. UFW permits only rate-limited
SSH inbound; SSH password authentication is disabled. App/SQL containers publish
no host ports. Private configuration uses generated database/session secrets and the
user's existing private Gruk password; no secret values were committed or printed.

A private HTTP run through the actual Gunicorn server completed 35 guest entrance
and shared-Grog login flows with eight concurrent clients in 65 seconds. The run
verified retained guest names, regular-user admin denial, secure-cookie flags,
administrator access after another browser's failed guesses, disabled public reset,
CSRF rejection and catalogue burst limits. It created no customer or order records.
Observed available host memory was about 2.6 GB during the run. A production backup
was checksum-verified, restored into a disposable database, compared successfully
and copied off the server. The disposable restore database was removed. This is
not a public-domain, static-asset load or future auction-bidding test. Later public
HTTPS endpoint checks are recorded in hosting; full asset-load and bidding tests
remain outstanding.

## Implementation and submission order

1. Completed: trust questions, centered name popup, server-side moderation and entry state, rejection shutter, falling lock board, and entry transition to the atmospheric room.
2. The default database, security and atmospheric-room milestones are implemented. Next design stable named audience positions and add SQL participant persistence, duplicate-name checks and moderation controls.
3. Implement transactional bidding, balances, reservations, settlement and admin controls.
4. Verify invalid names, unauthorized entry, simultaneous and late bids, duplicate requests, rollback, reload/reconnect behavior and classroom-sized traffic.
5. Before a further public release, verify normal DNS/browser access and deploy the reviewed room changes. Preserve the recorded shop endpoint and backup/recovery checks. Add voice after auction behavior works.
6. Complete the feature marking checklist, one-page executive summary, screenshot walkthrough, setup instructions, sample data, demo credentials, source/AI documentation and submission ZIP. Include both students' email addresses for badge eligibility.

The other suggested store enhancements are optional and are not all part of this agreed scope. Confirm auction/custom-feature credit with the TA rather than assuming the same work earns several categories.

## Review and provenance

### Auction artwork layers

Keenan selected `images/mockups/lab10-auction-cellars-20261201/19-fuller-row-subtle.png`
as the starting reference for reusable room artwork. Keep design explorations in
`images/mockups/` and reusable assets under `static/images/auction/`. Record prompts,
source relationships, dimensions and validation in `docs/lab10-asset-prompts.json`.

The approved background is `backgrounds/auction-room.png`. Its room layout, repaired
storage props, emblems, entrance steps and baked lighting remain unchanged by the
implementation. Earlier generated versions and their limitations are recorded in
the asset log; only the selected image is consumed by the room.

Lighting uses mockup 19's four suspended lanterns in two depth pairs and two stage
braziers. `22-lighting-source-study.png` in the mockup folder shows the sources in
place before separating lanterns and flames from the background. The final
background further reduces lantern spill on the nearest three rows, keeping their
rails and panels in shadow rather than repeating bright patches toward the camera.
This is an illustrated approximation, not a physical lighting simulation. The
study predates that foreground adjustment; verify overlay placement and brightness
against the selected final background. Version 5's inward-shifted source assumptions
are superseded. Lantern pivots and flame placements are now visually checked against
the selected background in the browser.

It retains the architecture, empty benches, desk and ledger, empty purple display
table, metal torch stands and environment lighting. Hanging lanterns and chains,
torch flames, Gruk, attendees and the displayed lot are absent for separate layers.
Entrance steps remain visible only within the center aisle; floor beneath the
seating continues to the foreground without a raised threshold.

`lanterns/hanging-lantern-rusted-contrast.png` is reused at two depths, with dark, lightly rusted metal,
a chain-top pivot and independent slow +/-1.4 degree swings. A stationary clipping
layer hides the distant chain tops behind the upper beam at approximately y=106/941;
the beam edge stays fixed during the swing. `fire/brazier-flame.png` supplies two layered
flame images per bowl, animated with modest independent deformation and opacity
changes. These are lightweight illustrative effects, not simulated combustion.
The baked room lighting stays fixed; no animated light is spread across the rows.

`views/auction.html` is a dedicated full-viewport scene, with room-specific CSS/JS.
The 1672:941 scene fits inside the viewport without cropping, and all overlays share
its percentage coordinates. It retains the existing signed-session entry guard,
requires no new database writes and exposes no bidding API. A small return link and
pause button remain available. Pause preference persists locally, reduced motion
disables animation/fading, and the visibility handler pauses hidden-tab effects.
Assets decode before the short reveal, with a three-second fallback; missing optional
overlays are hidden and a failed background offers a recovery message. The scene
also remains visible without JavaScript.

Validation: all 12 existing entrance tests pass. Browser checks cover the normal
Gruk entry transition, loaded sprites, scene fit at 1366x768, 1440x900 and 1920x1080,
pause persistence, reduced motion, an aborted flame request and JavaScript disabled.
The visibility handler was checked with a simulated visibility event because the
automation browser did not background tabs normally. No console errors occurred in
the normal room walkthrough. This milestone is local, not publicly deployed.

Future `characters/` and `items/` overlays still need bench/desk foreground masks or
equivalent clipping. Reserve `foreground/` for those masks; character seating and
auction interaction are outside this atmospheric-room pass.

Selected entrance concepts and prompt records are retained in `images/mockups/lab10-entry-20261201/`. Superseded concepts and private diagnostics are archived at `Z:\backup\grukdemo\2026-12-01-repo-cleanup`; see [history and archive locations](history/README.md). Mockups are design references, not runtime assets.

See [Provenance](PROVENANCE.md) for the assistance used and completed validation. Document feature credit with the TA before relying on custom-auction marks.
