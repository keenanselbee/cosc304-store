# Lab 10 TODO

The main shop and auction are finished and live at [gruk.bid](https://gruk.bid).
The main work left is final polish, the presentation rehearsal and documentation.
Suggested shop additions below can raise the expected mark.

## Finished

- [x] **Shop:** search, product details and images, cart additions, checkout, saved orders and shipping.
- [x] **Accounts:** registration/login, customer information, order history and spending summaries; administrator sales reports.
- [x] **Auction:** multiplayer SQL bidding, NPCs, balances, settlement, persistent winnings/Loot, ownership deeds and admin controls.
- [x] **Interactivity:** live auction updates, dialogue, animation and audio.
- [x] **Hosting:** shop and SQL auction deployed; public two-customer bidding, winnings, reconnect and administrator login verified on December 5, 2026.

## Expected marks

| Category | Expected marks | Status |
| --- | ---: | --- |
| Foundation/shop features | 15 | Finished |
| Cloud hosting | 10 | Finished |
| Custom auction features | 10 | Finished: bidding + settlement/ownership |
| Client-side interactivity | 4 | Finished |
| Documentation | 10 | To prepare |
| **Total with documentation** | **49/50** | Before additional features |

Planning estimates assume full credit, including 10 custom-feature marks for the
auction; final marks depend on assessment. Lab 9's separate grade does not add
marks to Lab 10.

## Suggested additions

| Addition | Marks | Expected running total |
| --- | ---: | ---: |
| Cart quantity editing and removal | +3 | 52 |
| Account editing; registration already exists | +4 | 56 |
| Administrator inventory viewing/editing | +5 | 61, capped at 60 |

These totals include completed documentation. Cart editing is the recommended
first addition. Account editing completes the registration/editing category;
inventory controls are another option if aiming for the full bonus.

### Feature ideas

| Idea | What to build | Effort |
| --- | --- | --- |
| Interactive cart | Quantity controls, removal and updating totals, with occasional Gruk reactions. Validate quantities and totals on the server. | Small |
| Adventurer Reviews | Ratings and comments from buyers, editing your own review, average ratings and a verified-purchaser label. The existing `review` table provides a starting point. | Medium |
| Gruk's Stockroom | Admin inventory page with product images, stock quantities, low-stock indicators and restocking controls. Uses existing inventory/warehouse data. | Medium |
| Wanted Gear wishlist | Save products to your account and add them to the cart later. | Small–medium |
| Gruk's Ledger | Extend the sales report with best-selling gear, category totals, date filters and a simple chart. | Medium |
| Gear recommendations | Show related products by category and budget on product pages using simple SQL rules. | Small–medium |
| Account editing | Edit fictional contact/shipping details while preserving addresses on past orders. | Small–medium |

## What is left

- [ ] **Keenan:** finish auction polish and rehearse on the presentation laptop/classroom network, including audio, controls, a two-customer sale and the local fallback.
- [ ] **Mathijs:** See suggested additions / feature ideas
- [ ] **Together:** prepare the submission documents below.
- [ ] **Together:** review contributions and understand the submitted work, including Keenan's explanation of the auction SQL transactions.
- [ ] **Together:** check the final submitted version locally and on the public site, including the shop and auction.

## Submission checklist

- [ ] Executive summary: up to one page (**2 marks**).
- [ ] Completed official feature checklist with code references (**2 marks**).
- [ ] Screenshot walkthrough: up to 15 pages (**4 marks**).
- [ ] Significant web/AI sources, how they were used and URLs where available (**2 marks**).
- [ ] Final README: setup, sample data, website URL and feature walkthrough, including how to run a sale and use the admin controls without code edits.
- [ ] Both students' identifying details and contributions; include email addresses if seeking the digital badge.
- [ ] Private submission ZIP with code, runtime assets, database setup/sample data, documentation and `login_credentials.md`. Keep credentials out of Git and exclude `.env`, tunnel tokens and database backups; use the existing private Gruk password.
- [ ] Extract the ZIP into a clean location and follow only its README/private credentials with a disposable database. Check shopping, account entry, bidding, settlement, Loot and an owned deed download.

References: [README](../README.md), [hosting and release checks](hosting.md),
[technical auction plan](auction-plan.md), [existing credits](PROVENANCE.md),
[Lab 10 requirements](https://github.com/rlawrenc/cosc_304/blob/main/labs/lab10/README.md)
and [official feature checklist](https://github.com/rlawrenc/cosc_304/blob/main/labs/lab10/develop/developProjectFeatureMarking.docx).
