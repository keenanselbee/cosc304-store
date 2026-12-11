window.AUDIENCE_SHOCK = {
  "version": 1,
  "defaultVariant": "ripple",
  "reactionDelay": 0.1,
  "returnAt": 2.4,
  "duration": 3.6,
  "variants": [
    {
      "id": "collective",
      "label": "Collective shock",
      "description": "A tight intake of breath, then a stunned guttural response."
    },
    {
      "id": "ripple",
      "label": "Ripple of disbelief",
      "description": "The gasp travels across the room, followed by confused muttering."
    }
  ],
  "clips": [
    {
      "id": "shock-collective-deep",
      "variant": "collective",
      "group": "deep",
      "url": "audio/shock/shock-collective-deep.wav",
      "onsets": [
        0.015,
        0.027,
        0.039,
        0.051000000000000004,
        0.063
      ],
      "peak": 0.56,
      "rms": 0.04677535329520682,
      "seconds": 2.8
    },
    {
      "id": "shock-collective-rasp",
      "variant": "collective",
      "group": "rasp",
      "url": "audio/shock/shock-collective-rasp.wav",
      "onsets": [
        0.015,
        0.027,
        0.039
      ],
      "peak": 0.56,
      "rms": 0.04223553686182192,
      "seconds": 2.8
    },
    {
      "id": "shock-collective-light",
      "variant": "collective",
      "group": "light",
      "url": "audio/shock/shock-collective-light.wav",
      "onsets": [
        0.015,
        0.027,
        0.039,
        0.051000000000000004,
        0.063
      ],
      "peak": 0.56,
      "rms": 0.039838071845660024,
      "seconds": 2.8
    },
    {
      "id": "shock-ripple-deep",
      "variant": "ripple",
      "group": "deep",
      "url": "audio/shock/shock-ripple-deep.wav",
      "onsets": [
        0.01090742436470464,
        0.09636728629586287,
        0.15022168640512973,
        0.2120642181520816,
        0.2641214060946368
      ],
      "peak": 0.56,
      "rms": 0.05218426353189245,
      "seconds": 2.8
    },
    {
      "id": "shock-ripple-rasp",
      "variant": "ripple",
      "group": "rasp",
      "url": "audio/shock/shock-ripple-rasp.wav",
      "onsets": [
        0.01090742436470464,
        0.09844561649602838,
        0.13550831065047533
      ],
      "peak": 0.56,
      "rms": 0.04519567828872203,
      "seconds": 2.8
    },
    {
      "id": "shock-ripple-light",
      "variant": "ripple",
      "group": "light",
      "url": "audio/shock/shock-ripple-light.wav",
      "onsets": [
        0.011327918748138474,
        0.06529517901362851,
        0.16341670893249102,
        0.19714334581512957,
        0.27719770595780574
      ],
      "peak": 0.56,
      "rms": 0.04951265699277029,
      "seconds": 2.8
    }
  ],
  "demos": [
    {
      "id": "collective",
      "url": "audio/shock/demo-collective.wav",
      "peak": 0.14018811659172054,
      "rms": 0.011808793907581971,
      "seconds": 3.2
    },
    {
      "id": "ripple",
      "url": "audio/shock/demo-ripple.wav",
      "peak": 0.1663136874736862,
      "rms": 0.013901020828375542,
      "seconds": 3.2
    }
  ],
  "sources": [
    {
      "file": "dist/audio/audience/orc-masculine-gasp.wav",
      "sha256": "2c31a33fc07bd6095c5eb85975fa584c835ed6fc1a5b71122727ad21ee1c4ae7"
    },
    {
      "file": "dist/audio/audience/orc-masculine-murmur.wav",
      "sha256": "8fc7ab6579df0800c9e15abd3ac635dd1f262958af9d91c5d00b0c387697d55c"
    },
    {
      "file": "dist/audio/audience/ogre-masculine-gasp.wav",
      "sha256": "d3405325c1c1700a47be0d9e2f1823f1d167aa17aea76b4c595c1e39b755d7cb"
    },
    {
      "file": "dist/audio/audience/ogre-masculine-murmur.wav",
      "sha256": "0006cd9a0c862ef7c3d771e345fb2bcaca48d0b498637ab900d3a48a0d91d0c3"
    },
    {
      "file": "dist/audio/audience/troll-masculine-gasp.wav",
      "sha256": "1184e423e17033fefdd84d377ea1123fcac19b33676be53b50d71dd1e80efbca"
    },
    {
      "file": "dist/audio/audience/troll-masculine-murmur.wav",
      "sha256": "8b3836b23bd4a7e18a355e7fa5d2c48a76cca601cad54049a97449059ea5cd85"
    },
    {
      "file": "dist/audio/audience/dragonborn-masculine-gasp.wav",
      "sha256": "f5cfbc82ea88dee3582b6877844ebe7e0c33b6b97eccdba28d3bc9b6febf074f"
    },
    {
      "file": "dist/audio/audience/dragonborn-masculine-murmur.wav",
      "sha256": "745d029d7ad486501988fe237c24cc77b4448a3a8960a032590c7f6b427a77e5"
    },
    {
      "file": "dist/audio/audience/goblin-masculine-gasp.wav",
      "sha256": "a4d967593f3be8875188dea80681a9773c16683a2c3070d6480b00be932413a0"
    },
    {
      "file": "dist/audio/audience/goblin-masculine-murmur.wav",
      "sha256": "ae0e6d26a2f6795e58f29fe8c81790019f1af421f869a189c07853a47ce1d3a0"
    },
    {
      "file": "dist/audio/audience/orc-feminine-gasp.wav",
      "sha256": "e17be1c33faefa83b2b4d5a3b74cc49fa5f2393da7b01b1d4685c2e0929f1e6e"
    },
    {
      "file": "dist/audio/audience/orc-feminine-murmur.wav",
      "sha256": "3c6daaef5ec3a45ac9a1c637c2a46744bc2467933a53963151012c612a3ee19b"
    },
    {
      "file": "dist/audio/audience/ogre-feminine-gasp.wav",
      "sha256": "eff705649b0602a1c188dccfef8cb9d3bc79df78a5fedd6aa08cfce90df89598"
    },
    {
      "file": "dist/audio/audience/ogre-feminine-murmur.wav",
      "sha256": "1bf26337ad22725f1060838ad06ffed6562a634d4563a13302b3532aa58170cb"
    },
    {
      "file": "dist/audio/audience/goblin-feminine-gasp.wav",
      "sha256": "79cba9b1a34cc26874cc2326f9f5586654d138f0075adb48f1b6f10c7287740a"
    },
    {
      "file": "dist/audio/audience/goblin-feminine-murmur.wav",
      "sha256": "836ecd97bf29396130b77cc147cc54b042bf87de0fdd896880b570b8a99279b3"
    },
    {
      "file": "dist/audio/audience/tiefling-feminine-gasp.wav",
      "sha256": "693d2eaa9db5f516310fc93f710fd7164acece920dbc21d57162957465bd6efd"
    },
    {
      "file": "dist/audio/audience/tiefling-feminine-murmur.wav",
      "sha256": "27d08ff971e465144fbf5f496bd49dbb84c6e64f22a57ce4674634e40b359486"
    },
    {
      "file": "dist/audio/audience/elf-feminine-gasp.wav",
      "sha256": "153c5af80fde4e259597821ded573b4b9b772d163342bd49c1558815ede605ec"
    },
    {
      "file": "dist/audio/audience/elf-feminine-murmur.wav",
      "sha256": "0f46b8dd7ac8f093d709b4f0d4699b605d70f3969823173945ff609d5b02e633"
    }
  ],
  "artwork": {
    "source": "static/images/auction/items/unobtainium.png",
    "url": "images/unobtainium.png",
    "sha256": "bcb02d8d2a246e55f4a7e3f7d0c060fc8c3a9b82630dae3c090f6e35e5112e6c"
  },
  "effect": {
    "source": "static/audio/unobtainium-vanish.wav",
    "url": "audio/shock/unobtainium-vanish.wav",
    "sha256": "38797c9e51b54fab043714252dbf1d974ce6f4a64be32c3dbebe89c2d27639ab"
  },
  "runtimeBytes": 1613064
};
