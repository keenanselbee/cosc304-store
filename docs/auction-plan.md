# Auction plan

The approved local room and entrance extend Gruk's Glorious Gear using Flask, SQL
Server and the existing browser stack. Preserve the working shop. The primary
classroom flow uses individual customer accounts for purchases and auction
participation. Shared Grog login is disabled while its historical records remain. Target 50–100
classmates on laptops, with one lot at a time and 15-second bidding windows.
Each customer's accepted dialogue answer determines their random starting balance:
Dozens gives 40-60 ears, Hundreds 200-400, and Lost count 400-1000, inclusive.
Gruk's administrator account receives 56,723 ears once per event.

**Implemented locally:** Gruk conversation, moderated registration/sign-in, SQL account/event
participation, shutter/footstep transition, the approved room, four swinging
lanterns, two brazier flames, the centered bidding-bar waiting state and the stylized audience: seven named NPCs plus the current visitor, with
Gruk behind the desk. Artwork and seats support 100 guests once multiplayer is built.
Ten SQL-backed collectibles have artwork, effects and Gruk dialogue, with separate
Ronni/Necronomicon speech and administrator previews for the dragon, disappearance
and sheep gags. Thundergrumble is the default display. **Future work:** live
bidding, settlement, multiplayer and between-round results. The recorded public release predates
the atmospheric room; see [hosting](hosting.md) for its verification scope.

Use [architecture](architecture.md) for code, database and security conventions.
This plan records current and agreed future behavior; previous branch milestones
and test chronology are preserved in Git.

## Implemented conversation

