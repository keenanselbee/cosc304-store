window.SHEEP_AUDITIONS = {
  "character": "Gruk transformed into a sheep",
  "status": "Indignant bleat approved for the planned Wabbajack gag, including sheep-voiced Sale final; integration deferred.",
  "source": "Fresh original Delay Lama hum/ah vowels, breath synthesis, pitch wobble and tremolo. No external animal recording.",
  "defaultVariant": "indignant",
  "approvedVariant": "indignant",
  "defaultVolume": 0.65,
  "sampleRate": 24000,
  "specs": [
    {
      "id": "closed",
      "note": 55,
      "bend": 1500,
      "voice": 78,
      "ms": 2600
    },
    {
      "id": "open",
      "note": 55,
      "bend": 12300,
      "voice": 78,
      "ms": 2600
    }
  ],
  "sources": [
    {
      "file": "assets/sheep/raw/closed.wav",
      "sha256": "42d5d05315cbfede541097b5ca712fabc804b3c17173fad91702916b4b07a85b"
    },
    {
      "file": "assets/sheep/raw/open.wav",
      "sha256": "1ea8c704c072fc238f88cfa98b7421307172a33f981d4d08830e588084c2f498"
    }
  ],
  "variants": [
    {
      "id": "bewildered",
      "name": "Bewildered baa",
      "description": "One clear, wavering baa. A sheep trying to understand what just happened.",
      "seconds": 1.18,
      "speed": 1,
      "vibrato": 6.7,
      "depth": 0.075,
      "tremolo": 0.23,
      "url": "audio/sheep/bewildered-baa.wav",
      "peak": 0.503604942346631,
      "rms": 0.12000000000000022
    },
    {
      "id": "grumpy",
      "name": "Grumpy sheep",
      "description": "Lower, shorter and chestier. Still recognizably annoyed Gruk.",
      "seconds": 0.96,
      "speed": 0.79,
      "vibrato": 5.5,
      "depth": 0.055,
      "tremolo": 0.18,
      "url": "audio/sheep/grumpy-baa.wav",
      "peak": 0.5006534515228087,
      "rms": 0.11999999999999975
    },
    {
      "id": "indignant",
      "name": "Indignant bleat",
      "description": "A longer rising protest, with a stronger wobble and a falling finish.",
      "seconds": 1.42,
      "speed": 1.12,
      "vibrato": 8.2,
      "depth": 0.105,
      "tremolo": 0.31,
      "url": "audio/sheep/indignant-baa.wav",
      "peak": 0.5086506557627885,
      "rms": 0.1199999999999998
    }
  ],
  "speech": {
    "text": "Sale final.",
    "voice": "selected-sheep",
    "cues": [
      {
        "word": "Sale",
        "index": 0,
        "at": 0.06
      },
      {
        "word": "final.",
        "index": 1,
        "at": 0.46
      }
    ],
    "clips": [
      {
        "id": "bewildered",
        "url": "audio/sheep/bewildered-sale-final.wav",
        "peak": 0.52,
        "rms": 0.10736691892152182,
        "seconds": 0.99
      },
      {
        "id": "grumpy",
        "url": "audio/sheep/grumpy-sale-final.wav",
        "peak": 0.52,
        "rms": 0.10987579520554974,
        "seconds": 0.99
      },
      {
        "id": "indignant",
        "url": "audio/sheep/indignant-sale-final.wav",
        "peak": 0.52,
        "rms": 0.10063322815854923,
        "seconds": 0.99
      }
    ],
    "url": "audio/sheep/sale-final.wav",
    "seconds": 0.99
  },
  "demos": [
    {
      "id": "bewildered",
      "speechId": "bewildered",
      "speechUrl": "audio/sheep/bewildered-sale-final.wav",
      "baaAt": 1.75,
      "finalAt": 3.5799999999999996,
      "restoreAt": 5.119999999999999,
      "end": 5.77,
      "url": "audio/sheep/bewildered-gag.wav",
      "previewUrl": "audio/sheep/bewildered-preview.wav",
      "peak": 0.52,
      "rms": 0.07016244919177322,
      "seconds": 5.77
    },
    {
      "id": "grumpy",
      "speechId": "grumpy",
      "speechUrl": "audio/sheep/grumpy-sale-final.wav",
      "baaAt": 1.75,
      "finalAt": 3.36,
      "restoreAt": 4.8999999999999995,
      "end": 5.55,
      "url": "audio/sheep/grumpy-gag.wav",
      "previewUrl": "audio/sheep/grumpy-preview.wav",
      "peak": 0.52,
      "rms": 0.06814923141196554,
      "seconds": 5.55
    },
    {
      "id": "indignant",
      "speechId": "indignant",
      "speechUrl": "audio/sheep/indignant-sale-final.wav",
      "baaAt": 1.75,
      "finalAt": 3.82,
      "restoreAt": 5.359999999999999,
      "end": 6.01,
      "url": "audio/sheep/indignant-gag.wav",
      "previewUrl": "audio/sheep/indignant-preview.wav",
      "peak": 0.52,
      "rms": 0.07120752655108288,
      "seconds": 6.01
    }
  ],
  "sequence": {
    "magicAt": 0.35,
    "puffAt": 0.8,
    "sheepAt": 1,
    "baaAt": 1.75
  },
  "copySource": "User-provided transformation plan",
  "pitch": "Changes anything into anything. Gruk knows which end to hold."
};
