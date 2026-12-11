window.WABBAJACK_EFFECTS = {
  "status": "Three base effects, four Chaos burst distortions and four new spell directions awaiting selection; approved Indignant bleat retained.",
  "source": "Original deterministic oscillator/noise synthesis in scripts/render-wabbajack.cjs; no external sound recordings. Sheep audio derives from the existing Delay Lama bank.",
  "sampleRate": 24000,
  "defaultVolume": 0.65,
  "sheepVariant": "indignant",
  "sheepSource": {
    "url": "audio/sheep/indignant-gag.wav",
    "sha256": "1f28132c5dbff7881dbeeca078ec5921ae1618e253719374bd1fcb37cf07b9e7"
  },
  "variants": [
    {
      "id": "crackle",
      "name": "Arcane crackle",
      "description": "A rising fizz, sharp purple snap, and scattered magical sparks.",
      "seed": 304,
      "weight": 0.38,
      "warp": 0.1,
      "sparks": 0.42,
      "seconds": 0.95,
      "peak": 0.62,
      "rms": 0.0628784510960488,
      "url": "audio/wabbajack/crackle-misfire.wav",
      "returnUrl": "audio/wabbajack/crackle-restore.wav",
      "returnSeconds": 0.58,
      "effectAt": 0.35,
      "impactAt": 0.8,
      "restoreEffectAt": 5.239999999999999,
      "gagUrl": "audio/wabbajack/crackle-gag.wav",
      "previewUrl": "audio/wabbajack/crackle-preview.wav",
      "gagSeconds": 6.01,
      "mixPeak": 0.62
    },
    {
      "id": "pop",
      "name": "Crooked spell-pop",
      "description": "A rubbery rising wobble, hollow pop, and falling enchanted twang.",
      "seed": 907,
      "weight": 0.28,
      "warp": 0.72,
      "sparks": 0.1,
      "seconds": 0.95,
      "peak": 0.62,
      "rms": 0.08485908543256397,
      "url": "audio/wabbajack/pop-misfire.wav",
      "returnUrl": "audio/wabbajack/pop-restore.wav",
      "returnSeconds": 0.58,
      "effectAt": 0.35,
      "impactAt": 0.8,
      "restoreEffectAt": 5.239999999999999,
      "gagUrl": "audio/wabbajack/pop-gag.wav",
      "previewUrl": "audio/wabbajack/pop-preview.wav",
      "gagSeconds": 6.01,
      "mixPeak": 0.62
    },
    {
      "id": "burst",
      "name": "Chaos burst",
      "description": "A low magical thump under a torn, crackling burst and dissonant shimmer.",
      "seed": 1701,
      "weight": 0.72,
      "warp": 0.25,
      "sparks": 0.27,
      "seconds": 0.95,
      "peak": 0.62,
      "rms": 0.07670265913896622,
      "url": "audio/wabbajack/burst-misfire.wav",
      "returnUrl": "audio/wabbajack/burst-restore.wav",
      "returnSeconds": 0.58,
      "effectAt": 0.35,
      "impactAt": 0.8,
      "restoreEffectAt": 5.239999999999999,
      "gagUrl": "audio/wabbajack/burst-gag.wav",
      "previewUrl": "audio/wabbajack/burst-preview.wav",
      "gagSeconds": 6.01,
      "mixPeak": 0.62
    },
    {
      "id": "burst-crushed",
      "name": "Shattered chaos",
      "description": "Crunchy, broken sparks and a clipped magical crunch.",
      "seed": 1701,
      "weight": 0.72,
      "warp": 0.25,
      "sparks": 0.27,
      "seconds": 0.95,
      "peak": 0.43759002379849293,
      "rms": 0.07670034394434072,
      "url": "audio/wabbajack/burst-crushed-misfire.wav",
      "returnUrl": "audio/wabbajack/burst-crushed-restore.wav",
      "returnSeconds": 0.58,
      "effectAt": 0.35,
      "impactAt": 0.8,
      "restoreEffectAt": 5.239999999999999,
      "gagUrl": "audio/wabbajack/burst-crushed-gag.wav",
      "previewUrl": "audio/wabbajack/burst-crushed-preview.wav",
      "gagSeconds": 6.01,
      "mixPeak": 0.519989013671875,
      "mode": "crushed",
      "parent": "burst",
      "processing": "crushed",
      "sourceHashes": [
        {
          "url": "audio/wabbajack/burst-misfire.wav",
          "sha256": "077840a1113365fc320945986ee889d4ed5cefac6c6fe458dd0d5f8d7d7ae445"
        },
        {
          "url": "audio/wabbajack/burst-restore.wav",
          "sha256": "775883e88741012e8d81f312d12264ca2f1052f0cf103a2b2791e6d960ea7445"
        }
      ]
    },
    {
      "id": "burst-growl",
      "name": "Beast in the staff",
      "description": "A lower, saturated growl under the explosion, like something trying to get out.",
      "seed": 1701,
      "weight": 0.72,
      "warp": 0.25,
      "sparks": 0.27,
      "seconds": 0.95,
      "peak": 0.3816197182249681,
      "rms": 0.07670034394434079,
      "url": "audio/wabbajack/burst-growl-misfire.wav",
      "returnUrl": "audio/wabbajack/burst-growl-restore.wav",
      "returnSeconds": 0.58,
      "effectAt": 0.35,
      "impactAt": 0.8,
      "restoreEffectAt": 5.239999999999999,
      "gagUrl": "audio/wabbajack/burst-growl-gag.wav",
      "previewUrl": "audio/wabbajack/burst-growl-preview.wav",
      "gagSeconds": 6.01,
      "mixPeak": 0.519989013671875,
      "mode": "growl",
      "parent": "burst",
      "processing": "growl",
      "sourceHashes": [
        {
          "url": "audio/wabbajack/burst-misfire.wav",
          "sha256": "077840a1113365fc320945986ee889d4ed5cefac6c6fe458dd0d5f8d7d7ae445"
        },
        {
          "url": "audio/wabbajack/burst-restore.wav",
          "sha256": "775883e88741012e8d81f312d12264ca2f1052f0cf103a2b2791e6d960ea7445"
        }
      ]
    },
    {
      "id": "burst-unstable",
      "name": "Unstable reality",
      "description": "Metallic, warbling distortion with a jagged, flickering tail.",
      "seed": 1701,
      "weight": 0.72,
      "warp": 0.25,
      "sparks": 0.27,
      "seconds": 0.95,
      "peak": 0.3243899233102967,
      "rms": 0.07670034394434073,
      "url": "audio/wabbajack/burst-unstable-misfire.wav",
      "returnUrl": "audio/wabbajack/burst-unstable-restore.wav",
      "returnSeconds": 0.58,
      "effectAt": 0.35,
      "impactAt": 0.8,
      "restoreEffectAt": 5.239999999999999,
      "gagUrl": "audio/wabbajack/burst-unstable-gag.wav",
      "previewUrl": "audio/wabbajack/burst-unstable-preview.wav",
      "gagSeconds": 6.01,
      "mixPeak": 0.519989013671875,
      "mode": "unstable",
      "parent": "burst",
      "processing": "unstable",
      "sourceHashes": [
        {
          "url": "audio/wabbajack/burst-misfire.wav",
          "sha256": "077840a1113365fc320945986ee889d4ed5cefac6c6fe458dd0d5f8d7d7ae445"
        },
        {
          "url": "audio/wabbajack/burst-restore.wav",
          "sha256": "775883e88741012e8d81f312d12264ca2f1052f0cf103a2b2791e6d960ea7445"
        }
      ]
    },
    {
      "id": "burst-stretched",
      "name": "Warped implosion",
      "description": "A stretched, downward-pulling burst with a dark, elastic aftershock.",
      "seed": 1701,
      "weight": 0.72,
      "warp": 0.25,
      "sparks": 0.27,
      "seconds": 0.95,
      "peak": 0.38918941942675617,
      "rms": 0.07670034394434072,
      "url": "audio/wabbajack/burst-stretched-misfire.wav",
      "returnUrl": "audio/wabbajack/burst-stretched-restore.wav",
      "returnSeconds": 0.58,
      "effectAt": 0.35,
      "impactAt": 0.8,
      "restoreEffectAt": 5.239999999999999,
      "gagUrl": "audio/wabbajack/burst-stretched-gag.wav",
      "previewUrl": "audio/wabbajack/burst-stretched-preview.wav",
      "gagSeconds": 6.01,
      "mixPeak": 0.519989013671875,
      "mode": "stretched",
      "parent": "burst",
      "processing": "stretched",
      "sourceHashes": [
        {
          "url": "audio/wabbajack/burst-misfire.wav",
          "sha256": "077840a1113365fc320945986ee889d4ed5cefac6c6fe458dd0d5f8d7d7ae445"
        },
        {
          "url": "audio/wabbajack/burst-restore.wav",
          "sha256": "775883e88741012e8d81f312d12264ca2f1052f0cf103a2b2791e6d960ea7445"
        }
      ]
    },
    {
      "id": "burst-vacuum",
      "name": "Void hiccup",
      "description": "Magic sucks inward, snaps shut, then coughs out a hollow burst.",
      "seed": 1701,
      "weight": 0.72,
      "warp": 0.25,
      "sparks": 0.27,
      "seconds": 0.95,
      "peak": 0.3515487604342174,
      "rms": 0.07670034394434046,
      "url": "audio/wabbajack/burst-vacuum-misfire.wav",
      "returnUrl": "audio/wabbajack/burst-vacuum-restore.wav",
      "returnSeconds": 0.58,
      "effectAt": 0.35,
      "impactAt": 0.8,
      "restoreEffectAt": 5.239999999999999,
      "gagUrl": "audio/wabbajack/burst-vacuum-gag.wav",
      "previewUrl": "audio/wabbajack/burst-vacuum-preview.wav",
      "gagSeconds": 6.01,
      "mixPeak": 0.519989013671875,
      "mode": "vacuum",
      "group": "directions",
      "parent": "burst",
      "processing": "vacuum",
      "sourceHashes": [
        {
          "url": "audio/wabbajack/burst-misfire.wav",
          "sha256": "077840a1113365fc320945986ee889d4ed5cefac6c6fe458dd0d5f8d7d7ae445"
        },
        {
          "url": "audio/wabbajack/burst-restore.wav",
          "sha256": "775883e88741012e8d81f312d12264ca2f1052f0cf103a2b2791e6d960ea7445"
        }
      ]
    },
    {
      "id": "burst-glass",
      "name": "Prismatic fracture",
      "description": "A brittle crystalline snap with a scattering of dissonant glass-like chimes.",
      "seed": 1701,
      "weight": 0.72,
      "warp": 0.25,
      "sparks": 0.27,
      "seconds": 0.95,
      "peak": 0.3789514606105512,
      "rms": 0.07670034394433979,
      "url": "audio/wabbajack/burst-glass-misfire.wav",
      "returnUrl": "audio/wabbajack/burst-glass-restore.wav",
      "returnSeconds": 0.58,
      "effectAt": 0.35,
      "impactAt": 0.8,
      "restoreEffectAt": 5.239999999999999,
      "gagUrl": "audio/wabbajack/burst-glass-gag.wav",
      "previewUrl": "audio/wabbajack/burst-glass-preview.wav",
      "gagSeconds": 6.01,
      "mixPeak": 0.519989013671875,
      "mode": "glass",
      "group": "directions",
      "parent": "burst",
      "processing": "glass",
      "sourceHashes": [
        {
          "url": "audio/wabbajack/burst-misfire.wav",
          "sha256": "077840a1113365fc320945986ee889d4ed5cefac6c6fe458dd0d5f8d7d7ae445"
        },
        {
          "url": "audio/wabbajack/burst-restore.wav",
          "sha256": "775883e88741012e8d81f312d12264ca2f1052f0cf103a2b2791e6d960ea7445"
        }
      ]
    },
    {
      "id": "burst-wet",
      "name": "Alchemist splat",
      "description": "A thick, bubbling magical splat with a rubbery liquid tail.",
      "seed": 1701,
      "weight": 0.72,
      "warp": 0.25,
      "sparks": 0.27,
      "seconds": 0.95,
      "peak": 0.382394647041512,
      "rms": 0.076700343944341,
      "url": "audio/wabbajack/burst-wet-misfire.wav",
      "returnUrl": "audio/wabbajack/burst-wet-restore.wav",
      "returnSeconds": 0.58,
      "effectAt": 0.35,
      "impactAt": 0.8,
      "restoreEffectAt": 5.239999999999999,
      "gagUrl": "audio/wabbajack/burst-wet-gag.wav",
      "previewUrl": "audio/wabbajack/burst-wet-preview.wav",
      "gagSeconds": 6.01,
      "mixPeak": 0.519989013671875,
      "mode": "wet",
      "group": "directions",
      "parent": "burst",
      "processing": "wet",
      "sourceHashes": [
        {
          "url": "audio/wabbajack/burst-misfire.wav",
          "sha256": "077840a1113365fc320945986ee889d4ed5cefac6c6fe458dd0d5f8d7d7ae445"
        },
        {
          "url": "audio/wabbajack/burst-restore.wav",
          "sha256": "775883e88741012e8d81f312d12264ca2f1052f0cf103a2b2791e6d960ea7445"
        }
      ]
    },
    {
      "id": "burst-sputter",
      "name": "Three false starts",
      "description": "An interrupted charge, three sputtering bursts, then the spell finally gives up.",
      "seed": 1701,
      "weight": 0.72,
      "warp": 0.25,
      "sparks": 0.27,
      "seconds": 0.95,
      "peak": 0.3087468698634793,
      "rms": 0.07670034394434082,
      "url": "audio/wabbajack/burst-sputter-misfire.wav",
      "returnUrl": "audio/wabbajack/burst-sputter-restore.wav",
      "returnSeconds": 0.58,
      "effectAt": 0.35,
      "impactAt": 0.8,
      "restoreEffectAt": 5.239999999999999,
      "gagUrl": "audio/wabbajack/burst-sputter-gag.wav",
      "previewUrl": "audio/wabbajack/burst-sputter-preview.wav",
      "gagSeconds": 6.01,
      "mixPeak": 0.519989013671875,
      "mode": "sputter",
      "group": "directions",
      "parent": "burst",
      "processing": "sputter",
      "sourceHashes": [
        {
          "url": "audio/wabbajack/burst-misfire.wav",
          "sha256": "077840a1113365fc320945986ee889d4ed5cefac6c6fe458dd0d5f8d7d7ae445"
        },
        {
          "url": "audio/wabbajack/burst-restore.wav",
          "sha256": "775883e88741012e8d81f312d12264ca2f1052f0cf103a2b2791e6d960ea7445"
        }
      ]
    }
  ]
};
