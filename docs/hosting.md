# Public classroom demo

The live site is https://gruk.bid on the 4-vCPU/8-GB DigitalOcean Droplet.
Verified December 10, 2026: schema **21**, application source `39d27245f1c391dd67b02c436c103e20e4d80e1f`,
release `39d27245f1c391dd67b02c436c103e20e4d80e1f-b85be549`,
image `sha256:7ea29d0b46ed1793aeacaa1eb4af2bb39ef43697aa3de3dc3d978361ac683d71`.

The first arrival starts the normal ten-item run: Thundergrumble, Cube,
Unobtainium, Demon Fruit, Ronni, Seven Wish Orbs, Necronomicon, Wabbajack,
Holy Grail and Astral Prism. Thundergrumble is visible during the ten-second
gathering countdown. Big Friendly Greeting Device is excluded from automatic
ordering but available through the host queue. Its round returns to Thundergrumble
and turns demo mode off while preserving accounts, presence, balances and Loot.
Prism advertises BFG as Next but still ends the session normally.

**Demo mode** is off by default.
Anyone, including signed-out visitors, can use **Tools > Queue demo** from the shop
while the auction is empty and idle with no unfinished lot. Gruk counts as an
occupant; only Gruk can cancel the queue. The queue waits for a customer.
It starts at Thundergrumble,
then follows Ronni, Seven Orbs, Necronomicon, Wabbajack and Prism. The in-auction
toggle enables the same mode without changing the current item or deadline.
Simulated classmates arrive over 8-12 seconds, with further groups growing toward
50 seated characters during Wabbajack. Their finite Dozens/Hundreds/Lost count
budgets and accepted purchases never affect classmates' real accounts.
Real players receive triple their usual starting allowance once per account/event
when entering a queued or active class demo. Existing players receive the same
bonus without refunding spending; room resets and reconnects cannot repeat it.
Earlier double allowances receive only the missing difference when eligible.
In Demo mode the stranger can help below 400 ears, with twice the probability
curve capped at 100%; gift amounts, cooldown and duplicate-grant protection stay intact.
Both modes use exact-price clicks and hold-to-bid after an outbid, sharing a
one-second browser cadence. Extra clicks are discarded; existing server limits
remain 30 bid attempts per browser/minute and 4,000 per network/minute.
Demo NPCs share a varying 1.2-1.8-second minimum reaction delay, with at least 1.5 seconds
after an accepted human bid in either mode. Slower ordinary NPC rules still apply.
Demo bidding starts at 15 seconds, with five-second replies and a 30-second
maximum. **Queue next item** is visible directly in
Auction controls and confirms **Next: [item]**; **Gift to yourself** is expandable.
Queueing preserves the current round and then continues from the chosen item's
position. During gathering, selection updates the preview immediately.
Demo mode proceeds to Prism automatically after Wabbajack; explicit queues still win.

After Prism, sold or unsold, demo mode turns off and saved normal timing returns.
Accounts, balances, Loot and host pauses remain intact. The possessed caster is
the present Necronomicon owner, or **Thrak** when no eligible owner is present.
The Prism winner keeps its crown unless also possessed. The aftermath shows
exhausted Gruk in the damaged shop; four answers, leaving or 45 seconds idle
close the shutter, with speech and hidden tabs pausing that timer. Refresh restores
the ordinary shop. See the [auction plan](auction-plan.md) for presentation behavior
and [architecture](architecture.md) for implementation details.

## Current verification

The deployed checkpoint passed **503 Python/SQL tests**, **116 JavaScript tests**,
built-image packaging, audio-manifest checks and disposable SQL production
activation/startup/HTTP checks. Shared-IP tests cover 35 independent Quick
Characters with and without a queued class demo, ownership through claiming and
reconnect, regular accounts and administrator access after another visitor's
failed guesses. Public queue checks also cover 35 independent browsers on one
IP, CSRF, host-only cancellation, occupied/unfinished rooms and concurrent queueing.
Bonus tests cover concurrent grants, rollback, spent balances, old double-allowance
top-ups, room resets and the existing balance ceiling. Schema-21 checks preserve
existing records through migration, repeated setup and interrupted-upgrade rollback.

Normal public DNS/HTTPS Chrome verification confirmed anonymous and authenticated
host Tools and exact release-byte hashes for the live controller, entry flow,
audience, bid-input and demo-tools scripts. The audience script was fetched
separately because it is not loaded on the shop page. The existing active Demo
state was preserved and both menus correctly showed disabled **Demo active**.
No browser JavaScript errors occurred. These checks added no live customers,
bids, awards or room-setting changes. The optional live bidding smoke remained skipped.

The complete local Chrome class-demo rehearsal used one actual browser customer
and reached 50 seated characters, including seven regular NPCs and 42 simulated
classmates. All six rounds settled, then Prism returned to the aftermath.
Prices were **135, 150, 325, 125, 160 and 245 ears** in lineup order. This single
run shows a calmer crowd, not a guaranteed price distribution. The customer's
ordinary 756-ear allowance became **2,268**. Normal dialogue choices returned
without an allowance notice. Holding submitted two accepted exact-price offers
1.898 seconds apart; releasing stopped further offers.
There were no JavaScript errors, failed requests or undecoded character images
at the six sampled round starts. This is a full local class-demo sequence check,
not a 50-browser capacity or public playback result. Separate Chrome input checks
covered clicking, holding, keyboard release and dragging off the disabled button,
with no queued clicks or sub-second fresh offers. Nameplate checks covered every
onscreen leader in a 50-character room at four desktop/laptop sizes, with normal
and reduced motion, without missing, overlapping or clipped leader labels.
The existing BFG queue, normal ten-item order, ownership and transaction cases
remain in the SQL suite.

Retained layout verification matched the approved category ordering. The auction header measured **90px at
1280 x 600** and **142px at 1800 x 1250**, with no horizontal overflow or reserved
scrollbar gap. Local browser previews covered 21 combinations of shop, auction
and Loot across laptop/desktop viewport and display-scaling scenarios. The larger
desktop header retained its original proportions. SQL regression tests cover an
unfinished introduction sleeping or pausing without duplicating Previous/Current.

Deployment used the verified image with `--migrate`, applying schema 21 without
resetting the database. The pre-upgrade backup was downloaded and checksum-verified.
Web, scheduler and renderer are healthy and no activation is pending.

