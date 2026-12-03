# Provenance

This is a dated record of sources, AI assistance and checks performed at the time,
not current setup instructions. Earlier entries retain their original filenames,
account policies and test counts. In particular, guest-only entry and shared Grog
login have been superseded by individual customer accounts. Use the
[README](../README.md), [architecture](architecture.md) and [hosting guide](hosting.md)
for current behavior, active module locations and the last recorded deployment.

## Auction item catalogue and characters

On 2026-12-02, [OpenAI Codex](https://openai.com/codex/) implemented the first
SQL-backed auction item showcase: item and event-lineup tables, explicit catalogue
import, joined room query, floating artwork, separate electrical arcs and Gruk's
text introduction. It also implemented Ronni's seated presentation, SQL character
dialogue, separate speech bubble and read-only item preview selector, plus the
seven-orb set's CSS sprite crops, orbital motion, glow and sparkles. SQL scope
was compared with the supplied COSC 304 Lab 6 Python
assignment, Lab 8 development requirements and Python SQL Server course example.
No new dependency or live bidding service was added. The catalogue uses ordinary
queries, keys and transactions; bids and settlement remain future work.

The catalogue baseline passed 140 built-image tests, including import rollback,
escaped dialogue, the upgrade from schema 7 and existing classroom/account tests.
The administrator-only preview, two-pose revision and subsequent orb addition passed five focused
built-image catalogue/authorization tests and packaging checks; the full suite
was not repeated for that revision.
Browser checks covered artwork and speech at laptop/narrow sizes, keyboard item
selection, normal/reduced motion, Ronni's reply/idle sequence and disabled bidding.
Orb checks also verified seven distinct sprites, upright stars during orbiting,
paused animation and beam clearance. Its explicit local import preserved existing
catalogue entries, dialogue, event lineup, accounts and balances.
Final CSS adjustments were checked in the browser and included in a refreshed
image with asset/catalogue packaging checks. The additive local migration preserved
signatures of all existing store, account, event and participant records. No public
deployment was performed.

The collection presents AI-generated fantasy items inspired by gaming and fictional
references, with original auction dialogue and effects. These are generated
homages, not official game assets. Keenan supplied reference images and manually
adjusted the sword; OpenAI's image tool generated and revised the artwork for the
scene's lighting, perspective and transparency. Codex suggested dialogue approved
by Keenan. The [asset log](lab10-asset-prompts.json) records files, tools, labelled
process summaries and validation; its inspiration IDs refer to the table below.
Summaries are not verbatim prompts; original records are preserved privately.

### Item inspirations

This is the central reference attribution for the items below. Except for the
linked publisher guidance, original URLs for the user-supplied reference images
were not supplied. The table records inspiration, not a claim of publisher approval.

| Inspiration ID | Project item | Reference and how it was used |
| --- | --- | --- |
| demon-fruit | Demon Fruit | Devil Fruits from **One Piece** informed the purple spiral fruit and swimming drawback. The supplied image informed a text description; it was not passed to the image tool. The runtime sprite is AI-generated. |
| wish-orbs | Seven Orbs of Questionable Wishes; the dragon | **Dragon Ball** wish spheres and **Shenron** informed the numbered star spheres and serpentine dragon. User-supplied imagery informed the generated artwork; the wish, orange-juice gag and scene effects were adapted for this project. |
| ronni | Ronni, Talking Doll | **Ranni, Elden Ring — FromSoftware/Bandai Namco.** Keenan identifies the supplied references as in-game imagery. AI-generated adaptations retain the hat, blue skin, four hands and cloak, omit the spectral second face, and use seated poses and auction-room lighting. |
| thundergrumble | Thundergrumble | **Thunderfury, World of Warcraft — Blizzard Entertainment.** Weapon and electricity references informed generated sword and effect artwork; Keenan manually adjusted the sword before scene relighting. |
| greeting-device | Big Friendly Greeting Device | **DOOM BFG.** Supplied game renders and a physical-replica photograph informed the generated silhouette, materials and green lighting. |
| wabbajack | Wabbajack | **The Elder Scrolls / Bethesda.** Supplied staff artwork informed a text description; it was not passed to image generation. Generated artwork and the sheep gag adapt the concept to the auction. |
| affectionate-cube | Suspiciously Affectionate Cube | **Companion Cube, Portal — Valve.** Supplied imagery informed the generated block-and-heart design, adjusted for tabletop perspective and lighting. |

For Ronni, the [FromSoftware FAQ](https://www.fromsoftware.jp/ww/faq-other.html)
(reviewed 2026-12-03) permits publishing artwork for personal enjoyment, subject
to restrictions on commercial use and content contrary to public policy, presenting
ethical problems or considerably harming the game image. FromSoftware reserves
removal rights. This supports the noncommercial fan-art presentation; it is not
a blanket licence for source-image redistribution or other publishers' properties.
The FAQ does not specifically address AI-generated artwork.

## Customer accounts and Loot

On 2026-12-02, [OpenAI Codex](https://openai.com/codex/) helped implement Keenan's
approved individual-account flow: shared registration validation for the page and
Gruk popup, Argon2 passwords, case-insensitive SQL usernames, account/event auction
participation and one-time allowances. Codex added the Loot purchase/download UI,
ownership-checked artwork delivery, checkout shipping collection, Grog retirement,
deployment permissions and regression tests. Existing name moderation was reused.
No external application code or new dependency was introduced.

The built-image suite passed 133 tests, including concurrent registration/entry,
rollback, restricted SQL permissions and 35 browsers registering/reconnecting on
one IP. Browser checks covered both entry paths, checkout, image download, popup
keyboard focus/Escape, speech-bubble visibility and reduced/normal motion. The local
upgrade preserved business/profile data and password hashes. Live bidding, settlement,
auction-win downloads and public deployment remain separate work.

## Atmospheric auction room

On 2026-12-01, OpenAI Codex implemented the approved atmospheric room in
`views/auction.html`, `static/css/auction-room.css`, `static/js/auction-room.js` and
the existing guarded route in `routes/auction.py`. The page scales the selected
background and overlays together, with gentle lantern motion, layered flame
animation, pause persistence, reduced motion and loading fallbacks. Asset prompts
and validation are recorded in `docs/lab10-asset-prompts.json`; artwork remains
covered by the general `static/images/` credit below. All 12 entrance tests passed,
with browser checks of entry, laptop sizing, motion controls and missing-asset /
JavaScript-disabled fallbacks. Hidden-tab handling was checked through a simulated
visibility event. No bidding functionality or public deployment was added.

## Production hosting preparation

Guest-first clarification (2026-12-01): at Keenan's request, Codex clarified `AGENTS.md` and the Lab 10 scope so guest auction entry is the primary classroom flow and shared Grog shopping login is optional for everyone. A new targeted integration test passed with 35 guest browsers on one IP entering without login, retaining 35 distinct auction identities when all subsequently sign into the same regular account, and creating no customer accounts. No application behavior changed; the preceding 93-test regression run remains the full-suite baseline.

Codex also added the agreed classroom-demo security guidance to `AGENTS.md`: retain the two account types, core request/data protections, shared-classroom tests, secret handling and safe hosting boundaries; keep future additions proportionate and distinguish entrance checks from future live-bidding security. This documentation-only update was checked against the implemented controls and Lab 10 scope; the latest code validation remains the 93-test run below.

Security review fixes (2026-12-01): [OpenAI Codex](https://openai.com/codex/) replaced username/account-wide action limits with signed browser identities preserved across login/logout. This addresses shared-Grog interference and the account-lockout denial-of-service risk discussed in the [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html). Existing SQL network limits remain; already-rejected browsers do not drain their network allowance. Codex added a bounded, thread-safe per-worker burst guard before dynamic route/database work, with static assets excluded and no new service or schema. All 93 tests passed, including the previously unrun password-minimum check, concurrent counter/burst tests, memory bounds, cookie-churn limits, and a 35-browser shared-account shopping/dialogue walkthrough. An isolated two-worker Gunicorn check completed 35 shared-Grog checkouts from one IP in 18.9 seconds, verified valid Gruk login despite guesses from another browser, and returned 429 for repeated catalogue requests while another browser remained usable. This is a bounded local simulation, not a public DDoS test. No public tunnel, push or merge occurred; local/production consolidation remains separate work.

At Keenan's request on 2026-12-01, Codex lowered the production administrator password minimum to 10 characters and saved the selected value only in the ignored private environment file. The value is not recorded in source, example configuration or documentation. SQL and session-secret requirements are unchanged. A boundary test covers rejection below 10 characters and acceptance at 10 before database work. Git exclusion and whitespace checks passed; the configuration tests could not run because Docker Desktop was stopped. No database password was changed or deployment started.

Public-demo account update (2026-12-01): at Keenan's request, Codex changed explicit production setup to enable shared `grog / ale` with regular-user permissions while keeping Gruk's password private. Startup rejects missing, duplicate, disabled or privileged Grog accounts and incorrect demo credentials. README, hosting instructions and design decisions now describe separate browser carts/logout and shared Grog orders/account limits. All 30 targeted setup, deployment and account-security tests passed. An isolated Gunicorn check verified two simultaneous Grog logins, separate carts and logout, shared order visibility, successful checkout, denied administrator tools, rejected `gruk / axe`, and private Gruk access. Earlier notes about disabling every sample login describe the superseded policy. No public deployment occurred.

On 2026-12-01, [OpenAI Codex](https://openai.com/codex/) created the standalone production Compose configuration, private account/SQL provisioning, startup checks, tunnel-header handling and hosting guide at Keenan's request. Sources: [Flask's Gunicorn deployment guide](https://flask.palletsprojects.com/en/stable/deploying/gunicorn/) for the application server; [Cloudflare Tunnel setup](https://developers.cloudflare.com/tunnel/get-started/) and [run parameters](https://developers.cloudflare.com/tunnel/reference/run-parameters/) for the outbound connector and token environment variable; [Cloudflare HTTP headers](https://developers.cloudflare.com/fundamentals/reference/http-headers/) for client-IP/HTTPS handling; [Microsoft object permissions](https://learn.microsoft.com/en-us/sql/t-sql/statements/grant-object-permissions-transact-sql?view=sql-server-ver17) for the restricted application login. No external application code was copied.

Validation: all 84 tests passed. A separate local production stack verified Gunicorn HTTP login, cookie flags, host/proxy checks, CSRF, admin access, disabled public sample logins/reset, checkout, shipping, logout and SQL rate limits. Restricted SQL credentials could not update administrator flags. Repeating setup preserved business/account checksums. A SQL backup, controlled reset and restore reproduced those checksums. The development database was not reset. No public connector was started; the real domain/HTTPS remain untested pending approval. Hosting is a separate commit from app security, and both remain unmerged for Keenan's review.

## Lab 10 account security

Security consolidation (2026-12-01): at Keenan's request, Codex retained Argon2id, two account types, ownership/CSRF checks and targeted SQL request limits, and simplified ordinary logout to clear only the current browser. A two-browser test verifies this behavior; account-version revocation remains available separately. All 81 tests passed after simplification. Earlier notes about automatic cross-browser logout describe superseded behavior. The pre-consolidation work is saved on `backup/security-before-squash-20261201`; the final branch remains separate for review.

Keenan selected `grog` / `ale` as the regular local demo login. Codex updated the sample profile and README, and explicitly changed local customer 2 to Grog Stonefist with an Argon2id hash while retaining its ID and order relationships. Other customers and business records were compared before/after and preserved. Fresh setup/reset and regular-user permission checks passed; a browser login confirmed Grog can view orders but receives 403 for Admin. Fresh production setup disables this shared demo account.

At Keenan's request on 2026-12-01, [OpenAI Codex](https://openai.com/codex/) switched password creation and verification to Argon2id through argon2-cffi, using its RFC 9106 low-memory profile. The library's [API reference](https://argon2-cffi.readthedocs.io/en/stable/api.html) and [hashing guide](https://argon2-cffi.readthedocs.io/en/stable/howto.html) informed parameter selection, random salts, mismatch handling and rehashing after successful login. Existing scrypt credentials retain verification compatibility and upgrade after a successful active-account login; no passwords were reset. Codex updated setup, login, tests and design documentation. All 81 tests passed, including legacy-hash upgrades, rejected/disabled logins, malformed hashes, Argon2 parameter upgrades and fresh setup. The rebuilt Docker application accepted Gruk's existing credentials, and its stored hash was verified as the selected Argon2id profile. Security remains unmerged pending Keenan's review.

Codex subsequently updated cart/checkout forms, server-side order ownership, bounded order history, response security headers and the external reset-confirmation handler. Product names/prices now come from SQL, checkout uses the authenticated customer, and regular users cannot read another customer's orders. Validation: all 70 tests passed, including seven new shop-security tests and existing price-confirmation/rollback cases. Browser checks covered product/cart forms, the checkout login gate, signed-in checkout, Gruk dialogue, absence of script/CSP errors, and cancelling the reset confirmation without resetting data. Shop and checkout screenshots were visually reviewed. This work preserves the two account types (Gruk administrator and regular user); hosting and abuse limits remain unfinished.

[OpenAI Codex](https://openai.com/codex/) implemented the agreed password-hash migration, SQL-backed account/administrator checks, login/logout CSRF and session revocation, restricted Tools menu and environment-specific session settings. The [Werkzeug security helpers](https://werkzeug.palletsprojects.com/en/stable/utils/#module-werkzeug.security) informed salted password hashing/verification; [Flask security guidance](https://flask.palletsprojects.com/en/stable/web-security/) informed CSRF, cookies, request limits and host validation. Validation on 2026-12-01: the existing 51 tests passed with real temporary account fixtures, followed by 12 targeted security tests including copied-cookie replay after logout. Browser login/Tools/logout was verified. Hash comparisons confirmed business records and customer profiles were preserved; credential hashing and new security fields were intentional changes. Deployment hardening and the remaining store request protections are still in progress.

## Lab 10 repository preparation

[OpenAI Codex](https://openai.com/codex/) helped review and commit the entrance checkpoint, rename its branch, merge it into local main, and plan the next milestones with Keenan. The entrance checkpoint passed all 43 tests and JavaScript syntax checks on 2026-12-01. Cleanup removes the unused teaching-example routes, their two exercise schemas and obsolete starter installation instructions; source history remains in checkpoint `f7ccb40`. Useful design records and course tests are retained.

The public-demo security plan was informed by the official [Flask security guidance](https://flask.palletsprojects.com/en/stable/web-security/), [Flask deployment guidance](https://flask.palletsprojects.com/en/stable/deploying/), and [OWASP authorization guidance](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html), reviewed on 2026-12-01. These informed request limits, cookie/CSRF configuration, use of a production application server and authorization on every request. The plan is not a claim that security hardening has been implemented.

Cleanup validation: all 43 existing tests passed after removal; the shop returned 200, retired example URLs returned 404 and no example routes remained registered. Compose configuration validated successfully. No existing database was reset or dropped during cleanup.

Codex implemented the agreed default fantasy-data setup in `database_setup.py`, `seed_data.py`, `ddl/store-schema.sql`, Docker configuration and the reset route, replacing the grocery seed/conversion workflow. It added disposable-database tests and updated documentation and existing catalogue tests. All 51 tests passed on 2026-12-01. A fresh isolated container served the default fantasy store with both image methods and demo login, and before/after hashes confirmed all 11 existing store tables were preserved after rebuilding the normal services. Failure-injection tests verified rollback of fresh setup and reset; concurrent setup produced one seed. Microsoft [SQL Server application-lock documentation](https://learn.microsoft.com/en-us/sql/relational-databases/system-stored-procedures/sp-getapplock-transact-sql?view=sql-server-ver17) informed transaction/session lock ownership, failure handling and explicit release.

| Student(s) | File | Path | Provenance label | AI tool, purpose, and influence | Validation |
| --- | --- | --- | --- | --- | --- |
| Keenan | README.md | `README.md` | AI-GENERATED / AI-REVISED | Codex drafted the README | Keenan reviewed the draft. Checked the project structure, Docker configuration, and local virtual environment path. |
| Keenan | lab7-design-decisions.md | `docs/lab7-design-decisions.md` | AI-GENERATED | Codex drafted the document from agreed design decisions. | Keenan reviewed and approved the content. |
| Keenan / Mathijs | lab8-design-decisions.md | `docs/lab8-design-decisions.md` | AI-GENERATED / AI-REVISED | Codex drafted the Lab 8 plan from Keenan and Mathijs's theme, currency, scope preferences, the Lab 8 requirements, and the existing Lab 7 decisions. | Keenan and Mathijs checked the plan against the lab requirements and existing planning documents. |
| Keenan / Mathijs | lab8-shop-content.md | `docs/lab8-shop-content.md` | AI-GENERATED / AI-REVISED | Codex drafted Gruk's personality, shop copy, quotes, proposed products and prices, and image ideas from Keenan's cartoon orc shop concept, elf-ear currency choice, and other specifications. | Keenan and Mathijs confirmed the shop name, currency and general direction. |
| Keenan | Website mockups | `assets/design/mockups/` | AI-GENERATED | OpenAI's built-in image generation tool created and revised mockups from the agreed cartoon orc shop theme. | Keenan reviewed and selected the designs as references for implementation. |
| Keenan | test_lab7.py and shared test support | `tests/test_lab7.py`, `tests/support.py` | AI-GENERATED | Codex reorganized the order tests into Lab 7 checks for search, cart quantities and totals, order history, saved orders, validation and rollback. Shared helpers create and clean up test records and simulate database failures. | All 10 Lab 7 tests passed against local SQL Server. A before-and-after database comparison confirmed that the combined test run preserved existing records. |
| Keenan | test_lab8.py | `tests/test_lab8.py` | AI-GENERATED | Codex created tests for product details and both image methods, login/logout, customer isolation, daily sales and shipment transactions. Shipment tests use test-created products and orders instead of consuming sample stock. | All 12 Lab 8 tests passed, including insufficient-stock, mid-update and commit failures. After the combined run, product, customer, order, order-item, inventory and shipment rows matched their starting state. |
| Keenan | ship.py | `routes/ship.py` | AI-ASSISTED | Codex cleaned up the code and fixed errors. | Keenan checked the logic and ensured successful shipments update inventory and failed shipments roll back all changes. |
| Keenan | Commit organization and messages | Git history | AI-ASSISTED | Codex grouped related changes and drafted commit messages. | Keenan reviewed and approved the proposed commit groups and messages. |

## Gruk Frontend and Theme

| Student(s) | Scope and main paths | Provenance label | AI tool, purpose, and influence | Validation |
| --- | --- | --- | --- | --- |
| Keenan | `app.py`, `html_utils.py`, `views/`, `static/css/shop.css`, `static/js/gruk.js`, `theme.py`, related route presentation and theme tests | AI-GENERATED / AI-REVISED | Codex implemented the agreed desktop theme, dialogue animation and catalogue setup. Integration added category filtering, past-stock cart checks and image lookups. Codex adapted `routes/display_image.py` to recognize PNG image bytes and return `image/png`, retaining JPEG as the fallback for the original lab images. Sample customer 1 became the Gruk demo account with fictional contact details, preserving order relationships. Required login, customer, sales, order and shipment logic was retained. | 24 integration tests passed after the account update. Verified Gruk login, complete customer details and removal of the unused duplicate account. Browser checks covered shopping through a saved order, both images for all eight products, desktop layouts and dialogue behaviour. A disposable database verified reset/theme setup and shipment success/rollback. |
| Keenan | Website image assets: `static/images/` including subfolders | AI-GENERATED | OpenAI's built-in image generation tool creates and revises website artwork from the agreed cartoon fantasy theme and selected visual references. Asset filenames and prompts are recorded in `docs/lab8-asset-prompts.json`. | Artwork reviewed for visual fit, readability at intended sizes and transparency where applicable. Final placement and texture repetition are checked during page styling. |

## Sound effects

`static/audio/shutter-close.wav` is a sound effect edited and mixed by **Keenan** from these external recordings, used when Gruk shuts the shop and when entering the auction:

| Original recording | Creator | Source | License |
| --- | --- | --- | --- |
| Barn wooden sliding door (`nematoki-barn-wooden-sliding-door-308389.mp3`) | nematoki | [Pixabay recording](https://pixabay.com/sound-effects/film-special-effects-barn-wooden-sliding-door-308389/) | [Pixabay Content License](https://pixabay.com/service/license-summary/) |
| Door Close (`universfield-door-close-123784.mp3`) | Universfield | [Pixabay recording](https://pixabay.com/sound-effects/household-door-close-123784/) | [Pixabay Content License](https://pixabay.com/service/license-summary/) |

Keenan supplied the combined `Untitled Session 46_mixdown.wav`. The unchanged 48 kHz stereo, 32-bit float master is preserved as `assets/audio/masters/shutter-close.wav`, outside Flask's static directory and excluded from the built deployment image. It is 3.3425 seconds long. Source and license pages were checked on 2026-12-01. These are externally sourced recordings, not AI-generated sounds.

[OpenAI Codex](https://openai.com/codex/) inspected the waveform and created `scripts/export-shutter-audio.cjs` to export a 16-bit PCM WAV for browser playback. The export preserves the speed, stereo channels and duration, reducing gain to approximately 0.753637 so its sample peak is −1 dBFS; the float master contains peaks above full scale. Regenerate with `node scripts/export-shutter-audio.cjs`. Codex integrated playback, persistent mute controls and shared shutter timing. The impact onset selected from waveform analysis is 1.915 seconds; this is the animation's landing cue, not the later amplitude peak. Browser checks validate decoding, timing, mute, failure fallback and both entrance paths; final perceived synchronization should also be reviewed by the students on their demonstration laptop.

The existing descending footsteps remain synthesized using Web Audio. They do not use either Pixabay recording.

`static/audio/wabbajack-void-hiccup.wav` and `wabbajack-void-return.wav` are
unchanged copies of Keenan's selected **Void hiccup** effects from the local
`delay-orc` project. That project's Codex-assisted renderer applies reversed
suction and nonlinear processing to original deterministic oscillator/noise
synthesis; no external recordings or sheep voice are included in these clips.
Source filenames, renderer paths, format and SHA-256 hashes are recorded in
[`assets/audio/wabbajack-void-source.json`](../assets/audio/wabbajack-void-source.json).
[OpenAI Codex](https://openai.com/codex/) integrated playback at 65% gain with
transformation timing, persistent mute, cancellation and reduced-motion handling.

`static/audio/unobtainium-vanish.wav` is an original synthesized effect made with
[OpenAI Codex](https://openai.com/codex/) using sine oscillators, a frequency
sweep and seeded noise bursts with short amplitude envelopes for the electrical
snap and crackling tail, without sampled recordings or an audio
generation service. Its reproducible source is
`scripts/generate-unobtainium-audio.cjs` (`node scripts/generate-unobtainium-audio.cjs`).
The 0.95-second mono 48 kHz, 16-bit PCM file peaks at approximately -3.1 dBFS;
its impact starts at 0.60 seconds to match the localized disappearance flash.
Browser playback uses 45% volume and the shop's persistent mute preference.

The dragon wish uses isolated effects from Keenan's `delay-orc` project,
created with [OpenAI Codex](https://openai.com/codex/) using original procedural
synthesis, without soundtrack or game recordings. Charging, juice puff and
**Solar torrent** with crashes are copied byte-for-byte. The arrival rumble
recreates only the source's 49 Hz/filtered-noise component, excluding its dragon
call. No Gruk dialogue or dragon voice clips are imported.

Reproduce with `node scripts/import-wish-audio.cjs <path-to-delay-orc>`.
[Source manifest](../assets/audio/wish-dragon-source.json) records filenames,
SHA-256 hashes, durations, source renderers, gains and playback rate. Solar
torrent's 2.8 seconds plays in 2.75 seconds to match the shorter flight window.
All effects use the saved mute preference and stop on reset, tab hiding,
navigation or before the closing line.

## Lab 10 entrance implementation

Codex replaced the decorative shutter straps with code-drawn CSS iron bands and bolts aligned to the wooden board spacing. This is CSS presentation work, not new raster artwork; previous generated strap assets are retained as unused iterations. The closed shutter was visually inspected and shared board/bolt spacing checked at viewport widths of 1280, 1366 and 1796 px.

On 2026-12-01, [OpenAI Codex](https://openai.com/codex/) expanded the locally maintained display-name blocker with explicit spelling variants, targeted insult compounds and numeric-decoration handling. Repeated-letter matching now permits added letters without removing required doubles. No external blocklist or moderation service was used. All 12 entry tests passed, including obfuscated compounds, endpoint rejection without publishing a name, and ordinary-name checks such as Hancock, Dickinson, Cassidy, Fukuda and Scunthorpe. The filter remains best-effort and does not retroactively change accepted names.

On 2026-12-01, [OpenAI Codex](https://openai.com/codex/) added the requested logged-in **Tools** dropdown beside the sound control, session-scoped Gruk reset, and persistent first-click invitation pulse. Related work added server-side login/CSRF checks to tool mutations and changed shipment GET requests into confirmation pages; the existing shipment integration tests now submit authenticated POST requests. All 40 tests passed, including six new Tools checks. Browser verification covered anonymous visibility, matched control placement, Escape dismissal, reset after acceptance and rejection, preserved mute/login, pulse persistence and reduced motion. No actual database reset was performed during this verification.

The Lab 10 design document was revised with Codex on 2026-12-01 to consolidate the user's agreed trust dialogue, name-only popup, best-effort name moderation, temporary rejection shutter, falling lock-board reveal, named bidder positions, multiplayer scope and deployment plan. Following implementation, it distinguishes the working entrance and plain placeholder from the planned room, SQL participants, multiplayer and deployment.

| Student(s) | Scope and main paths | Provenance label | AI tool, purpose, and influence | Validation |
| --- | --- | --- | --- | --- |
| Keenan | `views/page.html`, `views/shop.html`, `static/js/gruk.js`, `static/css/shop.css`, `docs/lab10-design-decisions.md`, `README.md` | AI-GENERATED / AI-REVISED | [OpenAI Codex](https://openai.com/codex/) implemented the agreed toolbar conversation, preset responses, existing-bubble speech integration, and seven-question-mark auction teaser. Codex adapted the existing quote scheduler to hold explicit replies and retain reduced-motion behavior. The speech-button icon is inline SVG/CSS created as part of this code change, not generated raster artwork. Codex documented current behavior separately from the planned auction backend. | On 2026-12-01, all 25 existing integration tests passed before and after the change. JavaScript syntax and whitespace checks passed. Browser checks covered every prompt, selected state, the locked hint on the shop and from the cart, Escape/focus return, restoring filtered results, category submission, replies surviving the idle interval, and motion-preference changes. Toolbar checks at 1280, 1366, 1440 and 1796 px found no horizontal overflow or overlap. JavaScript-disabled browsing and the locked-link fallback worked. The actual dialogue page was visually inspected. |
| Keenan | `routes/auction.py`, `routes/listprod.py`, `app.py`, `views/auction.html`, `views/auction-effects.html`, shared shop/page templates, `static/js/auction-entry.js`, Gruk JavaScript, shop CSS, `tests/test_auction_entry.py` and documentation | AI-GENERATED / AI-REVISED | [OpenAI Codex](https://openai.com/codex/) implemented the trust sequence, centered name-only modal preserving the original speech bubble, local best-effort moderation, signed-session entrance checks, falling lock board, shutter rejection and entry transition to a plain placeholder. The padlock is inline SVG; board and shutter reuse existing wood textures through CSS. Footsteps are synthesized using Web Audio without external recordings. No new raster artwork or auction SQL tables were added. | All 34 tests passed on 2026-12-01, including nine entry tests and the 25 existing integration tests. Browser checks verified all three rejection paths, reload reset, cancellation, correctable name errors, acceptance, mute and skip to the named placeholder. At 1280×720, 1366×768 and 1440×900, the name modal remained horizontally centered, inside the viewport and below the unobstructed speech bubble, including with validation feedback. The actual popup was visually inspected. |

## DigitalOcean deployment preparation

On 2026-12-01, [OpenAI Codex](https://openai.com/codex/) revised the deployment guide
for the selected Ubuntu DigitalOcean server, retaining Flask, SQL Server and
Cloudflare Tunnel. The guide uses the official
[Docker Ubuntu installation instructions](https://docs.docker.com/engine/install/ubuntu/),
[DigitalOcean Droplet guide](https://docs.digitalocean.com/products/droplets/how-to/create/)
and [firewall documentation](https://docs.digitalocean.com/products/networking/firewalls/how-to/configure-rules/).
Codex preserved the private marker-credentials workflow and excluded that file from
Git and Docker images. At that preparation stage the cloud server and domain had
not been deployed or tested; subsequent endpoint verification is recorded below
and in [hosting](hosting.md).

## Shipment duplicate protection

On 2026-12-01, [OpenAI Codex](https://openai.com/codex/) added a foreign-key shipment
link, a unique filtered order index and transactional order-row locking to prevent
repeat or simultaneous shipment submissions from deducting inventory twice.
The migration preserves historical shipments and stock, linking the first matching
legacy shipment when duplicates exist. Codex added migration, uniqueness, repeat,
concurrency and retry checks. All 98 regression tests passed in a disposable database;
a restricted-user route check verified the existing production permissions suffice.
The normal local database was backed up and upgraded without changing existing
account/business values. Hosting command examples also passed Bash syntax checks.

## Local and live administrator credentials

On 2026-12-01, [OpenAI Codex](https://openai.com/codex/) aligned local Gruk with the
server's privately configured password, added shared account provisioning and an
explicit local credential-update command, and updated setup instructions. Fresh
setup and reset read private configuration instead of seeding a public administrator
password. The fresh schema accommodates longer passwords before Argon2id migration.
Local login/access checks confirmed private Gruk and public Grog behavior; a before/
after comparison confirmed business records were preserved. Private local/server
configuration and the separate marker credentials were checked for consistency
without printing passwords or putting them in source control.
All 34 focused setup, deployment-configuration and authentication/security tests
passed, including reset rollback, long-password setup, session revocation and
idempotent credential updates. Setup/reset tests used disposable databases.

Codex also installed the privately supplied Cloudflare connector token on the
DigitalOcean server and verified the user's published route through public HTTPS.
Checks covered the redirect, shop/assets, guest entrance, Grog/Gruk access and CSRF
protection without placing orders or resetting store data. Token values were not
printed or committed. Browser audiovisual review remains a separate manual check.

## Repository organization

On 2026-12-01, [OpenAI Codex](https://openai.com/codex/) checkpointed the existing
account, hosting and auction-room work, reconciled current deployment notes,
excluded design/development files from Docker packaging, renamed the catalogue
test module, and organized selected history and external archives. Archived
artwork retains its original prompts and AI attribution; the public location map
records where superseded files were moved. The general website-artwork credit
above remains applicable.

At Keenan's request, Codex also grouped application modules under `gruk/` and
design sources under `assets/design/`, updated imports, mock targets and module
commands, and consolidated current conventions into the architecture guide.
The README and project instructions now direct readers to current guidance;
older lab plans are kept separately. The reorganization adds no auction behavior
and preserves the existing artwork, route contracts and transaction logic.

The two PNGs in `docs/history/screenshots/` are browser captures of historical
project interfaces, preserved by Codex from temporary diagnostics. They are not
new AI-generated pictures; the interfaces contain artwork credited above.

Validation: all 100 regression tests passed in a disposable SQL database, which
was removed afterward. The built image passed checks for required runtime files,
all 16 product pictures, auction access/rendering and static assets, and absence
of private/configuration, history and development files. Local browser checks
verified the room and shop assets. Archive copies were SHA-256 verified before
workspace removal. Copy verification is not a new SQL backup restore test.

After the package reorganization, the full 100-test suite passed again in a
disposable database. Route URLs, endpoint names and HTTP methods matched the
baseline; local store signatures matched across all 13 tables after restart and
testing. All 12 relocated design PNGs remained byte-identical. Image checks also
covered the new schema path, module commands, Gunicorn import and both Compose
configurations. The local shop and animated room loaded without missing assets
or browser errors. Nothing was pushed or deployed publicly.

## Release workflow

On 2026-12-01, [OpenAI Codex](https://openai.com/codex/) added committed-source
image verification, a disposable deployment rehearsal, explicit SSH release/status/
rollback commands and a GitHub verification workflow. Python dependencies and
container bases are pinned; deployment transfers the tested image. The release
tool backs up SQL before activation and refuses automatic code rollback across a
schema change. It never restores production data automatically. The current
commands and recovery limits are in [hosting](hosting.md#release-an-update).

Validation: all 110 tests passed against the packaged image using disposable SQL.
The initial local production-configuration rehearsal passed deployment, recovery from a
real missing-asset failure, explicit rollback and restoration of a SQL backup into
a separate test database. A compatibility test covers the older guest entrance
without requiring the new room assets. Disposable containers and volumes were
removed afterward. The GitHub workflow is prepared but has not run on GitHub;
SSH deployment and public HTTPS checks were not exercised in this work. Nothing
was pushed or deployed publicly.

Codex subsequently simplified routine verification: disposable-database tests are
the default local command, CI skips documentation/design-only changes, and manual
release preparation adds production startup checks. Full recovery rehearsals are
explicit for deployment/schema changes. Maintenance instructions select the active
release, public checks wait for tunnel reconnection, and tests are grouped by
behavior rather than historical lab numbers. Existing transaction and security
coverage is retained. Validation for this revision is reported with the change.

Codex also added checkout request IDs, a transactional duplicate-request lock and
a unique filtered order index. Existing orders retain their values and have no
request key. Tests cover concurrent submissions, replayed cookies, new purchases,
older carts and the non-destructive schema migration. This does not implement
future auction bidding or settlement.

## Administrator as auction host

On 2026-12-02, [OpenAI Codex](https://openai.com/codex/) implemented Keenan's
administrator presentation: the current SQL role selects a Gruk podium label
instead of an audience avatar, with a separate administrator welcome. Existing
participation and balances are preserved. Sixteen account/ownership tests and ten
request-limit tests passed in disposable databases, including both 35-browser
shared-IP scenarios. Browser checks covered the podium label at 1536px and 800px,
seven NPCs without a duplicate admin seat, and normal customer seating after
logout and registration. Codex also synchronized the introduction bubble with the
room fade, restored the returning host's two-second automatic entrance, and added
the one-time 56,723-ear host allowance. The allowance revision passed 17 account
tests, 17 setup/migration tests and 10 request-limit tests, including rollback,
preserved spending and shared-IP scenarios; built-image account and packaging checks
also passed. Browser checks measured matching scene/speech opacity and the return
delay in normal and reduced-motion modes. The local upgrade preserved unrelated
data. No live bidding or deployment was tested.
