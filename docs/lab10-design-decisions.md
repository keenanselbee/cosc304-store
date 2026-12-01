# Lab 10 Auction House

Extend Gruk's Glorious Gear with a hidden, laptop-only multiplayer auction house while retaining Flask, SQL Server, Docker and the existing shop artwork. Classmates will join the public website and bid against each other with fictional elf ears. Preserve the working catalogue, search, cart, checkout, customer information/history, sales reporting and transactional shipping.

This document records the agreed design as of 2026-12-01 and separates implemented behavior from planned work. Development has started on `feature/auction-house`. These Lab 10 decisions supersede the earlier Lab 8 limits on interactive shop dialogue.

## Implemented conversation

- Place a compact parchment speech-bubble button labelled **Talk to Gruk** at the far right of the search/category bar.
- Until its first click, gently pulse the button with a gold glow. Remember that click in browser local storage. Reduced-motion users see a static highlight. Resetting Gruk through Tools clears the remembered click.
- Opening conversation temporarily replaces the product area, including an empty search result, with centered text-only question buttons. Keep the welcome title, Gruk, counter and existing speech bubble in place. Ordinary conversation has no modal or separate background box; name entry is the only popup.
- Gruk answers only through his existing speech bubble, using the existing typewriter effect when motion is allowed. Pause idle quote rotation and product pitches until conversation closes. Reduced-motion mode shows the complete answer immediately.
- Preserve the current products and filter values when returning to browsing. Search/category submission returns to the corresponding catalogue results.
- Support keyboard activation, Escape to close, visible focus, a selected-question indicator and a polite announcement of explicit replies. Decorative idle quotes remain unannounced.
- A wooden board with a closed padlock covers **Auction**, replacing the earlier seven-question-mark teaser. Clicking it gives the exact reply **Not sure Gruk trust you yet.** Links from other pages return to the shop with the same message.
- The trust sequence below grants access to a plain auction placeholder. The auction room and bidding remain future work.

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

The Flask entry endpoint checks a CSRF token and ordered dialogue steps before issuing an accepted UUID/display name in the existing signed session cookie. Reload permits another attempt after rejection; an accepted identity survives reload. Direct `/auction` requests require acceptance. This phase performs no auction database writes and provides no bidding API.

## Display name and participant identity

The floating **Tools** button is available only to logged-in visitors and sits directly left of **Mute sound**. Its dropdown includes **Reset Gruk dialogue**, database setup/reset, and sample-shipment confirmation. Gruk reset is a CSRF-protected POST that clears only this visitor's auction identity and dialogue state, then reloads the shop and restores the first-visit pulse. Preserve login, cart and mute. Tools stays accessible over the rejection shutter. Database tools and shipment routes also require login; mutation requires CSRF protection. Shipment GET requests only show confirmation. This implements the requested login gate for local lab tools, not the future administrator-role system.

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

Both shutter paths and the lock-board reveal are implemented. The entrance currently ends at a plain `/auction` placeholder showing the accepted name and a return link. Footsteps are synthesized with Web Audio, with mute preference saved locally; Gruk voice lines and auction-room artwork remain future work.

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

## Voice and hosting

- Add Gruk's voice after the conversation and multiplayer flow work. Use dialogue state and committed auction events to trigger speech and character reactions. Provide captions and mute controls; cache reusable generated lines if that approach is selected.
- Proposed domain: **gruk.bid**, with **gruk.bid/auction** for the room. Domain registration was discussed but has not been verified as completed.
- Deploy the Flask application and SQL Server on a cloud VM using Docker, with Cloudflare's free DNS/HTTPS services. No paid Workers subscription is needed for this architecture.
- The previously agreed starting budget is approximately US$24/month for the VM, plus domain costs and applicable taxes. Confirm pricing and capacity when provisioning. Keep the site available through marking.
- Before public deployment, protect admin/reset/shipping actions, configure secrets outside source code, use a production application server, and keep database access private to the application and authorized administration.

## Implementation and submission order

1. Completed: trust questions, centered name popup, server-side moderation and entry state, rejection shutter, falling lock board, and entry transition to a plain placeholder.
2. Next: design the rectangular room with stable named positions and add SQL participant persistence, duplicate-name checks and moderation controls.
3. Implement transactional bidding, balances, reservations, settlement and admin controls.
4. Verify invalid names, unauthorized entry, simultaneous and late bids, duplicate requests, rollback, reload/reconnect behavior and classroom-sized traffic.
5. Add voice and final visual polish, then deploy and verify public access.
6. Complete the feature marking checklist, one-page executive summary, screenshot walkthrough, setup instructions, sample data, demo credentials, source/AI documentation and submission ZIP. Include both students' email addresses for badge eligibility.

The other suggested store enhancements are optional and are not all part of this agreed scope. Confirm auction/custom-feature credit with the TA rather than assuming the same work earns several categories.

## Review and provenance

Temporary concept images and generation prompts remain under `tmp/lab10-auction-concepts-20261201/`. The latest toolbar/product-area concept guides placement; use the actual page's assets and dimensions when implementing it. Existing mockups are design explorations, not finished website assets.

See [Provenance](PROVENANCE.md) for the assistance used and completed validation. Document feature credit with the TA before relying on custom-auction marks.