- Place a compact parchment speech-bubble button labelled **Talk to Gruk** at the far right of the search/category bar.
- Until its first click, pulse the button with a noticeable gold glow and slight scale change. Remember that click in browser local storage. Reduced-motion users see a static highlight. Resetting Gruk through Tools clears the remembered click.
- Opening conversation temporarily replaces the product area, including an empty search result, with centered text-only question buttons. Keep the welcome title, Gruk, counter and existing speech bubble in place. Ordinary conversation has no modal or separate background box; registration/sign-in is the only popup in this dialogue.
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
| Registration | Server detects prohibited language in a new username. | Reject the name and shutter the shop until reload. Never publish the rejected name. |
| Account accepted | Registration or sign-in succeeds, or the visitor is already signed in. | Save SQL participation and the one-time starting-ear allocation if absent, then deliver the customer or administrator welcome. Remove the navigation lock board and reveal **Auction**. Two seconds after the board falls away, automatically start the shutter and entrance sequence. |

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
- Cycle through the approved SQL lineup in its stored order, then wrap to the first item. Ten collectibles are prepared, with a target of 20 as further items are approved. Keep this catalogue distinct from ordinary shop products. Show only the current item name, not a lot number, cycle counter or "3 of 20" indicator. Use the [approved rotation](#approved-rotation-and-administrator-preview-order) to space major effects; do not randomize the order independently in browsers.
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
return visits through the dialogue. His returning welcome automatically starts
the shutter after two seconds; a first unlock also allows the board-fall animation.
Customers retain the personal welcome.

The participant's stable event/customer ID selects from the distinct guest designs,
with a modest 1.4 weight for unique armor. Each design uses its best-spaced reserved
seat. Reloads, resizing and later logins to the same account/event preserve the
selection; a different account/event can receive a different design. This local
selection is not yet a shared multiplayer seat allocation. The seven NPCs remain fixed.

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
  displayed name and race. The current visitor's name comes from their authenticated
  SQL account and is inserted as text, never HTML.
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
seconds. The full crowd/lantern/flame celebration remains future work.
New actions cancel old timers. Hidden tabs cancel sequences; reduced motion uses
static poses. Missing poses fall back to a decoded image. No controls, bids,
settlement or balance mutations are introduced by this presentation layer.

## Bottom bar and between-round results

- The selected centered-bid timber bar has a full rusty iron border with copper rivets and reserves space below the room: item and highest offer on the left; timer, prominent Bid button and balance centered; Winnings and Bidders on the right. No motion button or Tools menu appears on Auction. The implemented showcase shows the SQL item name and customer balance, no active lot/countdown and disabled buttons. An empty lineup shows the waiting state. Connect those controls to server state as bidding, winnings and participants are implemented; do not show sample bids as live data.
- Keep recent bids, participants and the visitor's winnings in compact expandable views rather than covering the room with permanent panels. Show pending, accepted, outbid, insufficient-funds and connection feedback beside the bidding controls.
- Fill the room frame proportionally above the bar, without vertical stretching or empty margins. Anchor the scene at the top and center it horizontally, cropping excess foreground on shorter windows. Background, characters and effects share the same coordinates. When designing seats, account for foreground positions being outside the visible area on shorter laptop windows.
- After server-confirmed settlement and the bounded celebration/item gag, fade the auction room to black and show a centered result popup over it. Keep the popup outside the fading scene so its artwork, text and controls remain readable. All visitors see the result: **[Username] won [item]** with artwork and final price; the winning customer sees **You won [item]!** and the amount paid instead.
- The winner immediately gets a download icon with a visible **Download image** label. Reuse the ownership-checked download endpoint and awarded artwork from Loot; do not automatically download anything. Other visitors get no ownership-protected download control. Downloading or closing the popup must never charge again or change settlement.
- Use this blackout to replace the item, reset its effects and update desk props before fading the next round in. Start with a proposed six-second shared result interval and a short smooth fade; the server owns the next round's start time. Show **Next item in…**. A slow download or a visitor leaving the popup open must not stall the room. Close the result overlay when the next round begins; keep every awarded image available in Loot afterward.
- Keep the dialog keyboard accessible, labeled and dismissible, with focus moved into it and restored to a sensible control when it closes. Dismissing it does not advance the shared round. Reduced motion uses a brief fade or immediate change; captions and results do not rely on animation or audio. Reconnect renders the current server phase/result without replaying old celebrations, charges or downloads.
- No bids means **No bids — item unsold**, with no winner/download. Unobtainium uses its saved **vanished, not charged** outcome, not a normal win or download. A settlement failure shows no success popup; retain a recoverable waiting/error state until the server confirms an outcome.

## Item presentation and catalogue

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
| 9 | Big Friendly Greeting Device | Recognizable visual heavyweight |
| 10 | Wabbajack - Results May Vary | Sheep transformation finale, then wrap to Thundergrumble |

Juice levels above apply after a successful wish; an unsold set
creates no drink. Keep Ronni and Necronomicon apart. As the remaining ten items
are approved, revise this sequence to preserve the spacing of large effects.
The preview dropdown reads `auction_event_item.position`, the same order planned
for live rounds. Fresh setup follows the catalogue file order. Existing stores
adopt it with the [explicit reorder-only command](architecture.md#auction-item-catalogue);
ordinary catalogue imports and application restarts preserve their SQL order.
Live cycling and the round-dependent juice changes are still planned.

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
downloadable sword artwork. Hidden
tabs pause motion and reduced motion uses a stationary sword and faint first frame.

Gruk introduces it through an HTML speech bubble beside his head, clear of the
blade: **DID SOMEONE SAY THUNDERGRUMBLE, BLESSED BLADE OF THE WINDED?** After 8.5
seconds the bubble changes to **Gruk did. Very loud. Sword comes with thunder.
Indoor use costs extra.** Both lines come from SQL. This is text, not a recorded
voice line. A ResizeObserver positions the bubble relative to Gruk's head in
scene coordinates, including when narrow windows crop the room. Its short side
pointer matches the storefront and stops with a clear gap before his face.
It does not create bids, winnings or charges.

Gruk's introduction bubble shares the room's 2.2-second fade from black. Reduced
motion shows both immediately once the room is ready.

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
edges for about two and three-quarter seconds. Meanwhile Gruk reaches left, takes a
calm sip, and returns the glass three-quarters full. At 9.25 seconds the
balls have disappeared, normal lighting returns, and Gruk says **Mmmm, tasty.
Gruk get those to you. Eventually. Congratulations.** At 12.25 seconds the
preview is complete. The partly filled glass and final line stay, with the orbs
gone, until **Reset preview** restores the display.
Charging, non-vocal arrival rumble, juice puff and Solar torrent with crashes
come from delay-orc. Effects follow the saved mute preference and stop before
the closing line. Gruk and dragon voice effects remain deferred.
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

Cycle through the enabled SQL event lineup in its stored order and wrap to the
first item. Each appearance is a new round with its own increasing sequence
number, bids and result; wrapping never restores balances or changes old wins.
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

Verify 75% → 50% → 25% → absent, full lineup wrap, unsold lots, early wish-orb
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
purple magic. Gruk introduces it: **Wabbajack. Turns problems into different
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
using the shared mute preference. Sheep dialogue remains text, without a voice.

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
  hover and glow with the room; reduced motion makes both static. No item audio.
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
holds for 2.6 seconds, then returns to waiting and says **Ah. Name makes sense
now.** Reduced motion shows the static shocked
pose immediately. Restore cancels a pending reaction and returns him to waiting.
The control becomes **Restore item**, returning the ore and restarting
its introduction/pitch. These are local visual controls, explicitly labelled as
previews: no winner, charge, winnings or database writes. Reduced motion hides
the ore immediately instead of flickering or shrinking, suppresses the flash and
plays only the sound's impact/tail if unmuted; idle shimmer/hover stop.

When live rounds are implemented, this is a deliberate no-charge exception:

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

The current catalogue import adds only the artwork, metadata and ordinary Gruk
lines. The settlement behavior, winner message and Loot receipt above remain
planned until live bidding is built; the preview does not validate that backend.

## Planned auction reactions

| Event | Presentation |
| --- | --- |
| Accepted bid | The bidder bounces slightly; their name and accepted amount become prominent. Gruk acknowledges the bid. Rejected or merely pending bids do not trigger this reaction. |
| Accepted administrator bid | Reuse the same SQL bid/settlement rules as customers. Bounce Gruk and his podium label gently together and show the accepted amount there; do not create an audience avatar. Reduced motion uses a static highlight. This reaction awaits live bidding. |
| Announcements | Gruk introduces the item, reacts to offers and announces the closing countdown and result through suitable poses and readable text. |
| Sale confirmed | Highlight the winner. All audience members bounce vigorously, lanterns swing much faster, brazier flames double in size and Gruk hides behind his desk. |
| Celebration ends | Return crowd, lanterns and flames to normal, fade the room to black and show the confirmed result popup. Replace the item and update juice while black, then fade in the next introduction on the shared schedule. |

Use a short bounded celebration; roughly three seconds is a starting proposal.
Keep flame growth anchored to the brazier rims and chains clipped behind their beams.
Bench and desk foreground masks must still hide the lower parts of moving characters.
Use CSS transforms and a small number of Gruk poses before considering longer sprite
sequences. Stagger crowd motion slightly so the room does not move as one rigid block.
Reduced-motion mode shows the result and winner highlight without vigorous
motion. Reconnects show the current state without replaying old celebrations. Add new
auction sound effects and voice only after the visual timing and bidding behavior work.

## Occasional Gruk bids — approved future behavior

Gruk can occasionally bid for his own stock when the administrator is absent.
This is a playful, beatable opponent using fictional ears. His existing podium
character, name label, poses and SQL account are the foundation; automatic bids,
presence tracking and settlement are not implemented yet. Add this after ordinary
customer bids and transactional settlement work. Keep an administrator-only
**Gruk joins the bidding** setting, default off until the behavior is verified.

### Challenge and timing

- Starting tuning proposal: participate in 25% of eligible rounds, with at most
  two scheduled opportunities around seconds 6 and 10 of the 15-second round.
  Choose and persist the schedule once per round on the server. Do not reroll it
  on page refresh, polling or worker restart.
- Only react to a real customer's leading bid. Raise by one normal increment,
  never bid against himself or chase another automatic bidder. Allow at least
  two seconds after the customer's bid. If an opportunity is no longer valid,
  skip it rather than queueing a burst of catch-up offers.
- Give each item a modest automatic-Gruk ceiling, independent of his 56,723-ear
  balance. Start around 20-30 ears for introductory lots, so a customer with 40
  ears can beat him. Skip the offer if the next increment exceeds that ceiling
  or his actual remaining funds. Higher-value lots need deliberate tuning.
- No automatic Gruk offers in the final five seconds. Keep the fixed server
  deadline and leave students time to respond. Accepted manual administrator bids
  follow the ordinary timing, increment and affordability rules.

### Administrator presence and control

- Reuse the planned authenticated room-state polling to refresh a server-timed
  administrator presence lease, at most once every 10 seconds. Proposed expiry:
  30 seconds without a heartbeat. No separate presence service is needed.
- Any active administrator auction tab suppresses automatic Gruk bids. Logging
  in elsewhere need not suppress him; the administrator must be in the room.
  Derive identity and role from the server session, never a submitted username
  or client-provided `isAdmin` flag.
- Decide eligibility at round creation. If the administrator arrives mid-round,
  cancel its remaining automatic Gruk opportunities; do not resume them that
  round if the administrator leaves again. Keep already accepted bids valid.
  If presence is uncertain, skip an automatic offer.
- The manual and automatic bidder use the same private administrator customer ID
  and event participation. Never create another account, audience avatar or
  allowance. Presence affects automation only; it grants no authority or funds.

### Shared SQL bidding and results

Use the same server bid validation, round lock and settlement transaction as
customers and the other planned NPCs. Recheck presence, deadline, current leader,
increment, ceiling and funds when executing a scheduled opportunity. Use the
shared NPC scheduler's persisted action identity and duplicate protection so
multiple workers or browsers cannot submit the same scheduled offer twice.
Do not add a separate Gruk bidding engine, timer per browser or migration just
for these draft lines. Add only the fields needed when real rounds are implemented.

If Gruk wins, the result stands: debit his event balance and record the round's
winner and price exactly once. The item appears in Gruk's Loot using the same
ownership query as other winners; customers see him as the winner, but cannot
access his private Loot. Do not refund his price, reset his allowance or grant
the item to a runner-up. The catalogue entry can return in a later round under
the normal rotation rules, without immediately repeating it as a consolation.
If settlement fails, show no win or celebration until the transaction succeeds.

### Gruk reactions and prepared dialogue

After an accepted manual or automatic Gruk bid, give his body and podium name a
small synchronized bounce and show the accepted amount beside his name. Reuse
the current pose/animation system; keep him behind the desk and ledger masks.
Reduced motion uses a static highlight. A pending or rejected bid triggers no
bounce, and reconnecting shows current state without replaying old reactions.

| Confirmed event | Prepared line |
| --- | --- |
| Gruk places his first automatic bid | That cheap? Gruk bids too. |
| Gruk places a second automatic bid | One more. Gruk has excellent taste. |
| A customer outbids Gruk | Good. Gruk was testing your commitment. |
| Gruk reaches his automatic ceiling | Fine. Gruk lets you have a chance. |
| Gruk wins after successful settlement | Sold! To Gruk. Excellent customer. Very handsome. |
| A customer wins after outbidding Gruk | Good purchase. Gruk almost kept that one. |

These lines are prepared copy, not an active idle-dialogue pool. Play only the
matching confirmed event, avoid repeating a line on each poll, and give the
closing countdown/result priority over banter. A Gruk win uses the normal winner
highlight and celebration; it does not pretend a classmate won.

Before enabling: test the per-round bid cap and ceiling, final-five-second cutoff,
no self/NPC bidding wars, manual takeover, multiple administrator tabs, stale
presence, duplicate workers, reconnects and ordinary affordability. Verify Gruk
settlement rollback, exactly one charge/win, private Loot ownership and no refill.

## Planned multiplayer and database behavior

- Run **one lot at a time**, with a **15-second bidding duration**. Real classmates are the primary bidders; the seven lowball NPCs are part of the initial planned experience. The server schedules NPC offers once for the shared room, never independently in each browser. Use low per-item ceilings and staggered timing so a modest student offer can beat them. Tune NPC ceilings and bid increments so even a guest starting with 40 ears can participate.
- The random answer-dependent allocation is the actual spendable starting balance, not a separate decorative stash: **Dozens 40-60**, **Hundreds 200-400**, **Lost count 400-1000**, inclusive. There is no additional fixed 100-ear budget. Its lifetime is the SQL auction event: registration, login and reconnect never refill it. Future normal wins deduct from it; new lots do not reset it.
- Proposed timing rule: use a fixed server deadline with no extension on each bid. Keep the sale celebration outside the 15-second bidding window. Confirm this rule before implementing round scheduling.
- Extend the existing SQL event, participant and item tables with rounds, bids and saved results. Reuse customer identity and Loot presentation; keep collectible ownership separate from ordinary shop orders and shipment stock.
- Validate the auction deadline using server time, the required bid increment, participant eligibility and available funds. Resolve simultaneous bids with transactions and appropriate locking; browsers display accepted server state.
- Auction collectibles belong to a separate catalogue and are not shipped from shop inventory. Each appearance is a new round; settle it exactly once by applying its server-owned settlement behavior and saving bidder, final offer, actual charge and outcome together. Normal sales charge the winner and grant ownership; Unobtainium records a vanished outcome without charging or granting ownership. Repeated items can produce separate wins. Keep ordinary shop stock and shipment transactions unchanged.
- Keep bid and balance history so results can be explained and checked. Duplicate requests, late bids, refreshes and reconnects must not create duplicate bids, charges or orders.
- Start with automatic browser updates approximately every second; adopt server-pushed updates if justified by testing. Presentation timing must not determine the winner.
- Extend the room's upper-left administrator-only **Auction controls** as each feature becomes available: event start/pause, lot controls, participant moderation and results are candidates. Do not show nonfunctional placeholders. Enforce administrator authorization and CSRF protection on server-side actions. Store-page Tools retains personal dialogue reset; that reset must never replenish SQL balances or erase settled results.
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
reads the SQL item catalogue without writing during room requests and exposes no bidding API. Shared navigation
provides the return to Shop. There is no manual motion control; reduced motion
disables animation/fading, and the visibility handler pauses hidden-tab effects.
The initial HTML hides the room against black before scripts or characters load.
Assets decode before the gradual 2.2-second reveal, with a three-second loading fallback; missing optional
overlays are hidden and a failed background offers a recovery message. The scene
also remains visible without JavaScript.

Audience row clipping and Gruk's desk/book mask are implemented. Item overlays
share the stage coordinates and stay above the purple table, behind the audience.

## Next work and submission

1. Completed: trust questions, centered registration/sign-in popup, server-side moderation and SQL account/event participation, rejection shutter, falling lock board, and entry transition to the atmospheric room.
2. The centered bottom bar, seven NPCs, current visitor and Gruk are displayed in the ordinary room. Only approved stylized artwork is served. Resolve foreground cropping on short laptops before finalizing interactive seats.
3. Thundergrumble, Ronni, Seven Orbs of Questionable Wishes, The Holy Grail, Suspiciously Affectionate Cube, Big Friendly Greeting Device, Unobtainium, Necronomicon, Wabbajack and Demon Fruit are SQL-backed item previews. Finalize the remaining ten item concepts and artwork, then extend the catalogue with the documented import command. Implement Unobtainium's no-charge exception and Wabbajack's post-sale gag alongside live round settlement.
4. Build one complete local presentation sequence with one item: introduction, 15-second countdown, low NPC offers, guest bid, confirmed result, celebration, blackout/result popup and next-round reveal. Include the winner's download control and the nonwinner/unsold outcomes. Use temporary development controls to preview states without pretending a sale occurred.
5. Build on SQL account/event participation: add moderation controls, server-controlled rounds/NPCs, transactional bidding, settlement and admin controls. Then add [occasional Gruk bids](#occasional-gruk-bids--approved-future-behavior) using the same scheduler and account rules. Expand to the 20-item rotation without showing its size or position in the UI.
6. Verify simultaneous and late bids, duplicate requests, rollback, stable seats, refresh/reconnect behavior and classroom-sized traffic. Verify the shared blackout/result interval, persistent winnings/download access, item-cycle wrap and juice-level progression/reset guard. Add remaining auction sound and voice afterward.
7. Before a further public release, verify normal DNS/browser access and deploy the reviewed changes. Preserve the recorded shop endpoint and backup/recovery checks.
8. Complete the feature marking checklist, one-page executive summary, screenshot walkthrough, setup instructions, sample data, demo credentials, source/AI documentation and submission ZIP. Include both students' email addresses for badge eligibility.

The other suggested store enhancements are optional and are not all part of this agreed scope. Confirm auction/custom-feature credit with the TA rather than assuming the same work earns several categories.
