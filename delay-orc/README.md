# Delay Orc

Optional audio authoring workshop for Gruk's Glorious Gear. It contains the
original vocal takes, processing scripts, listening comparisons and WAV masters.
The speech bubbles carry the words; the vocal performances use melodic gibberish.

The `dist/` folder contains handwritten preview code and intentional reference
renders. These are versioned with their render scripts so a fresh checkout can
audition sounds without rebuilding historical banks.

The shop runs without this folder. Approved derivatives are imported into the
main project's audio assets, and the workshop is excluded from deployment images.
These listening pages preserve earlier experiments and timing sketches; they are
not a preview of the current live auction sequence.

## Listen locally

On Windows, run `start-preview.cmd` with Node.js installed, then open
http://127.0.0.1:8766. Close the server window or press Ctrl+C to stop it.
The server binds only to the local computer.

| Page | Contents |
| --- | --- |
| `index.html` | Original Gruk voice comparisons |
| `focus.html` | Focused Gruk delivery comparisons |
| `speech.html` | Text, intent and phrase planning |
| `ronni.html` | Ronni's two vocal treatments |
| `book.html` | Necronomicon treatments and spell-like delivery |
| `cube.html` | Companion cube chirps |
| `sheep.html` | Wabbajack sheep reactions |
| `dragon-balls.html` | Wish-orb effects and dialogue |
| `grail.html` | Holy Grail effects |
| `audience.html` | Crowd reactions |
| `shock.html` | Shock reactions and Unobtainium sketch |
| `bid-voices.html` | Character bid calls |
| `bids.html` | Procedural bid-effect comparisons |

The individual pages retain their listening controls, processing descriptions and
downloads. Their historical approval and integration notes refer to the workshop
session; the main project's imported assets determine what the site uses today.

## Files and rebuilding

- `assets/`: source takes, processing settings, provenance and higher-quality masters.
- `dist/`: playable listening pages and their browser audio copies.
- `scripts/`: Node.js renderers, verification scripts and the local server.
- `tools/`: the original Delay Lama plugin and the small Windows rendering host.
- `Delay Lama.zip`: the complete original plugin distribution.

Source masters and browser copies can differ intentionally. Keep both.
Superseded iteration folders were archived outside the repository; four original
Ronni/Necronomicon recordings remain under `iterations/first-audition/audio/`
because the current comparisons and verification still use them.

Run commands from this folder. Renderers use Node's built-in libraries. Plugin
rendering additionally needs Windows and the .NET Framework C# compiler.
Build only the host with `node scripts/build-host.cjs`, without changing any audio.
The original `scripts/render-auditions.cjs` also builds it from `scripts/RenderLama.cs`;
other renderers reuse `tools/RenderLama.exe`. That generated executable is ignored
by Git. Rendering overwrites the corresponding workshop bank, so only rebuild
when intentionally changing it.

For example:

```powershell
node scripts/render-bid-voices.cjs
node scripts/verify-bid-voices.cjs
```

Run all existing workshop checks without regenerating audio:

```powershell
Get-ChildItem scripts/verify*.cjs | ForEach-Object {
    node $_.FullName
    if ($LASTEXITCODE -ne 0) { throw "Failed: $($_.Name)" }
}
```

The book workshop covers its five non-sale dialogue lines. The later sale threat
belongs to the main project's audio import workflow. Ronni's metadata lists the
current catalogue, while this workshop auditions three of her lines.

From the repository root, `scripts/import-shop-voice.cjs`,
`scripts/import-auction-audio.cjs` and `scripts/render-vesh-auditions.cjs` use
this folder by default; an explicit source-directory argument is still supported.
Those commands write project assets and are not necessary merely to listen here.

## Develop a new voice or effect

1. Listen to the existing banks and choose a useful starting point.
2. Create a separately named renderer and asset folder for the new character.
   Use `scripts/render-ronni.cjs` or `scripts/render-book.cjs` for vocal treatments,
   `scripts/render-speech.cjs` and `dist/speech-plan.js` for phrase delivery,
   or `scripts/render-cube.cjs` for procedural effects.
3. Adjust note, vowel/pitch-bend, Voice, duration, and velocity in the renderer.
   Preserve raw takes and record processing settings and source hashes.
4. Audition the new sound at matched loudness, check clipping and fades, and run
   the relevant verifier before importing an approved version into the shop.

Use `.scratch/` for temporary experiments; it is ignored by Git. Keep permanent
new source takes under `assets/<character>/` and listening copies under
`dist/audio/<character>/`. Do not overwrite the existing comparison baselines.
The VST renders offline on Windows; website visitors only receive audio files
and never need to install the plugin.

## Original plugin and credits

Delay Lama is freeware by AudioNerdz. Original download:
http://www.audionerdz.nl/download/Delay%20Lama.zip

The original [documentation](tools/delay-lama/Delay%20Lama%20Documentation.html)
permits free redistribution only when all supplied files accompany the plugin.
It prohibits selling it, including it in a commercial package, or using it in
commercial promotion; CD collections require contacting AudioNerdz. This is not
an open-source license. Keep the complete original package and its credits intact.

The ZIP and its six extracted files have been checked against one another.
Original ZIP SHA-1: `a81e8ac00dacaeb1fed67b011d3833f0924a72a3`.

Workshop renderers also use original synthesis, project artwork and an existing
credited Pixabay bid sound. Their manifests preserve source hashes and processing
settings. See the project's [provenance](../docs/PROVENANCE.md) for site credits.

The original plugin, rendering host and editing masters are not shipped in the
production image.
