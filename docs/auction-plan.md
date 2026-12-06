# Auction plan

The approved local room and entrance extend Gruk's Glorious Gear using Flask, SQL
Server and the existing browser stack. Preserve the working shop. The primary
classroom flow uses individual customer accounts for purchases and auction
participation. Shared Grog login is disabled while its historical records remain. Target 50–100
classmates on laptops, with one lot at a time, 20-second initial bidding windows,
five-second human-bid response extensions and a 40-second hard cap.
Each customer's accepted dialogue answer determines their random starting balance:
Dozens gives 40-60 ears, Hundreds 200-400, and Lost count 400-1000, inclusive.
Gruk's administrator account receives 56,723 ears once per event.

**Implemented and deployed:** Gruk conversation, moderated registration/sign-in, SQL account/event
participation, shutter/footstep transition, the approved room, four swinging
lanterns, two brazier flames, the centered bidding-bar waiting state and the stylized audience: seven named NPCs plus the current visitor, with
Gruk behind the desk. Artwork and seats accommodate 100 guests; local capacity results and their limits are recorded below.
Ten SQL-backed collectibles have artwork, effects and Gruk dialogue, with separate
Ronni/Necronomicon speech and administrator previews for the dragon, disappearance
and sheep gags. Thundergrumble is the default first lot and showcase display; live
waiting has an empty table until SQL assigns a lot. SQL mode implements the ten-item auction, NPCs,
patron recovery, durable presentation, saved winnings and host controls. Production
integration includes the scheduler and queued deed renderer, now live at `gruk.bid`.
The normal local Compose setup remains a separate development database.
**Remaining work:** the user's presentation-device/graphics pass and later Lab 10
submission. Local 100-customer capacity and public two-customer functional checks
pass; simulation alone does not establish SQL correctness or public capacity.
See [hosting](hosting.md) for the deployed image and verification scope.

Use [architecture](architecture.md) for code, database and security conventions.
This plan records current and agreed future behavior; previous branch milestones
and test chronology are preserved in Git.

## Completion priorities and course scope

