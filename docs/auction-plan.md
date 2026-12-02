# Auction plan

The approved local room and entrance extend Gruk's Glorious Gear using Flask, SQL
Server and the existing browser stack. Preserve the working shop. The primary
classroom flow uses individual customer accounts for purchases and auction
participation. Shared Grog login is disabled while its historical records remain. Target 50–100
classmates on laptops, with one lot at a time and 15-second bidding windows.
Each guest's accepted dialogue answer determines their random starting balance:
Dozens gives 40-60 ears, Hundreds 200-400, and Lost count 400-1000, inclusive.
This replaces the fixed 100-ear allowance.

**Implemented locally:** Gruk conversation, moderated registration/sign-in, SQL account/event
participation, shutter/footstep transition, the approved room, four swinging
lanterns, two brazier flames, the centered bidding-bar waiting state and the stylized audience: seven named NPCs plus the current visitor, with
Gruk behind the desk. Artwork and seats support 100 guests once multiplayer is built. **Future work:** displayed
items, live bidding, settlement and multiplayer. The public release predates
the atmospheric room; see [hosting](hosting.md) for its verification scope.

Use [architecture](architecture.md) for code, database and security conventions.
This plan records current and agreed future behavior; previous branch milestones
and test chronology are preserved in Git.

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

All preset choices use the existing conversation area in place of the products. This includes the Yes/No question and the elf-count answers. Gruk continues to speak through his existing bubble. **Only registration/sign-in opens a popup dialog; signed-in customers skip it.** Center it horizontally and as close to the viewport center as possible while keeping the entire speech bubble visible above it. The backdrop is lightly shaded. The popup contains neutral form labels and validation feedback; all visible Gruk dialogue stays in his original bubble. Focus is contained in the popup, with an invisible live announcement of Gruk's line for screen readers.

| Step | Gruk and the visitor | Result |
| --- | --- | --- |
| Request | Visitor selects **Show me the good stuff.** | Gruk asks **You not an elf, are you?** Show **Yes** and **No** in the product-area dialogue menu. |
| Elf answer | Visitor selects **Yes**. | Gruk shutters the shop until reload. Do not grant entry. |
| Elf answer | Visitor selects **No**. | Gruk asks how many elves the visitor has killed. Replace the choices with several preset count answers. |
| Elf count | Visitor selects **None** or **A few**. | Gruk shutters the shop until reload. **A few** receives **Not worth Gruk time.** |
| Elf count | Visitor selects **Dozens**, **Hundreds** or **Lost count**. | If signed out, Gruk asks for the visitor's name and opens registration/sign-in. Signed-in customers continue immediately using their username. |
| Name submission | Server detects prohibited language. | Reject the name and shutter the shop until reload. Never publish the rejected name. |
| Name submission | Server accepts the name. | Save the participant identity and a random starting-ear allocation for their count answer, then Gruk says the visitor looks trustworthy. Remove the navigation lock board and reveal **Auction**. Two seconds after the board falls away, automatically start the shutter and entrance sequence. |

Implemented count choices run from highest to lowest: **Lost count**, **Hundreds**, **Dozens**, **A few**, then **None**. This is fantasy character dialogue, not a real-world profile statistic. The top three choices proceed to account-backed entry:

| Answer | Gruk's reply | Starting ears |
| --- | --- | --- |
| Lost count | Gruk impressed! What's your name? | 400-1000 |
| Hundreds | Amazing! What's your name? | 200-400 |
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
- The expanded blocker checks explicit common spellings such as `fack`/`fuk`/`phuck`, selected inflections, and recognizable compound insults such as `fackface` and `shithead`. It handles separators, added repeated letters, common lookalikes and numeric handle decorations. Short roots are not blocked indiscriminately inside ordinary names, and no fuzzy or phonetic similarity matching is used. Checks apply when a name is submitted; previously accepted sessions are not retroactively renamed or revoked. Tools → Reset Gruk dialogue allows testing a fresh submission.
- A case-insensitive unique username identifies the public name. SQL relationships use customerId and eventId; the username alone never authenticates a visitor.
- Room requests verify the active signed-in customer and current SQL participation independently of the visual lock. Future bidding must additionally validate SQL funds, timing and eligibility.
- Use the accepted name consistently above the participant's crowd position, beside their bids, and in results. Show their latest accepted bid at their position only after they have placed one. Distinguish that personal latest bid from the current leading bid.
- Preserve participant identity and assigned position on reconnect. Render names as escaped text, never executable markup.

