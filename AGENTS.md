# Project Instructions

## Current Project References

- Read [Architecture](docs/architecture.md) for current code, database, transaction, security and visual conventions. It carries forward the applicable Lab 7/8 rules.
- Read [Auction Plan](docs/auction-plan.md) for implemented behavior and agreed future scope.
- Use [Shop Content](docs/shop-content.md) for character copy and asset ideas; respect labelled drafts.
- Historical lab plans are optional background, not required reading or current instructions. Follow current documentation and explicit user direction when older plans differ.

## README Style and Scope

- Keep the root README a concise guide to the project's current state: setup, demo credentials, available features, a short walkthrough, useful commands and links to supporting documentation.
- Write in the present tense. Revise existing descriptions when behavior changes instead of appending a running history.
- Do not put changelog entries, migration-by-migration narratives, commit hashes, retired commands, legacy recovery instructions or implementation chronology in the README. Keep relevant history and technical rationale in the design documents or Git history.
- Keep archive indexes, completed milestone narratives and empty placeholder documents out of the main reading path. Link to history only when it explains a concrete current decision.
- Preserve the information a TA needs to run and test the project without changing code. State current limitations briefly and link to design documents for future plans.

## Classroom Demo Security

- Target a laptop-based class demonstration using fictional products, money and customer data. Protect against quick attempts to disrupt the demo or use administrator tools. Prefer small, understandable controls using the existing Flask/SQL Server stack; do not add account hierarchies, external identity services or new infrastructure without a concrete need.
- The primary classroom flow is guest auction entry: visitors choose a name through Gruk without signing in or creating a customer account. Each browser has its own auction identity. Signing into a shared shopping account must not merge or replace those guest identities.
- Keep two customer account types: private Gruk administrator and regular customer. Public `grog / ale` is optional, and the whole class must be able to sign in if desired. Browsers have separate carts, logout and action allowances, but share Grog's profile and orders.
- Preserve server-side authorization and order ownership, parameterized SQL, escaped output, CSRF-protected mutations, Argon2id password storage and bounded inputs. Hiding buttons or validating only in JavaScript does not enforce permissions.
- Keep actual administrator credentials, session keys and database secrets in ignored private configuration, excluded from Git and deployment images. Do not copy them into examples, documentation, test fixtures or logs. Keep accepted security tradeoffs explicit; Git exclusion does not make a guessable password strong or erase existing history.
- Gruk uses the same private password locally and live. Read it from `GRUK_PASSWORD` in private environment files; fresh setup/reset must not restore a public administrator password. Apply credential changes explicitly without resetting business data, and keep the privately supplied marker credentials consistent.
- Keep action limits browser-based with larger network ceilings that accommodate a classroom sharing one IP. Avoid global username lockouts and shared-Grog allowances that let one visitor block everyone. Preserve the cheap burst guard before database work; keep its memory bounded and document its per-worker limits. Cookie clearing must not bypass network ceilings.
- Public hosting uses HTTPS, private app/database networks, restricted application SQL credentials and separate privileged setup. Browser database reset stays disabled publicly. Trust proxy headers only through the explicitly private tunnel path. Configuration consolidation must preserve these protections while sharing application/setup logic.
- For security-related changes, run relevant authorization, CSRF, ownership and limiter tests. Entrance/limiter changes should verify at least 35 guest browsers on one IP without login, plus optional shared-account login preserving their separate auction identities and allowances. Retain checks for valid admin login after another browser's failed guesses. Use disposable records/databases for destructive and load checks. Verify the actual domain/tunnel before declaring public deployment tested; do not claim DDoS immunity.
- Future live auctions must validate participant identity, eligibility, balances, timing and bids on the server, with SQL transactions and protection against duplicate/concurrent submissions. The current entrance tests do not validate a future bidding system. Follow the auction plan and user-approved scope before adding auction behavior.

## Image Asset Provenance

- The `static/images/` entry in `docs/PROVENANCE.md` covers AI-generated artwork in that folder and its subfolders.
- Keep the website image provenance entry as a general statement about the AI tool, purpose and validation. Do not list every asset or expand the entry whenever an image is added.
- Record individual asset filenames, prompts and any asset-specific validation notes in `docs/lab8-asset-prompts.json` or equivalent lab file. Update the general provenance entry only when the source, tool or overall process changes.
- Record any externally sourced or manually created images separately rather than including them under the AI-generated credit.
