window.DRAGON_BALL_AUDIO = {
  "status": "Storm in the clouds selected as the base; deeper elder-dragon revision and orange-juice sequence prepared for audition.",
  "source": "Original oscillator, harmonic/formant, filtered-noise and echo synthesis in scripts/render-dragon-balls.cjs. No soundtrack, dialogue or game audio sampled.",
  "sampleRate": 24000,
  "defaults": {
    "call": "elder-storm",
    "glow": "pulse",
    "effectVolume": 0.45,
    "glowVolume": 0.12
  },
  "timing": {
    "chargeAt": 0,
    "impactAt": 1.4,
    "callAt": 1.7,
    "end": 4.8
  },
  "calls": [
    {
      "id": "majestic",
      "name": "Emerald sovereign",
      "description": "A broad, deep dragon call with a warm harmonic body and a long exhale.",
      "pitch": 69,
      "noise": 0.18,
      "rough": 0.12,
      "seed": 71,
      "url": "audio/dragon-balls/majestic-call.wav",
      "seconds": 2.65,
      "channels": 1,
      "peak": 0.5,
      "rms": 0.11608965622793237,
      "summonUrl": "audio/dragon-balls/majestic-summon.wav",
      "summonSeconds": 4.8,
      "previewUrl": "audio/dragon-balls/majestic-preview.wav"
    },
    {
      "id": "storm",
      "name": "Storm in the clouds",
      "description": "A rougher, thunderous roar wrapped in wind and crackling breath.",
      "pitch": 53,
      "noise": 0.48,
      "rough": 0.45,
      "seed": 701,
      "url": "audio/dragon-balls/storm-call.wav",
      "seconds": 2.65,
      "channels": 1,
      "peak": 0.5,
      "rms": 0.09010248293885938,
      "summonUrl": "audio/dragon-balls/storm-summon.wav",
      "summonSeconds": 4.8,
      "previewUrl": "audio/dragon-balls/storm-preview.wav"
    },
    {
      "id": "oracle",
      "name": "Ancient wishkeeper",
      "description": "A low, resonant, almost vowel-like call with a restrained otherworldly double.",
      "pitch": 81,
      "noise": 0.1,
      "rough": 0.08,
      "seed": 1701,
      "url": "audio/dragon-balls/oracle-call.wav",
      "seconds": 2.65,
      "channels": 1,
      "peak": 0.4368010291726087,
      "rms": 0.12000000000000043,
      "summonUrl": "audio/dragon-balls/oracle-summon.wav",
      "summonSeconds": 4.8,
      "previewUrl": "audio/dragon-balls/oracle-preview.wav"
    }
  ],
  "glows": [
    {
      "id": "pulse",
      "name": "Sleeping stars",
      "description": "A warm, slow golden pulse for quietly glowing Dragon Balls.",
      "url": "audio/dragon-balls/pulse-glow.wav",
      "seconds": 6,
      "channels": 2,
      "peak": 0.25137317859823777,
      "rms": 0.08999999999999983,
      "loop": true
    },
    {
      "id": "stars",
      "name": "Gathering starlight",
      "description": "The same low glow with delicate points of shimmering energy.",
      "url": "audio/dragon-balls/stars-glow.wav",
      "seconds": 6,
      "channels": 2,
      "peak": 0.283450749554569,
      "rms": 0.09000000000000057,
      "loop": true
    }
  ],
  "integration": {
    "glow": "Start while the item is present; fade in/out. One loop at a time.",
    "summon": "One-shot from an authoritative scene cue; replace repeated preview requests.",
    "limits": "One glow plus one call source. Cache buffers once. Shared mute/unlock and cancel on hidden tab/item change.",
    "ducking": false
  },
  "deepCall": {
    "id": "elder-storm",
    "name": "Storm of the elder dragon",
    "description": "Storm in the clouds lowered about nine semitones, with a deeper double, slower breath and cavernous echoes.",
    "url": "audio/dragon-balls/elder-storm-call.wav",
    "seconds": 4.569,
    "channels": 1,
    "peak": 0.5,
    "rms": 0.09340132758985446,
    "parent": "storm",
    "playbackScale": 0.58,
    "sourceHash": "812d579612fcea86ec5d679a6bf7e6f76c5a81ffe319e4542ef9fd16c8cd0de6"
  },
  "preferredBase": "storm",
  "gag": {
    "name": "One legendary wish. One orange juice.",
    "seconds": 12,
    "url": "audio/dragon-balls/orange-juice-gag.wav",
    "previewUrl": "audio/dragon-balls/orange-juice-preview.wav",
    "channels": 2,
    "peak": 0.4903944922879495,
    "rms": 0.07817161175314329,
    "lines": [
      {
        "id": "wish",
        "text": "Gruk wishes for orange juice.",
        "intent": "casual",
        "at": 4,
        "seconds": 1.7200660639159366,
        "wordEvents": [
          {
            "at": 0.08,
            "index": 0,
            "word": "Gruk"
          },
          {
            "at": 0.46826948592027184,
            "index": 1,
            "word": "wishes"
          },
          {
            "at": 0.7197096539888658,
            "index": 2,
            "word": "for"
          },
          {
            "at": 0.9595063192338767,
            "index": 3,
            "word": "orange"
          },
          {
            "at": 1.4021487910341404,
            "index": 4,
            "word": "juice."
          }
        ],
        "url": "audio/dragon-balls/juice-wish.wav"
      },
      {
        "id": "delivery",
        "text": "Gruk get those to you. Eventually. Congratulations.",
        "intent": "dismissive",
        "at": 9,
        "seconds": 2.5564352219295206,
        "wordEvents": [
          {
            "at": 0.08,
            "index": 0,
            "word": "Gruk"
          },
          {
            "at": 0.45182709679678085,
            "index": 1,
            "word": "get"
          },
          {
            "at": 0.6954121182159398,
            "index": 2,
            "word": "those"
          },
          {
            "at": 0.9374495803540287,
            "index": 3,
            "word": "to"
          },
          {
            "at": 1.1593320590399177,
            "index": 4,
            "word": "you."
          },
          {
            "at": 1.6680920587066765,
            "index": 5,
            "word": "Eventually."
          },
          {
            "at": 2.232837404072113,
            "index": 6,
            "word": "Congratulations."
          }
        ],
        "url": "audio/dragon-balls/juice-delivery.wav"
      }
    ],
    "tracks": [
      {
        "id": "gathering-energy",
        "at": 0,
        "seconds": 2.1,
        "gain": 1,
        "pan": 0
      },
      {
        "id": "elder-dragon-arrival",
        "at": 2,
        "seconds": 2,
        "gain": 0.95,
        "pan": 0
      },
      {
        "id": "golden-presence",
        "at": 0,
        "seconds": 9,
        "gain": 0.26666666666666666,
        "pan": 0
      },
      {
        "id": "wish",
        "at": 4,
        "seconds": 1.7200833333333334,
        "gain": 0.85,
        "pan": 0
      },
      {
        "id": "delivery",
        "at": 9,
        "seconds": 2.5564583333333335,
        "gain": 0.85,
        "pan": 0
      },
      {
        "id": "juice-puff",
        "at": 6,
        "seconds": 0.65,
        "gain": 0.65,
        "pan": 0
      },
      {
        "id": "orb-1",
        "at": 6.25,
        "seconds": 1.15,
        "gain": 1,
        "pan": -0.85
      },
      {
        "id": "orb-2",
        "at": 6.42,
        "seconds": 1.3299999999999998,
        "gain": 1,
        "pan": 0.8
      },
      {
        "id": "orb-3",
        "at": 6.59,
        "seconds": 1.15,
        "gain": 1,
        "pan": -0.55
      },
      {
        "id": "orb-4",
        "at": 6.76,
        "seconds": 1.3299999999999998,
        "gain": 1,
        "pan": 0.55
      },
      {
        "id": "orb-5",
        "at": 6.93,
        "seconds": 1.15,
        "gain": 1,
        "pan": -0.25
      },
      {
        "id": "orb-6",
        "at": 7.1,
        "seconds": 1.3299999999999998,
        "gain": 1,
        "pan": 0.2
      },
      {
        "id": "orb-7",
        "at": 7.27,
        "seconds": 1.15,
        "gain": 1,
        "pan": 0.95
      },
      {
        "id": "seven-powered-orb-crashes",
        "at": 6.2,
        "seconds": 2.8,
        "gain": 1,
        "pan": 0
      },
      {
        "id": "dragon-retreat",
        "at": 6.05,
        "seconds": 0.9,
        "gain": 1,
        "pan": 0
      }
    ],
    "departures": [
      {
        "orb": 1,
        "at": 6.25,
        "seconds": 1.15,
        "pan": -0.85,
        "bounces": [
          6.61,
          7.01
        ]
      },
      {
        "orb": 2,
        "at": 6.42,
        "seconds": 1.3299999999999998,
        "pan": 0.8,
        "bounces": [
          6.78
        ]
      },
      {
        "orb": 3,
        "at": 6.59,
        "seconds": 1.15,
        "pan": -0.55,
        "bounces": [
          6.95,
          7.35
        ]
      },
      {
        "orb": 4,
        "at": 6.76,
        "seconds": 1.3299999999999998,
        "pan": 0.55,
        "bounces": [
          7.12
        ]
      },
      {
        "orb": 5,
        "at": 6.93,
        "seconds": 1.15,
        "pan": -0.25,
        "bounces": [
          7.29,
          7.6899999999999995
        ]
      },
      {
        "orb": 6,
        "at": 7.1,
        "seconds": 1.3299999999999998,
        "pan": 0.2,
        "bounces": [
          7.46
        ]
      },
      {
        "orb": 7,
        "at": 7.27,
        "seconds": 1.15,
        "pan": 0.95,
        "bounces": [
          7.63,
          8.03
        ]
      }
    ],
    "cues": [
      {
        "at": 0,
        "label": "Golden energy gathers"
      },
      {
        "at": 2,
        "label": "The elder dragon rises"
      },
      {
        "at": 4,
        "label": "Gruk wishes for orange juice."
      },
      {
        "at": 6,
        "label": "Orange juice. With a tiny umbrella."
      },
      {
        "at": 6.25,
        "label": "The seven balls scatter"
      },
      {
        "at": 9,
        "label": "Gruk get those to you. Eventually. Congratulations."
      },
      {
        "at": 12,
        "label": "The drink stays. The wish is spent."
      }
    ],
    "juiceAt": 6,
    "scatterAt": 6.25,
    "crashBaseUrl": "audio/dragon-balls/juice-crash-base.wav",
    "scatterRevision": "golden-energy-crashes-v2",
    "energyLevels": {
      "seconds": 2.8,
      "channels": 2,
      "peak": 0.36,
      "rms": 0.06536619857247908
    },
    "scatterLevels": {
      "seconds": 2.8,
      "channels": 2,
      "peak": 0.495235929730297,
      "rms": 0.1030741151813635
    },
    "dialogueAt": 9,
    "effects": [
      {
        "id": "charge",
        "name": "Gathering energy",
        "url": "audio/dragon-balls/juice-charge.wav"
      },
      {
        "id": "arrival",
        "name": "Elder dragon arrival",
        "url": "audio/dragon-balls/juice-arrival.wav"
      },
      {
        "id": "puff",
        "name": "Juice puff and chime",
        "url": "audio/dragon-balls/juice-puff.wav"
      },
      {
        "id": "scatter",
        "name": "Golden rush, slams and crashes",
        "url": "audio/dragon-balls/juice-scatter.wav"
      },
      {
        "id": "energy",
        "name": "Golden flight energy only",
        "url": "audio/dragon-balls/juice-flight-energy.wav"
      }
    ],
    "mixNote": "One pre-rendered scene mix. At 45% scene volume, glow is authored at 12%; independent glow audition is stopped when starting the scene.",
    "grukSource": "assets/speech/manifest.json",
    "sourceHashes": [
      {
        "url": "audio/speech/gruk-base.wav",
        "sha256": "7bf811d7f62be5d9238b666b5e0327e3c785371a054fdc7ccb6f2f346d5038c7"
      },
      {
        "url": "audio/speech/gruk-short.wav",
        "sha256": "0dbdb68edd0bb834dddf51351e28a31d1db20564487215cc501a34e710f93831"
      },
      {
        "url": "audio/speech/gruk-soft.wav",
        "sha256": "bc603f3523a05129aff1e0ae4e14a46d3806acd199d236658743417868a49e0e"
      },
      {
        "url": "audio/speech/gruk-low.wav",
        "sha256": "007b4d229b0237ec354f8a5314ead905a0c5771873c59219fa82d2179e824d4d"
      },
      {
        "url": "audio/speech/gruk-lift.wav",
        "sha256": "15d404850859384e19c884f6e5b05fee9c27ccb388d9cb1ffd6ef7a8e11df360"
      },
      {
        "url": "audio/speech/gruk-long.wav",
        "sha256": "fed6b5d28de5dabe75ad5d0df27b660a90d06ee98de570b52f1ab6cd8fffd434"
      },
      {
        "url": "audio/speech/gruk-rough.wav",
        "sha256": "4ab177f2461ccee2f15b6a280ca5e302779098b1c899361458bb846fd1ceb826"
      },
      {
        "url": "audio/speech/gruk-fall.wav",
        "sha256": "e5ef64820db344b08afd837f692922c3749096002719fa074e85638b0e8c8ce7"
      },
      {
        "url": "audio/speech/elf-base.wav",
        "sha256": "35f7e6768a6eea49894f1a6df179cc1d44249b373cf7c0c08f4a43fcad19ad41"
      },
      {
        "url": "audio/speech/elf-short.wav",
        "sha256": "fc398c995e5a5638d004ad02374d2d01f9c4331fbcc491aff6af2e626051fec8"
      },
      {
        "url": "audio/speech/elf-soft.wav",
        "sha256": "e99ef42a18859fc922ce5989112fc0ba464494b98a507c13fac3e62bdc620456"
      },
      {
        "url": "audio/speech/elf-low.wav",
        "sha256": "fdf936195750bb83d25cc908d1aa02e831e4b88ba07709f04c68781152430dad"
      },
      {
        "url": "audio/speech/elf-lift.wav",
        "sha256": "54de1023867ca10331690bee9085db7b80a58ff8039a830777ec100bec987a8d"
      },
      {
        "url": "audio/speech/elf-long.wav",
        "sha256": "de6059dcf78dc8aebefdbdd4f2af1beba48e177f6e86886bb0e62a69eadbe4aa"
      },
      {
        "url": "audio/speech/elf-rough.wav",
        "sha256": "030b6d9105712d952469accde283e205c8a2ee5d22c56da0c92909e6bd4be15e"
      },
      {
        "url": "audio/speech/elf-fall.wav",
        "sha256": "5dedd3cc7d46157aa542af17b41b2cce0a5ca5aa755b17c3defa8fa6f15a0fa1"
      }
    ],
    "energyVariants": [
      {
        "id": "original",
        "name": "Original golden rush",
        "description": "The current rising whine and crackling flight layer.",
        "url": "audio/dragon-balls/juice-flight-energy.wav",
        "scatterUrl": "audio/dragon-balls/juice-scatter.wav",
        "gagUrl": "audio/dragon-balls/orange-juice-gag.wav",
        "previewUrl": "audio/dragon-balls/orange-juice-preview.wav",
        "seconds": 2.8,
        "channels": 2,
        "peak": 0.3599853515625,
        "rms": 0.06536419651266687
      },
      {
        "id": "solar",
        "name": "Solar torrent",
        "description": "A broad, smooth surge with a warm low core and powerful rising air.",
        "mode": "solar",
        "seconds": 2.8,
        "channels": 2,
        "peak": 0.2649526511970059,
        "rms": 0.06536419651266605,
        "url": "audio/dragon-balls/energy-solar.wav",
        "scatterUrl": "audio/dragon-balls/energy-solar-crashes.wav",
        "gagUrl": "audio/dragon-balls/energy-solar-gag.wav",
        "previewUrl": "audio/dragon-balls/energy-solar-preview.wav",
        "mixPeak": 0.4651634303492108
      },
      {
        "id": "lightning",
        "name": "Golden lightning",
        "description": "Sharp electrical zips, unstable buzzing and crackling rebound flares.",
        "mode": "lightning",
        "seconds": 2.8,
        "channels": 2,
        "peak": 0.2728993658137614,
        "rms": 0.06536419651266721,
        "url": "audio/dragon-balls/energy-lightning.wav",
        "scatterUrl": "audio/dragon-balls/energy-lightning-crashes.wav",
        "gagUrl": "audio/dragon-balls/energy-lightning-gag.wav",
        "previewUrl": "audio/dragon-balls/energy-lightning-preview.wav",
        "mixPeak": 0.48835297466641236
      },
      {
        "id": "celestial",
        "name": "Celestial shimmer",
        "description": "Airy, luminous flight with a cascade of bright magical harmonics.",
        "mode": "celestial",
        "seconds": 2.8,
        "channels": 2,
        "peak": 0.2510390646670795,
        "rms": 0.06536419651266696,
        "url": "audio/dragon-balls/energy-celestial.wav",
        "scatterUrl": "audio/dragon-balls/energy-celestial-crashes.wav",
        "gagUrl": "audio/dragon-balls/energy-celestial-gag.wav",
        "previewUrl": "audio/dragon-balls/energy-celestial-preview.wav",
        "mixPeak": 0.47250508761826693
      },
      {
        "id": "dragonfire",
        "name": "Dragonfire surge",
        "description": "A rough, roaring energy jet with throaty power and a scorching rush.",
        "mode": "dragonfire",
        "seconds": 2.8,
        "channels": 2,
        "peak": 0.26305024612920375,
        "rms": 0.06536419651266705,
        "url": "audio/dragon-balls/energy-dragonfire.wav",
        "scatterUrl": "audio/dragon-balls/energy-dragonfire-crashes.wav",
        "gagUrl": "audio/dragon-balls/energy-dragonfire-gag.wav",
        "previewUrl": "audio/dragon-balls/energy-dragonfire-preview.wav",
        "mixPeak": 0.47176122364887
      }
    ],
    "energyVariantsStatus": "Four new alternatives plus the original; no golden flight variant approved.",
    "energyVariantSources": [
      {
        "url": "audio/dragon-balls/juice-crash-base.wav",
        "sha256": "c0f0f587f7e7e3379006d5ef36cbbfdd10049f8c4ce056f5482db49188219481"
      },
      {
        "url": "audio/dragon-balls/orange-juice-gag.wav",
        "sha256": "810c08ee210fff3851e0be953a55df246f9b9f42dbcfc5d57872b7b023a0ede4"
      },
      {
        "url": "audio/dragon-balls/juice-scatter.wav",
        "sha256": "6437a427d18a6ff8e12f692f431de50fe58b18039606e1fa6cde9f9880d9171f"
      },
      {
        "url": "audio/dragon-balls/juice-flight-energy.wav",
        "sha256": "046e98bd10c6e94af8410b624e1d3f02d96276021c2fc676023a29ec2d3cefb8"
      }
    ]
  }
};