## Locked navigation and shutter behavior

- Cover the **Auction** navigation item with a small wooden board bearing a **closed-padlock icon**. This replaces the question-mark design.
- Clicking the board before acceptance makes Gruk say **Not sure Gruk trust you yet.** Preserve the return-to-shop behavior for links from other pages.
- Only after the server accepts the display name does the board **fall away**, revealing **Auction**. Use a noticeable short pulse, slight scale/pop and gold glow to draw attention to the revealed link. Reduced-motion mode reveals it directly with a strong static highlight.
- Successful account-backed entry automatically starts the transition two seconds after the 850 ms board reveal (2.85 seconds total). Reduced motion reveals the link immediately and waits two seconds. Clicking **Auction** can start entry sooner; cancel the pending timer to avoid duplicate transitions. Reloading an already-unlocked shop does not automatically enter. Pause dialogue choices during the pending entry; Tools and mute remain available.
- **Rejection shutter:** close the wooden shop shutter and prevent further shop interaction for that visit, including activating controls beneath the shutter. Keep a clear reload instruction. Reload restores the shop and permits a fresh attempt; rejection is not a permanent account ban and never grants auction access.
- **Entry shutter:** after the automatic entry delay or an accepted visitor's **Auction** click, close the shutter, fade the screen to black, play heavy footsteps descending stairs, and load/reveal the auction page.
- The shutter is a rigid sliding timber panel: plain, square-ended iron bands reinforce it, and the top retracts behind the header. Build the bands and bolts in CSS using the same top origin and 64 px pitch as the board seams, with one bolt centered on each board. Use dark metal, subdued highlights and tight contact shadows. The bands extend beneath the thick timber bottom rail; the forged pull handle sits above it. Both pivot hinges and pointed strap artwork are superseded. Visible side guide rails were removed to keep the open storefront clear; the wooden posts frame the opening. The header slot stays fixed while the panel moves.
- Include keyboard-accessible dialogs and controls, a transition skip/reduced-motion path, captions and mute controls. Audio and animation must not decide access or delay committed auction state. Handle navigation/loading failures with a usable retry or return path.

Both shutter paths and the lock-board reveal are implemented. The entrance ends at the atmospheric `/auction` room, with shared navigation back to the shop. The account username appears in the accessible page description and crowd. Footsteps are synthesized with Web Audio, with mute preference saved locally; Gruk voice lines remain future work.

Shutter closure uses Keenan's combined Pixabay sound effect, credited separately in [Provenance](PROVENANCE.md). Preload the sound and unlock Web Audio within a user gesture. Use one closure routine for rejection and entry: descend for 1.915 seconds to meet the measured impact onset, then let the recording decay. Preserve the 1.7-second reading pause before a rejection closure. Auction entry holds the closed shutter briefly before fading to black; footsteps start after the shutter recording ends. A persistent sound control is available before closure and during rejection, with the same mute preference as the transition control. Reduced motion closes instantly and plays only the impact and tail. Missing or blocked audio never prevents closure or navigation; skipping stops the remaining sound.

## Loot and account scope

Login links to Register. Registration requires no email or address; checkout asks
for missing fictional shipping details. Loot replaces Orders, with Purchases and
Auction winnings sections. Each acquired product with available artwork has a
thumbnail and direct image download. The server checks ownership; original local
artwork is preferred, with database-image fallback. Winnings remain honestly empty
until settlement exists. The future winner popup uses the same download behavior.
Multiple accounts can obtain separate allowances; password recovery is administrator
assisted rather than a self-service feature. These are class-demo limitations.

## Planned participants and items