The isolated one-minute local solo trial on the released image measured **21.00
seconds**, comparable to the upper end of the existing 19.4-21.0-second reference.
Signup took 218 ms; the authored welcome accounted for 10.79 seconds. No visible asset gaps,
failed requests or late observed item/speech cues occurred. Its legacy ten-second
overall reveal assertion still failed; that failure and the existing reference
were preserved. This paced local origin check does not establish public delivery
or physical classroom performance. No classroom stress trial was repeated.
Browser checks caught and resolved two candidate defects before deployment:
the queue button used the wrong CSRF token, and initial waiting-room rendering
dereferenced a missing rejected-price record. Earlier SQL fixtures moved NPC
counter deadlines without moving the preceding bid timestamp, and the stranger
fixture modelled spent funds before granting its entry allowance; both were
corrected without relaxing assertions. One disposable setup also exhausted local
Docker address pools; removing completed test networks resolved it while retaining
their databases. Failed runs, final checks, screenshots and the database backup
are archived under `Z:\backup\grukdemo\2026-12-10-demo-ux`.

The first remote 100-customer attempt stopped during preparation with `room_full`.
Read-only diagnostics found 100 assigned customer seats whose highest number was
206. The allocator overlooked unused lower numbers once all assigned seats were
live. The deployed fix allocates a free gap under the existing room lock, keeping
active seats, identity and winnings intact. Tests retain the actual 200-customer
limit, admin access, concurrent uniqueness and rollback. The stopped trial and
its unpaired local observers are excluded from the capacity results below.

### Optional one-minute public capacity checks

**The 50-customer comparison passed; the valid 100-customer retry missed two
targets.** Bulk traffic ran on the repository's GitHub-hosted runner, with two
additional Chrome viewers on the local
connection. The 50-customer trial used the preceding application image; the
100-customer retry used the current seat-allocation fix. Each paired measurement
lasted 60 seconds and started within two seconds across locations.

| Trial | Result | Generator state p95 | Local viewer state p95 | Room reveal, four browsers | Winner deed visible | Media requests |
| --- | --- | --- | --- | --- | --- | --- |
| 50 load + 2 local viewers | Pass | 146 ms | 250 ms | 5.8-6.3 s | 19.4 ms | 14,448, all 200 |
| 100 load + 2 local viewers | Missed targets | 771 ms | 875 ms | 4.0-7.1 s | 18.9 ms | 24,794, all 200 |

All **34/34 observed speech cues** were decoded at their cue. No missing customer
figures, failed game-asset requests, browser JavaScript errors, unexpected auction
HTTP errors or missed poll schedules were recorded. The CSP-blocked external Cloudflare Insights beacon
is recorded separately; the site's CSP was not relaxed. Server/tunnel logs after
deployment and during the final trial showed no counter/connection failures,
worker crashes or origin resets.

The generator downloaded **0.79 GB** at 50 load customers and **1.22 GB** at 100.
Initial requested asset sets finished at **9.3/11.3 seconds p95**, respectively;
these sets include optional preloads and are not all required for the first frame.
No media work remained after the bounded drain. Winner timing runs from receipt
of the results response making the popup due until its decoded image is visible,
against the 500 ms target; it excludes settlement-to-poll latency.

The 100-customer retry failed its strict acceptance targets:

- Demon Fruit finished decoding **0.26-1.60 seconds after first table visibility**
  across all four browsers. The three-second `prepareLotArt` fallback releases
  the stage while decode is pending. Ronni was ready at reveal in all four.
- Bid p95 was **2.14 seconds** across **11 attempts**, all in the opening
  15 seconds. Three bids were accepted and eight correctly rejected as too low.
  This misses the one-second target; it is not a steady-state bidding sample.
  State/presence p95 improved from **1,395/3,056 ms** in the first 15 seconds to
  **630/1,004 ms** afterward. There were no expired visits or missed polls.

The current release promotes current artwork, gates reveal on decoding
with a bounded placeholder fallback, and reserves audio capacity for current cues.
Opening-burst bidding is measured separately from the winner test. These changes
passed the preceding checkpoint's public two-account functional checks above;
the latest presentation update did not repeat those checks or the 50/100-customer
public capacity trials. Do not call the
100-customer presentation fully verified yet.

The separate 100-client API trial provides broader bidding evidence:
**73 attempts, 14 accepted**, no unexpected HTTP errors, and state/presence/bid
p95 **685/1,640/846 ms**. That trial uses the same
four-per-worker SQL checkout gate and unchanged bidding/counter code. It does not
prove 100 simultaneous bidders. Bounding cold native SQL checkout previously
removed 50 opening-burst counter-admission failures without changing allowances.

The earlier single-connection 100-client media trial congested the development
path: cached-file median latency rose from 21 to 126 ms, state p95 reached 2.53 s,
one room reveal took 12.9 s and one Demon Fruit download took 12.5 s. The separate
generator comparisons remove local bulk traffic from the viewing link and provide
stronger capacity evidence. Different rounds and CDN locations mean this is not
an isolated measurement of one variable or a guarantee for classroom Wi-Fi.

The readiness observer now checks actual stage visibility, including loading and
blackout ancestors, and retains late decode times without erasing deadline misses.
A quiet two-browser baseline also passed Demon Fruit readiness in both browsers.

Each trial had **four real browsers**, with the remaining load customers replaying
public asset requests and API traffic. Accounts were prepared before measurement;
these are not simultaneous quick-registration tests. Observed ordinary transitions
and Prism entrance do not establish a complete multi-minute demo or its full
queued finale. The presentation laptop and classroom network remain manual checks.
Keep these optional stress trials separate from normal release verification.

