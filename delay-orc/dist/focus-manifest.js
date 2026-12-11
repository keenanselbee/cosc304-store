window.GRUK_FOCUS = {
  "sourceVoice": "Deep chest",
  "sourceUrl": "audio/deep-chest-audition.wav",
  "sourceSha256": "80a5198a692aa6cbdcf95253022ea99f2141a89ca32d487c83e47d336b6ccb06",
  "cues": {
    "gruk": {
      "from": 1.85,
      "to": 2.15,
      "sample": "ah-short"
    },
    "an": {
      "from": 5.95,
      "to": 6.25,
      "sample": "ah-short"
    },
    "elf": {
      "from": 6.25,
      "to": 6.6,
      "sample": "bark"
    }
  },
  "variants": [
    {
      "id": "original",
      "name": "Original Deep chest",
      "note": "The exact sounds from the audition.",
      "kind": "exact",
      "clips": {
        "gruk": {
          "url": "audio/focus/original-gruk.wav",
          "peak": 0.51611328125,
          "rms": 0.09682069096007054,
          "seconds": 0.3
        },
        "elf": {
          "url": "audio/focus/original-elf.wav",
          "peak": 0.462554931640625,
          "rms": 0.09914706921838332,
          "seconds": 0.35
        },
        "an-elf": {
          "url": "audio/focus/original-an-elf.wav",
          "peak": 0.51611328125,
          "rms": 0.09808021306370271,
          "seconds": 0.65
        }
      }
    },
    {
      "id": "lower-two",
      "name": "A little lower",
      "note": "Two semitones down. The same shape, with more weight.",
      "kind": "pitch",
      "semitones": -2,
      "clips": {
        "gruk": {
          "url": "audio/focus/lower-two-gruk.wav",
          "peak": 0.5152990169415864,
          "rms": 0.09682069096006961,
          "seconds": 0.33675
        },
        "elf": {
          "url": "audio/focus/lower-two-elf.wav",
          "peak": 0.4626316964789868,
          "rms": 0.0991470692183829,
          "seconds": 0.392875
        },
        "an-elf": {
          "url": "audio/focus/lower-two-an-elf.wav",
          "peak": 0.5152990169415864,
          "rms": 0.10064768913652829,
          "seconds": 0.692875
        }
      }
    },
    {
      "id": "lower-four",
      "name": "Deeper still",
      "note": "Four semitones down. Darker and slightly longer.",
      "kind": "pitch",
      "semitones": -4,
      "clips": {
        "gruk": {
          "url": "audio/focus/lower-four-gruk.wav",
          "peak": 0.5148075655966041,
          "rms": 0.0968206909600705,
          "seconds": 0.378
        },
        "elf": {
          "url": "audio/focus/lower-four-elf.wav",
          "peak": 0.463454921536892,
          "rms": 0.09914706921838312,
          "seconds": 0.441
        },
        "an-elf": {
          "url": "audio/focus/lower-four-an-elf.wav",
          "peak": 0.5148075655966041,
          "rms": 0.10311319586976372,
          "seconds": 0.741
        }
      }
    },
    {
      "id": "gravel",
      "name": "More gravel",
      "note": "Original pitch, with stronger uneven throat pulses.",
      "kind": "gravel",
      "clips": {
        "gruk": {
          "url": "audio/focus/gravel-gruk.wav",
          "peak": 0.3992396789822985,
          "rms": 0.09682069096007061,
          "seconds": 0.3
        },
        "elf": {
          "url": "audio/focus/gravel-elf.wav",
          "peak": 0.3635320074231535,
          "rms": 0.09914706921838348,
          "seconds": 0.35
        },
        "an-elf": {
          "url": "audio/focus/gravel-an-elf.wav",
          "peak": 0.3992396789822985,
          "rms": 0.09808021306370274,
          "seconds": 0.65
        }
      }
    },
    {
      "id": "falling",
      "name": "Falling growl",
      "note": "Drops in pitch through the sound for a heavier finish.",
      "kind": "fall",
      "clips": {
        "gruk": {
          "url": "audio/focus/falling-gruk.wav",
          "peak": 0.5402598399349332,
          "rms": 0.09682069096007039,
          "seconds": 0.348875
        },
        "elf": {
          "url": "audio/focus/falling-elf.wav",
          "peak": 0.48462387658481804,
          "rms": 0.09914706921838319,
          "seconds": 0.407
        },
        "an-elf": {
          "url": "audio/focus/falling-an-elf.wav",
          "peak": 0.5402598399349332,
          "rms": 0.10141368265179504,
          "seconds": 0.707
        }
      }
    }
  ]
};