- Use a **rectangular** room with clearly defined attendee positions, a central aisle and Gruk's auction stage. Circular amphitheatre concepts are superseded.
- The room should feel like a large, secret high-fantasy black market. Gruk is the announcer. Attendees are shady cloaked trolls, ogres, orcs, horned tieflings and humanoid dragonborn. The distinctive elf wears a black hood with only a small purple ear tip visible. Match mockup 19's continuous benches, shadowy audience and perspective; keep horns and clothing anatomically consistent.
- Keep an always-present cast of approximately seven NPCs with predetermined names, races, appearances and stable seats. Spread them across both banks, bench widths and the full room depth, including the foreground. They submit easily beaten low offers, rather than competing aggressively with students.
- Every attendee has a stable race, with matching name colour. Use mockup 19's varied crowd: broad ogres, tall trolls, orcs, horned tieflings, dragonborn and occasional hooded elves. Larger characters reserve more bench width; do not enlarge artwork into a neighbour's seat. Race also appears as text in the attendee list.
- In the two rows nearest the stage, reserve the centre-facing seats for small goblins or similarly small creatures so they do not obscure Gruk, the desk or the item. Mix other races, including larger figures, into the outer ends. The prototype protects the central x=620..1080 sightline with separate seating zones. All names, including goblins, appear above heads rather than on bench rails. Morg is a goblin.
- Each joining guest adds an audience character at a stable bench position, with their accepted name above their head. Keep seat assignment and appearance consistent across browsers and reconnects. Plan capacity for 100 guests in addition to the NPCs.
- Reuse guest artwork as attendance grows; each guest still has a distinct identity and position. Scale figures by row depth and layer them behind the appropriate bench foreground. Generate one properly seated character and a bench mask before producing the full cast.
- Keep labels as HTML text, separate from the artwork. Idle names are subdued. On an accepted bid, show the amount beside the bidder's name and make that label more opaque and place it above non-bidding labels. Highlight the leading bidder distinctly; a participant's older bid must not look like the current highest offer.
- Proposed crowded-room behavior: stagger labels into nearby free space with short pointers, prioritizing the current visitor, leader and recent bidders. Avoid overlap between high-priority bid labels. A searchable or scrollable Bidders list gives access to everyone when all names cannot remain readable at once. Test with 7, 25, 50 and 100 guests before finalizing the rule.
- Rotate a catalogue of 12 high-fantasy rarities, including powerful grimoires and nightmare gem hearts. Keep the auction catalogue distinct from ordinary shop products. Show only the current item name, not a lot number, cycle counter or "3 of 12" indicator. Proposed scheduling: vary the order and avoid immediate repeats so the cycle does not feel mechanical.
- Each appearance is a new lot with its own bids and result; repeating an item must not remove or overwrite a prior win. Define how repeatable copies are represented before implementing inventory settlement.
- Target laptops. A mobile layout is outside the agreed scope.

## Audience presentation

The ordinary auction room shows seven NPCs and the accepted customer, without a
preview panel or fabricated classmates. This is presentation only: other browsers
are not yet visible, and no automatic bids or participant database writes occur.
The administrator appears as Gruk at the podium with a **Gruk** name label and
does not occupy an audience seat. SQL account role selects this presentation;
participation, unlock state and balance remain unchanged. Gruk's administrator
welcome is **Gruk knows Gruk. No questions. Come around back.** on acceptance and
return visits through the dialogue. Customers retain the personal welcome.

The visitor's random visit ID selects from the distinct guest designs, with a
modest 1.4 weight for unique armor. Each design uses its best-spaced reserved seat.
Reloads and window resizing preserve that visit's character and seat; a new visit
can receive a different design. The seven NPCs remain fixed.

- Eight measured rows reserve 118 places across both banks, enough for 100 guests
  and the seven NPCs. Seats retain their race footprint when empty. Arrivals favour
  the largest gaps, with a modest 1.4 score multiplier for six unique armored
  designs. Existing attendees never move when attendance changes.
- Vesh is an elf, Durn a troll, Zug an orc, Morg a goblin, Thrak an ogre, Karr a red
  dragonborn and Nix a tiefling. Their approved positions and stature stay fixed.
  Small creatures occupy the inner half of the two stage-side rows.
- Only the 30 approved stylized sprites are served: seven NPCs and 23 reusable
  guest designs. Hooded elves conceal their purple features; trolls have tusks.
  Unique armor designs are distributed across both banks and several depths.
- One adult height per row supplies perspective, increasing from 46 source pixels
  near the stage to 212 nearest the camera. Race proportions remain independent:
  goblins use 70% of adult height, trolls are taller and ogres broader. Vesh keeps
  his approved 172.64-pixel height; Morg uses 38 pixels near the stage.
- Fixed footprint measurements preserve the approved allocation while the live
  sprite anchors register heads and hips. Scale uniformly, clip lower fabric
  behind stationary bench rails and constrain silhouettes to their own bank.
  Right-bank guest sprites mirror inward around the opaque silhouette.
  Display clipping follows the current background's measured rail edges separately
  from allocation coordinates, so alignment edits do not change assigned seats.
  Hips overlap the hidden side of the rail by one source pixel. Sprite-specific
  `seatedScale` adjusts size around that anchor and moves the name with the head;
  the bronze-lamellar orc uses 1.15. Everyone in the two stage-side rows also gets
  a 1.15 multiplier, stacking with individual adjustments (1.3225 for that orc).
  Row clips allow room for the adjusted height; race proportions stay intact.