Detailed remote evidence: [50-customer run](https://github.com/keenanselbee/cosc304-store/actions/runs/47783121420)
and [100-customer retry](https://github.com/keenanselbee/cosc304-store/actions/runs/47787776694).
See [architecture](architecture.md) for the manual workflow and paired-observer
commands. Detailed local evidence is retained in the private project archive.

### Single-person arrival reference

The [recorded reference](arrival-baseline.json) preserves the earlier reference
image `20835840f8ff` with one cold Chrome browser and no competing visitors or
measured administrator requests. Three separate one-minute samples used the same
10 Mbps download / 80 ms browser pacing as the local load trials. Browser and
local-proxy caches started empty each time; origin disk/SQL caches were not flushed.
Normal sound, motion, NPC artwork and opening timings were retained; NPC bidding
was disabled as in the compared load trials. Choices were automated, so real
human reading and decision time must be added.

**The measured solo arrival is 19.4-21.0 seconds, median 19.5 seconds**, from
starting shop navigation to a complete visible scene. About 13 seconds is authored
welcome/transition and fade. Accepted signup to complete scene took 15.2-17.0 s.
This is the reference for observed behavior, not approval of every existing delay.

| Stage | Solo median | Extra time at 50 | Extra time at 100 |
| --- | ---: | ---: | ---: |
| Shop loading and automated choices | 3.52 s | +0.35 s | +1.24 s |
| Signup, including any retries | 0.69 s | +1.49 s | +7.56 s |
| Welcome, shutter and footsteps | 10.79 s | +0.00 s | +0.05 s |
| Preflight and room navigation | 0.23 s | -0.01 s | +0.00 s |
| Room state/artwork preparation before fade | 2.08 s | +1.19 s | +1.35 s |
| Fade, configured for 2.2 s | 2.16 s observed | +0.04 s | +0.05 s |
| Complete journey | 19.45 s | +3.08 s | +10.27 s |

The load columns compare medians of the two rendering observers in each earlier
same-image trial. At 100, both observers needed a signup retry; total admission
was still only 96/100 on the first attempt and 98/100 after those retries. Stage
medians need not sum exactly to the median total. Three solo samples are a small
observed range, not a p95 estimate. Solo preparation ranged from 2.03 to 3.82 s,
so its apparent load delta is not proof of a consistent regression.

**Additional observed time is not automatically server serving time.** In the
solo samples, signup's browser-visible wait was 0.47-0.85 s, while the matching
local-origin request-to-header time was 0.10-0.23 s. The room HTML's local-origin
time was 0.02-0.07 s. Browser pacing, transfer, scheduling and decoding contribute
to the remaining wait. Older load reports lack these dynamic origin timings, so
they cannot establish the exact backend share of their added time. Future local
trials record both measurements. A slower welcome/fade suggests choreography or
browser scheduling changes; signup/preparation increases warrant investigation.

All three solo admissions succeeded with no unexpected request errors, and
sampled dialogue/item-art deadlines passed. However, two samples flagged about
1.01-1.02 s without ready current-item evidence during the initial fade. The
focused candidate below fixes the empty-waiting-state reveal; these original
failures remain in the reference and are not acceptable presentation time.
All three reports also retain the old ten-second aggregate-target failure; that
target does not describe the authored full entrance. Timing comparisons do not
erase either class of failure, and this reference is not a full-demo pass.

Review this reference after changes to entry speech/animation, first-round
sequencing/settings, initial assets or decode priority, authentication/SQL,
worker resources, caching/delivery, browser version or diagnostic definitions.
Use the [solo recording and comparison commands](architecture.md) to create a new
proposal, inspect changed stages and failures, and explicitly replace the reference
after review. The comparison tool flags changed runtime contents or image; it
never automatically makes a regression the new baseline. Stress tests remain
outside normal release verification. Detailed raw evidence is SHA-256-verified
under `Z:\backup\grukdemo\2026-12-07-single-person-baseline`.

### Local candidate readiness, pending deployment

The latest working-tree diagnostic image is
`sha256:6da3edef7fbfe9e8241c1e9be846d3a59763752db1b47b9583e68973c2516af0`.
It includes separate finale edits that are excluded from the arrival-readiness
checkpoint. These timings describe that diagnostic image. Normal release
verification builds the committed snapshot separately; its exact commit, image
and SQL smoke-check status are recorded in `tmp/releases/COMMIT/release.json`.
Local diagnostics use disposable SQL, four shared CPU cores, two real Chrome
viewers and synthetic HTTP customers. The local asset proxy coalesces requests;
it does not establish public CDN/tunnel behavior or classroom Wi-Fi capacity.
Each load sample lasts one minute and remains outside normal release verification.

The visual-readiness changes hold a customer's initial auto-start reveal through the
empty waiting snapshot until the opening item is known and decoded. A trace on
the reference image showed waiting at 0.84 s, presence confirmed at 1.65 s, and
the opening item published at 2.86 s after room document creation. The fade had
already started at 2.09 s; artwork appeared at 3.11 s. This was a real empty-table
handoff, not simply a late measurement. A deterministic waiting-to-gathering test
with delayed art recorded 304 incomplete-scene frames before the fix and zero
after it. A follow-up solo trial exposed the same issue while a sleeping room
woke, with a 0.66 s item gap. That failure is retained; the initial hold now also
covers sleeping. Its reduced-motion regression recorded 496 incomplete frames
on the intermediate image and zero on the final image. Paused rooms and
administrator views still open empty.

Optional reaction-image and spare-Gruk-pose warmups now wait until first reveal;
throw props have low fetch priority. On-demand poses/decorations still load when
needed. Initial scenery, audio and artwork quality are unchanged. That visual
pass changed no authentication, admission, SQL or request-limit code. Existing
uncommitted finale work was preserved in the built candidate.

Three visual-candidate (`2b5a652b2322`) solo samples completed in
**20.1-20.7 s, median 20.6 s**, with
zero initial artwork gaps, no unexpected browser/request errors and all sampled
speech/item-art deadlines met. They exercised both waiting and sleeping arrivals.
Preparation before the fade was 2.76-2.78 s, followed by the unchanged 2.17 s
observed fade. Compared with the original reference, median preparation increased
by 0.69 s and total arrival by 1.17 s; the old reveal overlapped with missing item
artwork in two samples. This is a reliability improvement, not evidence of faster
arrival. All 20 optional reaction/spare-pose requests began at first reveal in
each sample. Deferral changes ordering, not total asset bytes. The original
reference is preserved; a separate candidate reference is retained for review.

The current signup optimization removes repeated password hashing from
**Quick Character** admission. Before the change, a one-minute 100-person profile
admitted 93/100; seven requests hit the unchanged eight-second deadline. All 100
server signups eventually completed, illustrating why retry ownership matters.
Hash-slot wait was 6.42 s p95, actual hash work 0.35 s, and SQL calls 0.14 s.
The workers received 78/22 signups. A separate 40-hash scheduling comparison did
not improve throughput by reducing concurrency, so hashing limits are unchanged.

Unclaimed customers already cannot authenticate by password. Each worker now
generates one random, unusable Argon2id placeholder for that field; customer IDs,
signed visits and SQL ownership remain individual. Claiming atomically replaces
it with a fresh, individually salted password hash before enabling password
login. Hash strength, rate limits, CSRF, timeouts, allowances and existing SQL
records are unchanged, with no migration. The matching candidate profile admitted
100/100 first attempt: HTTP signup p95 was **2.26 s**, maximum 2.52 s, with no
per-signup hash work. Remaining rate-limit handling was 1.81 s p95 and remains
enforced. Both browser journeys completed in 21.4/22.4 s with zero initial gaps.
These capacity results apply to Quick Character. Password registration and
account claiming still require individual Argon2 work; simultaneous bursts of
those actions were not capacity-tested in this pass.

With profiling removed, the separate 100-person sample again admitted **100/100
first attempt**, with HTTP signup p95 **1.93 s**, maximum 2.22 s, no request errors
and no missed schedules. Both browser signups took about 0.52-0.53 s. Complete
scenes took 22.3/23.4 s, but this sample **failed visual readiness**: one newly
arriving customer appeared as a seated placeholder for 77 ms at the start of
the fade. A roster update arrived 81 ms after reveal started, adding that figure
after the initial crowd had decoded. Background and current/next item artwork
remained ready, and sampled speech deadlines passed. Preserve this failure;
do not treat successful admission as a clean 100-person presentation pass.
The ordinary-startup state p95 was 121/450 ms at 50/100 players. The slowest
100-person state response was 2.09 s and presence response 3.65 s. These are
arrival samples without bids, not new bidding or full-sequence verification.

The audience-readiness candidate isolates that first-fade case with a genuinely
delayed newcomer image (1.8 s). The preceding image showed **190 unfinished-figure
frames and 189 early-name frames**. The candidate shows **zero of each**, with one
room reveal, retained existing figures and the latest name/bid after loading.
Newcomers now stay outside the displayed scene until their artwork decodes;
initial crowd readiness still uses the original room gate. Normal/reduced motion
and departure during loading pass. An intentional image failure still produces
the explicit seated fallback and name, without exposing either before failure.
This changes presentation only; admission, ownership, limits and asset quality
are unchanged. The load observer and its visual acceptance criteria are unchanged.

The audience-only candidate (`299923d60141`) had **zero initial artwork gaps** in
its separate 100-person arrival sample, no
missed schedules or sampled media deadlines, and complete browser journeys of
**21.7/22.9 s**. However, it **failed admission at 99/100**: one HTTP customer's
generated-name selection returned 422 because the name was taken before signup.
There were no signup timeouts. HTTP signup p95 was 2.30 s, maximum 2.65 s;
state p95 was 231 ms, maximum 1.95 s. The two browser signups took 0.34/1.36 s.
The diagnostic records both the rejected response and that client's failed entry,
not two failed customers. Its strict failure remains; this sample was not repeated.
Names are checked when offered and again at insertion, so a simultaneous offer
race can still reject the first submission. The current collision-recovery change
returns fresh browser-bound choices in that same 422 response. It selects a fresh
name for the chosen race and focuses Join, requiring one explicit confirmation.
Recovery therefore takes **one action instead of roll/select/join**, with no extra
suggestion request. No account is created or renamed without confirmation; the
occupied account, identity keys, limits and database records remain protected.
There is no migration or name-reservation service. A bounded-generation failure
retains manual rolling. The name pool and first-attempt collision probability are
unchanged, and the previous 99/100 result remains a failure.

The forced two-browser SQL race reproduces the old missing recovery response,
then verifies one winner, a still-unclaimed loser, signed replacement ownership,
distinct recovered identity, retained race and unchanged winner allowance/balance.
The focused security suite passed **55 tests**, including the required 35-browser
shared-IP scenarios. A subsequent **11-test Quick Character run** also passed the
added generation-exhaustion fallback and invalid-token assertions (56 distinct
tests across both runs). Native Chrome and Firefox each used a real competing
registration to take an offered name, then verified the actual 422, fresh choices,
one keyboard confirmation, separate identities, unchanged rival balance, audio
and clean cleanup. The fixture no longer fabricates the collision response.
All 103 JavaScript tests and built-image packaging/audio checks passed. No large
arrival burst was repeated for this recovery-only change; these focused checks
do not establish 100-person capacity or eliminate first-attempt collisions.
The isolated one-minute solo recheck completed in **20.3 s**, with no initial
artwork gaps, request errors or sampled media deadline misses: shop/choices 3.46 s,
signup 0.93 s, welcome/shutter 10.79 s, navigation 0.23 s, preparation 2.76 s and
fade 2.16 s. Relative to the preceding audience candidate's solo, signup rose
0.81 s while shop/choice time fell 1.22 s and total time fell 0.48 s. One sample
does not establish a speed improvement or explain this variation. The matching
signup request spent 109 ms in the measured local-origin interval; the remaining
browser-visible wait is not evidence of 0.93 s of server processing. The original
three-sample reference is unchanged; the raw report retains its legacy ten-second
aggregate failure. Bidding, deed timing and queued Prism load trials were not
repeated for this entrance-only change.

The independent 50-person sample admitted **50/50**, with HTTP signup p95 1.40 s,
maximum 1.56 s, state p95 130 ms and no request errors, missed schedules or initial
artwork gaps. Browser journeys took **21.1/22.1 s**. The same-image solo recheck
took **20.8 s**: shop/automated choices 4.69 s, signup 0.11 s, welcome/shutter
10.81 s, navigation 0.23 s, room preparation 2.79 s and fade 2.18 s. It had no
initial gaps or sampled media deadline misses. The 50/100 journey medians add
0.78/1.49 s relative to that solo sample, including browser scheduling and decode
time. Compared with the preceding signup solo, this solo total rose 0.81 s while
room preparation fell about 0.10 s; most of the increase was in shop/choice time.
These isolated samples do not establish a speed improvement or replace the saved
three-sample reference. All full-UI reports still fail the retained legacy
ten-second aggregate target; the 100-person sample additionally fails admission.

One isolated solo recheck on the signup candidate completed in **20.0 s**, with
0.50 s browser signup, 10.80 s welcome/shutter, 2.89 s room preparation and
2.17 s fade. It had zero initial gaps or sampled media deadline misses. The
50/100 browser-journey medians added 1.78/2.85 s relative to this sample; added
time includes shop loading, scheduling and decoding, not just server work.
This single comparison does not replace the three-sample original reference or
the preceding visual candidate's separate proposed reference.

**Prioritize first-arrival reliability and complete visual reveal.** The previous
API-assisted arrival measurements excluded welcome speech and shutter animation.
They admitted 50/50 and 100/100, with API entry p95 5.43/11.01 seconds and two room
reveals per trial under ten seconds. They did not establish the actual first-time
UI experience. The newer diagnostic drives both observers through the real shop
controls and synchronizes all signup submissions. It measures signup, authored
transition, room navigation, decoded artwork and completed scene separately.

| Actual UI arrival sample | First-attempt admission | Complete scenes in the two browsers | Initial artwork gaps |
| --- | --- | --- | --- |
| 50, baseline | 50/50 | 25.3 / 25.8 s | Background up to 0.51 s late; initial audience up to 2.28 s late |
| 100, baseline | 93/100 | Neither observer reached the room | Five HTTP and two UI signup timeouts |
| 50, preceding candidate `20835840f8ff` | 50/50 | 22.1 / 23.0 s | Zero |
| 100, preceding candidate `20835840f8ff`, corrected diagnostic | 96/100; 98 after the two UI retries | 29.6 / 29.8 s | Zero; admission still failed |
| 50, focused candidate `2b5a652b2322` | 50/50 | 22.4 / 24.5 s | Zero |
| 50, signup candidate `67a8522421bf`, ordinary startup | 50/50 | 21.6 / 22.0 s | Zero |
| 100, signup candidate `67a8522421bf`, ordinary startup | 100/100 | 22.3 / 23.4 s | One arriving figure unavailable for 77 ms during the initial fade |
| 50, audience candidate `299923d60141` | 50/50 | 21.1 / 22.1 s | Zero |
| 100, audience candidate `299923d60141` | 99/100 | 21.7 / 22.9 s | Zero, but one generated-name collision failed admission |

The focused 50-person sample used **Quick Character**, with synchronized signup
submissions. Its median complete journey was 23.42 s, 2.80 s above the matching
candidate's solo median. Browser signup took 2.47/3.82 s; matching local-origin
request-to-header waits were 2.27/3.07 s. The 48 HTTP clients' signup requests had
p95 3.70 s and maximum 3.85 s. Use these signup stages rather than the legacy
`metrics.signup` field, which combines HTTP entrance and full browser-journey
clocks. Room preparation took 3.27/3.82 s, median 0.76 s above solo. There were
no unexpected request errors, missed schedules, expired visits or pending media;
all 13,200 mirrored media requests returned 200, and all six observed speech
cues and the sampled Thundergrumble/Cube artwork met their deadlines. Optional
reaction/spare-pose warmups began at reveal in both browsers, and the lossless
background was reused from the welcome preload. This one sample does not show
a speed improvement over the preceding 50-person sample. The subsequent signup
candidate's separate 50-person trial admitted 50/50, with HTTP signup p95 1.08 s
and maximum 1.17 s. Browser signup took 0.57/0.84 s and both scenes completed
without initial gaps, request errors or sampled media deadline misses. Its two
journeys were 1.65 s faster on average than the preceding 50-person sample;
these remain small samples, not latency guarantees.

Times start with the measured cold arrival, include automated shop choices and
exclude human decision time. The preceding candidate's room navigation to completed
scene took 5.47-5.65 seconds at both sizes, including the 2.2-second fade. About
10.8 seconds elapsed between accepted signup and room preflight for welcome
speech and the shutter. Do not interpret all this time as network loading.
The unchanged lossless background transferred once during the welcome, then both
browsers reused it with zero transfer after navigation. No image/audio quality was
reduced. The local proxy now forwards origin cache headers; because the baseline
omitted those headers, these single-sample timings are not an isolated causal
estimate of the optimization's speed benefit.

The visual change replaces the three-second unconditional reveal with decoded
background, initial crowd and current-item readiness. Slow loading gets a visible
recovery message after eight seconds; later arrivals do not restart the initial
gate. A deterministic five-second background delay exposed 186 incomplete-scene
frames in the baseline and zero in the candidate. The accepted-signup path warms
the background using a low-priority image. Its first link-prefetch version caused
a duplicate download and was replaced. Entry preflight now uses HEAD, preserving
its access/redirect checks while avoiding a cancelled HTML body before navigation.

The corrected 100-person trial still hit the eight-second signup deadline: two
HTTP clients and both browsers failed their first attempts; API signup p95 was
7.76 s. Both browsers recovered through their ordinary retry, leaving 98 completed
admissions. The preceding same-image trial admitted 97 on the first attempt and
had API signup p95 7.86 s. Its browser retry exposed a diagnostic
error that counted the old visible error again before the retry completed; its
raw result remains failed and its completed-count field undercounts recovery.
The diagnostic now records each request's rejection/success separately. An
unexpected cancelled shop-frame image also remains recorded as a failure.
Abandoned proxy requests caused a cleanup delay; the diagnostic now closes both
sides, with cleanup completion logged explicitly.
The corrected one-minute sample exited cleanly after collection and cleanup.

All full-UI samples remain **overall failures** under the retained ten-second
aggregate reveal target. The separate visual check passes only when both scenes
complete with zero initial gaps; it cannot erase admission, request, audio or
timing failures. The candidate's sampled item-art and dialogue deadlines passed.
The tests use only two rendering browsers, so they do not prove that every
student's device decodes or plays media on time.

Other isolated local evidence remains useful but is not a complete demo pass.
These bidding, winner and Prism samples preceded the visual-arrival changes and
were not repeated in this focused pass:

| Workload | 50 players | 100 players |
| --- | --- | --- |
| Opening-burst bids | 150 attempts / 48 bidders; bid p95 161 ms, opening p95 116 ms | Latest ordinary-startup sample: 153 attempts / 98 bidders; whole-minute bid p95 629 ms, opening bid/state p95 262/506 ms |
| Separate book winner | Decoded deed visible 28.6 ms after results receipt | 51 ms |
| Queued and sold Prism | 18/18 speech cues ready; decoded dark sprites, storm playback and aftermath reached | Same sampled deadlines passed; zero reset errors |

One earlier 100-player opening failed at bid/state p95 1,065/1,121 ms. A cold
repeat passed without changing the image, and prewarming did not consistently
improve state latency. The candidate reuses successful heartbeat state for one
second before the next routine poll, reducing measured state GETs by 10.5%.
This is demonstrated request reduction, not a proven latency improvement. Failed
heartbeats, reconnection and uncertain bids still trigger timely state recovery;
the slowest state response in the final bidding sample was 2.80 seconds.

Earlier admission improvements expand/filter the generated-name pool and avoid
rehashing known collisions or successful retries. Names remain display values;
identity, ownership, Argon2id, allowances, database data and request limits are
preserved. No server authentication, database or limit changes were made in the
visual-arrival pass. The preceding 75 focused Python/SQL checks, including the
35-browser shared-IP scenarios, ownership, CSRF, rollback and administrator access
after another browser's failed guesses, remain applicable.

The signup change passed **54 focused Python/SQL tests**, including shared-IP
Quick Character claiming, individual registration/reconnect, shared-account
isolation, CSRF, rollback, limits and administrator access after failed guesses.
A new test supplies a known placeholder plaintext and verifies that it cannot
authenticate either guest, merge their identities or affect the other customer's
password when one claims their account. The test database was removed afterward.

The preceding visual candidate passed **103 JavaScript tests**, including
baseline-comparison and first-visitor checks, disposable startup and built-image
packaging/audio checks. Its full browser fixture passed failed-first-
poll recovery, crowd updates, delayed background and normal/reduced-motion round
transitions with zero wrong-art frames, worker restart recovery, private deed
authorization and immutable winner charging, then exited with clean cleanup.
This is a regression fixture, not a complete multi-minute demo-sequence pass.
The audience-readiness candidate also passed all **103 JavaScript tests**, the
full browser regression (including the new delayed-arrival cases), built-image
packaging/audio checks and clean cleanup. The first full run failed the old
returning-member assertion, which assumed two animation frames were sufficient.
It now waits at most five seconds for the returning figure's decoded artwork and
still requires its identity, self label and other existing audience behavior.
The initial delay fixture also failed because its URL matcher missed nested
character directories; its corrected matcher requires exactly one delayed request.
Both diagnostic failures are preserved alongside the reproduced runtime failure.
Native Firefox also passed actual Quick Character entry, deliberate collision
recovery, trusted-click audio, keyboard previews and identity checks on this image,
then exited cleanly. Chrome supplied the separate load/solo observations. These
checks do not establish playback across 50 or 100 real classroom devices.
The signup candidate passed built-image packaging/audio checks and ordinary
disposable startup. Native Chrome and Firefox passed actual signup, collision
recovery, trusted-click audio, laptop viewport, keyboard previews and account
identity. An initial Chrome host-setup state request failed without recording
its HTTP status; its cause remains unconfirmed. Firefox passed, but that runner
lingered after its results were written and was stopped after preserving them.
The fixture now reports failing setup statuses, uses the existing proxy cleanup
helper to close both request sides, and separates its one-second host API loop
from live-page polling. Customer flows and assertions remain unchanged. The
Chrome diagnostic retry passed and exited cleanly; the original failure remains.
Both engines then passed with the corrected host setup and clean proxy shutdown.
An earlier image's initial keyboard check failed because its preceding fixture left the room
paused without a current item; that failed result is retained. The compatibility
fixture now stages the disposable room explicitly and still requires multiple
enabled previews. Chrome supplied the full-UI load observations; the broader
regression fixture used Edge. Earlier checks decoded all 210 unchanged MP3s in
Chrome and Firefox. Native macOS Safari and classroom-device playback remain
unvalidated; the Windows WebKit test build exposes no Web Audio.

The HTTP simulator follows browser generation/revision and sold-Prism visit
expiry. Unexpected reset responses remain failures. The audience fixture isolates
synthetic results from live updates and checks the 249/250 ms curse boundary.
Browser cleanup closes proxy requests and restores disposable workers. Earlier
failures, including stale-generation responses and fixture races, remain archived.

The preceding visual pass's raw reports, failed intermediate candidates, proposed
solo reference and reviewable source snapshots are SHA-256-verified under
`Z:\backup\grukdemo\2026-12-07-first-item-readiness`. Earlier visual reports remain
under `2026-12-07-visual-arrival`; the preceding admission and bidding
evidence is retained under `2026-12-07-arrival-readiness-followup` and
`2026-12-07-opening-burst` in the same private archive.
Signup profiles, the scheduling control, the failed 100-person visual sample,
browser setup/cleanup failures, final checks and a patch isolating this pass from
the previous uncommitted work are SHA-256-verified under
`Z:\backup\grukdemo\2026-12-07-quick-signup-queue`.
Audience-readiness reports, diagnostic failures, comparisons and the patch against
that signup snapshot are SHA-256-verified under
`Z:\backup\grukdemo\2026-12-07-audience-arrival-readiness`.
The forced collision failure, security/browser checks, solo comparison and a patch
against that snapshot are SHA-256-verified under
`Z:\backup\grukdemo\2026-12-07-collision-recovery`.

**50 players have stronger local arrival evidence. The latest 100-person sample
has clean observed artwork, but 99/100 admission because of a generated-name
collision; it is not a clean capacity pass.** The candidate is now deployed after
committed-image verification and public two-account browser smoke checks, without
migration or reset. Public capacity has not been remeasured. Hold the room
while students arrive for a controlled 50-player rehearsal. Concurrent-name
recovery now has focused SQL/browser evidence; obtain
separately authorized public delivery evidence before any public capacity claim.
Public CDN/tunnel delivery under load, laptop/classroom conditions and a complete multi-minute
demo sequence remain separate checks.

Browser audio uses **210 MP3 copies totaling 4.50 MiB**, down from **25.17 MiB**
of WAV transfers, with at most **1.75 ms** measured Chrome decode-duration drift.
Editing sources are excluded from deployment. The lossless auction background
and full-resolution deed PNG downloads remain unchanged. Current speech and
essential ambience take priority, next-item dialogue preloads, obsolete lookahead
is cancelled and essential crowd retries use roughly 1-5 seconds. The lineup
preview adds no API requests or periodic timers.

Production retains two web workers, 64 threads and 512 connections each,
120-second origin keepalive and four concurrent SQL counter batches per worker.
Memory limits remain SQL **4,608 MiB**, web **768 MiB**, scheduler **256 MiB**,
renderer **768 MiB** and tunnel **128 MiB**. No administrator priority, extra
service or server upgrade was introduced.

Local auction demos use the same production SQL topology with separate disposable
data. The old in-memory rehearsal engine and simulation-only controls are retired;
shop/showcase development and the small NPC-policy sampler remain available.

SSH is `root@165.227.52.171`, project `/opt/gruk`, with verified ED25519 fingerprint
`SHA256:yxI4/xsr6WvivLZwjmQev/5FIrJd9iBCh0B/OXJcmU8`. The private environment contains
the restricted web/scheduler/renderer credentials. The `gruk-demo` tunnel routes
`gruk.bid` to `http://app:5000`; HTTPS and private networks remain unchanged.

Do not combine the production file with `docker-compose.yml` or expose the local
teaching stack to the Internet.


## Release an update

Class-demo data is disposable. **Database backup, off-server copying and backup
restoration rehearsals are not release requirements.** Use `--skip-backup` for
demo publishing. It skips backup creation and download; it does not delete data.
Normal setup preserves compatible records. If a clean reset becomes necessary,
perform it deliberately during maintenance: it erases accounts, orders, balances
and winnings. Do not reset automatically when activation fails.

Verified bundles are stored under `tmp/releases/COMMIT`. Before deployment, the
release manifest must record `smoke_checked: true` and `checked_backend: sql`.

For a new application build, commit intended runtime changes, then verify once:

```powershell
python scripts/release.py verify --revision HEAD --auction
```

Verification uses the committed Git archive, builds Linux/amd64, runs image and
packaging tests, then checks SQL-mode production activation/HTTP with disposable
data. It does not use the working database or production secrets. For an existing
bundle, use `python scripts/rehearse-release.py tmp/releases/COMMIT --auction --smoke-only`
only when a changed release helper/startup path needs checking. Do not repeat the
capacity trial for a publishing-only change. `--recovery` remains an optional
extended diagnostic; it is not part of normal demo preparation.

For an approved update to a configured server:

```powershell
python scripts/release.py deploy tmp/releases/COMMIT --host root@165.227.52.171 --skip-backup
python scripts/release.py status --host root@165.227.52.171
```

Add `--migrate` only for schema upgrades or changed worker grants. The first
schema-4-to-20 upgrades and resource-limit configuration are complete.
The tool verifies bundle hashes, loads the tested image, records the old image,
stops public access and writers, runs authorized setup, starts the candidate and
checks SQL-backed HTTP before reopening the tunnel. It never rebuilds on the
server. Keep SSH host-key verification, private `.env.production` mode 600 and
the existing private Gruk password. Expect a short maintenance outage.

After publishing, check normal `gruk.bid` HTTPS with two customer accounts:
entry, competing bids, one winner charge, the winner popup, private Loot/deeds
and reconnect. Check the shop, scheduler/renderer health and host resources.
The actual presentation laptop remains a separate graphics/device check.

If activation fails with the old schema still intact, the tool can restart the
compatible old image. If the schema changed, access stays closed for a forward
fix or deliberate demo reset; no database restoration/reset runs automatically.
Inspect status and `/opt/gruk/release-state.json` before retrying an interrupted
release. Remove a stale `release.lock` only after confirming no release is active.
Explicit code rollback requires a matching schema and a recorded release ID:

```powershell
python scripts/release.py rollback --host root@165.227.52.171 --to RELEASE_ID --skip-backup
```

The public release checker identifies itself as `Gruk-Release-Check/1.0`.
Cloudflare rejects Python's default client identification from this Droplet;
the named checker and real browsers pass without relaxing Cloudflare settings.

Setup preserves existing catalogue content and room settings. During auction
activation, the release helper runs the existing privileged catalogue importer
with `--current-event`, while writers are stopped. This brings current item art
and dialogue into the open event without changing saved rounds, awards, balances,
settings or existing lineup order/enabled flags. The approved shared ten-item
lineup was previously applied at an idle opening boundary,
preserving the current position and queued overrides. Future deliberate lineup changes
use `--current-event --apply-lineup` through privileged setup with writers stopped.
No schema migration or reset is needed for content updates. Verify
settings and winner deeds after publishing rather than relying on health alone.
Shop content uses the separate `gruk.database.shop_catalogue` preview and `--apply`
commands through the active release's privileged setup service. Use that release's
Compose file and image override, not the older bootstrap Compose in `/opt/gruk`.
The current release checker verifies the fifteen approved product IDs on All and
the exact products in every category; an incomplete shop fails the release smoke
check with an import instruction. It does not silently import content or reset SQL.

Backups remain available by omitting `--skip-backup`: SQL checksum backup and
`RESTORE VERIFYONLY` run before migration, then the local tool downloads and
checks copies under `tmp/release-backups/backups`. Preserve any wanted copies
privately before clearing temporary files. This is optional for this project.

## Automated checks

`.github/workflows/verify-release.yaml` builds the image and runs its regression
and packaging checks for pull requests and pushes to `main`. Documentation and
design-source-only changes skip that job. These routine runs do not export image
archives or rehearse deployment.

Use a manual workflow run to prepare a release bundle, including the production
startup/HTTP check. Select **rehearse** for the full recovery drill when relevant.
Successful manual runs retain the bundle for 14 days. Download and extract it,
then pass its directory to `deploy`. CI uses no production secrets and never
deploys. The workflow becomes active after an authorized push to GitHub.
Manual builds use `--auction`; selecting **rehearse** adds `--recovery` to that
same command instead of starting a second rehearsal. The artifact also retains
the committed SQL recovery fixture for a deliberate later rerun.

During development, use [focused tests](architecture.md#development-and-deployment). A successful CI
release bundle can be deployed directly; do not rebuild/retest the same source
locally merely to produce another equivalent bundle. Check presentation changes
in a browser, including keyboard access and reduced motion.

`requirements.txt` declares direct dependencies; `requirements.lock` fixes the
tested transitive versions. The Docker base, production SQL and tunnel images are
pinned by digest. Update these deliberately and rerun verification/rehearsal.
APT packages may still change during a rebuild, which is why deployment transfers
the exact tested image instead of rebuilding it on the server.

## Prepare the server for the first installation

Create a Basic Droplet with Ubuntu 24.04 LTS, Intel/AMD x86-64, 8 GB RAM and 4 vCPUs.
Confirm the current price before purchasing; this is the selected demo size to verify under
classroom load. Use SSH-key authentication and keep the private key on your computer.
See [DigitalOcean's creation guide](https://docs.digitalocean.com/products/droplets/how-to/create/).

Attach a [DigitalOcean Cloud Firewall](https://docs.digitalocean.com/products/networking/firewalls/how-to/configure-rules/)
allowing inbound SSH (TCP 22) from your administration IP address only, with outbound
traffic allowed. Update the SSH allowance if your IP changes. Do not add public
80, 443, 5000 or 1433 rules: website traffic enters through the outbound tunnel.
Install Docker Engine and the Compose plugin using the
[official Ubuntu instructions](https://docs.docker.com/engine/install/ubuntu/).
The server commands below assume an SSH Bash session as root; use `sudo` for Docker
and protected paths if using a non-root administrator.

## Upload the reviewed source

Export a committed revision locally in PowerShell. This includes tracked project
files, not your environment file, private marker credentials or external archives.
`.dockerignore` excludes documentation, tests and design/reference artwork from
the runtime image even when they are present in the source archive. Local tests
remain available through the development Compose bind mount.
Replace `SERVER_IP` with the Droplet's address. Verify the SSH host fingerprint
against the server console before accepting it.

```powershell
New-Item -ItemType Directory -Force tmp | Out-Null
git archive --format=tar --output=tmp/gruk-deploy.tar HEAD
scp tmp/gruk-deploy.tar root@SERVER_IP:/root/gruk-deploy.tar
ssh root@SERVER_IP
```

On the server, for the first deployment:

```bash
install -d -m 700 /opt/gruk
tar -xf /root/gruk-deploy.tar -C /opt/gruk
cd /opt/gruk
docker compose version
```

For later releases, use the release tool above. The fixed Compose project name
`gruk-demo` retains the existing production database volume.

## Prepare privately

On the server, create the private configuration:

```bash
cd /opt/gruk
umask 077
cp .env.production.example .env.production
chmod 600 .env.production
nano .env.production
```

Alternatively, transfer a completed private environment file over SSH and set its
permissions to 600. Do not overwrite an existing configured file with the example.
Set `PUBLIC_HOST` to your
domain without `https://`. Replace every password/key placeholder with a private
value, using distinct values for the SQL logins and Flask key. It is excluded from Git and the
Docker image. For example, generate each value with a local Python installation:

```bash
python3 -c "import secrets; print('Gruk!' + secrets.token_urlsafe(32))"
```

`GRUK_PASSWORD` is the private website administrator password (10 to 128 characters).
Use the same value in local `.env` and the server's `.env.production`.
Keep its actual value only in ignored private configuration and provide it privately
to markers. Do not put it in the README, sample configuration or source code.
`DB_ADMIN_PASSWORD`
is used only by SQL Server and the explicit setup job; the running app receives
the restricted `DB_APP_PASSWORD` instead. Keep SQL passwords unchanged after
initial setup unless deliberately rotating the corresponding SQL login.

Run these commands from the project directory in the server Bash session:

```bash
demo() {
    local release_dir
    release_dir=$(python3 - <<'PY'
import json
from pathlib import Path
state = Path('release-state.json')
if state.exists():
    release = json.loads(state.read_text())
    if release.get('pending'):
        raise SystemExit('Inspect the pending release before maintenance.')
    print('releases/' + release['current']['id'])
PY
    ) || return
    if [ -n "$release_dir" ]; then
        docker compose -p gruk-demo --env-file .env.production \
            -f "$release_dir/compose.production.yaml" -f "$release_dir/image.json" "$@"
    else
        docker compose -p gruk-demo --env-file .env.production -f compose.production.yaml "$@"
    fi
}
# First installation only:
demo build
demo --profile setup run --rm setup
demo up -d app
demo ps
demo logs --tail 30 app
```

The `demo` function selects the recorded active image after managed releases;
before the first managed release it uses the original Compose file. Define it in
each SSH session, from `/opt/gruk`. Do not bypass it with the original Compose
file after a managed deployment, and do not rebuild an active managed release.

Wait for the app to be healthy. This starts no public connection. Setup creates
the fantasy store, enables `gruk` with your private password, and disables sample
logins including Grog. Customers register individual accounts.
Supply the shared local/live Gruk credentials privately to markers. The old public
administrator password is not used in either environment.
Visitors can browse without signing in. Auction entry requires registration or
login; SQL participation and balances belong to each customer and event. The
local source includes the account-backed SQL auction, scheduler and deed renderer.
The deployed SQL auction and its public verification are recorded at the top of
this guide. Recheck affected public behavior after subsequent releases.

Setup preserves store records when repeated. It applies migrations and updates
the private Gruk password if changed, and keeps the shared Grog login disabled. Normal app restarts neither run setup nor
reset passwords/data. Database reset is unavailable through the public website.

## Configure or recover the domain connection

The published connection is already configured. These steps document setup or
recovery; use them for a new installation or an explicitly approved change:

1. In Cloudflare, create a remotely managed Cloudflare Tunnel for the domain.
   Put its connector token in `TUNNEL_TOKEN` in `.env.production`.
2. Add a published application route for `gruk.bid`, leaving subdomain and path
   blank. In a single **Service URL** field, enter **http://app:5000**, including
   the protocol. If the form separates type and address, select **HTTP** and enter
   **app:5000**. Leave the origin Host header unchanged. The Docker connector
   resolves this private service name.
3. Enable **Always Use HTTPS** for the domain. Keep Cloudflare's standard DDoS
   protection enabled. Do not add a rule that caches application HTML.
4. Start the connector:

   ```bash
   demo --profile public up -d tunnel
   demo logs --tail 30 tunnel
   ```

5. From another network, check HTTPS, customer registration/entry, private Gruk login, admin
   access and logout. Confirm the old shared logins fail, customers can shop and
   download their own Loot, and customers cannot open Admin or reset the database. Check that app
   and SQL ports have no public forwarding. Provide the private admin login only to authorized markers through the separate submission file.

The app accepts Cloudflare's client-IP and HTTPS headers only with explicit tunnel
trust enabled. This is safe only while its ingress network stays private and the
connector is the only external entry point. Other forwarded-IP/host headers are
ignored. Cloudflare reduces direct flooding risk; these measures cannot guarantee
an uninterrupted demo against every denial-of-service attempt.

Before the demonstration, check normal HTTPS access and the audiovisual flow from
another network. Run the 35-browser shared-IP scenarios after authentication or
request-limit changes, and focused activation/startup checks after publishing changes.
These checks do not replace mixed-load or actual-host capacity testing.

The deployed [production deed queue/cache](architecture.md#production-deed-queue-and-cache)
uses two Gunicorn processes and a separate supervised renderer with a private
shared artifact volume, disk/queue quotas, restricted job permissions and restart
recovery. Web filesystems remain read-only and cached deeds retain ownership checks.
Use the [classroom acceptance workload](auction-plan.md#classroom-traffic-and-acceptance)
for later capacity changes, including normal classroom DNS/tunnel access.

See [architecture](architecture.md#accounts-and-request-protection) for the
current browser/network limits and their scope.

## Stop, restart and recover

The SQL auction scheduler supervises one worker inside its existing container.
A worker crash exits the service; 30 seconds without a completed loop attempt
triggers termination (at most five additional seconds before forced kill) and
the existing Docker restart policy. Transient SQL failures retry with bounded
delays. The separate three-second SQL heartbeat disables auction mutations while
unhealthy; neither process liveness nor Docker's health label authorizes a bid.
Recovery resumes saved auction state and respects manual pause. A normal empty
room is healthy and follows the existing grace/sleep/wake rules; NPCs do not keep
it awake. Invalid persisted state fails safely and needs diagnosis instead of
an automatic financial reset. These protections are part of the deployed SQL auction.

```bash
demo stop tunnel             # Immediately disconnect public access
demo restart app             # Restart without changing data
demo start app              # Resume the existing selected app
# Wait for healthy status in `demo ps`, then:
demo --profile public start tunnel
demo stop                    # Stop the private services too
```

Ordinary restart/setup retains the database volume. Demo data may be deliberately
discarded during maintenance, but `down -v` is destructive and is not a normal
restart command. A fresh database needs privileged setup, the existing private
Gruk password and new customer accounts. Keep reset disabled in the public browser.
Backups are optional; use the release command without `--skip-backup` if wanted.

To rotate the website administrator password, stop public access, update
`GRUK_PASSWORD`, rerun `setup`, then restart the app and verify login. Existing
Gruk sessions are invalidated. Ordinary logout affects only the current browser.

For the concrete protection scope and remaining auction work, see
[architecture](architecture.md#accounts-and-request-protection) and [auction plan](auction-plan.md).
