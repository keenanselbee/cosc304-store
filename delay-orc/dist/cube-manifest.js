window.CUBE_AUDIO = {
  "status": "Pocket companion approved as the planned cube voice, including all four reactions; main-project integration deferred.",
  "source": "Original oscillator synthesis in scripts/render-cube.cjs. No sampled game audio, speech or external recordings.",
  "sampleRate": 24000,
  "defaultStyle": "soft",
  "defaultVolume": 0.45,
  "styles": [
    {
      "id": "soft",
      "name": "Pocket companion",
      "description": "Soft, rounded coos and little questioning whistles. A gentle starting point.",
      "base": 620
    },
    {
      "id": "robot",
      "name": "Tiny machine",
      "description": "Playful electronic peeps with small stepped notes. More toy robot than animal.",
      "base": 760
    },
    {
      "id": "glass",
      "name": "Glass heart",
      "description": "Delicate bell-like chirps with a faint crystalline shimmer.",
      "base": 900
    }
  ],
  "clips": [
    {
      "id": "soft-hop",
      "style": "soft",
      "gesture": "hop",
      "name": "Little hop",
      "url": "audio/cube/soft-hop.wav",
      "seconds": 0.25,
      "peak": 0.2051991918040549,
      "rms": 0.08499999999999995
    },
    {
      "id": "soft-bounce",
      "style": "soft",
      "gesture": "bounce",
      "name": "Happy double-chirp",
      "url": "audio/cube/soft-bounce.wav",
      "seconds": 0.47,
      "peak": 0.21267840661050158,
      "rms": 0.08500000000000009
    },
    {
      "id": "soft-curious",
      "style": "soft",
      "gesture": "curious",
      "name": "Curious?",
      "url": "audio/cube/soft-curious.wav",
      "seconds": 0.55,
      "peak": 0.19443511672073352,
      "rms": 0.08499999999999995
    },
    {
      "id": "soft-settle",
      "style": "soft",
      "gesture": "settle",
      "name": "Contented settle",
      "url": "audio/cube/soft-settle.wav",
      "seconds": 0.42,
      "peak": 0.1981940033759891,
      "rms": 0.0850000000000002
    },
    {
      "id": "robot-hop",
      "style": "robot",
      "gesture": "hop",
      "name": "Little hop",
      "url": "audio/cube/robot-hop.wav",
      "seconds": 0.25,
      "peak": 0.16666437221751995,
      "rms": 0.0849999999999997
    },
    {
      "id": "robot-bounce",
      "style": "robot",
      "gesture": "bounce",
      "name": "Happy double-chirp",
      "url": "audio/cube/robot-bounce.wav",
      "seconds": 0.47,
      "peak": 0.17269635942594225,
      "rms": 0.08499999999999992
    },
    {
      "id": "robot-curious",
      "style": "robot",
      "gesture": "curious",
      "name": "Curious?",
      "url": "audio/cube/robot-curious.wav",
      "seconds": 0.55,
      "peak": 0.15792133277506018,
      "rms": 0.0849999999999996
    },
    {
      "id": "robot-settle",
      "style": "robot",
      "gesture": "settle",
      "name": "Contented settle",
      "url": "audio/cube/robot-settle.wav",
      "seconds": 0.42,
      "peak": 0.16093713986489025,
      "rms": 0.08500000000000013
    },
    {
      "id": "glass-hop",
      "style": "glass",
      "gesture": "hop",
      "name": "Little hop",
      "url": "audio/cube/glass-hop.wav",
      "seconds": 0.25,
      "peak": 0.21417773900233314,
      "rms": 0.08500000000000008
    },
    {
      "id": "glass-bounce",
      "style": "glass",
      "gesture": "bounce",
      "name": "Happy double-chirp",
      "url": "audio/cube/glass-bounce.wav",
      "seconds": 0.47,
      "peak": 0.2262446760830911,
      "rms": 0.0850000000000001
    },
    {
      "id": "glass-curious",
      "style": "glass",
      "gesture": "curious",
      "name": "Curious?",
      "url": "audio/cube/glass-curious.wav",
      "seconds": 0.55,
      "peak": 0.19324222339847313,
      "rms": 0.08499999999999999
    },
    {
      "id": "glass-settle",
      "style": "glass",
      "gesture": "settle",
      "name": "Contented settle",
      "url": "audio/cube/glass-settle.wav",
      "seconds": 0.42,
      "peak": 0.19926843323696222,
      "rms": 0.08500000000000026
    }
  ],
  "demos": [
    {
      "style": "soft",
      "url": "audio/cube/soft-demo.wav",
      "previewUrl": "audio/cube/soft-preview.wav",
      "seconds": 4.2,
      "peak": 0.21267840661050158,
      "rms": 0.041073562056388624
    },
    {
      "style": "robot",
      "url": "audio/cube/robot-demo.wav",
      "previewUrl": "audio/cube/robot-preview.wav",
      "seconds": 4.2,
      "peak": 0.17269635942594225,
      "rms": 0.04107356205638843
    },
    {
      "style": "glass",
      "url": "audio/cube/glass-demo.wav",
      "previewUrl": "audio/cube/glass-preview.wav",
      "seconds": 4.2,
      "peak": 0.2262446760830911,
      "rms": 0.04107356205638837
    }
  ],
  "bounces": [
    {
      "start": 0.1,
      "land": 0.65,
      "height": 90
    },
    {
      "start": 0.65,
      "land": 1.15,
      "height": 46
    },
    {
      "start": 1.15,
      "land": 1.52,
      "height": 18
    }
  ],
  "events": [
    {
      "at": 0.65,
      "gesture": "bounce",
      "gain": 1,
      "label": "Happy landing"
    },
    {
      "at": 1.52,
      "gesture": "hop",
      "gain": 0.6,
      "label": "One last little hop"
    },
    {
      "at": 2.45,
      "gesture": "curious",
      "gain": 0.7,
      "label": "Curious?"
    },
    {
      "at": 3.45,
      "gesture": "settle",
      "gain": 0.6,
      "label": "Contented settle"
    }
  ],
  "proposedRuntime": {
    "trigger": "Landing events from the animation, not an independent repeating sound timer.",
    "cooldownMs": 400,
    "maxVoices": 1,
    "smallBounceThreshold": "Keep tiny settling bounces silent.",
    "idle": "Occasional curiosity only on interaction; no continuous chirping.",
    "variation": "Small pitch variation on playback, about +/-3%, for repeated landings."
  },
  "approvedStyle": "soft"
};