- Names sit over heads and use race colours. Colliding idle labels are hidden,
  while an active bidder takes priority. A screen-reader roster includes every
  displayed name and race. The current visitor's name comes from the accepted
  session and is inserted as text, never HTML.
- Exposure follows the four lantern pools, two braziers and row depth. Rear seats
  stay dimmer, with brighter painted highlights beneath lamps. Lighting is static;
  there is no per-frame filter calculation or crowd timer.
- Character and name bounce together for 650ms when the presentation hook is
  called. Hidden tabs pause paired motion; reduced motion retains a static
  highlight. Resize cancels motion before rebuilding labels. Missing artwork
  retains a seated silhouette.
- Short laptop windows still crop foreground rows because the scene fills its
  frame. Do not squeeze or reassign seats on resize. Resolve this before final
  multiplayer interaction and its bidder list.

Edit `static/js/auction-character-art.js` for sprite files and measured anchors.
`auction-audience.js` contains fixed seats, race proportions, lighting and name
placement; its matching CSS handles row clipping and fallback silhouettes.
`window.auctionAudience.bounce(id)` and `members()` are presentation hooks.
The former also cues Gruk toward the bidder's bank; neither submits a bid.
A future server participant list must replace the single local visitor before
claiming multiplayer support. Old seating/style query parameters have no effect.

### Gruk presentation

Twelve approved poses in `static/images/auction/gruk/` share the shop's identity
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
retains waiting, presenting, final-call, bid and sold reactions for future accepted
auction events. Paired variants alternate after a random initial choice.
Sold sequences run through fist, desk thump, duck, peek and return in about three
seconds. The full crowd/lantern/flame celebration remains future work.
New actions cancel old timers. Hidden tabs cancel sequences; reduced motion uses
static poses. Missing poses fall back to a decoded image. No controls, bids,
settlement or balance mutations are introduced by this presentation layer.

## Bottom bar and planned winner popup

- The selected centered-bid timber bar has a full rusty iron border with copper rivets and reserves space below the room: item and highest offer on the left; timer, prominent Bid button and balance centered; Winnings and Bidders on the right. No motion button or Tools menu appears on Auction. The implemented waiting state shows the customer's SQL balance, no active lot/countdown and disabled buttons. Connect those controls to server state as bidding, winnings and participants are implemented; do not show sample bids as live data.
- Keep recent bids, participants and the visitor's winnings in compact expandable views rather than covering the room with permanent panels. Show pending, accepted, outbid, insufficient-funds and connection feedback beside the bidding controls.
- Fill the room frame proportionally above the bar, without vertical stretching or empty margins. Anchor the scene at the top and center it horizontally, cropping excess foreground on shorter windows. Background, characters and effects share the same coordinates. When designing seats, account for foreground positions being outside the visible area on shorter laptop windows.
- Later, a guest who wins receives a popup showing the awarded item and an explicit Download image button. Open it after the sale celebration, only after server-confirmed settlement. Do not automatically download a file or interrupt other guests with this popup.
- Make the popup dismissible and keyboard accessible. Preserve a Winnings entry so a dismissed popup or reconnect does not lose access to the image. The download awards the image; it must not trigger another charge or settlement. The auction continues independently of whether the popup is open.

## Planned auction reactions

| Event | Presentation |
| --- | --- |
| Accepted bid | The bidder bounces slightly; their name and accepted amount become prominent. Gruk acknowledges the bid. Rejected or merely pending bids do not trigger this reaction. |
| Announcements | Gruk introduces the item, reacts to offers and announces the closing countdown and result through suitable poses and readable text. |
| Sale confirmed | Highlight the winner. All audience members bounce vigorously, lanterns swing much faster, brazier flames double in size and Gruk hides behind his desk. |
| Celebration ends | Smoothly return the crowd, lanterns and flames to their normal state. Gruk reappears to introduce the next item. |

Use a short bounded celebration; roughly three seconds is a starting proposal.
Keep flame growth anchored to the brazier rims and chains clipped behind their beams.
Bench and desk foreground masks must still hide the lower parts of moving characters.
Use CSS transforms and a small number of Gruk poses before considering longer sprite
sequences. Stagger crowd motion slightly so the room does not move as one rigid block.
Reduced-motion mode shows the result and winner highlight without vigorous
motion. Reconnects show the current state without replaying old celebrations. Add new
auction sound effects and voice only after the visual timing and bidding behavior work.

