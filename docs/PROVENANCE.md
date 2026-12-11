# Provenance

Credits for **Mathijs Deelen and Keenan Selbee's COSC 304 project**. This overview
records significant external sources and AI assistance. See the [README](../README.md)
for setup and features, [architecture](architecture.md) for implementation, and
[hosting](hosting.md) for deployment and recovery.

## AI assistance

[OpenAI Codex](https://openai.com/codex/) generated and revised code, tests and
documentation from the students' requirements and feedback. Its contributions
include shop presentation, catalogue setup, accounts and Loot, checkout and
shipment transactions, security controls, auction entry and item previews,
animation and audio integration, deployment utilities and repository organization.
It also helped draft Gruk's dialogue, item descriptions, design plans and commit
messages. Keenan and Mathijs directed the project and reviewed the resulting work.

Keenan implemented SQL queries and helpers in the initial partial auction backend
and directed its scope and coding style. Codex assisted with database setup,
migrations, catalogue validation, and completion and revision of auction functions.
Keenan and Mathijs reviewed and edited the more complex AI-generated SQL.

OpenAI's built-in image generation tool created and revised mockups and artwork
from the agreed fantasy theme and selected references. Keenan selected references,
reviewed iterations, extensively edited the auction-room background, adjusted
Gruk's colouring across multiple poses and manually edited the Thundergrumble
sword before relighting.
Detailed generation records and recorded checks remain in the asset logs below.
The students are responsible for understanding and verifying submitted work.

## Artwork and inspirations

**Website artwork (`static/images/`, including subfolders): AI-generated, with manual edits by Keenan.**
OpenAI's built-in image generation tool creates and revises website artwork from
the agreed cartoon fantasy theme and selected visual references. Artwork is
reviewed for visual fit, readability at intended sizes and transparency where
applicable; placement and texture repetition are checked during page styling.
Pillow creates browser WebP copies and resizes character, lantern and icon copies
for their displayed sizes without generating new artwork. Registered animation
atlases retain their registered dimensions; the auction background stays lossless. Originals remain
available for source editing and deed rendering.
Pillow also creates cool, dark character variants for the Astral Prism finale
using a fixed colour adjustment, preserving the original poses and transparency.

- [Lab 8 asset log](lab8-asset-prompts.json): shop artwork, filenames and prompts.
- [Lab 10 asset log](lab10-asset-prompts.json): auction artwork, references, manual
  contributions and validation. Auction-item prompt summaries are retrospective
  descriptions, not verbatim transcripts; original records are preserved privately.

Inline SVG icons, CSS shutter hardware and browser-drawn particles are
code-created visuals.

This is an unofficial, noncommercial educational project. Referenced characters
and designs belong to their respective rights holders, who do not endorse the
project. Referenced material is used for education and creative commentary, with
the intention of qualifying under applicable fair dealing or fair use provisions.

### Item inspirations

This is the central reference attribution for these items. Original URLs for
user-supplied reference images were not supplied. Detailed adaptation processes
are recorded in the asset log; attribution does not imply publisher approval.

| Inspiration ID | Project item | Inspiration | Adaptation notes |
| --- | --- | --- | --- |
| demon-fruit | Demon Fruit | Devil Fruits — One Piece | Generated spiral fruit with a swimming drawback, based on a text description of the reference. |
| wish-orbs | Seven Orbs of Questionable Wishes; the dragon | Dragon Balls and Shenron — Dragon Ball | Generated orbs and dragon, with an orange-juice wish and animated scattering effect. |
| ronni | Ronni, Talking Doll | Ranni — Elden Ring (FromSoftware / Bandai Namco) | Generated seated doll based on in-game references, without the spectral second face. |
| thundergrumble | Thundergrumble | Thunderfury — World of Warcraft (Blizzard Entertainment) | Generated sword and lightning; Keenan adjusted the sword before scene relighting. |
| greeting-device | Big Friendly Greeting Device | BFG — DOOM | Generated cannon based on game renders and a replica photo, with green lighting. |
| wabbajack | Wabbajack | Wabbajack — The Elder Scrolls (Bethesda) | Generated staff based on a text description of the reference, with a sheep-transformation gag. |
| affectionate-cube | Suspiciously Affectionate Cube | Companion Cube — Portal (Valve) | Generated heart-panel cube, adjusted for tabletop perspective and lighting. |
| necronomicon | Necronomicon | H. P. Lovecraft's fictional grimoire | Text-based AI generation with no reference image supplied to the image tool; adapted as a talking auction item. |
| holy-grail | Holy Grail | Arthurian legend and Christian tradition | Generated golden chalice, adjusted for tabletop perspective and warm lighting. |
| astral-prism | Astral Prism | Astral Prism — Baldur's Gate 3 (Larian Studios) | User-supplied generated prism artwork, adapted into the auction finale. |
| unobtainium | Unobtainium | Unobtanium — Avatar | Generated mineral artwork informed by a user-supplied coal reference, with hovering and disappearance effects. |

For Ronni, the [FromSoftware FAQ](https://www.fromsoftware.jp/ww/faq-other.html)
(reviewed 2026-12-03) permits publishing artwork for personal enjoyment, subject
to restrictions on commercial use and content contrary to public policy, presenting
ethical problems or considerably harming the game image. FromSoftware reserves
removal rights. This supports the noncommercial fan-art presentation; it is not
a blanket licence for source-image redistribution or other publishers' properties.
The FAQ does not specifically address AI-generated artwork.

## Deed typography

The dynamic ownership deed uses **EB Garamond**, downloaded from the
[Google Fonts source repository](https://github.com/google/fonts/tree/main/ofl/ebgaramond).
The unmodified regular and italic variable fonts are bundled under
`static/fonts/eb-garamond/` with their [SIL Open Font License](../static/fonts/eb-garamond/OFL.txt).
Pillow composes the saved award text and item illustration over the generated
stationery; those dynamic text and ribbon elements are code-rendered.

## Sound effects

**Delay Orc audio workshop:** Keenan's repository-local `delay-orc` workshop is where he
synthesizes and auditions character voices and sound effects with Codex assistance.
Its voice experiments use AudioNerdz's freeware **Delay Lama** synthesizer
([original download](http://www.audionerdz.nl/download/Delay%20Lama.zip)), alongside
custom procedural synthesis and audio processing. The live auction imports
rendered character performances alongside the procedural effects.

Our use of Delay Lama to synthesize audio for this noncommercial educational
project is consistent with our understanding of the AudioNerdz manual bundled
with the original download. Only rendered audio is used in the website;
the plugin itself is excluded from the runtime image. The optional offline
workshop retains the complete original package and its documentation. Its terms
allow redistribution with all accompanying files, prohibit sale or inclusion in
a commercial package or promotion, and are not an open-source license.

**Shutter:** Keenan edited and mixed these external recordings into
`static/audio/shutter-close.wav`. They are not AI-generated sounds.
Source and licence pages were checked on 2026-12-01.

| Original recording | Creator | Source | License |
| --- | --- | --- | --- |
| Barn wooden sliding door (`nematoki-barn-wooden-sliding-door-308389.mp3`) | nematoki | [Pixabay recording](https://pixabay.com/sound-effects/film-special-effects-barn-wooden-sliding-door-308389/) | [Pixabay Content License](https://pixabay.com/service/license-summary/) |
| Door Close (`universfield-door-close-123784.mp3`) | Universfield | [Pixabay recording](https://pixabay.com/sound-effects/household-door-close-123784/) | [Pixabay Content License](https://pixabay.com/service/license-summary/) |

The unchanged mixdown is preserved at `assets/audio/masters/shutter-close.wav`
and excluded from deployment images. Codex created
[`export-shutter-audio.cjs`](../scripts/export-shutter-audio.cjs) to export browser
audio with reduced gain and integrated playback with the shutter animation.

**Footsteps:** synthesized in the browser using Web Audio with Codex assistance;
no external recordings.

**Thrown crowd props:** short whooshes, boot thuds and tomato splats are synthesized
in the browser in `static/js/auction-audio.js` with Codex assistance, using noise
and oscillator waveforms without external recordings.

**Unobtainium disappearance:** original oscillator/noise synthesis created with
Codex, without sampled recordings or an audio-generation service. Reproducible
source: [`generate-unobtainium-audio.cjs`](../scripts/generate-unobtainium-audio.cjs).

**Sphere of Annihilation:** original procedural noise, swept filters and oscillator
synthesis created with Codex. No external recordings or audio-generation service.
The selected Annihilation Storm effect is generated by
[`render-prism-audio.py`](../scripts/render-prism-audio.py); its
[source record](../assets/audio/prism-sound-source.json) includes the master,
runtime hash and retained sound preview. Gruk's separate voice retains the
Delay Orc workshop attribution below.

**Wabbajack:** unchanged copies of the selected **Void hiccup** effects from
the workshop. Its Codex-assisted renderer uses original procedural
synthesis with reversed suction and nonlinear processing; no external recordings
are included in those effects. The rehearsal sheep voice is credited below. The [source manifest](../assets/audio/wabbajack-void-source.json)
records filenames, renderers, processing and hashes.

**Dragon wish:** effects from the workshop, created with Codex using
original procedural synthesis, without soundtrack or game recordings. Charging,
juice puff and **Solar torrent** with crashes are copied unchanged; playback timing
is adjusted in the browser. Arrival recreates only the source's non-vocal rumble.
The ordinary showcase retains that mix; rehearsal adds the approved Elder dragon
arrival and Gruk performances described below. The
[source manifest](../assets/audio/wish-dragon-source.json) records sources and
processing; [`import-wish-audio.cjs`](../scripts/import-wish-audio.cjs) reproduces the import.

**Auction bid, result, desk-impact and brazier sounds:** the nine selected MP3s are copied unchanged
from Keenan's downloads, including two user-supplied Badge Coin Win variants
named Copy and Copy (2). Notification gain is 0.65; the desk knock uses 0.85;
the fallback bid accent uses the selected 1.5 gain on its independent source.
Source pages and their Pixabay
Content License labels were verified on 2026-12-03; file hashes and original
filenames are in [the source record](../assets/audio/auction-notifications-source.json).
The two fire recordings supplied on December 6, 2026 use gains 0.32 and 0.28,
with opposite stereo positions swapped per sale and an 80 ms tail fade. biww's
source page was checked; Keenan supplied the exact ZenoWaves source URL below.
These public attributions also appear on Art & Credits.

**Patron purse transfer:** original Codex-assisted Web Audio synthesis in
`static/js/auction-audio.js`. Short triangle-wave ticks accompany the ear transfer;
no downloaded recording or additional audio asset is used.

| Use | Sound | Creator / source | License |
| --- | --- | --- | --- |
| Bid voice fallback | place | [89o (Freesound), uploaded by freesound_community](https://pixabay.com/sound-effects/place-100513/) | [Pixabay Content License](https://pixabay.com/service/license-summary/) |
| Item received popup | Badge Coin Win | [steaq (Freesound), uploaded by freesound_community](https://pixabay.com/sound-effects/film-special-effects-badge-coin-win-14675/) | [Pixabay Content License](https://pixabay.com/service/license-summary/) |
| Confirmed sale | Friendly Success Notification Ding | [Turning_Pages](https://pixabay.com/sound-effects/film-special-effects-friendly-success-notification-ding-606325/); source labels this AI-generated | [Pixabay Content License](https://pixabay.com/service/license-summary/) |
| Other-player/NPC win popup; unsold/vanished popup | Badge Coin Win, supplied Copy and Copy (2) variants respectively | [steaq (Freesound), uploaded by freesound_community](https://pixabay.com/sound-effects/film-special-effects-badge-coin-win-14675/) | [Pixabay Content License](https://pixabay.com/service/license-summary/) |
| Gruk's desk impact | Door Knock | [Natty23 (Freesound), uploaded by freesound_community](https://pixabay.com/sound-effects/household-door-knock-47175/) | [Pixabay Content License](https://pixabay.com/service/license-summary/) |
| Paired brazier flare | Fire Burst Flame Sound Effect | [biww](https://pixabay.com/sound-effects/film-special-effects-fire-burst-flame-sound-effect-561958/) | [Pixabay Content License](https://pixabay.com/service/license-summary/) |
| Paired brazier flare | Fire Flame Rush | [ZenoWaves](https://pixabay.com/sound-effects/film-special-effects-fire-flame-rush-628045/) | [Pixabay Content License](https://pixabay.com/service/license-summary/) |
| Confirmed unclaimed result, before popup | UI Drop Success | [SoundShelfStudio](https://pixabay.com/sound-effects/film-special-effects-ui-drop-success-521938/) | [Pixabay Content License](https://pixabay.com/service/license-summary/) |

**Browser audio delivery:** WAV performances and effects are exported directly to
MP3 using FFmpeg/libmp3lame VBR quality 2, matching Context Suite's MP3 preset.
The WAV sources and existing source credits remain intact; existing MP3s are not
re-encoded. [The export script](../scripts/optimize-browser-audio.py) records source
and output hashes and durations in `static/browser-audio.json`.

**Auction voices and crowd:** selected rendered performances from Delay Orc,
using the approved Gruk bank, Ronni feminine-v2 spectral bank, Necronomicon Unbound
legion, indignant sheep and deeper Elder dragon. Codex completed five Ronni lines
from the approved bank and assembled Gruk's caption-matched expressive gibberish;
these are synthesized character performances, not recordings of a person's voice.
Cube, Grail and creature crowd sounds reuse the selected workshop assets. Ripple
of disbelief is selected for live surprise reactions; collective gasp is an admin
audition. The 24 approved character bid takes are copied unchanged from Delay Orc;
21 matching alternate creature takes use the selected Gruk and nonspectral Ronni
source banks. Sources, processing, and hashes are in
[the bid voice record](../assets/audio/auction-bids-source.json) and
[its importer](../scripts/import-bid-voices.cjs). Other sources, hashes and selections
are recorded in [the voice manifest](../assets/audio/auction-voices-source.json);
[the importer](../scripts/import-auction-audio.cjs) reproduces the runtime assets.
New render masters are kept outside deployment. The Delay Lama plugin is not bundled in the runtime image.

**Storefront Gruk speech:** the same approved "A little lower" Delay Orc bank and
speech planner used for auction Gruk, assembled locally into one voice buffer per
caption at 60% intention intensity. No recordings of new speakers or external
speech service are used. Sources and unchanged input hashes are recorded in
[the shop voice manifest](../assets/audio/shop-voice-source.json); regenerate with
[the shop voice importer](../scripts/import-shop-voice.cjs). The sixteen bank
masters are retained in `assets/audio/masters/shop/`.

## Starter code and external resources

The project builds on the
[COSC 304 Python starter](https://github.com/rlawrenc/cosc_304/tree/main/labs/lab7/python).
Course SQL Server examples and lab requirements informed database queries, keys
and transactions. The following documentation informed implementation and review.

| Source | How it was used |
| --- | --- |
| [Flask security](https://flask.palletsprojects.com/en/stable/web-security/) | CSRF, cookies, request limits and host validation. |
| [Flask deployment](https://flask.palletsprojects.com/en/stable/deploying/) and [Gunicorn guide](https://flask.palletsprojects.com/en/stable/deploying/gunicorn/) | Production application-server configuration. |
| [Werkzeug security helpers](https://werkzeug.palletsprojects.com/en/stable/utils/#module-werkzeug.security) | Password hashing and verification in the earlier implementation. |
| [argon2-cffi API](https://argon2-cffi.readthedocs.io/en/stable/api.html) and [hashing guide](https://argon2-cffi.readthedocs.io/en/stable/howto.html) | Argon2id parameters, salts, verification and rehashing. |
| [OWASP authentication](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) and [authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) | Login-abuse protections and server-side access checks. |
| [SQL Server application locks](https://learn.microsoft.com/en-us/sql/relational-databases/system-stored-procedures/sp-getapplock-transact-sql?view=sql-server-ver17) and [object permissions](https://learn.microsoft.com/en-us/sql/t-sql/statements/grant-object-permissions-transact-sql?view=sql-server-ver17) | Transaction locking and restricted application SQL access. |
| [Cloudflare Tunnel setup](https://developers.cloudflare.com/tunnel/get-started/), [run parameters](https://developers.cloudflare.com/tunnel/reference/run-parameters/) and [HTTP headers](https://developers.cloudflare.com/fundamentals/reference/http-headers/) | Outbound connector, token configuration and proxy-header handling. |
| [Docker on Ubuntu](https://docs.docker.com/engine/install/ubuntu/), [DigitalOcean Droplets](https://docs.digitalocean.com/products/droplets/how-to/create/) and [firewalls](https://docs.digitalocean.com/products/networking/firewalls/how-to/configure-rules/) | Server setup and network restrictions. |