Deliver a reliable account-backed auction alongside the existing shop. The Lab 10
course mapping, conditional marks and submission checklist live in
[Lab 10 TODO](lab10-todo.md); artwork alone does not demonstrate bidding or settlement.
The SQL contracts and implementation conventions are in
[architecture](architecture.md#auction-implementation-and-sql-contracts).
The [preparation and review workflow](#autonomous-preparation-and-manual-review)
defines how to finish local work before requesting manual review.

1. Preserve the verified SQL entry, competing bids, settlement, private Loot/deeds
   and restart behavior while completing classroom acceptance.
2. Validate the implemented ten items, seven item-sensitive NPCs including Karr,
   audited funding, patron recovery and shared presentation with 50-100 customer
   sessions. Seat artwork is not evidence of server capacity.
3. Reuse the approved speech/audio, crowd effects and deed presentation. Gruk bids
   only when the administrator submits a manual offer, using ordinary bid rules.

Use the shared contracts and policy helpers for defaults. SQL is the sole bidding
engine and behavior reference; use the isolated production SQL demo locally.

### Local SQL implementation

The current working tree includes the following implementation. This is a code
status summary, not a claim that migrations have been applied to the working or
hosted database. Verification scope is recorded under [current evidence](#current-verification-evidence).

- Core schema/setup support for room state, presence leases, rounds, bids and
  request receipts, using the existing event/customer participation and balances.
- SQL state reads, assigned customer seats, round/item/settings snapshots, human
  bids with request deduplication and deadline extensions, and transactional
  settlement. Sold results charge the winner; unsold and vanished results do not.
- Saved personal awards and ownership-checked artwork/deeds in Loot, plus basic host
  pause/resume, bidding/timing settings, next-item selection and room reset.
  Selection requires a paused waiting room. Resets queue behind an open lot and
  its result, preserving money, wins and manual pause. Customer restrictions block
  future bids without cancelling a previously accepted leading offer.
- Persisted empty-room grace/sleep deadlines, a shared three-second wake,
  automatic lineup reset after sleep, and retry-safe host reset operations.
- Audited balance grants and original-allowance resets, with host-only recipient
  previews, frozen recipient identities, queued application after settlement,
  whole-batch overflow rejection and transactional rollback/retry.
- Private host gifts with immutable award/deed snapshots, actor-bound retry
  receipts and explicit award URLs independent of lot numbers. Focused SQL
  scenarios cover concurrency, rollback, ownership and restart recovery.
- Seven persistent NPCs, item/crowd policy snapshots, finite balances and optional
  audited top-ups at round creation. Ordinary opportunities and Karr counters use
  saved SQL timing; concurrent ticks and restart recovery cannot replay accepted
  offers or funding. NPC wins debit only that NPC and create no customer Loot.
- Private SQL patron decisions, persistent pity/cooldown history and queued host
  tests. Midpoint credits commit with their balance audit; cancellation, retries
  and scheduler restarts cannot reroll or duplicate a gift.
- Durable shared speech and idle-line rotation, event-stable appearance, saved
  bidder reactions and bounded round-based clutter, and juice after the Orbs sale.
  All ten items retain their full special-effect/closing-voice windows; unsold
  remarks finish before intermission. State polling consumes no presentation state.
- Local SQL routing and a scheduler through `scripts/run-sql-auction.py`, which
  requires the current schema and retains data on shutdown. The disposable
  production stack uses restricted web/scheduler roles and shared health;
  the default application still uses showcase mode.
- Disposable-database scenarios in `tests/test_auction_sql.py`, covering
  competing bids/retries, settlement rollback and saved ownership, validation,
  unsold/vanished results, controls/presence, scheduler recovery and timing,
  roster privacy, event/account notices, response loss after commit, immutable
  catalogue/award snapshots and rollback after failed award creation. The
  process test kills/restarts the actual local HTTP/scheduler server and verifies
  settlement and queued reset recovery. Lifecycle checks cover empty-room draining,
  wake/sleep races, frozen idle settings, restriction, reset rollback and retries.
  Full-stack load acceptance is separate.

The production topology adds queued deed rendering with restricted permissions,
private artifacts and restart recovery. Classroom acceptance and live activation
remain outstanding; production integration is implemented and tested locally.

## Implemented conversation

- Place a compact parchment speech-bubble button labelled **Talk to Gruk** at the far right of the search/category bar.
- Until its first click, pulse the button with a noticeable gold glow and slight scale change. Remember that click in browser local storage. Reduced-motion users see a static highlight. Resetting Gruk through Tools clears the remembered click.
- Opening conversation temporarily replaces the product area, including an empty search result, with a centered list of question buttons, aligned text and muted-gold icons on the left. Keep the welcome title, Gruk, counter and existing speech bubble in place. Ordinary conversation has no modal or separate background box; registration/sign-in is the only popup in this dialogue.
- Gruk answers only through his existing speech bubble, using the existing typewriter effect when motion is allowed. Pause idle quote rotation and product pitches until conversation closes. Reduced-motion mode shows the complete answer immediately.
- Preserve the current products and filter values when returning to browsing. Search/category submission returns to the corresponding catalogue results.
- Support keyboard activation, Escape to close, visible focus and a polite announcement of explicit replies. Focus moves to the next choices when a question opens a branch. Decorative idle quotes remain unannounced.
- Equipment, elves and shop stories offer twelve short preset replies with shallow follow-ups; **Something else...** returns to the main menu. Ordinary conversation stays in browser memory and reuses the current voice. **Show me the good stuff** stays first with stationary text and a gently pulsing unlocked padlock on its right; back-room follow-ups use the same protected entrance. See [shop conversations](shop-content.md#shop-conversations).
- A wooden board with a closed padlock covers **Auction**, replacing the earlier seven-question-mark teaser. Clicking it gives the exact reply **Not sure Gruk trust you yet.** Links from other pages return to the shop with the same message.
- The trust sequence grants access to the atmospheric room locally and on the live site. Shared SQL bidding is deployed; the isolated production SQL demo provides local testing.

| Prompt | Gruk's reply |
| --- | --- |
| Open conversation | What you want to know? |
| Show me the good stuff. | You not an elf, are you? |
| What gear do you recommend? | Axe for problems. Shield for problems with friends. |
| Why do you hate elves? | Elf called Gruk uncultured. Then asked for discount. |
| Tell me about this place. | Good gear in front. Interesting business in back. Mind the shelves. |
| Just browsing / Back to products / close | Browse away. Gruk will be here counting ears. |

## Implemented trust dialogue

All preset choices use the existing conversation area in place of the products. This includes the Yes/No question and the elf-count answers. Gruk continues to speak through his existing bubble. Search/category controls hide during conversation and return with the products. Desktop viewports at most 800 CSS pixels high use a shorter decorative header and shop scene, with tighter dialogue spacing, so the speech and choices fit together at normal browser zoom. Narrow screens retain readable scrolling layouts.

**Only registration/sign-in opens a popup dialog; signed-in customers skip it.** Center it horizontally and as close to the viewport center as possible, keeping Gruk's bubble clear when space permits. The complete form takes priority on short screens; its content can scroll on mobile. The popup contains neutral form labels and validation feedback; all visible Gruk dialogue stays in his original bubble. Focus is contained in the popup, with an invisible live announcement of Gruk's line for screen readers.

| Step | Gruk and the visitor | Result |
| --- | --- | --- |
| Request | Visitor selects **Show me the good stuff.** | Gruk asks **You not an elf, are you?** Show **Yes** and **No** in the product-area dialogue menu. |
| Elf answer | Visitor selects **Yes**. | Gruk shutters the shop until reload. Do not grant entry. |
| Elf answer | Visitor selects **No**. | Gruk asks how many elves the visitor has killed. Replace the choices with several preset count answers. |
| Elf count | Visitor selects **None** or **A few**. | Gruk shutters the shop until reload. **A few** receives **Not worth Gruk time.** |
| Elf count | Visitor selects **Dozens**, **Hundreds** or **Lost count**. | If signed out, Gruk asks for the visitor's name and opens registration/sign-in. Signed-in customers continue immediately using their username. |
| Registration | Server detects prohibited language in a new username. | Reject the name and shutter the shop until reload. Never publish the rejected name. |
| Account accepted | Registration or sign-in succeeds, or the visitor is already signed in. | Save SQL participation and the one-time starting-ear allocation if absent, then deliver the customer or administrator welcome. Remove the navigation lock board and reveal **Auction**. Two seconds after the board falls away, automatically start the shutter and entrance sequence. |

Implemented count choices run from highest to lowest: **Lost count**, **Hundreds**, **Dozens**, **A few**, then **None**. This is fantasy character dialogue, not a real-world profile statistic. The top three choices proceed to account-backed entry:

| Answer | Gruk's reply | Starting ears |
| --- | --- | --- |
| Lost count | Gruk impressed!! What's your name? | 400-1000 |
| Hundreds | Glorious! What's your name? | 200-400 |
| Dozens | Good work! What's your name? | 40-60 |
| A few | Not worth Gruk time. | No entry |

**None** retains its existing rejection and shutter closure.

The server allocates starting funds once per customer per auction event, inside a
SQL transaction. Invalid registration, repeat submissions, refreshes and dialogue
resets cannot replenish them. SQL participation stores the accepted count, starting
allocation, current balance and join time; the signed session identifies the customer.
A unique key and transaction lock serialize duplicate entry requests.

The popup offers Create account and Sign in using the same services as the standalone
pages. Usernames are unique ignoring case and are also the displayed auction names.
Passwords require 4-128 characters and use Argon2id. Signed-in users skip the popup:
Gruk says "Hmm. [Username]. You look a trustable sort. Come around back." The lock
reveals and the existing automatic transition continues. Returning participants can
enter directly after logging in, including on another browser.

Cancelling the popup grants nothing. Invalid fields permit correction; prohibited
registration names shutter the shop. A taken name requires signing in or choosing
another. Login/logout rotate form tokens; the popup receives a fresh entry token
when authentication succeeds. Old browser-only guest cookies confer no access.

## Display name and participant identity

The floating **Tools** button is available to everyone, including guests, on the shop and other store pages; it is omitted from Auction for now. Every visitor can **Reset Gruk dialogue** from the shop; Gruk's administrator menu additionally offers database setup/reset in local development. The menu has no hardcoded shipment shortcuts. Gruk reset is a CSRF-protected POST that clears only this visitor's dialogue state, without deleting SQL participation or funds, then reloads the shop and restores the first-visit pulse. Preserve login, cart and mute. Tools stays accessible over the rejection shutter. Database and shipment routes retain server-side administrator and CSRF checks. Browser database reset is disabled in production.

- Label the field as Username and explain that other bidders will see it.
- Validate and moderate names on the server with a **best-effort** local blocker for slurs and inappropriate language. Normalize Unicode and whitespace; allow 2–24 characters consisting of letters, numbers, spaces, apostrophes or hyphens, with at least one letter. Moderation checks common separators, repeated letters, lookalikes and number substitutions. It is intentionally incomplete.
- Do not claim that the blocker catches every inappropriate name. Planned administration must allow renaming or removing an inappropriate participant.
- The expanded blocker checks explicit common spellings such as `fack`/`fuk`/`phuck`, selected inflections, and recognizable compound insults such as `fackface` and `shithead`. It handles separators, added repeated letters, common lookalikes and numeric handle decorations. Short roots are not blocked indiscriminately inside ordinary names, and no fuzzy or phonetic similarity matching is used. Registration checks new usernames; existing accounts are not retroactively renamed or revoked. Test new-name moderation through registration while signed out. Tools → Reset Gruk dialogue does not rename an account or remove its participation.
- A case-insensitive unique username identifies the public name. SQL relationships use customerId and eventId; the username alone never authenticates a visitor.
- Room requests verify the active signed-in customer and current SQL participation independently of the visual lock. Future bidding must additionally validate SQL funds, timing and eligibility.
- Use the accepted name consistently above the participant's crowd position, beside their bids, and in results. Show their latest accepted bid at their position only after they have placed one. Distinguish that personal latest bid from the current leading bid.
- Preserve participant identity and assigned position on reconnect. Render names as escaped text, never executable markup.

## Locked navigation and shutter behavior

- Cover the **Auction** navigation item with a small wooden board bearing a **closed-padlock icon**. This replaces the question-mark design.
- Clicking the board before acceptance makes Gruk say **Not sure Gruk trust you yet.** Preserve the return-to-shop behavior for links from other pages.
- Only after the server confirms authenticated account/event participation does the board **fall away**, revealing **Auction**. Signed-in users keep their existing username. Use a noticeable short pulse, slight scale/pop and gold glow to draw attention to the revealed link. Reduced-motion mode reveals it directly with a strong static highlight.
- Successful account-backed entry automatically starts the transition two seconds after the 850 ms board reveal (2.85 seconds total). Reduced motion reveals the link immediately and waits two seconds. Clicking **Auction** can start entry sooner; cancel the pending timer to avoid duplicate transitions. Reloading an already-unlocked shop does not automatically enter. Pause dialogue choices during the pending entry; Tools and mute remain available.
- **Rejection shutter:** close the wooden shop shutter and prevent further shop interaction for that visit, including activating controls beneath the shutter. Keep a clear reload instruction. Reload restores the shop and permits a fresh attempt; rejection is not a permanent account ban and never grants auction access.
- **Entry shutter:** after the automatic entry delay or an accepted visitor's **Auction** click, close the shutter, fade the screen to black, play heavy footsteps descending stairs, and load/reveal the auction page.
- The shutter is a rigid sliding timber panel: plain, square-ended iron bands reinforce it, and the top retracts behind the header. Build the bands and bolts in CSS using the same top origin and 64 px pitch as the board seams, with one bolt centered on each board. Use dark metal, subdued highlights and tight contact shadows. The bands extend beneath the thick timber bottom rail; the forged pull handle sits above it. Both pivot hinges and pointed strap artwork are superseded. Visible side guide rails were removed to keep the open storefront clear; the wooden posts frame the opening. The header slot stays fixed while the panel moves.
- Include keyboard-accessible dialogs and controls, a transition skip/reduced-motion path, captions and mute controls. Audio and animation must not decide access or delay committed auction state. Handle navigation/loading failures with a usable retry or return path.

Both shutter paths and the lock-board reveal are implemented. The entrance ends at the atmospheric `/auction` room, with shared navigation back to the shop. The account username appears in the accessible page description and crowd. Footsteps are synthesized with Web Audio, with mute preference saved locally; shop and entrance replies now use the same local Delay Orc Gruk bank as the live SQL auction. Welcome/rejection reading pauses include the planned voice duration before closing the shutter.

Shutter closure uses Keenan's combined Pixabay sound effect, credited separately in [Provenance](PROVENANCE.md). Preload the sound and unlock Web Audio within a user gesture. Use one closure routine for rejection, entry and the Prism aftermath: descend for 1.915 seconds to meet the measured impact onset, then let the recording decay. Preserve the 1.7-second reading pause before a rejection closure. Auction entry holds the closed shutter briefly before fading to black; footsteps start after the shutter recording ends. A persistent sound control is available before closure and during rejection, with the same mute preference as the transition control. Reduced motion closes instantly and plays only the impact and tail. Missing or blocked audio never prevents closure or navigation; skipping stops the remaining sound.

## Loot and account scope

Login links to Register. Registration requires no email or address; checkout asks
for missing fictional shipping details. Loot replaces Orders, with Purchases and
Auction winnings sections. Purchased products have ownership-checked artwork
previews, with local artwork preferred and database-image fallback. Raw item
download controls are retired. SQL winnings include private
deed previews and PNG downloads when the saved item contains deed content.
Historical SQL awards retain their original artwork and do not invent deeds from
today's catalogue. Showcase mode has no active winnings backend.
Multiple accounts can obtain separate allowances; password recovery is administrator
assisted rather than a self-service feature. These are class-demo limitations.

## Planned participants and items

- Use a **rectangular** room with clearly defined attendee positions, a central aisle and Gruk's auction stage. Circular amphitheatre concepts are superseded.
- The room should feel like a large, secret high-fantasy black market. Gruk is the announcer. Attendees are shady cloaked trolls, ogres, orcs, horned tieflings and humanoid dragonborn. The distinctive elf wears a black hood with only a small purple ear tip visible. Match mockup 19's continuous benches, shadowy audience and perspective; keep horns and clothing anatomically consistent.
- Keep an always-present cast of seven NPCs with predetermined names, races, appearances and stable seats. Spread them across both banks, bench widths and the full room depth, including the foreground. SQL bidding uses the shared item-interest caps, difficulty and crowd scaling.
- Every attendee has a stable race, with matching name colour. Use mockup 19's varied crowd: broad ogres, tall trolls, orcs, horned tieflings, dragonborn and occasional hooded elves. Larger characters reserve more bench width; do not enlarge artwork into a neighbour's seat. Race also appears as text in the attendee list.
- In the two rows nearest the stage, reserve the centre-facing seats for small goblins or similarly small creatures so they do not obscure Gruk, the desk or the item. Mix other races, including larger figures, into the outer ends. The prototype protects the central x=620..1080 sightline with separate seating zones. All names, including goblins, appear above heads rather than on bench rails. Morg is a goblin.
- Each joining guest adds an audience character at a stable bench position, with their accepted name above their head. Keep seat assignment and appearance consistent across browsers and reconnects. Plan capacity for 100 guests in addition to the NPCs.
- Reuse guest artwork as attendance grows; each guest still has a distinct identity and position. Scale figures by row depth and layer them behind the appropriate bench foreground. Generate one properly seated character and a bench mask before producing the full cast.
- Keep labels as HTML text, separate from the artwork. Idle names are subdued. On an accepted bid, show the amount beside the bidder's name and make that label more opaque and place it above non-bidding labels. Highlight the leading bidder distinctly; a participant's older bid must not look like the current highest offer.
- Crowded-room labels try nearby horizontal and upward offsets with short pointers. Winner, leader and current visitor retain priority; idle characters directly in front of a large NPC's colliding name are placed last. Remaining names use stable seat order. The Bidders list retains access to actual participants when all labels cannot fit. Host controls offer browser-only audience previews of 25, 50, 75 or 100 total seated characters, including actual attendees and NPCs; Actual or reload clears the preview. These extras never bid or affect SQL, balances, room activity, difficulty or crowd audio.
- Run the ten enabled SQL items in stored order, ending with Astral Prism and returning everyone to the shuttered shop. Refreshing the shop and deliberately re-entering starts a new run without resetting balances or Loot. Keep this catalogue distinct from ordinary shop products. Show only the current item name, without a lot number or cycle counter. Use the [approved order](#approved-rotation-and-administrator-preview-order); do not randomize it independently in browsers.
- Each appearance is a new lot with its own round ID, bids and result. A normal sold round represents one awarded collectible copy; repeated appearances can produce separate wins of the same catalogue item. Keep those wins independently addressable in Loot, without deducting ordinary shop inventory or maintaining a second authoritative winnings copy.
- Target laptops. A mobile layout is outside the agreed scope.

## Audience presentation

The default showcase room shows seven NPCs and the accepted customer, without a
preview panel or fabricated classmates. This is presentation only: other browsers
are not yet visible, and no automatic bids or participant database writes occur.
The administrator appears as Gruk at the podium with a **Gruk** name label and
does not occupy an audience seat. SQL account role selects this presentation;
participation, unlock state and balance remain unchanged. Gruk's administrator
welcome is **Gruk knows Gruk. No questions. Come around back.** on acceptance and
return visits through the dialogue. His returning welcome automatically starts
the shutter after two seconds; a first unlock also allows the board-fall animation.
Customers retain the personal welcome.

The participant's stable event/customer ID selects from the distinct guest designs,
with a modest 1.4 weight for unique armor. Each design uses its best-spaced reserved
seat. Reloads, resizing and later logins to the same account/event preserve the
selection; a different account/event can receive a different design. This local
selection is separate from the shared seat assignment in SQL
mode. The seven showcase NPCs remain fixed.

- Eight measured rows reserve 118 places across both banks, enough for 100 guests
  and the seven NPCs. Seats retain their race footprint when empty. Arrivals favour
  the largest gaps, with a modest 1.4 score multiplier for six unique armored
  designs. Existing attendees never move when attendance changes.
- Vesh is an elf, Durn a troll, Zug an orc, Morg a goblin, Thrak an ogre, Karr a red
  dragonborn and Nix a tiefling. Their approved seat assignments stay fixed.
  Small creatures occupy the inner half of the two stage-side rows.
- Only the 30 approved stylized sprites are served: seven NPCs and 23 reusable
  guest designs. Hooded elves conceal their purple features; trolls have tusks.
  Unique armor designs are distributed across both banks and several depths.
- Fixed allocation heights run from 46 source pixels near the stage to 212
  nearest the camera; these reserve seats, not the final displayed stature.
  Race proportions remain independent: goblins use 70% of adult height,
  trolls are taller and ogres broader. Morg's approved displayed size (about
  53 source pixels including his cowl) anchors the first row's goblin scale.
- Fixed footprint measurements preserve the approved allocation while the live
  sprite anchors register heads and hips. Scale uniformly, clip lower fabric
  behind stationary bench rails and constrain silhouettes to their own bank.
  Right-bank guest sprites mirror inward around the opaque silhouette.
  Display clipping follows the current background's measured rail edges separately
  from allocation coordinates, so alignment edits do not change assigned seats.
  Hips overlap the hidden side of the rail by one source pixel. Sprite-specific
  `seatedScale` adjusts size around that anchor and moves the name with the head;
  the bronze-lamellar orc uses 1.15. Rows 1–6 use crown-to-hip adult heights of
  72.2, 80, 90, 102, 118 and 137 source pixels before race and individual
  adjustments. Named NPC crown anchors exclude hair/horns; guest sprites use
  their upper silhouette bounds. Morg retains his size while ordinary goblins
  and larger races follow the same depth progression. Rows 7–8 retain their
  existing displayed sizes, including Vesh. Allocation footprints stay fixed.
  Row clips allow room for the adjusted height; race proportions stay intact.
- Names sit over heads and use race colours. A bounded search tries nearby
  offsets before hiding colliding idle labels; displaced names use short pointers.
  An active bidder takes priority. A screen-reader roster includes every
  displayed name and race. The current visitor's name comes from their authenticated
  SQL account and is inserted as text, never HTML.
- Exposure follows the four lantern pools, two braziers and row depth. Rear seats
  stay dimmer, with brighter painted highlights beneath lamps. Lighting is static;
  there is no per-frame filter calculation or crowd timer.
- Character and name bounce together for 650ms when the presentation hook is
  called. Hidden tabs pause paired motion; reduced motion retains a static
  highlight. Resize cancels motion before rebuilding labels. Missing artwork
  retains a seated silhouette.
- Seated customers and NPCs make an occasional subtle 1.1-second wiggle, with
  independently staggered 4-8-second cycles. The body rises 1-3 source pixels
  and rocks less than one degree; names follow vertically and stay level.
  Idle timelines survive polling and label rebuilds. Bid reactions take priority,
  sold-result sequences and result fades suppress idle movement, and hidden tabs
  or reduced motion cancel it. These are decorative browser animations, with no
  bidding events, speech or server timers.
- Short laptop windows still crop foreground rows because the scene fills its
  frame. Do not squeeze or reassign seats on resize. Resolve this before final
  multiplayer interaction and its bidder list.

Losing bidders can throw cosmetic boots, tomatoes, cabbages, crumpled parchment
or wooden mugs during Gruk's sale duck. The server rolls once per qualifying sale:
45% chance, then a weighted volley capped by the available losers. One to seven
eligible losers permits up to seven throwers; eight to fourteen permits up to ten;
fifteen or more permits up to fourteen. Counts 1-14 have relative weights
30/24/18/12/8/5/3/3/2/2/2/1/1/1, truncated at the applicable cap, keeping small
reactions common. Only present,
eligible, seated actual bidders qualify; exclude Gruk and the winner. Save the
chosen throwers, props and trajectories in the result so viewers share the plan.
Select distinct throwers with relative weights 1/1/4/7 for sad/teary/angry/furious,
using the same cue-and-participant hash as the visible reaction icons. The annoyed
wish-orb winner remains excluded. Targets use clear stage patches and the central
aisle near Gruk, avoiding the stage-side benches, with 35% of floor targets in
the aisle. Tomatoes hit clear wall/curtain panels 65% of the time; rotate among
four panels before repeating a panel in the same volley.
Unobtainium's apparent sale qualifies; unsold rounds and free host gifts do not.
No inventory, balance, charge or round deadline changes.

Windups start at Gruk's desk impact (550ms into the sale), followed by launches
200-350ms later and 700ms flights toward the stage. Volleys above seven launch
in pairs 25ms apart, fitting the same duck interval. Props reach the stage
while Gruk is ducked, then become static floor litter or tomato stains before
his return and the item gag. Tomatoes occasionally hit designated curtain/wall
patches; other objects land on the floor. All floor debris and wall stains survive
the next two rounds. Retire expired clutter when a new
round starts under the existing transition. Room reset clears all ages. The
snapshot and renderer retain at most 42 remnants (three fourteen-prop volleys),
including pending landings, without evicting debris early.
Shared residue IDs,
surface, coordinates, rotation, flip, size and visibility timestamps restore the
same clutter on refresh, including reduced-motion views, without replaying throws.
Small 192px WebPs reuse decoded images; settled nodes have no animations and are
not recreated on unchanged polls. The original background remains untouched.
Quiet synthesized whooshes, soft thuds and splats overlap crowd audio. Throwers
briefly replace their cheer motion with a backward/forward tilt. Missing art,
late delivery, hidden tabs and reduced motion skip the effect; reconnect never
replays old throws. Admin **Bidding & timing > Losing bidders throw props** applies
next round. **Participants & diagnostics > Preview crowd throws** auditions up to fourteen
props locally while the room is paused, without settlement or an award.

Edit `static/js/auction-character-art.js` for sprite files and measured anchors.
`auction-audience.js` contains fixed seats, race proportions, lighting and name
placement; its matching CSS handles row clipping and fallback silhouettes.
Live customer arrival order is shuffled within the stage-side, middle and rear
depth groups using one server-owned appearance seed. A fresh SQL event gets a new
seed; refresh, reconnect and room reset preserve assignments. Fixed NPC identities
and protected seat silhouettes remain unchanged. SQL retains the seed with the
event's saved presentation state.
`window.auctionAudience.bounce(id)` and `members()` are presentation hooks.
The former also cues Gruk toward the bidder's bank; neither submits a bid.
A future server participant list must replace the single local visitor before
claiming multiplayer support. Old seating/style query parameters have no effect.

### Gruk presentation

Registered poses in `static/images/auction/gruk/` share the shop's identity
and stage lighting. `auction-gruk.js` registers each torso and hand contact with
uniform scale; its CSS clips him behind the taller desk and both ledger pages.
The shared figure scale is .5412 and desk-contact anchor is source pixel (783, 300).
The book mask follows source y=286..304, keeping pages in front of his hands.

Waiting, broad presenting A and broad pointing sprites use their matched source
lighting without filters. The other poses retain small fixed brightness/contrast
corrections. Arm extension does not determine body size; each pose has its own
torso/hand anchors and uniform scale.

The ordinary room uses subtle idle breathing and alternates waiting A/B every five
seconds. Reactions cancel the idle timer; returning to waiting starts a fresh interval.
Hidden tabs and reduced motion stop automatic pose changes.
`window.auctionGruk.play(action, side)`
retains waiting, presenting, shocked, final-call, bid and sold reactions for future accepted
auction events. Paired variants alternate after a random initial choice.
Sold sequences run through fist, desk thump, duck, peek and return in about three
seconds. Confirmed SQL sales give the winner a gold glow until the next
round and make the seated crowd jump vigorously with alternating rocking tilts.
Names follow each jump but stay level. Seat-based offsets stagger the motion;
the hops run at a constant cadence from Gruk's hand impact until the server's
`post_sale_at` cutoff. His hand reaches the desk about 550ms into the three-second
sale, so the outburst lasts at most about 2.45 seconds (less with polling delay).
It never extends into the dragon, staff transformation or closing dialogue.
The winner glow remains until the next round. Reduced motion keeps
the winner highlight without the jumping. The same impact cue swings the four
lanterns sharply with decreasing amplitude and erupts both braziers upward with
a bright flame layer and a short warm glow. The effect ends within the existing
outburst cutoff. It reuses the cached flame atlases; the extra layers pause when
idle, and reconnects do not replay the effect.
New actions cancel old timers. Hidden tabs cancel sequences; reduced motion uses
static poses. Missing poses fall back to a decoded image. No controls, bids,
settlement or balance mutations are introduced by this presentation layer.

## Bottom bar and between-round results

- The selected centered-bid timber bar has a full rusty iron border with copper rivets and reserves space below the room: item and highest offer on the left; timer, prominent Bid button and balance centered; Winnings and Bidders on the right. No motion button or Tools menu appears on Auction. The implemented showcase shows the SQL item name and customer balance, no active lot/countdown and disabled buttons. An empty lineup shows the waiting state. Connect those controls to server state as bidding, winnings and participants are implemented; do not show sample bids as live data.
- Keep recent bids, participants and the visitor's winnings in compact expandable views rather than covering the room with permanent panels. Show pending, accepted, outbid, insufficient-funds and connection feedback beside the bidding controls.
- Fill the room frame proportionally above the bar, without vertical stretching or empty margins. Anchor the scene at the top and center it horizontally, cropping excess foreground on shorter windows. Background, characters and effects share the same coordinates. When designing seats, account for foreground positions being outside the visible area on shorter laptop windows.
- After server-confirmed settlement and the bounded celebration/item gag, fade the auction room to black and show a centered result popup over it. Keep the popup outside the fading scene so its artwork, text and controls remain readable. All visitors see the result: **[Username] won [item]** with artwork and **Sold for:** before the price; the winning customer sees **You won [item]!** and the amount paid instead.
- For every winning item, finish Gruk's full three-second sale/duck/peek/return animation before starting any item-specific post-sale reaction, dialogue, or sound. This includes Unobtainium's disappearance/shock, the staff transformation, and the dragon wish. Reserve that sale interval in addition to the item-effect window on the shared server schedule; a browser's animation completion never delays settlement or advances the room. Hidden, disconnected, and reduced-motion views restore the current outcome without replaying the sequence.
- The winner sees **Download PNG deed** when the awarded item has a deed. Other items keep a small image preview without a raw-image download control. Reuse ownership-checked award routes; do not automatically download anything. Other visitors get no ownership-protected download control. Downloading a deed or closing the popup must never charge again or change settlement.
- Use this blackout to replace the item, reset its effects and update desk props before fading the next round in. The default shared result interval is six seconds; the server owns the next round's start time. Observer popups show **Next item in…** and close when the next round begins. An owned-deed popup stays open until its recipient closes it, without a countdown. Downloads and open popups never stall the room; saved awards remain available in Loot.
- Keep the dialog keyboard accessible, labeled and dismissible, with focus moved into it and restored to a sensible control when it closes. Dismissing it does not advance the shared round. Reduced motion uses a brief fade or immediate change; captions and results do not rely on animation or audio. Reconnect renders the current server phase/result without replaying old celebrations, charges or downloads.
- No bids means **No bids - item unsold**, with no winner/download. Unobtainium uses its saved vanished outcome, explains that no ears were taken and provides no deed. A settlement failure shows no success popup; retain a recoverable waiting/error state until the server confirms an outcome.

### Agreed bidding feedback

For an unsold item, finish the unclaimed sound, then let Gruk deliver the catalogue's
item-specific `unsold_comment` before the normal result popup. The shared server
schedule reserves the recorded voice duration and reading time (currently about
six seconds including the sound and polling slack). No sale pose, winner glow or
item-specific winning effect plays. Captions remain when muted or using reduced
motion; reconnect skips old remarks. The existing result/stranger interval follows
unchanged. At winning post-sale handoffs, stop scheduling cheers but let active
short crowd calls finish while the cheering background fades.

Connected in the SQL auction. Richer dialogue,
crowd effects and production acceptance remain separate completion work.
Use the existing Bid button and its adjacent hint as one stable feedback area;
reserve enough height for two short lines without shifting the bar. Keep the
desktop Bid button at 58px and center the button/hint group vertically, retaining
the compact timber bar. Reserve two title lines on wide screens and three at
narrower desktop widths; mobile controls stack without clipping messages. Keep the item,
leader/price, round timer, and balance in their existing positions. Explain a disabled
action in visible text, not only through colour, hover, or Gruk's dialogue.
The adjacent +/- controls change the prepared offer by five ears. Holding changes
it once immediately, then repeats every 100ms after a 400ms delay. Release, drag
away, lost focus, hidden page, round change or disabled bidding stops repetition.
Minimum-offer and balance limits still apply; holding never submits a bid.

| State | Button | Hint example |
| --- | --- | --- |
| Ready | Bid 15 ears | Minimum raise: 5 ears |
| Request pending | Sending... | Checking your 15-ear bid |
| Accepted and leading | You're leading | Your bid: 15 ears. No need to bid again. |
| Outbid | Bid 20 ears | Outbid by Morg at 15 ears |
| Insufficient funds | Not enough ears | Next bid: 25. Your balance: 20. |
| Server request limit | Wait 3s | Please wait before bidding again. |
| Uncertain request outcome | Checking bid... | Connection interrupted. Confirming your last bid. |
| Stale connection, no pending bid | Reconnecting... | Bidding resumes when we're connected. |
| Round closed | Bidding closed | Confirming the result... |
| Host pause | Auction paused | Waiting for the host |
| Participation restricted | Bidding unavailable | The host has disabled bidding for your account. |

These are examples, not simultaneous messages. Derive one coherent state from the
server response; connection uncertainty and restrictions must not be overwritten
by a cosmetic outbid message. Keep the actual round timer separate from any retry
countdown. A server retry deadline only clears that restriction: recheck round,
funds, leadership, and connection before enabling Bid. Never auto-submit when a
countdown ends. A lost response stays unresolved until the original request ID is
reconciled, rather than displaying a false rejection or sending a fresh bid.

Do not introduce a routine multi-second cooldown after every accepted bid. Disable
repeat submission while pending and self-bidding while leading; enforce genuine
request limits on the server and explain their bounded wait using `Retry-After`.
Submit the amount the visitor actually chose; a price change requires another
deliberate action, never a silent higher offer. Keep routine feedback inline without
popups, stacked notifications, or repeated sounds. Minus and plus beside Bid adjust
the displayed offer in five-ear steps, bounded by the minimum and available balance.
A manually chosen offer stays fixed when other bids arrive; prompt the visitor to
raise it if it falls below the new minimum. Reset the choice after an accepted bid
or when the round changes. Auction controls is admin-only and holds room management,
gifts, timing, balances and diagnostics. The bottom bar contains Winnings, Bidders
and Mute sound / Enable sound. Remove the higher-offer field and rules/recent-offers
disclosure. Identify NPCs
in Bidders; detailed difficulty and crowd scaling stay in admin controls.

Use restrained visual emphasis: leading is positive, temporary waits are neutral,
and actionable failures get a warning. Announce meaningful status transitions to
screen readers without moving focus or announcing every countdown tick/poll; follow
[W3C status-message guidance](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html).
Keep critical text literal and readable; Gruk's jokes and later speech supplement it.

## Item presentation and catalogue

**Final item:** Astral Prism ends the ten-item run. Big Friendly Greeting Device is
temporarily disabled, with its artwork and saved deeds retained. Gruk's queue
control brings the finale forward to the next lot; cancellation removes only that
early queue. NPC interest is High, one tier below the Grail. Only a sale
starts the 15-second transformation: glowing cracks, expanding plates, a growing
blue-black vortex and plates sucked inward. The displayed name becomes **Sphere
of Annihilation**; the winner's deed remains **Astral Prism**. Gruk reacts, hides,
the room and lanterns go dark, and the audience files out. Red electricity overlays
the hovering Prism at 85% opacity. During bidding it drifts slightly toward the
latest accepted bidder's side, staying above its own table; its hover continues
without restarting. Settlement recentres it before the collapse flash masks lights-out.
The Annihilation Storm audio continues through Gruk's speech without ducking,
then fades during blackout. The irregular dark vortex pulls lanterns, bent flames,
generated tapered dust ribbons, textured scraps and a few existing loose props inward.
An animated sprite sheet makes the black silhouette undulate and tear inward,
with intermittent blue edge turbulence instead of a rigid circular portal.
Eight metal plates open to staggered table-local positions, clear of Gruk and the
braziers. Blue sprite-sheet lightning links them to the sphere while they tremble,
then collapse rapidly around the impact. The empty room ends with accelerating sphere
growth. Audience members recoil and bob toward the aisle, then accelerate out in
staggered groups; each takes roughly 3.2–3.6 seconds. Gruk says **“Oh, that bad.
EVERY ORC FOR HIMSELF! Gruk outta here!”** in one performance with two pauses,
then ducks at 9.2 seconds. A full-screen blackout carries
viewers into the damaged, unlit shop with Gruk absent. Its shutter starts open
briefly, then uses the normal shutter descent, impact shake and sound before
displaying the renovation note.
The shutter note says **Shopping is temporarily suspended following the event.**
The parchment keeps **Your ears and Loot are safe.** and **View your Loot** above
the usual five-column stock grid. All 15 items have damaged artwork, their original
names, a short damage caption and **Not for sale**, with no prices or purchase links.
Filters and dialogue stay hidden. Damaged WebPs load only during aftermath visits,
with later rows loaded lazily; normal inventory and orders remain unchanged.
The auction entrance stays locked; refresh restores normal presentation.
The queue, sale and deadline are saved in SQL, but the closure is browser-only and
does not reset accounts, balances or Loot. An unsold prism has no catastrophe.
Either outcome ends the visit and clears all presence. A saved completion marker
sends disconnected/background tabs to the shuttered shop when they return, even
after another run has begun. Refreshing that shop and deliberately re-entering
starts at Thundergrumble. An explicit host pause still requires Resume.

### Ownership deeds

All ten collectible items, including Astral Prism, have saved ownership deeds. The winner sees
the lightweight WebP deed preview and **Download PNG deed** in the shared between-round result interval,
after Gruk's sale animation and item effects finish. The winner's popup stays open
until they close it, while the shared auction continues. Keep the saved deed and
download intact across rounds, without a background-continuation message.
Other viewers' result popups still close with the intermission. Unsold, vanished
and another bidder's win have no return button; Escape remains available for
keyboard dismissal. Result and host-gift popups initially focus their heading
without a selection outline; Tab still highlights actionable controls. Timed results
close at the known deadline even if polling stalls, and a scheduled stranger still
replaces them at the midpoint without cutting off the result sound. Owned deed popups
retain their return button and remain open until dismissed.
Popup prices pair the numeric amount with the existing elf-ear icon and its
accessible unit label, matching the balance display.
The winning browser starts loading its small WebP one second before the results
deadline and reuses the decoded image at opening. Popup timing is unchanged;
late/failed images retain the normal loading message and deed links.
Loot puts auction winnings above purchases as linked WebP deeds, without captions,
in rows of up to four. Awards without deeds remain readable below the gallery.
The Winnings popup retains **View deed**. The full deed page has a Loot back arrow
and centered Download PNG action on one row, with screen-reader text and no extra
visible heading or text disclosure. The full view opens in a
new tab from the popup without navigating away in the auction tab. Loot's attention
pulse waits until the winner closes the won-deed popup. A host-only sample preview
creates no sale. Remaining items retain small image previews with no raw-image
download controls. The reusable royal parchment has the crossed-axes wax
seal from Gruk's banner, "Gruk did fancy bits." in the margin, and the NO REFUNDS
stamp. Use Keenan's supplied `royal-parchment-v1.png` unchanged, including its
"Gruk Bargaintusk" signature and absence of a proprietor tagline.
Compact collectibles use the separate `royal-parchment-compact-v1.png` variant:
title, subtitle and ownership frame centred across the page, without the margin
note; artwork centred in the lower left column beside WHAT YOU GET. This applies
to the cube, Grail, Ronni, Demon Fruit, Necronomicon and greeting device.
Thundergrumble, Wabbajack and the wishing orbs keep the original template/layout.
Select templates explicitly in catalogue deed content and save that choice with
each award; previously saved original-template deeds retain their old layout.
Use readable dynamic type for ownership facts, not generated handwriting.

Every award displays the saved winner, item title/subtitle and art, unique deed
number in the small footer, round/lot, actual charge, and settlement date formatted
like "December 3, 2026" (UTC). Repeated wins get separate
deeds. Later name/content edits or room resets must not rewrite earlier awards.
Only host sample exports are marked SAMPLE - NOT AN AWARD. Popups use 512 x 768 WebP
previews; the deed and sample pages use full 2048 x 3072 quality-96 WebP images.
Downloads retain the full lossless PNG. An optional
matching PDF can follow. Keep rendering separate from settlement and preserve
authorization on previews and downloads. The technical/SQL boundary is described
in [architecture](architecture.md#dynamic-ownership-deeds).

**Gallery loading is implemented:** at most two visible/nearby previews load per
browser, with bounded Retry-After handling for temporary busy/rate-limit responses,
manual retry, and usable deed links on failure. Four real cold renders now load
successfully without exceeding two concurrent requests. Server protection remains
unchanged; this browser queue does not coordinate the whole classroom.

The SQL-backed class demo commits the award and a small preview-job record
together, then renders outside settlement. One supervised renderer runs three
bounded children, with a private cache shared by the web workers. Generate each
winner's small WebP once and reuse it in the popup/gallery. Generate and cache the
full WebP when the deed page opens, and the PNG when downloaded.
Rendering must not occupy all bid-serving threads, delay the room,
or depend on the winner keeping a tab open. Ownership checks apply to cache hits.
SQL auctions and queued rendering are deployed and checked in disposable
production-mode stacks and through the public customer flow.
The [production queue/cache handoff](architecture.md#production-deed-queue-and-cache)
assigns SQL and application responsibilities, restart recovery, and bounded work.
Keep the private cache quota, queue cap and request budgets bounded, and verify
them against classroom measurements before deployment.

**Immediate host test:** Auction controls can grant a selected collectible to the
authenticated administrator, defaulting to Thundergrumble. The free gift
is saved in Winnings and opens the same deed presentation in a separate popup.
It does not settle, pause, or replace the active lot or run its stage effects.
Retries of the same request produce one gift; another deliberate click creates
another. Gift deeds say "Host gift | No ears charged". Unobtainium cannot be granted.
This works in the SQL auction. SQL stores a separate award with no
round, a saved owner and an atomic request receipt; it requires existing event
participation and never enrolls or funds the administrator implicitly.

Implemented item-specific deed copy:

| Item | Where Gruk got it | What you get | Care instructions |
| --- | --- | --- | --- |
| Thundergrumble | Bought from a knight who needed both hands to catch his breath. Thunder came free. | Two blades. One storm. Several honest dents. | Do not wave indoors. Gruk learned this. |
| Affectionate Cube | Previous owner said never abandon it. Then sold it to Gruk. Gruk has questions. | One sturdy cube. Glowing hearts. Friendship with excellent load-bearing capacity. | Keep company. Do not put in furnace. This apparently important. |
| Holy Grail | Bought from a very old knight. Said cup grants eternal life. Would not explain missing handle. | One golden cup. Holy glow. No saucer. | Hand wash. Do not test eternal life by doing something stupid. |
| Ronni | Found sitting on a moonlit ruin. Said she awaiting a consort. Gruk heard consignment. | One doll. Four hands. Enormous hat. Cooperation not included. | Do not touch hat. This deed covers doll, not witch's obedience. |
| Demon Fruit | Bought from a pirate before his final swimming lesson. Gruk recommends different instructor. | One mysterious fruit. Powers unspecified. Terrible taste included. | One bite. Stay out of fountain. Gruk means all fountains. |
| Necronomicon | Collected from a wizard's estate. Wizard still somewhere in book. Estate easier to negotiate with. | One extensively cursed book. Forbidden knowledge. Unsolicited criticism. | Do not fold corners. Do not read aloud. Especially names. |
| Big Friendly Greeting Device | Bought from a diplomat who said it clears rooms. Gruk thought he meant cleaning. | One green-powered greeting device. Enough hello for everyone. | Point away from shop. Start negotiations with waving. |
| Wabbajack | Won from a magician who became a chicken before explaining rules. Gruk counted that as concession. | One staff. Three faces. Results may include livestock. | Point strange end away from self. If sheep, wait before complaining. |

**Wish orbs: ownership remains valid; retrieval is pending.** Keep DEED OF
OWNERSHIP and the actual paid amount. Circle "PROPERTY SECURED. LOCATION LESS SO."
with a thick, uneven dark ink loop beneath the orbs. Omit the former "Retrieval
pending" label. Implemented copy:

- Where Gruk got it: "Bought from a man who wished for unlimited wealth. Now works in accounting."
- What you own: "Seven wish orbs, complete set. All seven yours. Currently in seven other places."
- Care instructions: "Keep this deed safe until orbs recovered. Then count seven. Gruk insists on counting."
- Delivery arrangement: "Orbs departed shortly after sale. Gruk will find them and arrange delivery. Ownership remains yours. Delivery date remains a mystery."
- Handwritten note: "Gruk already looking. Very big sky. You first on list." The existing parchment signature and seal remain below the note.

This is saved souvenir text, not a shipping/tracking subsystem. **Unobtainium
remains a vanished, uncharged receipt with no ownership deed.** A future optional
"Certificate of Almost Ownership" would be explicitly void, say "GOT AWAY",
and show zero paid; it is not part of the first implementation.

### Approved rotation and administrator preview order

The current ten-item rotation spaces the major sale surprises at positions 3,
6 and 10. The administrator preview uses this same SQL lineup order:

| Position | Item | Pacing / desk prop |
| --- | --- | --- |
| 1 | Thundergrumble, Blessed Blade of the Winded | Lightning and a strong opening announcement |
| 2 | Suspiciously Affectionate Cube | Quieter hopping-cube comedy |
| 3 | Seven Orbs of Questionable Wishes | First major spectacle; starts the orange-juice gag |
| 4 | The Holy Grail | Calm golden glow; juice 75% full |
| 5 | Ronni, Talking Doll | Character banter; juice 50% full |
| 6 | Unobtainium - Allegedly | Surprise disappearance; juice 25% full |
| 7 | Demon Fruit - Forbidden Lunch | Colourful breather; juice removed |
| 8 | Necronomicon - Slightly Used | Talking-book humour and dark smoke |
| 9 | Wabbajack - Results May Vary | Sheep transformation before the final lot |
| 10 | Astral Prism | Sphere of Annihilation finale; ends the run |

Big Friendly Greeting Device is temporarily disabled. These are active lot numbers;
disabled catalogue entries keep their SQL identities and saved ownership records.

The optional **Class demo mode** starts with Ronni, Seven Wish Orbs, Wabbajack
and Holy Grail, followed by Cube, Unobtainium, Demon Fruit, Necronomicon and
Astral Prism. Thundergrumble is excluded. Enable the toggle during any item;
the current round completes unchanged before this lineup starts. Demo rounds
use 15-second bidding, five-second late-bid replies and a 30-second hard maximum.
Queue Prism during Wabbajack or Grail to fit the presentation time. Prism ending,
sold or unsold, switches demo mode off and restores saved normal timing/order,
preserving accounts, balances and Loot. No catalogue positions are rewritten.

Juice levels above apply after a successful wish; an unsold set
creates no drink. Keep Ronni and Necronomicon apart. As the remaining ten items
are approved, revise this sequence to preserve the spacing of large effects.
The preview dropdown reads `auction_event_item.position`, the same order planned
for live rounds. Fresh setup follows the catalogue file order. Existing stores
adopt it with the [explicit reorder-only command](architecture.md#auction-item-catalogue);
ordinary catalogue imports and application restarts preserve their SQL order.
Live cycling and round-dependent juice state are persisted in SQL.

Thundergrumble, Blessed Blade of the Winded, floats blade-up above the purple
cloth-covered table. Its canvas bottom anchor is source-room x=943, y=316; the
artwork's transparent bottom margin leaves its pommel just above the tabletop.
SQL display height controls size without stretching the artwork.
Thundergrumble uses 155 source-room pixels so even its highest floating position
clears the lower wooden beam.
Keenan's manually adjusted sword is the shape reference. Soft painted reflections
account for both braziers, stronger from the nearby right flame; the orb retains
its cool blue light. Electricity uses a separate transparent 4-by-4 sprite atlas:
sixteen equal square frames in a 1254-by-1254 sheet at 10 fps, using the same
discrete CSS frame playback as the brazier fire. Thick blue-white branches loop
around the orb, leaving the blade tips visible. The effect is not part of the
sword artwork. Hidden
tabs pause motion and reduced motion uses a stationary sword and faint first frame.

Gruk introduces it through an HTML speech bubble beside his head, clear of the
blade: **DID SOMEONE SAY THUNDERGRUMBLE, BLESSED BLADE OF THE WINDED?** After 8.5
seconds the bubble changes to **Gruk did. Very loud. Sword comes with thunder.
Indoor use costs extra.** Both lines come from SQL. This is text, not a recorded
voice line. A ResizeObserver positions the bubble relative to Gruk's head in
scene coordinates, including when narrow windows crop the room. Its short side
pointer matches the storefront and stops with a clear gap before his face.
It does not create bids, winnings or charges.

Gruk's and the item's dialogue bubbles stay hidden throughout loading and the
result blackout. They appear only after the room's 2.2-second fade from black
finishes; reduced motion shows them immediately once the room is ready. Explicit
blackout visibility rules override animation fill and item-effect inline styles.
In the live room, bubble visibility follows the scene fade; changing a line does
not start another fade. The ten-second gathering countdown displays the upcoming
SQL item (Thundergrumble by default). Queuing Prism or selecting another item
during gathering updates everyone's table preview without restarting the timer;
the latest explicit item selection replaces a queued early finale. The five-second
lot introduction locks the current item and begins its dialogue as usual.
The introduction gets 4-6 visible seconds according to
length, then the pitch follows during bidding. The five-second introduction and
shared bid deadline stay independent of local reading time. Optional chatter
waits for both. The server gives the opening reply its fixed place, then an idle
line, then an eligible bid reaction before further idle lines. Speaking turns are
at least five seconds apart, fit their reading budget plus a polling second, and
cannot start in the final five seconds. Idle lines come from a shared shuffled
pool per item: use every line before refilling, avoid an immediate boundary repeat,
and carry unused lines across appearances and room resets. Never repeat an idle
line within the same round. Consume only when the
server publishes an actual turn with humans present; a hidden browser may miss it.
All viewers receive the same cue; reconnects skip already-active or expired cues.
Item order, opening replies, sold lines and authored gag sequences stay unchanged.
Sale lines replace old chatter only after Gruk's complete sale animation; gag
cleanup hides the bubble instead of restoring the introduction.

Ronni, Talking Doll sits on the front edge of the purple table, with her legs
hanging down, one face, four hands, braided hair and a wide hat. Her hips anchor
at source y=315, 60% down a 150-pixel-tall sprite; the draped skirt leaves purple
tablecloth visible at either side. Her seated presentation has no levitation.
Two head poses share the same lower-body artwork. Her blue parchment bubble
grows upward from a fixed pointer beside her mouth, as does the Necronomicon's
bubble. Gruk's bubble positioning is separate. Gruk says
**Says she brings age of stars. Gruk would settle for age of paying customers.**
Her own blue bubble with navy lettering replies **Thou hast mistaken my presence for consent to
this auction.** It then cycles the approved idle lines. Her bid/sold lines remain
stored for future server-confirmed events; previews never pretend a sale occurred.

Seven Orbs of Questionable Wishes floats as a single set above the purple table.
The four-star orb stays in the centre while the other six orbit slowly, with
upright red stars, a soft golden glow and occasional sparkles. The arrangement is
scaled to 70% around its existing centre within the 150-pixel presentation anchor,
clearing the overhead beam. Reduced motion displays a stationary set.
Gruk introduces it with **Seven balls. One wish. Gruk already checked - cannot
wish for refund.** His pitch is **Last owner wished for unlimited wealth. Got
job in accounting.** Both lines come from SQL. The set is one catalogue item and
one future auction award, not seven separately owned items. Administrators can
select the orbs and use **Preview dragon summon** to rehearse a roughly twelve-second
sequence: the orbs stop and brighten, a golden pulse spreads at one second,
and a huge horned dragon shadow with large red eyes rises across the rear stage
at two seconds. Gruk looks shocked, then returns to waiting at four seconds:
**Gruk wishes for orange juice.** At six seconds a glass of orange juice with a
tiny paper umbrella appears on the left side of his desk in a golden puff with
the isolated juice-puff sound. The dragon dissipates into drifting smoke; the balls flare gold, then scatter in seven
fast bouncing paths from 6.5 seconds, trailing gold and sparking at the room
edges for about two and three-quarter seconds. Seated customers and NPCs duck
behind the benches while their nameplates fade, then rise over 300ms once the
orbs have passed. This temporarily overrides the winner's annoyed wiggle, which
resumes afterward; reduced motion skips ducking. Meanwhile Gruk reaches left, takes a
calm sip, and returns the glass three-quarters full. At 9.25 seconds the
balls have disappeared, normal lighting returns, and Gruk says **Mmmm, tasty.
Gruk get those to you. Eventually. Congratulations.** At 12.25 seconds the
preview is complete. The partly filled glass and final line stay, with the orbs
gone, until **Reset preview** restores the display.
Charging, non-vocal arrival rumble, juice puff and Solar torrent with crashes
come from delay-orc. Effects follow the saved mute preference and stop before
the closing line. Live SQL auction now adds Gruk and the approved Elder dragon arrival voice; the ordinary showcase retains its earlier effects.
Reset, leaving the page, hiding the tab or changing motion preferences cancels
the sequence and removes the drink and scattered copies. Reduced motion uses
stationary fades without the pulse, rise, puff particles or scattering.
This preview creates no sale, charge or winnings. Future server-confirmed sales
should trigger the same sequence once per sale ID, without replay on refresh;
normal transactional payment and ownership still apply to the complete set.
For live auctions, use the round-based drink progression below. The current
preview has page-local state and uses the same 75% returned-glass sprite.
The 50% and 25% sprites are prepared for round integration.

### Orange juice across rounds — approved plan

Run the enabled SQL event lineup in stored order through Astral Prism, then close
the visit. Fresh entry from the shop begins a new run. Each appearance has its own increasing sequence
number, bids and result; starting again never restores balances or changes old wins.
Keep the rotation size/position out of the public UI.

After a successful wish, keep the glass on the left of Gruk's desk.
For the live sequence, return the 75% sprite after his sip, then retain it
for the first following round. Change subsequent levels only while the room is
black between rounds, so the glass never visibly jumps or refills:

| Round relative to the wish | Desk prop |
| --- | --- |
| Wish reveal | Existing full glass, then Gruk takes his sip |
| First following round | Three-quarters full: `gruk-orange-juice-75.png` |
| Second following round | Half full: `gruk-orange-juice-50.png` |
| Third following round | Quarter full: `gruk-orange-juice-25.png` |
| Fourth following round onward | Glass, umbrella and contact shadow removed |

All sprites are transparent 1254-square images under `static/images/auction/items/`
and use the same existing desk anchor and display dimensions. An empty-glass
sprite is unnecessary: the whole prop disappears. Extra drinking animations on
later rounds are optional future polish, not required for the level changes.

Before **every** wish-orb appearance, explicitly clear the glass, its shadow,
puff, held-glass state and pending drinking animation during the pre-round
blackout. Do this even if the normal progression already removed it, or an admin
skips/reorders lots. The fresh wish is the only action that creates another
drink; an unsold wish-orb round creates none.

Keep this deterministic and lean: derive the level from the shared round
sequence and the most recent wish-orb appearance's confirmed outcome in the
current event. Count subsequent rounds, including unsold ones, rather than
browser timers or polling calls. A newer wish-orb appearance clears any old
wish even before it sells. Reloads, reconnects and late arrivals show the same
level; changing accounts never resets the room prop. No juice table, per-sip
updates or artwork migration is needed. Add this derivation with the planned
round/result queries, not to the current catalogue-preview database schema.

Verify 75% → 50% → 25% → absent, finale closure/re-entry, unsold lots, early wish-orb
selection, reset/pause, two simultaneous viewers and reconnect at each phase.
The prepared artwork and plan do not yet implement live rounds or these guards.

The Holy Grail is an engraved golden chalice resting upright on the purple table,
with the opening gently facing the viewer to reveal a little of the inner back rim.
Its 100-pixel presentation is scaled to 85%, with the base seated on the tabletop
oval. An ivory-gold halo, luminous edges and four rising golden motes suggest its
sacred nature; the cup itself stays stationary. Gruk introduces it with **Next:
fancy cup. No handle. Poor design.**
His pitch is **Previous owner said it grants eternal life. Gruk asked if dishwasher
safe. No answer.** Both lines come from SQL. The cup has no speaking character
or gameplay power; eternal life is flavour text. Future ownership and artwork
downloads use the same settlement/Loot rules as other collectibles.

Prepared Gruk reactions for future confirmed events: **For a cup? Gruk should sell
dishes.** on a higher bid; **Sold! Eternal life not covered by warranty.** on a sale;
**Finally. Something for Gruk's good ale.** if Gruk wins. These are planned copy,
not currently played or seeded as a second character's dialogue.

Suspiciously Affectionate Cube rests heavily on the table with weathered grey
corner blocks and pink heart panels. Every five seconds it briefly rocks, makes a
tiny hop and settles with a wobble. Its softly pulsing hearts move with it, while
the shadow stays on the cloth. It does not speak. Reduced motion keeps the cube
still with a static pink glow. Gruk introduces it:
**Next: friendship cube. Quiet. Strong. Already better than most friends.** His
SQL pitch is **Previous owner said never abandon it. Then sold it to Gruk. Mixed
messages.** The extra joke **Does not talk. Gruk charges extra for that.** is
reserved for future auction reactions, not a second character's dialogue.
It uses the existing item/lineup tables and normal future ownership rules.

The catalogue tables are auction_item (reusable entries), auction_event_item
(event lineup) and auction_item_line (ordered character dialogue). The first
enabled item is shown by default; the upper-left administrator controls preview
all ten collectibles and compare Ronni's head poses until live round control is built.
Customers cannot use the preview controls or select an item through the URL.
Add items through the explicit catalogue import described
in [architecture](architecture.md#auction-item-catalogue); no per-item route or
animation script is needed for supported effects. The remaining ten goods are
still concept drafts, not seeded records.

### Demon Fruit - Forbidden Lunch

A whole purple fruit with raised spiral patterns and a curled woody stem, seated
on the purple table with a soft contact shadow and warm brazier highlights.
Gruk delivers its catalogue dialogue in his existing bubble:

- Introduction: **Demon Fruit. Gives great power. Takes away swimming. Fair trade. Gruk hates baths.**
- Pitch: **One bite. Mysterious powers. Gruk cannot be more specific. Pirate drowned.**
- Idle: **Apparently tastes terrible. You buying powers or lunch?**
- Sold: **Sold. No refunds. Stay out of fountain.**

Introduction, pitch and idle play in the preview; sold stays reserved for confirmed
settlement. This is one existing-schema catalogue entry with normal future purchase
and Loot ownership. No transformation, new table, migration or special charge rule.

### Wabbajack - Results May Vary

A floating twisted staff with three sculpted faces, a slight tilt and restrained
purple magic. Gruk introduces it: **Wabbajack! Turns problems into different
problems.** His pitch is **Changes anything into anything. Gruk knows which end
to hold.**

The admin-only **Preview transformation** demonstrates the future sold gag:
the staff's transparent sprite magic charges, then a large purple explosion
envelops Gruk and reveals a bewildered sheep standing in the centre of his desk.
The sheep retains his black topknot and raised eyebrow. After a short
silent beat, his normal bubble says **Baa.**, then **Sale final.**, with an
animated open-mouth pose for both lines. A second explosion restores Gruk.
**Restore Gruk** cancels early; tab hiding and motion-preference changes also
restore him. Reduced motion uses static swaps and a fixed talking pose without
the explosions. Both the staff magic and explosion use transparent sprite atlases.
Void hiccup's isolated misfire and quieter return sound accompany the swaps,
using the shared mute preference. The live SQL auction adds the approved indignant sheep performances; captions remain the fallback.

One existing SQL catalogue item owns the staff and its two `sold` lines, with
Gruk as speaker. The sheep is a presentation sprite, not a separate collectible.
The preview writes no sale, balance or award. Future confirmed sales must charge
and award the staff normally before triggering the gag once per round; reconnects
must not replay it. No schema migration or alternate settlement rule is needed.

### Necronomicon - Slightly Used

A battered brown leather grimoire with an original offended face, uneven pages,
faint red eyes and page-edge light. It hovers low above the purple table at a
five-degree tilt at 57.5% of its original display size, with the cover facing the
audience and a little spine visible.
Black smoke tendrils curl out from behind its edges using a transparent sprite
sheet, with a subtle mirrored second layer favouring the right side at a different
speed. The cover and mouth remain in front so the face stays clear. Reduced
motion holds a faint static smoke frame; hidden tabs pause the loop.
The matched speaking sprite supplies only a feathered mouth patch, animated
briefly at each line; reduced motion uses a static expression. Its deep dusty-red
parchment bubble has dark burgundy text and the same short pointer as Ronni's.

Gruk introduces it: **Necronomicon. Slightly used. Previous owner unavailable.**
His pitch: **Previous owner finished book. Book also finished previous owner.**
The book replies: **He wanted a book he could lose himself in.**
Idle lines rotate through **Slightly used? I am extensively cursed.**, **Do not
fold the corners.**, and **I was promised a summoning. This is a clearance sale.**
Reserve **I have swallowed kingdoms. Thou offerest pocket change.** for a future
actual low bid, not an idle line.

This is one ordinary collectible in the existing SQL catalogue, lineup and
dialogue tables. Future settlement grants normal ownership and a Loot image
download; there is no disappearance exception or new migration.

### Big Friendly Greeting Device

This collectible is a recognizable DOOM BFG-inspired weapon whose
name and sales pitch treat an enormous energy cannon as a polite greeting tool.
The user's two game renders guide its chunky silhouette and proportions; the
physical replica photograph guides panel materials and green illumination.
These are references for new artwork, not runtime assets. Original source URLs
were not supplied. The references and generation prompt are recorded in the asset
log. Its metadata, Gruk dialogue and event-lineup entry come from SQL.

- **Artwork:** broad grey industrial housing, heavy side rails, dark inset
  machinery, an unmistakable large green muzzle aperture and green side strips.
  Preserve the recognizable shape rather than turning it into a generic fantasy
  rifle. Add warm reflections from both braziers, stronger on screen right.
- **Pose:** floating horizontally above the purple table, muzzle toward screen
  left and slightly toward the viewer so the glowing aperture and side profile
  are both readable. Use an almost eye-level view with minimal visible top.
  Reuse Thundergrumble's gentle hover, with no cradle or support.
- **Fit:** a 120-source-pixel square sprite scaled to 85%, whose transparent lower margin keeps
  the weapon clear of the tabletop. It stays centered above the table and clear
  of the brazier, Gruk and ceiling beams. Bold contours keep it readable at room scale.
- **Effect:** a restrained, slow green pulse localized to the muzzle and side
  strips. No firing, beam, explosion or screen flash in the item preview. Pause
  hover and glow with the room; reduced motion makes both static. The live SQL auction adds the approved Grail ambience at 15%.
- **Gruk introduction:** "Big Friendly Greeting Device. For when knocking fails."
- **Gruk pitch:** "Previous owner said it clears rooms. Gruk thought he meant cleaning."
- **Future reaction draft:** "One greeting. Whole room says goodbye." Reserve
  this for later auction reactions; the weapon has no speech bubble of its own.

Use slug `big-friendly-greeting-device`, kind `Weapon`, floating presentation and
the existing `none` effect key with a small item-specific CSS glow, as with the
cube. Description: "A bulky grey energy cannon with an ominously green
core. Gruk insists it is a diplomatic instrument. Previous negotiations left
very little paperwork."

The transparent sprite has a registered CSS energy overlay. Name, description,
image path and both Gruk lines use the existing transactional catalogue import,
preserving other items and participation. No schema migration, new table, bidding
exception or special ownership rules are needed.

### Unobtainium: preview and planned settlement

**Unobtainium - Allegedly** is a large jagged black-silver metal chunk hovering
above the purple table with the shared gentle bob and a faint blue shimmer.
Its SQL catalogue entry uses slug `unobtainium`, kind `Reagent`, floating
presentation and a 120-source-pixel display height scaled to 60%, hovering low
above the tablecloth.
Gruk introduces it with
**Unobtainium. Gruk obtained some. Already suspicious.** His pitch is **Rarest
material in existence. Ownership apparently negotiable.**

The admin's **Preview disappearance** button demonstrates a short flicker and
contraction to a point before the ore disappears, with one bright white flash
and an original synthesized electrical crack timed to the .60-second collapse,
followed by a short crackling tail. A sound button
shares the shop's saved mute preference. Gruk's bubble stays visible during the
buildup, then hides as the ore vanishes at .60 seconds. His shocked pose appears,
holds for 2.6 seconds, then returns to waiting and says **Oh, so that's why it's called
that. Keep your ears.** Reduced motion shows the static shocked
pose immediately. Restore cancels a pending reaction and returns him to waiting.
The control becomes **Restore item**, returning the ore and restarting
its introduction/pitch. These are local visual controls, explicitly labelled as
previews: no winner, charge, winnings or database writes. Reduced motion hides
the ore immediately instead of flickering or shrinking, suppresses the flash and
plays only the sound's impact/tail if unmuted; idle shimmer/hover stop.

SQL rounds implement this deliberate no-charge exception:

- Add a small validated item settlement behavior (`normal` by default,
  `vanish_no_charge` for Unobtainium) alongside the round/settlement schema work.
  The server reads it from SQL; the browser cannot choose the charging behavior.
- With a valid winning bid, atomically save the highest bidder, final bid,
  outcome `vanished` and actual amount charged **0**. Never deduct then refund.
  Preserve normal identity, eligibility, funds, timing and duplicate-settlement
  checks. No bids means an ordinary unsold round, with no winner or receipt.
- After server confirmation, announce the winning bidder and play the vanishing
  effect for viewers. Tell the winner **Unobtainium became unobtainable. You were
  not charged.** Then proceed to the next round.
- Loot may show **Almost acquired: Unobtainium**, with the final offer, date and
  zero charged. It is a round-history receipt, not ownership: no awarded item or
  ownership-protected image download. Reconnect shows this saved outcome without
  charging again. All other items retain normal settlement and ownership rules.
- Verify concurrent settlement, rollback, retries/reconnect, unchanged balance,
  no ownership/download and the unsold path before enabling the live exception.

The catalogue import supplies artwork, metadata and ordinary Gruk lines. SQL
settlement and its tests cover the vanished outcome, zero charge and absence of
an owned award. The standalone visual preview does not validate that backend.

## Planned auction reactions

| Event | Presentation |
| --- | --- |
| Accepted bid | The bidder bounces slightly; their name and accepted amount become prominent. Gruk acknowledges the bid. Rejected or merely pending bids do not trigger this reaction. |
| Accepted administrator bid | Reuse the same SQL bid/settlement rules as customers. Bounce Gruk and his podium label gently together and show the accepted amount there; do not create an audience avatar. Reduced motion uses a static highlight. SQL accepts manual administrator bids using the same bid validation and saved presentation. |
| Announcements | Gruk introduces the item, reacts to offers and announces the closing countdown and result through suitable poses and readable text. |
| Sale confirmed | Give the winner a gold glow immediately, clearing it next round (or when Unobtainium disappears). All seated audience members jump and rock vigorously while Gruk completes his sale animation. The live presentation includes crowd reactions, decaying lantern swings and a brazier flare. |
| Celebration ends | Return crowd, lanterns and flames to normal, fade the room to black and show the confirmed result popup. Replace the item and update juice while black, then fade in the next introduction on the shared schedule. |

Reserve three seconds for Gruk's complete sale animation, followed by the bounded
item-effect interval. Ordinary sale lines reserve 4-6 seconds of reading time,
rounded up with two seconds for polling/pose handoff (one second for Ronni). The special intervals after
the sale are 7.5 seconds for Unobtainium, eight for Wabbajack and 15 for the orbs.
The admin celebration setting can extend these minimums.
Keep flame growth anchored to the brazier rims and chains clipped behind their beams.
Bench and desk foreground masks must still hide the lower parts of moving characters.
Use CSS transforms and a small number of Gruk poses before considering longer sprite
sequences. Stagger crowd motion slightly so the room does not move as one rigid block.
Reduced-motion mode shows the result and winner highlight without vigorous
motion. Reconnects show the current state without replaying old celebrations.
The auction adapter connects Keenan's `delay-orc` speech and effects through
stable dialogue cue IDs and optional local speech-clip mappings,
and pass round/bid identifiers to confirmed-event presentation so repeated polls
and reconnects do not replay speech. Keep readable dialogue as the fallback.
Closing calls and results take priority over idle speech; cancel stale queued
clips on phase changes, navigation or tab hiding. Reuse the persistent mute
preference and user-gesture audio unlock. Missing or blocked clips must never
delay bidding, settlement or the shared next-round deadline. Fit clips
within the agreed presentation intervals; browser playback never controls them.
Keep audio masters in `assets/audio/masters/` and runtime clips in `static/`,
with source credits recorded when imported. Speech integration needs no separate
SQL task or artwork/audio migration.

For the implemented auction voice mix, Gruk must sound louder than any individual crowd member
and remain clearly distinguishable over normal crowd chatter, even in a full room.
Bound the combined crowd volume and simultaneous voices as attendance increases;
gently lower normal crowd chatter during Gruk's lines if needed. A full crowd
uproar, such as the sale celebration, is the deliberate exception: let it briefly
overpower Gruk without lowering the uproar to protect his voice. Restore the normal
balance smoothly afterward and keep his speech bubble readable throughout.
Verify this balance at 7, 25, 50 and 100 attendees on laptop speakers, including
the transition into and out of an uproar.

The auction connects 51 caption-matched performances, including ten unsold
comments, the approved deeper Elder
dragon arrival, sheep, cube landings, Grail ambience and bounded roster-driven
crowd. Five new Ronni performances await listening review. Ripple of disbelief is
selected for the dragon reveal, Unobtainium disappearance, and the book's first
spoken line per round, paired with a single sub-second crowd recoil. Collective
gasp remains audition-only. Admin Voice review plays locally without changing
the shared room. Measured clips extend reading budgets where needed, never bidding
deadlines. See [audio behavior and review](architecture.md#auction-voices-and-crowd)
for preload limits, cancellation, source mapping and the SQL timing contract.

The selected notification sounds are distinct: Friendly Success Notification Ding
at confirmed sale, Badge Coin Win when the recipient's item/deed popup opens
(including admin gifts), its supplied Copy variant for another customer's or NPC's
win popup, and Copy (2) for an unsold popup. UI Drop Success marks an unclaimed
settlement, followed by three seconds for the cue and polling slack, then Gruk's
item-specific unsold comment before the popup. No sale pose or crowd
celebration plays. Keep that server timing even when muted. Preserve the shared
mute preference and suppress duplicates/reconnect replay. Vanished items use
Copy (2) on their "It got away." popup, with no received-item cue. A winning
Unobtainium offer first gets the usual sale ding and gold winner glow. Its crowd
outburst starts at Gruk's desk impact and ends after his complete sale animation.
Then the ore flickers away; at the 600ms disappearance, clear the glow and replace
the apparent winner's crown with the yellow mind-blown face until the next round,
including Gruk. Restore this static reaction after reconnect without restoring
winner glow. Cue the
surprised crowd, and hold shocked Gruk for 1.5 seconds before the restored naming joke and
"Keep your ears." The financial outcome remains zero charged and no ownership.
The selected Door Knock accompanies Gruk's actual desk contact, including a
winning offer that later vanishes. Sources are credited in [Provenance](PROVENANCE.md).

## Manual Gruk bidding

Gruk bids only through an explicit offer from the signed-in administrator.
SQL supports these manual bids. Automatic bidding belongs to
the seven named NPCs; Gruk has no automatic bidding policy or setting.

Use Gruk's existing customer ID, event participation and remaining balance.
Apply the same presence, eligibility, increment, funds, deadline and human-bid
extension rules as other customers. His accepted bid animates Gruk and his podium
label without adding an audience avatar; reduced motion uses a static highlight.

If Gruk wins, charge his event balance once and save the award in his private Loot.
Other customers see the result but cannot access his owned artwork or deed.
Room resets and reconnects never refund the price or refill his allowance.
Retain duplicate-request, rollback and ownership checks for administrator bids.

## Planned multiplayer and database behavior

- Run **one lot at a time**, with **20 seconds initially, a five-second response interval and a 40-second hard cap**. Real classmates are the primary bidders. Reuse the seven NPCs' current item-interest caps, Karr response rules and crowd scaling below. Schedule each opportunity once for the shared room, never independently in each browser. Keep low-interest items accessible to guests starting with 40 ears; higher-interest items deliberately attract stronger offers.
- The random answer-dependent allocation is the actual spendable starting balance, not a separate decorative stash: **Dozens 40-60**, **Hundreds 200-400**, **Lost count 400-1000**, inclusive. There is no additional fixed 100-ear budget. Its lifetime is the SQL auction event: registration, login and reconnect never refill it. Future normal wins deduct from it; new lots do not reset it.
- Accepted human bids, including manual Gruk bids, move the deadline to the later of its current value or five seconds after acceptance, capped at 40 seconds from bidding start. Near that hard cutoff the response interval can be shorter. NPCs, rejected offers and request retries do not extend it. Keep introduction, sale and results outside bidding. Administrator timing edits apply to the next round; zero response seconds disables extensions. SQL saves the bid, receipt and extension in one transaction.
- Extend the existing SQL event, participant and item tables with rounds, bids and saved results. Reuse customer identity and Loot presentation; keep collectible ownership separate from ordinary shop orders and shipment stock.
- Validate the auction deadline using server time, the required bid increment, participant eligibility and available funds. Resolve simultaneous bids with transactions and appropriate locking; browsers display accepted server state.
- Auction collectibles belong to a separate catalogue and are not shipped from shop inventory. Each appearance is a new round; settle it exactly once by applying its server-owned settlement behavior and saving bidder, final offer, actual charge and outcome together. Normal sales charge the winner and grant ownership; Unobtainium records a vanished outcome without charging or granting ownership. Repeated items can produce separate wins. Keep ordinary shop stock and shipment transactions unchanged.
- Keep bid and balance history so results can be explained and checked. Duplicate requests, late bids, refreshes and reconnects must not create duplicate bids, charges or orders.
- Start with automatic browser updates approximately every second; adopt server-pushed updates if justified by testing. Presentation timing must not determine the winner.
- Local SQL supports administrator pause/resume, next-item selection, bidding/timing settings, restrictions, queued room reset and audited balance grants/resets. Item selection requires a paused waiting room; reset drains an open lot and its result. Preserve authorization, CSRF protection and event history as remaining controls are added. Personal dialogue reset remains separate and never changes SQL balances or settled results.
- Real payments and multiple simultaneous auctions are outside the initial scope.

### Round rules for SQL completion

| Decision | Recommended baseline |
| --- | --- |
| Bid amount | Confirmed: opening minimum 5 ears and minimum raise 5 ears. Allow explicit higher whole-ear offers; show the exact amount on the Bid button. Admin tuning applies to future rounds, with neither minimum below 5. Persist the rules used by each round. |
| Stale offers | Submit the displayed amount and round ID. If another offer has overtaken it, reject with current state; never silently raise what the customer agreed to spend. A leader cannot bid against themselves. |
| Deadline | Database UTC decides acceptance inside the locked transaction; an offer must validate before the deadline. Clicking before zero or arriving at the web server before zero does not reserve acceptance. Explain the final-second limitation in the walkthrough. |
| Ties and retries | Serialize competing offers. At an equal amount, only the first eligible accepted offer succeeds. Retrying an accepted request returns its saved result, without creating another bid; a new offer needs a new request ID. |
| Pause and next item | Pause finishes the current round and result, then waits. Resume creates a fresh full bidding window. Item selection affects only an unstarted round; no reopening or overwriting settled rounds. |
| NPC policy | Seven persistent, non-login NPC identities with finite event balances and the agreed difficulty/crowd scaling below. NPC wins deduct funds and remain in result history, without a customer login or downloadable Loot interface. Finalize their SQL identity/foreign-key representation before schema implementation; never give an NPC administrator rights. |
| Moderation | Restriction blocks future bids; an already accepted leading bid remains valid and settles normally. Never silently disqualify it or promote a runner-up. Display-name moderation remains a separate future account feature; preserve all auction history. |
| Presentation interval | Reserve three seconds for Gruk's sale, then the closing-line reading budget or authored gag interval above, and six seconds for results. The admin celebration setting can extend the post-sale interval. The server publishes the next start; later speech fits inside it. |

Use the sequence waiting -> introduction -> bidding -> settlement pending ->
celebration/result -> next introduction, with pause returning to waiting after
the current result. Bidding closes at its stored deadline even if settlement is
temporarily unavailable. A failed settlement stays pending, shows no winner or
celebration and prevents the next round from opening. Retry the same settlement
operation; no recharge, refund workaround or new winner selection on a browser retry.
Unsold and vanished outcomes use their own messages and never imply ownership.

The server must complete outstanding rounds and the empty-room lifecycle without
browsers connected, then stop opening rounds while asleep or waiting. Implement one
small server scheduler using persisted deadlines and action IDs, with SQL guarding
each transition against duplicate workers. Browser polling must not create NPC
offers or settle rounds. After a restart, recover the existing round and persisted
room timers; do not create a burst of missed bids or race through unseen rounds.
Expired NPC opportunities are skipped, and any next bidding round gets a full
window after recovery. Package and test the scheduler with the app; choose its
exact launch arrangement before startup changes.

### NPC difficulty and crowd scaling

Connected in SQL; final presentation-device and classroom checks remain separate. Hard with crowd scaling is
the default. Admin controls offer Off, Easy, Normal, and Hard, with changes applied
to future rounds. Ordinary offers share one budget across the seven characters;
Karr has the separate Hard-mode counter budget described below. NPCs can counterbid
each other only while eligible NPCs outnumber present eligible humans, including
Gruk once and deduplicating tabs. Recheck that ratio before each offer; never
self-bid. Leave the final two seconds free of automatic offers for the Grail,
five seconds for other items, and never extend the deadline for an NPC bid.

| Item interest | Items | Hard ceiling | Shared opportunities | Hard response delay |
| --- | --- | --- | --- | --- |
| Low | Cube, Necronomicon | 30 ears | 4 | 3-4 seconds |
| Moderate | Ronni, Demon Fruit, Wabbajack, Unobtainium | 90 ears | 8 | 2.2-3 seconds |
| High | Thundergrumble, wishing orbs, greeting device | 170 ears | 11 | 1.7-2.4 seconds |
| Highest | Holy Grail | 250 ears | 15 | 1.3-2 seconds |

Catalogue `npc_interest` selects the tier. Easy uses one-third of its ceiling,
half its opportunities, 60% of its response chance and two extra seconds of delay;
Normal uses two-thirds, three-quarters, 80% and one extra second. Round ceilings
down to five ears and opportunities up. Off has zero opportunities. Explicit
manual refill allowances remain Easy 60, Normal 100, Hard 150; these are not prices.

At round creation, choose each NPC's ordinary limit within the tier's range:
Hard Low 25-30, Moderate 60-90, High 120-170, Grail 180-250 ears. Scale these with
difficulty and round up to five ears, plus choose one delay within the tier's range.
Snapshot those choices. Response chances by price band (up to 50%, up to 80%, then
the remainder of the available personal cap) are Low 45/25/10%, Moderate 90/65/30%,
High 97/80/45%, Highest 100/95/65%. Each due opportunity is consumed even when the
NPC passes; polling and repeated scheduler ticks cannot reroll it. Rotate among
eligible non-leading NPCs able to afford the offer. Successful Hard responses have
a 25% chance of a ten-ear raise for Moderate, 65% chance of a 10-20-ear raise for
High, and 85% chance of a 15-30-ear raise for Grail. Easy scales the larger-raise
chance and amount by one-third, Normal by two-thirds. Respect the configured
minimum and personal cap; opening offers remain minimum.
These are limits, not target prices; never match a customer's private balance.

In Hard mode, Karr gets a separate budget of two special counters per round, reduced
to one with six or more affordable present customers when crowd scaling is enabled.
An accepted human bid that rises by at least 50% and 20 ears gives him one server-side
chance to respond: 15% for Low, 35% for Moderate, 50% for High/Highest interest.
A successful roll queues a counter 4.5 seconds later; it raises
the offer by at least 50% and 20 ears again, obeys the configured minimum raise, and
rounds up to a five-ear amount. His maximum offer is 150 ears, also limited by his
remaining event balance. This does not replenish funds or consume ordinary NPC
offers. His eight-second cooldown starts when a special counter is accepted.
Opening bids and NPC bids cannot trigger this response. A newer accepted bid cancels
the pending response; it gets its own chance only if it independently qualifies.
No retries or polls reroll the decision. Empty rooms, unavailable funds, exhausted
counter budget, and the item's final quiet period suppress it. Karr never
extends bidding. This is a deliberate bounded exception to the crowded-room
opening-only policy; Off, Easy and Normal have no special counters. Karr's ordinary
Grail offers can exceed 150, up to his snapshotted personal Grail limit; the special
surprise-counter cap remains 150.

| Present customers who can afford the opening bid | Crowd adjustment |
| --- | --- |
| 1 | Full selected difficulty |
| 2 or more, while NPCs still outnumber humans | Reduce the item opportunity budget by one; NPC rivalry allowed |
| 6 or more, with humans equal to or outnumbering NPCs | Grail retains up to four ordinary opportunities and its item spending caps; other items get at most one low opening offer (10-ear cap) |
| 0, host present | Full selected difficulty for solo host testing |
| 0, host absent | No automatic offers |

Snapshot the crowd adjustment at round creation, counting distinct eligible customer
accounts rather than tabs or NPCs. A present administrator supplies a one-bidder
fallback when no customer can afford the opening bid; the host does not increase
crowd scaling when customers are already counted. Recheck human presence before
each offer; an empty room always suppresses new automation. Show the effective policy in admin controls,
for example "Hard; crowded room; opening offers only". Allow a deliberate admin
crowd-scaling override for local review; it never overrides the empty-room restriction.

**Fund NPCs each round** is on by default and applies at the next round creation.
Top eligible NPCs up to their snapshotted personal ordinary caps, based on item
interest, difficulty and crowd scaling; Hard-mode Karr tops up to the larger of
his ordinary limit and 150-ear special cap. Off or an inactive policy adds nothing. Preserve higher balances, original
allowances, customer/Gruk balances and all winnings; do not add an accumulating
allowance. Record only actual top-ups, once per round. Turning the toggle off
restores finite-funds behavior. Difficulty changes do not refill mid-round.
The separate manual NPC refill still restores the selected preset allowance
after settlement through a recorded adjustment. Room reset preserves balances;
the next round may top up NPCs if funding is enabled. SQL makes round creation
and funding one retry-safe transaction.

### Private low-balance patron

Implemented in SQL. At the start of results, a present
eligible human with fewer than 200 ears
who received no collectible in this round gets one private decision. Other-player
wins, unsold rounds and vanished Unobtainium qualify. NPCs never receive gifts.
Default chance is `95% * max(0, 1 - balance / 200)`: 0% at/above 200 ears,
23.75% at 150, 47.5% at 100, 71.25% at 50, 85.5% at twenty and 95% at zero.
Only balances at twenty ears or fewer accumulate misses toward a guaranteed visit
after two eligible misses; higher balances clear that miss count. Zero maximum
chance or disabling visits also disables this guarantee. Gifts use five-ear steps
within 40-400 by default. After a visit triggers, choose a band: 58% at 40-80,
24% at 85-150, 12% at 155-250, 6% at 255-400, then choose an amount uniformly
within that band. The expected gift is 106.95 ears. These are gift odds, separate
from visit chance. Custom admin bounds clip the fixed bands (up to 80, 150, 250,
then the permitted maximum) and normalize the remaining weights; fixed bounds
give exactly that amount. Select and save the amount once when scheduling, never
on refresh or delivery. A minimum three-completed-round gap remains between
grants. Room resets preserve this history, funds and winnings. Admin item grants
do not advance the completed-round counter.

Keep the ordinary result popup for the first half of its existing interval, then
show the hooded figure and dark brown note above the recipient's balance for the
remaining half. Default timing is three seconds plus three seconds. Do not cut
short the sale, dragon, disappearance or other special presentation. The note
says “Psst. Bid up the next lot.” This is flavour, with no enforced bid or debt.
The scheduler awards once at the midpoint after rechecking eligibility, presence,
funds and balance bounds. A departed recipient or balance now at/above the
threshold cancels that visit;
a missed window does not award late.

The gift counts down while the displayed balance counts up. Small ear icons drop
into the balance with a quiet synthesized purse trickle, respecting mute and
audio permission. Reduced motion shows the final balance immediately, with no
falling ears or trickle. Refresh cannot re-award or replay that tab's animation.
The event does not steal focus, require a click, hold the shared auction, or
replace an owned-deed popup or another open dialog. Hidden tabs skip animation.
An accessible status message announces the credited amount once. The stranger's
art is a separate layer beneath the HUD timber/frame, hiding the lower cloak.
The extended `shadow-patron-v2.png` continues opaque fabric below his hands,
without a pale fade at the bar. It retains its natural aspect ratio at 120px wide.
The note matches result popups with a dark brown background, gold border and cream
text; the transfer amount is gold. It stays twelve pixels above the bar; the falling ears remain above
the bar to reach the balance. No artwork regeneration or bar resize is needed.

Admin next-round controls group enable, zero-chance threshold, maximum chance,
gift range and cooldown under
**Patron visits**. **Test visit for me next intermission** bypasses chance, balance
and cooldown for the authenticated admin only, waits for a non-winning round,
and credits a saved gift. All grants have an adjustment audit entry.

### Shared settings and room lifecycle

Confirmed direction: a live shared room, five-ear opening/raises, admin-adjustable
settings, 30 seconds of empty-room grace, then one minute asleep before resetting
the room. Room resets preserve balances and winnings. Separate administrator
actions can reset balances or give participants extra ears. The lifecycle below is
agreed, including holding the next lot while empty and a three-second wake countdown.
This lifecycle is implemented in SQL. Current local capacity evidence and
presentation-device limits are recorded below. SQL balance actions use the same
ordered queue as host resets and preserve saved ownership.

| Situation | Agreed shared behavior |
| --- | --- |
| Waiting for the first person | The live display table stays empty until SQL assigns a lot; Gruk, his nameplate and speech stay hidden. The first eligible human entering starts one shared 10-second gathering countdown. At the five-second introduction he pops up and introduces the item, then bidding opens. Between rounds, keep the result blackout through the brief automatic waiting tick and the next item's decode, so the new lot is already mounted when fading in. Manual waiting or an empty room reveals an empty table. Every subsequent round repeats the hidden-to-presenting entrance after the room fades in. Simultaneous arrivals cannot start multiple rounds. Late joins/reconnects show the current state without replaying a missed entrance. Reduced motion shows him without the jump. For the class presentation, the host can hold the room in manual waiting until everyone is ready. |
| Last person leaves | Start a persisted 30-second grace deadline when the server detects no active humans. Finish any open lot normally, then hold the next item; do not open bidding on another lot while empty. A return cancels the empty-room deadline and joins the current phase, or starts the next item's introduction if the previous result finished. NPCs never keep the room awake; suppress new automatic offers while no humans are present. Previously accepted offers remain valid. |
| Grace expires | Finish any already-open round at its current stored deadline, commit settlement, and finish its result interval before sleeping. If still in gathering/introduction with no bidding opened, keep that lot unstarted. Settlement failure holds recovery; it cannot trigger a reset or discard a bid. |
| Sleeping | Keep the next unstarted lineup position for 60 seconds. No new bids or rounds. A returning human starts one shared three-second "Auction resuming" countdown, then a fresh introduction for that next lot, with the same balances and winnings. Later arrivals do not restart the countdown; do not reopen the settled lot. |
| Sleep expires | Reset lineup position and transient scene progression, then wait for a human. Preserve event participation, appearance/seat assignments, settings, all financial history, and winnings. Clear obsolete presence and pending presentation cues. A later arrival gets the gathering countdown again. |
| Administrator resets the room | Use the same protected action from store Tools and Auction controls. Finish an open round and its result first, then restart the lineup with preserved balances and winnings. With humans present, show the gathering countdown; otherwise wait. An existing manual pause remains in force until Resume. |

This deliberately takes **30 seconds plus any remaining round/result time, then
60 seconds asleep**, rather than forcing a reset exactly 90 seconds after departure.
A return while draining the current round cancels automatic sleep. Manual pause
always overrides automatic start/wake, and queued admin actions remain explicit.
Later arrivals do not restart the first-person gathering countdown. If everyone
leaves during gathering or wake, hold the unstarted lot and use the same empty-room
grace/sleep rules; a countdown cannot open bidding in an empty room.
Use one room status and one set of deadlines for all viewers, including the host.

Presence means an eligible signed-in human with a visible auction tab, including
Gruk when viewing the room. Store-page Tools alone does not keep it awake. Proposed
heartbeats are every five seconds with a 15-second lease; any live tab keeps that
customer present, and closing one tab must not evict their other tabs. Hidden tabs
stop heartbeats and polls, then refresh on return. Departure notifications are best
effort; a crashed or disconnected browser can take up to the lease timeout to be
recognized as absent, before the 30-second grace begins. Do not depend on unload
events for correctness; see [browser departure limitations](https://developer.mozilla.org/en-US/docs/Web/API/Navigator/sendBeacon)
and [page visibility](https://developer.mozilla.org/en-US/docs/Web/API/Page_Visibility_API).

Admin settings should cover opening/raise amounts, bidding duration (default 20
seconds), gathering/introduction/result timing, NPC enablement and ceilings,
automatic start, and grace/sleep durations.
Validate bounded values and combinations on the server, including automatic-offer
timing and minimum time for prepared item effects. Show current and pending values.
Round settings take effect at the next unstarted round; never change an active
deadline, accepted offer, or settlement rule. Grace/sleep settings take effect on
the next empty-room episode, not halfway through its countdown. Persist settings
and reject stale admin edits rather than silently overwriting another tab's change.

Keep these three actions visibly distinct:

- **Reset auction room:** restart the lineup and scene only, as described above.
- **Reset balances:** recommended meaning is restoring each selected participant
  to their saved original event allowance, without rerolling the entrance answer
  or removing winnings. Show the affected scope and require confirmation in the UI.
- **Give ears:** add a positive whole-ear amount X once to each selected participant.
  Recommended default scope is all existing customer participants in this event,
  including offline customers. Gruk and NPCs require explicit selection. People
  joining afterward receive their ordinary allowance, not a replay of past grants.

Both balance actions use that explicit scope. Requesting either during bidding
queues it after settlement and before the next round; hold round advancement until
it completes. Preview the recipient count, capture the recipient identities on
confirmation, and report completion or failure. Record the admin, action ID, time,
reason, and each old/new balance. Retries must not grant twice, and the whole batch
must commit or roll back. Room reset never includes an implicit balance action;
personal dialogue reset and production database-reset restrictions stay unchanged.

All browsers consume the same SQL-owned round, room status, settings revision,
deadlines, and server UTC. Render countdowns against those timestamps, resynchronizing
on each response. Ignore stale responses and requests from a previous room reset.
Shared truth does not imply frame-perfect delivery: use the classroom two-second
visibility target below, and disable bidding when state is stale. Reconnect restores
the current phase without replaying old effects or speech; the `delay-orc` audio adapter
follows shared cue IDs and never delays settlement or waking the room.

### Classroom traffic and acceptance

Plan for 100 customer browsers sharing one public IP, seven NPCs and the host.
The SQL-mode guard separates state polling from other requests: 20 state polls
per browser and 2,000 per IP per ten seconds; other dynamic traffic allows 30
per browser and 1,200 per IP, **per worker**. Other application modes retain the
600-request network ceiling. These settings are not proof of classroom capacity.
Keep a bounded guard before authentication/database work; do not disable protection
or whitelist the classroom IP. Preserve the existing trusted-tunnel handling.

Implemented SQL-mode settings, still requiring full classroom acceptance:

| Request class | Browser allowance | Shared-IP allowance |
| --- | --- | --- |
| Room-state polling only | 20 per 10 seconds per worker | 2,000 per 10 seconds per worker |
| Other dynamic requests | 30 per 10 seconds per worker | 1,200 per 10 seconds per worker |
| Login | 10 per minute across workers | 300 per minute across workers |
| Registration | 5 per minute across workers | 300 per minute across workers |
| Bids | 30 per minute across workers | 4,000 per minute across workers |
| Presence | 240 per minute across workers | 24,000 per minute across workers |
| Small deed previews | 60 per minute across workers | 6,000 per minute across workers |
| Full-page deeds and PNG exports | 12 per minute across workers | 1,200 per minute across workers |

Classify polling by the exact endpoint and method, not a browser-submitted flag;
charge it to its own guarded budget rather than both general and polling budgets.
Bound the combined counter memory when adding request classes. Check the browser
allowance before consuming the network allowance, retain network limits despite
cookie clearing and avoid account-wide login lockouts. Per-worker limits multiply
with worker count and reset on restart; they are not deployment-wide guarantees.
Retain SQL-backed action limits for mutations. Test the separate bid limit
with multiple tabs, repeat requests and cookie churn;
polling must not use that allowance. Do not add SQL limiter writes on every poll.

Use one bounded state response at about one-second intervals during bidding and
slower updates while waiting/paused. Derive the visible countdown from server time
and the deadline, with no extra countdown requests. Keep one poll in flight, stagger
clients slightly, stop hidden-tab polling and refresh on return. Honour `Retry-After`,
use bounded backoff on failures, and show when state is stale. A reconnect restores
the current phase; it never replays old speech, awards or automatic downloads.
Keep expensive history/download queries outside the polling path. A roster may use
its own revision to avoid retransmitting unchanged names; private balances/Loot
must never enter a shared response cache.

At 100 browsers, one-second polling alone is about 100 requests per second;
five-second presence heartbeats add about 20 requests per second before bids and
other activity. Include heartbeat mutations in the guarded shared-IP load rehearsal.
The higher ceiling does not establish that Flask, SQL or the tunnel can sustain it.
Measure query count, latency, lock waits, errors and process/database load before
choosing final settings. Do not rely on even distribution across Gunicorn workers.
The seven NPCs run on the server and add no browser polling traffic.

Release acceptance requires the existing 35-browser shared-IP identity/limit tests
plus 50- and 100-customer scenarios with production limits enabled. Use the agreed
one-minute capacity checks, with separate complete enabled-lineup coverage, including:

- Registration/login arrivals, simultaneous offers, last-second rejection, duplicate
  submissions, two tabs per selected customer and one noisy browser. Other customers
  and the administrator must remain usable under the defined single-browser abuse
  scenario; do not claim unlimited abuse resistance.
- Reconnect, logout/account switch, stable seats and appearance, host pause/resume,
  SQL failure during settlement, duplicate scheduler execution and worker restart.
  Verify saved rows and balances, not just screenshots or HTTP success codes.
- Simultaneous first arrivals; final-tab departure and lease expiry; returns during
  grace, draining, and sleep; return racing sleep expiry; manual pause surviving
  reconnect; both admin reset entry points; old requests after reset; settings
  changed mid-round; duplicate grants, balance-reset/settlement races, and batch
  rollback. Confirm offline recipients receive exactly one intended adjustment,
  later arrivals receive none, and room reset never changes balances or winnings.
- Customer and NPC wins, unsold and vanished results; private Loot/downloads; repeated copies;
  full lineup ending; sheep/dragon gags and deterministic juice progression.
- The default one-minute release workload uses 50/100 bidders, the actual winner's
  preview, and three staggered visits to existing Loot with occasional PNG downloads.
  Keep the 35-gallery/144-cold-deed burst as an explicit optional stress diagnostic
  for renderer/cache/queue/resource changes or a measured performance problem.
  In that diagnostic include four cold previews from one browser, cached galleries,
  concurrent PNG requests, duplicate requests for the same award, queue saturation,
  503/429 retry delays, and a noisy downloader. Verify bounded memory/queue/disk use,
  no permanently broken previews, and no starvation of state or bid requests.
  Record time to a winner's usable WebP separately from bid/settlement latency.
- Restart the renderer and web workers with jobs pending; expire a claimed job's
  lease and evict a cached artifact. Confirm recovery without duplicate awards,
  charges, or publication of partial images. Check cached ownership after logout
  and account switching, including forged deed IDs. No failed export may change
  settlement or delay the shared next lot. The existing image-fixture layout checks
  and single-process render tests do not satisfy these production checks.
- At 100 customer sessions, proposed targets are p95 state/bid responses under one
  second, accepted state visible in other active tabs within two seconds, and no
  unexpected 429/5xx responses during normal traffic. Measure admission and deliberate
  failure tests separately. If targets fail, tune queries/polling or document a lower
  verified capacity; do not keep an unverified 100-person claim.
- Real laptop browsers at short viewport heights, keyboard-only controls, reduced
  motion, muted/blocked audio and missing optional art. Keep the visitor, leader and
  bid controls usable, with the complete Bidders list available when seats are cropped.

Use disposable databases for load, rollback and migration checks. Repeat selected
HTTP/browser checks through normal DNS and the actual public tunnel from the intended
network before claiming the deployed demo works. Local tests alone do not establish it.

## Room artwork and animation

Keenan selected `assets/design/mockups/lab10-auction-cellars-20261201/19-fuller-row-subtle.png`
as the starting reference for reusable room artwork. Keep design explorations in
`assets/design/mockups/` and reusable assets under `static/images/auction/`. Record prompts,
source relationships, dimensions and validation in `docs/lab10-asset-prompts.json`.

The approved background is `backgrounds/auction-room.png`. Its room layout, repaired
storage props, emblems, entrance steps and baked lighting remain unchanged by the
implementation. Only the selected image is consumed by the room.

Lighting uses mockup 19's four suspended lanterns in two depth pairs and two stage
braziers. `22-lighting-source-study.png` in the mockup folder shows the sources in
place before separating lanterns and flames from the background. The final
background further reduces lantern spill on the nearest three rows, keeping their
rails and panels in shadow rather than repeating bright patches toward the camera.
This is an illustrated approximation, not a physical lighting simulation. The
study predates that foreground adjustment; verify overlay placement and brightness
against the selected final background. Lantern pivots and flame placements are now visually checked against
the selected background in the browser.

It retains the architecture, empty benches, desk and ledger, empty purple display
table, metal torch stands and environment lighting. Hanging lanterns and chains,
torch flames, Gruk, attendees and the displayed lot are absent for separate layers.
Entrance steps remain visible only within the center aisle; floor beneath the
seating continues to the foreground without a raised threshold.

`lanterns/hanging-lantern-candlelit.png` is reused at two depths, with dark upper chains
and warm reflections on the lightly rusted frame nearest the candle,
a chain-top pivot and independent slow +/-1.4 degree swings. A stationary clipping
layer hides the near chain tops behind the top beam at approximately y=45/941
and the distant chain tops behind the next beam at y=106/941;
the beam edge stays fixed during the swing. `fire/brazier-flame-sheet.png` and
`fire/brazier-flame-sheet-right.png` give each bowl its own flame sequence, using
4-by-4 atlases of 16 registered 256-by-384 frames. Each bowl clips one atlas
image; CSS selects frames at 12 fps with a seven-frame phase offset between bowls.
The illustrated tongues change shape while the fire bed slightly overlaps the rim
to keep the flame seated on the bowl. There
is no whole-flame scaling, layered fading, per-frame JavaScript or particle simulation.
The previous single-frame flame remains the artwork reference.
The baked room lighting stays fixed; no animated light is spread across the rows.
Character lighting follows these actual light positions: figures under lanterns
or near the stage braziers receive stronger warm highlights; figures in the rear
rows near the camera stay dim. Paint the direction and falloff into artwork for its
assigned seat rather than applying uniform golden outlines. Thrak's rear-seat art
has a subdued back with faint crown/shoulder reflections from lights ahead/above.
Characters reused at a different lighting depth may need a separate lighting variant.

`views/auction.html` is a scene fragment inside the shared `page.html` navigation,
hanging sign and timber frame, with room-specific CSS/JS. The frame fills the
space below the header and above the centered bidding bar. The 1672:941 scene scales
to fill it without stretching; excess foreground is cropped while the stage stays
anchored at the top. All overlays share its percentage coordinates.
It retains the existing signed-session entry guard,
reads the SQL item catalogue without writing during room requests. Showcase mode
has no shared bidding; SQL mode uses the authenticated auction API. Shared navigation
provides the return to Shop. There is no manual motion control; reduced motion
disables animation/fading, and the visibility handler pauses hidden-tab effects.
The initial HTML hides the room against black before scripts or characters load.
Assets decode before the gradual 2.2-second reveal, with a three-second loading fallback; missing optional
overlays are hidden and a failed background offers a recovery message. The scene
also remains visible without JavaScript.

Audience row clipping and Gruk's desk/book mask are implemented. Item overlays
share the stage coordinates and stay above the purple table, behind the audience.

## Verification and release

### Live SQL goal and completion boundary

**Revised goal:** Deliver the agreed ten-item, account-backed auction on
`https://gruk.bid` for the **December 8, 2026 class demo with 20–100 students**,
preserving the working shop, accounts and data. Finish through three gates:
**A: complete local candidate**, **B: verified demo capacity and review package**,
and **C: approved, publicly verified release**. The current engineering task is repository cleanup, final local browser/capacity
verification and a reviewed Git checkpoint. The user upgraded and verified the
server at four vCPUs and 8 GB RAM on December 4. Test the complete local topology
within that budget; deployment, public push and live migrations remain separate
authorized actions. Lab 10 submission preparation belongs to Keenan later.
Complete C before calling the live goal achieved.

**Approved configuration:** use the existing `DEFAULT_SETTINGS` from
`gruk/auction/contracts.py` unchanged: Hard NPCs, crowd scaling, NPC round
funding, patron visits, crowd throws, 20-second bidding with five-second late-bid
extension and a 40-second cap. The first arrival starts the room automatically;
nine regular lots lead to the Astral Prism finale. After it closes the shop,
refreshing and entering again starts a fresh run. No manual class-start procedure
or new preset is needed.

Customers must register, enter, bid against customers and the seven NPCs, receive
the correct saved result and private Loot/deed, and return after logout or restart
without duplicate charges, credits or awards. Preserve host controls, NPC funding
and Karr counters, patron recovery, room lifecycle, shared speech and every agreed
special-item behavior. Retain current artwork and voices. Fix demonstrated demo
blockers while leaving broad graphics/code optimization for the user's later pass.

**Planning checkpoints:** target A and B plus consolidated review on December 6,
and approved live release on December 7, leaving December 8 for the
class demo. These are planning targets, not completion claims. The demo's exact
time is still unspecified. If a checkpoint is at risk, report the specific failed
gate, remaining work and a concrete recovery or scope decision; do not silently
drop agreed behavior, lower capacity, spend money or bypass approval. Prepare the
tested local fallback before the release checkpoint.

| Gate | Completion evidence | Current status |
| --- | --- | --- |
| A. Complete local candidate | All agreed behavior runs against disposable SQL in the production topology, including patron recovery, durable item presentation and background deed rendering. Existing shop/account flows remain correct. All ten items, customer/NPC wins, unsold/vanished outcomes, private Loot/deeds, host actions and restart/reconnect pass. | Current release: 398 Python tests, 36 JavaScript tests, packaging and SQL production startup/HTTP checks passed. Desktop/mobile quick-account, claiming, race appearance and lock/reduced-motion browser checks passed. Earlier recovery and browser evidence is distinguished below. |
| B. Verified demo capacity and review package | The same candidate passes the measurable acceptance table below, 35-browser identity/limit scenarios, the normal one-minute 100-customer workload (50 selectable) and production activation/startup checks. Provide exact source/image identity, SQL walkthrough, private demo access, fallback and unresolved human decisions. Database backup/restoration is optional. | An earlier image passed the normal 100-customer workload and winner-popup check with 0 ms observed wait. That load trial was not repeated for this cleanup. The current release passed SQL, startup/recovery and two-customer public checks; the presentation laptop remains a separate check. |
| C. Approved live release | After manual review and separately authorized release actions, deploy the exact verified image using the disposable-data demo path. Verify shop regression and two real customer entry/bid/settlement/private Loot/deed/reconnect flows through normal `gruk.bid` HTTPS/DNS and the actual tunnel; confirm scheduler/renderer health and host resources. | Complete December 5: schema 19 and tested image deployed without backup/reset; all services healthy with resource caps. Public quick signup, two-customer bids, one charge, ready-at-opening deed, private Loot/PNG, guest password claiming/relogin, reconnect, shop and private Gruk login passed. Public 100-user load and the presentation laptop are not established by this check. |

Track each requirement as **implemented**, **verified for a named environment**,
or **blocked by a named dependency**, with its test/log/image evidence. A passing
test count, an implemented feature or a successful rehearsal cannot substitute
for another gate. Retain the full scope until the user explicitly revises it.

Keep Flask, SQL Server, explicit parameterized queries and short transactions.
Use the current catalogue, policy helpers, artwork and browser presentation.
Preserve the fifteen active shop products and fourteen history-only products.
The catalogue remains at ten items and Gruk bids manually; neither an item-count
expansion nor automatic Gruk bidding is planned. Real payments and other optional
shop enhancements are outside this release. Course credit still needs
the separate TA agreement described in [Lab 10 TODO](lab10-todo.md).

This plan authorizes no deployment or working-database migration. Implementation
can prepare and verify the complete release on disposable data; public push,
commit and live activation follow the user's explicit authorization. Deployment
approval must identify the exact tested image, setup/migration and failure path.
Class-demo records are disposable: use `--skip-backup` and permit a deliberate
maintenance reset when needed. Backup/restoration is outside the required scope.
Do not automatically reset after a failure or use reset to hide auction bugs.

### Autonomous preparation and manual review

Reviewing this plan does not start implementation. When implementation resumes,
carry the authorized local work through gates A and B before asking
for a consolidated manual review. Milestone evidence is a technical gate, not a
request for user approval after each feature. Fix failures and rerun affected
checks; continue independent work while a dependency is blocked. Do not enable
unverified controls or mark an incomplete milestone passed.

The agreed SQL features, migrations and application integration are implemented.
Keenan owns the auction and reviews/understands its SQL; Codex assists with the
remaining verification, demonstrated fixes and repository cleanup. References to
the SQL handoff describe contracts and review responsibility, not missing bodies.
Preserve accurate contribution attribution.

Use the existing ten items, selected artwork/voices, policy helpers and documented
defaults. Resolve routine schema names, queries, indexes, fixture design and
packaging locally, with tests and updated architecture guidance. Keep changes
reviewable on the feature branch and commit when the user requests a checkpoint.
Do not request new design,
dialogue or tuning approval merely to connect already prepared behavior.

Browser inspection is implementation work: exercise separate customer/host
sessions, keyboard controls, short viewports, mute, reduced motion and reconnects
using disposable accounts. Automate repeatable functional checks and inspect
rendered output before presenting it. Human listening and preference checks can
wait until the integrated experience is ready; retain the selected performances
while those checks are pending.

| Manual decision | Prepare before asking | Does it block local implementation? |
| --- | --- | --- |
| Keenan's SQL and functional review | Working local candidate, transaction/lock/rollback explanation, migration preservation evidence, test results and a short two-customer demonstration. | No routine intermediate approval; review the integrated candidate before release. |
| Final appearance, voices and mix | All ten item outcomes, deed variants and a repeatable audition through the existing Voice review controls, including Ronni's five new lines and crowd levels at 7/25/50/100. | No; technical timing, cancellation and fallback checks proceed with the selected assets. Subjective approval remains pending. |
| TA credit and student contributions | Proposed bidding/settlement feature descriptions, code references and demonstration evidence from Lab 10 TODO. | Not a technical dependency. Seek TA agreement early because course-credit risk remains; do not contact anyone without explicit instruction. |
| Commit, public push, working-database migration and deployment | Reviewed diff and checks, then the exact image-verified release, setup/schema upgrade and failure procedure. Backups are optional for disposable demo data. | These actions require explicit authorization; disposable development and rehearsals can finish first. Permission for one action does not imply the others. |

Ask earlier only for a decision that changes agreed behavior or scope, spends
money, lowers the capacity target, replaces approved creative work, or requires
access/authorization that is genuinely missing. State the concrete blocked action
and continue unaffected work. Test failures, routine SQL choices and pending
listening review are not reasons to hand unfinished implementation back to the user.

### Current verification evidence

The deployed application source is `6401435cedf260e68318ff8c62cac0caa56913bb`, schema 19.
Its exact image passed **398 Python tests**, **36 JavaScript tests**, packaging
and production activation/startup/HTTP checks, including the catalogue import.
Coverage includes shared-network identity/limits, settlement/concurrency, immutable
ownership, deed designs, finale queueing, unsold fallback, session closure and
stale-visit rejection. The approved ten-lot run ends with Astral Prism.
No migration or database reset was needed.

The deployed optimization retains original PNGs and
supplies 121 browser copies totaling 26.8 MB instead of 202.9 MB. The original lit
auction background remains pixel-identical at 1672×941. Textures and sprite sheets
retain their dimensions; audience sprites fit 768px, Gruk poses 512px and icons
256px. The 45 matching dark character sprites total 1.93 MB. The separate dark
room and unlit lantern total 145 KB and load only for the Prism round.
Gruk's two entrance poses gate readiness; the rest warm in low-priority pairs.
Crowd layout is retained across unchanged polls; animation uses bounded transforms
rather than per-frame layout.

The built image passed six static/artwork checks and 36 JavaScript checks. Local
cold-cache artwork bodies fell from 19.7 to 6.5 MB for the shop and from 34.1 to
6.7 MB for the auction. With 100 visual characters, the decoded RGBA estimate for
26 unique crowd sprites fell from 163.5 to 61.3 MB. The ten-second headless sample
had p95 10.1 ms frame intervals and none above 50 ms. Shop and crowd screenshots
were inspected at 1400×900 and a 1280×720 viewport with 150% display scaling;
no broken images or obvious quality loss appeared. This is local graphics evidence,
not a new SQL capacity trial or a presentation-laptop guarantee.

The optimized local production browser finale passed with 100 preview audience characters:
plates open and collapse into the sphere, the displayed name changes while the
deed stays Astral Prism, lights extinguish, Gruk hides and the audience exits.
Late arrival, reduced motion, reloading during evacuation and one-visit shop
closure/restoration passed with no JavaScript errors. The desktop sample had
1561 frame intervals, p95 10.1 ms and 6 intervals above 50 ms; this is a local
diagnostic with screenshots and a second tab, not a laptop FPS guarantee.

The preceding **100-customer, 60-second** local capacity check passed on the four-CPU
production topology: state p95 59.9 ms, no missed polls or heartbeats, unavailable
states, failed scheduler ticks or missing update observations. The real winner's
WebP was ready 1.87 seconds before popup opening (**0 ms observed wait**). Three
staggered Loot galleries and PNG exports also passed. This short sample includes
one completed sale, not the complete rotation or public classroom network.

Actual public DNS/HTTPS and Chrome verified the new controls/assets, private Gruk
login, damaged-shop reveal and full shop. SQL confirmed the approved settings,
ten enabled lots ending in Prism, the revised dialogue and disabled BFG.
Continuous finale audio, mute/resume and delayed aftermath artwork also passed
locally. The full finale was deliberately exercised only locally.
See [hosting](hosting.md) for the live image/release and evidence paths. Capacity
evidence is under `tmp/auction-capacity-prism-*`; browser finale results are in
`tmp/prism-browser-result.json`. Presentation-laptop and classroom checks remain.

Earlier verification of `025e5872a154d6b7e13dd3b914ee2d8bfc80e560` established
broken-release rejection, compatible-image recovery, explicit rollback and backup
restoration with matching table digests. Those optional recovery drills were not
repeated for this update. Its **14 local HTTPS browser cases** covered
real competing bids and one winner charge, pending images across
worker restarts, ownership isolation, keyboard/text fallback, reconnect, Loot
and reduced motion. The PNG regression forces five busy replies before a successful
download. There were no JavaScript errors. The 512-pixel previews were visually
inspected in the actual Loot gallery; all nine full-size PNG designs preserve
their original pixels and metadata.

The optimized renderer compiles public stationery during the image build and
uses three bounded reusable children. Private ownership stays in SQL, image
publication is atomic, and duplicate requests share one job. Cold history is
seeded after presence setup so account setup cannot quietly warm the gallery.
Previews and PNG requests allow six bounded attempts; full-page images allow
four. The existing rate limits, cancellation and ownership checks remain active.
See [architecture](architecture.md#dynamic-ownership-deeds) for implementation.

The **normal 100-customer, 60-second release profile passed** on that earlier image
(`025e5872a154d6b7e13dd3b914ee2d8bfc80e560`); it was not repeated for this update:
state/bid p95 **88/54 ms**, maximum accepted-update delay **1,006 ms**, preview
preparation p95 **2.30 seconds**, PNG preparation p95 **1.25 seconds**, and successful
preview-response p95 **78 ms**. Three customers opened existing Loot at 15-second
intervals and downloaded one PNG each; the actual human winner's preview also
returned successfully. There were no missed polls/heartbeats, missing accepted
updates, ordinary API errors or image failures. All services remained healthy
without OOM kills or restarts. Mean CPU was **26.9%** of the four-CPU budget;
scheduler tick p95 was **59 ms**. Across all 125 observer snapshots, p95 maximum
lock wait was **5 ms**; the positive-wait-only tail reached 834 ms, which is a
different conditional population and not a per-transaction latency distribution.
Evidence is under `tmp/auction-capacity-normal-*`; the generated fixture was removed.
The current public two-customer checks do not establish 100-user public capacity.

**Mandatory release performance check: winner popup readiness.** The
2.30-second figure above combines gallery and winner preview preparation; it is
not popup-open-to-image-visible latency. The server queues a new award's preview
at settlement, and the browser currently preloads it one second before the results
phase, during the preceding celebration. The default normal release workload now
uses 99 simulated customers and one real winning browser to verify that head start.

Use one focused, approximately one-minute check with 100 active customer sessions
and a real browser as the winning customer. Measure whether the WebP is decoded
and visible when the popup opens; otherwise require **less than 500 ms from popup
opening to image visibility** for each observed win. Use a newly settled award,
and let the winning browser perform its own preload rather than fetching that
award first through the HTTP probe. Record the popup-open and image-visible
timestamps and readiness at opening separately from queue, HTTP and PNG timings.
A single observed win is a sample, not a p95 claim. A missing popup/image, browser
error or delay of 500 ms or more fails the release check. If it misses, prioritize preview preparation/preloading over optional
gallery stress tuning. Preserve the six-second results interval and settlement
correctness; do not hide a delay by extending the intermission.

The one-minute check passed on the verified image: **0 ms observed wait** at popup
opening, with the WebP already decoded **1.79 seconds earlier**. A normal-motion
Edge browser won through the actual bid controls; the HTTP helper did not fetch
that award first. The screenshot confirms the full deed was visible. Polling,
accepted-update and ordinary-request checks also passed. Timing is sampled at
browser animation frames, not an exact physical display timestamp. Evidence is
`tmp/auction-capacity-winner-gruk-auction-check-ff1b1243b2ff.json` and its `.png`,
plus `tmp/auction-capacity-popup-browser-*`. This verifies one local sample;
repeat the winner flow through the public site after deployment.

The final runtime change extends the bounded PNG retry window. The user approved
**one-minute** final checks at 50 and 100 customers; longer repeated trials are
not required for this fix. Each includes 35 simultaneous galleries, 144 cold
saved deeds, duplicate exports, a noisy downloader and a warm reopen at 45 seconds.

| One-minute check | 50 customers | 100 customers | Target |
| --- | ---: | ---: | ---: |
| State response p95 | 43 ms | 545 ms | <1,000 ms |
| Bid response p95 | 407 ms | 40 ms | <1,000 ms |
| Maximum accepted-update delay | 1,039 ms | 1,638 ms | <=2,000 ms |
| Cold preview p95, including gallery queue | 7.46 s | 9.99 s | <10 s |
| PNG p95, including preparation | 8.69 s | 13.46 s | <15 s |
| Successful preview response p95, cold and warm | 294 ms | 653 ms | <1,000 ms |
| Average combined CPU / four-CPU budget | 24.2% | 51.0% | <85% |
| Scheduler tick p95 | 35 ms | 226 ms | <500 ms |

Both runs delivered all 140 normal previews and 35 normal PNGs, followed by all
140 warm preview requests. No polls, heartbeats, accepted updates, ordinary API
requests or normal image requests failed. Services stayed healthy without OOM
kills or restarts. The queue drained; final SQL contained only ready jobs.
At 100 customers, the oldest observed outstanding job was 9.54 seconds.

The 100-customer probe originally exited nonzero solely because it required the
deliberately noisy downloader to receive a PNG after spending its minute's rate
allowance. Expected 429s on that lane are not an ordinary-customer failure. The
probe now requires all 35 normal downloads; saved raw results were reevaluated
without another trial. Original logs remain intact alongside
`tmp/auction-capacity-png-final-evaluation.json` and the service/SQL summaries.

**Optional stress findings:** these recorded runs used the deliberately heavy
35-gallery workload, not the current normal release profile. The user has removed
that burst from the default release gate while retaining it as a diagnostic.
The 100-customer cold-preview p95 has almost no
margin below ten seconds. Sampled maximum SQL lock wait across all 125 snapshots
had p95 **291 ms**, above the plan's **250-ms** target; restricting the population
to snapshots with a wait gives 687 ms. No lock timeout or transaction error
occurred. These are sampled waits, not exact per-transaction distributions.
Retain these findings without treating stress-only timing misses as blockers for
the normal class demo. Normal traffic must still meet its response/image targets
and have no ordinary errors, lost updates, stalled rounds or duplicate charges.
Do not repeat long trials without a specific unresolved stability question.

The full suite includes both 35-browser shared-IP identity/limit scenarios,
concurrent bids and settlement, stale-worker fencing, queue bounds, all ten items,
NPC outcomes, patron credits, ownership, rollback and migration preservation.
Growing from 30 to 300 saved grants creates 30,000 audit rows while customer
polling stays at three driver calls/111 returned rows and administrator polling
at five calls/249 rows. This is bounded adjustment-history evidence, not every
possible history-growth case. Native ODBC memory regressions remain in the suite.

The unchanged backend's watchdog was verified on predecessor image
`sha256:77718d5c001a71207b14efba1358a8b896a7cbb166f6b6ca241f3ccd78c4e307`.
Freezing the actual scheduler child with SIGSTOP triggered automatic Docker
recovery in **41.7 seconds**, including health-check observation. Bids were blocked
while health was stale; the saved five-ear bid produced one award and one charge.
A 15-second SQL pause recovered without another charge, and manual pause remained
set. The final image changes only the browser's PNG retry bound; it has also passed
the complete release/recovery rehearsal. A watchdog does not repair invalid
financial data or a host outage.

Capacity services share local CPUs 0-3 and the production memory ceilings. A
64-MiB read-only telemetry helper uses part of the absent tunnel reservation.
One-minute checks cover the burst and warm reopen, not long-duration stability
or a complete ten-item cycle. Local CPU limits cannot reproduce DigitalOcean
shared-CPU contention or classroom network latency. Public DNS/tunnel acceptance
and actual presentation-laptop graphics remain separate checks. The user will
test their laptop later; Lab 10 submission preparation remains their later task.
The local fallback needs Docker with four logical CPUs/8 GB and Node; availability
on the presentation machine has not been established.

### Remaining engineering work

| Order | Work | Completion evidence |
| --- | --- | --- |
| 1 | User's later presentation-device and graphics pass | Verify the actual laptop, classroom network and usable fallback; prepare Lab 10 submission separately. The live release and public functional checks are complete. |

Reusable helpers live in `scripts/`. The local demo and release preparation use
production SQL mode with restricted workers. Use the verified image above for
review and release; documentation/test-tool changes need no runtime rebuild.

Keep Flask, explicit SQL and short transactions. Do not reopen completed feature
design or add infrastructure without a demonstrated need. The four-CPU/8-GB host
upgrade is complete and the production resource limits are applied to the live
services. Broader graphics/code optimization remains the user's later
pass. Preserve automatic start, the ten-item run through Astral Prism and existing artwork.

### Schema decisions for implementation

Use these decisions without reopening approved behavior. Record the concrete
keys, constraints and URL mapping in architecture before writing the upgrade;
verify them on disposable databases rather than requiring a separate design
approval. Escalate a genuine conflict with data preservation or agreed behavior.

- Keep existing customer/event identity and historical round IDs. Add separate
  event-scoped NPC records rather than customer logins. Use explicit checked
  customer/NPC alternatives and foreign keys for bids and winners; prevent a
  browser from impersonating an internal NPC operation.
- Keep one authoritative settlement per round. Use an award record for sold
  ownership and host gifts, linked uniquely to a sold round when applicable;
  vanished receipts remain non-owning results. Preserve existing winnings URLs
  through an explicit identifier mapping and backfill existing sold ownership
  without charging again. No fabricated bid for a gift.
- Reuse audited adjustment batches/rows for admin grants, NPC funding and patron
  credits. Record source, operation/request identity, recipients and before/after
  balances. System credits reference their real round/decision, not an invented
  administrator. Persist both granted and skipped/cancelled patron decisions.
- Store identity, money, deadlines, eligibility and operation status in typed
  columns with checks/keys. Small bounded JSON is for content/settings/cosmetic
  snapshots. Rendering and audio never run while financial locks are held.
- Treat migration 10 as immutable once applied. Add later schema changes through
  the existing migration mechanism; never add migration versions for new images,
  dialogue or tuning. Detect partial/unknown schemas and stop without resetting.
- Make the API contract and fixture contract explicit, including queued operation
  status, public versus caller-only fields and stable IDs. Resolve the planned
  `advance_round` contract versus the current internal `advance` helper without
  adding an unused abstraction solely to match old prose.

### Failure and production rules

Use one independently supervised scheduler process in the existing app image,
with SQL-owned deadlines, heartbeat and idempotent operations. Do not launch a
scheduler inside each Gunicorn worker. SQL guards must make accidental duplicate
processes safe. On restart, settle an expired current round once, skip expired NPC
opportunities and give the next lot a full window; never extend the expired lot
or run a burst of missed bids. No browser is required for recovery.

Publish scheduler health through shared state, not an in-memory web-worker flag.
If the scheduler is stale, hold new auction mutations and show an unavailable
status; keep the shop available when its own dependencies are healthy. Distinguish
retryable connection/deadlock failures from invalid state needing intervention.
Use bounded retries with the same operation identity; never retry a money change
under a fresh ID. A settlement failure blocks advancement and successful-result
presentation until the original operation commits.

Use a separate bounded deed renderer because image work must not occupy bidding
workers. Store jobs in SQL and artifacts in a private shared volume; authorize
every cached response, atomically publish completed files and recover expired job
leases. Preview/display/PNG are distinct variants. Limit queue, concurrency and
disk growth from measured load. No external broker, ORM or new platform is needed.

Extend restricted runtime grants only for the actual queries; the renderer must
not receive balance or account-role write privileges. Keep setup/admin credentials
out of web and background processes. Preserve the existing private networks,
tunnel-only proxy trust, non-root/read-only runtime and disabled public reset.
Production startup and health must validate the auction schema, permissions and
scheduler readiness as well as the existing shop, without creating sample wins.

Every credit/debit, accepted bid, settlement and queued control has a durable
identity and atomic state transition. Test both rollback before commit and loss of
the HTTP response after commit. Reads are bounded and side-effect free. Inspect
the current room-wide lock and polling/heartbeat query cost under load before
changing isolation or raising timeouts; preserve one consistent lock order.

### Release gates and safe activation

The nine original handoff scenarios now run with a concrete SQL fixture, including
queued adjustments. They do not establish completion of the remaining features.
Gift and immutable-award scenarios now cover SQL rollback, ownership and restart.
Add funding, patron, Karr and render-job tests alongside their implementation.
Cover real process restarts and multiple connections, not
only Python module reloads. Run migrations and destructive fault injection only
against disposable data. Repeat the 35-browser ownership/limit checks after
identity or limiter changes.

Run 100 customer sessions by default (50 is selectable), plus the host and seven server-side NPCs using
production limits and the intended worker configuration. The user prefers
one-minute local checkpoints; use longer runs only for a specific unresolved
stability concern or an explicit request. Retain separate complete ten-item
functional coverage; one minute does not finish the lineup or prove a long soak.
Require p95 state/bid responses under one second,
accepted state visible within two seconds, and no unexpected 429/5xx responses
under ordinary traffic. Include cold/warm deeds, noisy clients, last-second bids,
multiple tabs, cookie churn and reconnects. See the full
[classroom acceptance](#classroom-traffic-and-acceptance) matrix. If capacity fails,
fix the measured bottleneck or agree a lower advertised capacity before release;
do not silently lower this goal's 100-customer target.

Retain the bounded guard before SQL, add shared action allowances where needed,
and treat polling, presence and expensive exports separately. Current ceilings
are not sufficient evidence for this traffic; measure lock waits, query rate,
memory, latency, errors, scheduler lag and renderer backlog. Logs/diagnostics must
omit credentials, raw cookies and private patron details from public responses.

Use these additional gate-B thresholds, fixed before final measurement. Evaluate
both 50 and 100 customers on the same complete candidate; short integration probes
are diagnostics only. Keep raw measurements and any failure visible.

| Measurement | Acceptance threshold |
| --- | --- |
| Combined server resources | Enforce at most 4 CPUs across SQL/web/scheduler/renderer/tunnel. Steady mean CPU below 85% of that budget; combined service ceilings total 6,528 MiB, leaving about 1.6 GiB of an 8-GiB host outside those ceilings. No OOM kill or unexplained service restart. Verify actual host headroom separately. |
| Scheduler | p95 tick duration below 500 ms and ordinary-traffic heartbeat gaps below 2 seconds; no stale-health interruption. Due actions start within 1 second of their saved due time at p95, with no replay burst after restart. |
| SQL | No ordinary-traffic lock timeout or transaction error; p95 observed lock wait below 250 ms. Record statements/second and statements per state/action. Tenfold saved-history growth must not raise per-poll query count or returned rows by more than 10%, using the same active roster. |
| Deeds | Warm preview p95 below 1 second; cold preview p95 below 10 seconds; PNG p95 below 15 seconds, including queue time. Oldest ordinary queued job below 30 seconds and backlog drains within 60 seconds after a burst. No duplicate render job or unbounded disk growth. |
| Winner popup (release priority) | At 100 active customers, the newly won WebP should already be decoded and visible when its popup opens; any observed delay must be below 500 ms. Measure the real browser separately from gallery preparation and PNG export, without prewarming the award through another client. Keep the six-second results interval. |
| Demo laptop | Normal-motion auction averages at least 30 frames/second, p95 frame interval below 50 ms, and p95 local input feedback below 200 ms through bids and special effects. Check reduced motion, muted audio and hidden-tab/reconnect separately. Server latency and browser rendering results are separate evidence. |

If an initial limit allocation is too tight, redistribute the existing combined
budget and repeat the affected measurement. A paid resize requires the user's
approval and a new capacity run; do not quietly relax acceptance thresholds.

Inspect the actual live schema/revision read-only early if access is available
within the task's authorization. If unavailable, continue local work against
known supported versions; do not guess the live baseline or claim its upgrade
verified. Before activation, also verify available disk/resources and environment
configuration without exposing secrets. No backup destination is required.

Local acceptance does not require an unauthorized commit. Identify the candidate
by its base revision, exact source manifest (including intended untracked files)
and built image ID; exclude secrets and unrelated user changes. Rehearse the
forward migration, restricted production startup and HTTP flow on disposable
containers using [hosting](hosting.md#release-an-update). Backup restoration
drills are optional and need not be repeated for the class demo.
After review and commit authorization, build and verify the final committed
release with the existing release checks; deploy that same tested image. Record
its revision, image identity and schema version. Changed code, assets or build
inputs invalidate the corresponding candidate evidence and need fresh checks.

### Package for consolidated manual review

Prepare this from the implemented candidate, without publishing it or committing
automatically. Keep current instructions in the existing README/architecture/
hosting documents; keep disposable logs and screenshots in `tmp/` and preserve
useful review/recovery evidence under `Z:\backup\grukdemo` as required by project
instructions. Do not create another chronological status document.

- A reproducible local startup and short walkthrough using two customers and
  Gruk on disposable SQL, covering entry, competing bids, ordinary/unsold/vanished
  results, Loot/deeds, host controls and restart/reconnect. Supply private demo
  access separately from tracked documentation and logs.
- The candidate identity, schema/upgrade paths, tested commands and results,
  measured 50/100-customer performance, restart and failure-handling evidence, and
  an explicit list of failed, skipped or unrun checks. Distinguish real browser
  checks, synthetic load and public DNS/tunnel checks.
- A concise SQL walkthrough: identity and foreign keys, lock order, deadline
  validation, receipt retries, settlement/credit atomicity, immutable ownership
  and renderer permissions. Keenan must be able to explain the submitted work.
- Prepared visual/audio review cases and screenshots, including all ten item
  outcomes, nine collectible deeds, short viewports and accessibility fallbacks.
  Identify subjective choices still awaiting approval without calling them bugs.
- The proposed release steps, expected outage, exact migration and failure/reset
  path, plus the remaining human decisions. If live access is unavailable, list
  the missing preflight evidence rather than claiming deployment readiness.

The stopping point is **ready for manual review**, not **live goal complete**.
Reach it only when required local implementation and verification are complete;
otherwise report the specific unresolved dependency and completed independent
work. A green basic suite or a working rehearsal alone does not reach this point.

### Deployment and recovery approval

The deployment approval describes outage expectations, exact image, setup/migration
and failure path. Demo publishing uses `--skip-backup`; backups and off-server
copies are optional. Stop tunnel, web and auction background writers before
migration. Release tooling includes scheduler and renderer services. Do not let an old scheduler write
against a new schema. Restore service only after candidate health and internal
smoke checks succeed, then verify the normal public hostname from a browser.

Code rollback is allowed only for a compatible schema. After a schema-changing
failure, hold access and background writes for a forward fix or deliberate demo
reset. Reset discards accounts, orders, balances and winnings; it is a maintenance
choice, never automatic watchdog behavior. Auction recovery during the running
demo must preserve settlement correctness and must not implicitly refill funds.

For classroom use, retain automatic start on the first eligible arrival. Astral
Prism ends the run and returns viewers to the shuttered shop. A deliberate fresh
entry starts another run; stale tabs cannot restart it. An explicit host pause
still requires Resume and is not a registration step.
Provide a tested local fallback and a concise pause/recovery walkthrough. Finish
the private marker credentials, screenshots and clean-install submission rehearsal
in [Lab 10 TODO](lab10-todo.md); document significant assistance accurately in
[Provenance](PROVENANCE.md). The live goal is complete only after authorized
deployment and successful public verification, not when a local suite is green.