## Planned multiplayer and database behavior

- Run **one lot at a time**, with a **15-second bidding duration**. Real classmates are the primary bidders; the seven lowball NPCs are part of the initial planned experience. The server schedules NPC offers once for the shared room, never independently in each browser. Use low per-item ceilings and staggered timing so a modest student offer can beat them. Tune NPC ceilings and bid increments so even a guest starting with 40 ears can participate.
- The random answer-dependent allocation is the actual spendable starting balance, not a separate decorative stash: **Dozens 40-60**, **Hundreds 200-400**, **Lost count 400-1000**, inclusive. There is no additional fixed 100-ear budget. Proposed balance lifetime: one auction session, decreasing only on wins rather than resetting for each lot.
- Proposed timing rule: use a fixed server deadline with no extension on each bid. Keep the sale celebration outside the 15-second bidding window. Confirm this rule before implementing round scheduling.
- Store auction sessions, participants, bids, balances, auction events and results in SQL Server. Reuse existing product, inventory and order relationships where appropriate.
- Validate the auction deadline using server time, the required bid increment, participant eligibility and available funds. Resolve simultaneous bids with transactions and appropriate locking; browsers display accepted server state.
- Reserve auction stock against ordinary shop sales. Settle each auction exactly once, charging the winner and recording the result/order atomically. Release reservations when appropriate; avoid deducting inventory again during shipping.
- Keep bid and balance history so results can be explained and checked. Duplicate requests, late bids, refreshes and reconnects must not create duplicate bids, charges or orders.
- Start with automatic browser updates approximately every second; adopt server-pushed updates if justified by testing. Presentation timing must not determine the winner.
- Add auction administration to the existing admin Tools menu as each feature becomes available: session start/pause, lot controls, participant moderation and results are candidates. Do not show nonfunctional placeholders. Enforce administrator authorization and CSRF protection on server-side actions; ordinary visitors retain only their own dialogue reset. Once live balances and winnings exist, resetting the conversation must not replenish funds or erase settled results.
- Real payments and multiple simultaneous auctions are outside the initial scope.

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
requires no new database writes and exposes no bidding API. Shared navigation
provides the return to Shop. There is no manual motion control; reduced motion
disables animation/fading, and the visibility handler pauses hidden-tab effects.
The initial HTML hides the room against black before scripts or characters load.
Assets decode before the gradual 2.2-second reveal, with a three-second loading fallback; missing optional
overlays are hidden and a failed background offers a recovery message. The scene
also remains visible without JavaScript.

Audience row clipping and Gruk's desk/book mask are implemented. Future item
overlays must respect the same stage coordinates and foreground occlusion.

## Next work and submission

1. Completed: trust questions, centered name popup, server-side moderation and entry state, rejection shutter, falling lock board, and entry transition to the atmospheric room.
2. The centered bottom bar, seven NPCs, current visitor and Gruk are displayed in the ordinary room. Only approved stylized artwork is served. Resolve foreground cropping on short laptops before finalizing interactive seats.
3. Audience and Gruk presentation hooks are ready; generate the item overlays next.
4. Build one complete local presentation sequence with one item: introduction, 15-second countdown, low NPC offers, guest bid, confirmed result, celebration and reset. Use temporary development controls to preview the states. Reserve a later step for the downloadable-item winner popup.
5. Build on SQL account/event participation: add moderation controls, server-controlled rounds/NPCs, transactional bidding, reservations, settlement and admin controls. Expand to the 12-item rotation without showing its size or position in the UI.
6. Verify simultaneous and late bids, duplicate requests, rollback, stable seats, refresh/reconnect behavior and classroom-sized traffic. Complete the winner popup and persistent winnings/download access, then add auction sound and voice.
7. Before a further public release, verify normal DNS/browser access and deploy the reviewed changes. Preserve the recorded shop endpoint and backup/recovery checks.
8. Complete the feature marking checklist, one-page executive summary, screenshot walkthrough, setup instructions, sample data, demo credentials, source/AI documentation and submission ZIP. Include both students' email addresses for badge eligibility.

The other suggested store enhancements are optional and are not all part of this agreed scope. Confirm auction/custom-feature credit with the TA rather than assuming the same work earns several categories.
