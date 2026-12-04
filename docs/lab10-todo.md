# Lab 10 TODO

**Keenan owns the auction and will prepare the Lab 10 submission later.** Current
engineering work is repository cleanup, robust/performance-verified auction delivery
and a reviewed Git checkpoint. SQL features are implemented locally; the
[auction delivery plan](auction-plan.md#live-sql-goal-and-completion-boundary) owns
the remaining technical acceptance and release status. Keep student and AI
contribution attribution accurate; Keenan reviews and understands the SQL.

## Course requirements and conditional marking plan

Reviewed against the published [Lab 10 requirements](https://github.com/rlawrenc/cosc_304/blob/main/labs/lab10/README.md)
and [development feature checklist](https://github.com/rlawrenc/cosc_304/blob/main/labs/lab10/develop/developProjectFeatureMarking.docx)
on 2026-12-03. The course grades correct functionality, completeness and quality;
it does not require an auction, ten collectibles, voice acting or 100-person
capacity. Those are our demo goals. AI assistance is allowed with disclosure,
understanding and verification; code from other students is prohibited.

| Category | Marks | Status / what counts |
| --- | ---: | --- |
| Foundation | 15 planned | Previously verified Lab 7/8 shop features using our own products; preserve them through auction changes. |
| Cloud hosting | 10 planned | Public hosting at [gruk.bid](https://gruk.bid) previously verified; verify the final submitted release again. |
| Custom auction features | Up to 10; approval not recorded | Propose two distinct features: concurrent server-validated bidding, and transactional settlement with persistent ownership/Loot. Obtain instructor/TA agreement on their separation and marks. |
| Client-side interactivity | 4 planned | Auction updates without page reloads: bids, countdowns, balances and results, plus interactive dialogue and audience/item effects. |
| Documentation | 10 | Complete the submission checklist below. |
| **Conditional total after auction and documentation** | **49** | **With full marks and both custom features approved; cart editing (+3) targets 52.** |

These totals are planning estimates, not awarded marks. Custom credit requires
instructor/TA approval: at most 5 per feature and 10 total. Record the agreed feature
descriptions and marks in the submission checklist. If only one 5-mark custom feature
is accepted, the 52-mark route becomes 47; arrange the course-credit fallback early.
Do not assume auction extras automatically replace denied custom credit. Demonstrate
server-side auction features separately from client-side interactivity; the official
checklist forbids double counting that UI work as navigation improvements.

| Claim | Evidence to prepare for the TA |
| --- | --- |
| Live bidding, proposed custom feature | Two signed-in customers competing; accepted/rejected/late offers; authoritative SQL bids and deadline; concurrency/duplicate tests and the relevant SQL code. |
| Settlement and ownership, proposed custom feature | Exactly one balance deduction and saved win, persistent Loot after reconnect, ownership-checked download, rollback evidence and the Unobtainium no-charge exception. |
| Client-side interactivity | The same shared round updates in two browsers without reload, with clear pending/outbid/result states and usable keyboard controls. |
| Foundation and hosting | Working shop purchase/order/shipment flows and the exact final release accessible through normal public HTTPS; retain setup and sample data for local marking. |

The custom-feature split is our proposal, not a claim that the rubric has approved
these specific auction features. The local simulation is development evidence only.

## Remaining work

- [ ] **Keenan:** confirm custom credit with the TA. This is a course-credit decision, not a reason to halt the agreed technical implementation.
- [x] **Implementation:** human/NPC SQL bidding, funding/Karr, lifecycle, adjustments, gifts, patron recovery, durable presentation and background deed rendering are implemented with disposable SQL coverage.
- [ ] **Engineering acceptance:** finish the browser/capacity and release gates in the auction plan. Do not duplicate their changing test status here.
- [ ] **Keenan's consolidated review:** review the integrated candidate, explain its SQL transactions and inspect the prepared appearance/audio cases. Complete local technical work first; commit and deployment remain separately authorized actions.
- [ ] Complete the shared-IP, concurrency, recovery, restricted-SQL and browser acceptance checks before claiming the demo ready.
- [ ] Rehearse shared first arrival, 30-second empty grace, one-minute sleep, and return/reset behavior; demonstrate admin settings and room reset from both control locations. Verify separate balance reset/grant actions preserve winnings and apply only once, including to offline recipients.
- [ ] **Recommended shop addition (+3):** cart quantity editing/removal, with validated quantities and correct totals.
- [ ] **Keenan, later:** prepare the submission documents below; outside the current engineering pass.
- [ ] Deploy the finished auction to gruk.bid and verify the live flow and marker logins.
  Hosting already works; the public build is older than Keenan's local build.

For a **60-mark bonus target**, also add account editing (**+4**, completing the
registration/editing category) and administrator inventory viewing/editing (**+5**).
Together with cart editing, the expected total is 61, capped at **60**. These are
conditional targets assuming full marks and both custom approvals. The 4-point
customer category includes registration **and** editing; registration alone does
not justify claiming all four. These additions need agreed ownership and time;
preserve saved order addresses and transactional stock updates. Protect the working
auction and documentation before expanding toward bonus marks.

## Required submission work — 10 documentation marks

- [ ] Executive summary: up to one page (**2 marks**).
- [ ] Completed official feature checklist with code references (**2 marks**).
- [ ] Screenshot walkthrough: up to 15 pages (**4 marks**).
- [ ] Significant web/AI sources and how they were used (**2 marks**).
- [ ] README with working setup instructions, website URL, sample data and feature walkthrough. Include auction start/pause/reset controls, initial accounts/funds, safe admin settings and balance actions, and how a marker can demonstrate a real sale without editing code.
- [ ] Include `login_credentials.md` with usable marker login details in the private submission ZIP; keep it out of Git.
- [ ] Submission ZIP containing the code, required documentation and `login_credentials.md`, without production environment secrets.
- [ ] Both students' identifying details; add email addresses if seeking the digital badge.
- [ ] Record each student's contribution and significant AI/tool assistance, including how it was used and URLs where available. Both students must understand the submitted work; include Keenan's SQL transaction explanation.
- [ ] Extract the final ZIP into a clean location and follow only the README/private credentials to start a disposable database, register, enter, bid, settle, inspect Loot and download an owned image. Verify the existing shop as well. Include required runtime assets and schema/sample-data files; exclude `.env`, tunnel tokens, database backups and simulated results.

The public README should point to the private submission credentials rather than
publishing passwords. Keep marker credentials consistent with private `GRUK_PASSWORD`;
do not reset the deployed database to produce marking data. The course requires a
runnable submission; hosting does not replace setup or sample data. Keep the live
classroom rehearsal and the submitted-code rehearsal as separate checks.

## Existing verification and final release checks

The checks below record the existing shop/entrance baseline, not completion of the
future auction or proof of 100-person load. New code needs the relevant checks again.

- [x] **Lab 7:** product search, cart additions, checkout, saved orders and order history.
- [x] **Lab 8:** product details, file/database images, login/logout, customer information and daily sales reports.
- [x] **Lab 9:** account order counts, spending totals and paginated order history.
- [x] **Shipping:** success and insufficient-stock rollback verified using disposable data.
- [x] **Accounts:** customer isolation and administrator restrictions verified.
- [x] Run automated tests locally: all 146 passed.
- [x] **Hosting:** gruk.bid loaded over public HTTPS on 2026-12-03.

Local verification on 2026-12-03 used `docker compose exec -T app python scripts/test.py`
with a disposable database. Browser checks covered search, images, cart additions
and logged-out restrictions. Recheck affected features after changes.

**Lab 9's feature is Order History & Spend Summary on My Account.** Keep its
three paragraphs, screenshot and summary as Lab 9 evidence. Its separate lab grade
does not add marks to Lab 10.

References: [README](../README.md), [auction plan](auction-plan.md),
[existing credits](PROVENANCE.md),
[Lab 10 requirements](https://github.com/rlawrenc/cosc_304/blob/main/labs/lab10/README.md)
and [official feature checklist](https://github.com/rlawrenc/cosc_304/blob/main/labs/lab10/develop/developProjectFeatureMarking.docx).
