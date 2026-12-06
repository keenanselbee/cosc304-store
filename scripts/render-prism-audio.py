"""Render the approved Annihilation Storm effect. Standard library only.

One 15-second stereo buffer follows the server finale clock. No speech ducking,
seal strain, shutter or embedded dialogue. Keep the fixed synthesis seed so
rebuilding preserves the selected texture.
"""
from array import array
import hashlib
import json
import math
from pathlib import Path
import random
import sys
import subprocess
import wave

ROOT = Path(__file__).resolve().parents[1]
RATE, TAU, DURATION = 24000, math.tau, 15

def sound(seconds, fn):
    return array('d', (fn(i / RATE) for i in range(round(seconds * RATE))))

def envelope(t, duration, attack=.03, release=.15):
    return min(1, max(0, t / attack), max(0, (duration - t) / release))

def filtered_air(seconds, seed, low, high, speed, q=.6):
    """Swept biquad bandpass on noise: broad, moving wind, not pitched metal."""
    rng = random.Random(seed)
    result = array('d')
    x1 = x2 = y1 = y2 = 0.
    for i in range(round(seconds * RATE)):
        if i % 120 == 0:
            t = i / RATE
            sweep = .5 + .5 * math.sin(TAU * speed * t + seed)
            frequency = low * (high / low) ** sweep
            w = TAU * frequency / RATE
            alpha = math.sin(w) / (2 * q)
            b0 = alpha / (1 + alpha)
            a1 = -2 * math.cos(w) / (1 + alpha)
            a2 = (1 - alpha) / (1 + alpha)
        x = rng.uniform(-1, 1)
        y = b0 * (x - x2) - a1 * y1 - a2 * y2
        x2, x1, y2, y1 = x1, x, y1, y
        result.append(y)
    return result


def spatial_add(channels, clip, at=0, gain=1, orbit=.2, phase=0):
    start = round(at * RATE)
    left, right = channels
    for i, value in enumerate(clip):
        j = i + start
        if not 0 <= j < len(left):
            continue
        pan = .5 + .32 * math.sin(TAU * orbit * i / RATE + phase)
        left[j] += value * gain * math.cos(pan * math.pi / 2)
        right[j] += value * gain * math.sin(pan * math.pi / 2)


def render(config):
    channels = [array('d', [0]) * (DURATION * RATE) for _ in range(2)]
    seed = 300 + int(config['id'][:2]) * 20
    low = filtered_air(13.6, seed, 25, 180, .12)
    wind = filtered_air(13.6, seed + 1, config['low'], config['high'], config['speed'])
    tearing = filtered_air(13.6, seed + 2, 450, 3800, .72, .85)
    for layer, weight, orbit in ((low, config['bass'] * 2.2, .08),
                                 (wind, config['wind'], config['orbit']),
                                 (tearing, config['grit'], .64)):
        shaped = array('d')
        for i, value in enumerate(layer):
            t = i / RATE
            # Pressure builds before the collapse; the destructive wind grows
            # again after Gruk speaks. Long tail reaches the blackout smoothly.
            growth = (.045 + .12 * (t / 4.6) ** 2) if t < 4.6 else (.65 + .35 * min(1, (t-4.6)/4))
            flutter = .72 + .18 * math.sin(TAU * config['pulse'] * t) + .1 * math.sin(TAU * 3.13 * t)
            shaped.append(value * growth * flutter * envelope(t, 13.6, 1.5, .8))
        spatial_add(channels, shaped, gain=weight, orbit=orbit, phase=seed)
    # Broad low pressure with audible upper harmonics for laptop speakers.
    body = sound(13.6, lambda t: envelope(t, 13.6, 2.7, 1) *
                      (.03 if t < 4.6 else .10) * config['bass'] *
                      (math.sin(TAU * (47*t + .25*math.sin(TAU*.18*t))) +
                       .55*math.sin(TAU*(94*t + .33*math.sin(TAU*.23*t))) +
                       .27*math.sin(TAU*141*t)))
    spatial_add(channels, body, gain=1, orbit=.07)
    # Long reverse gust, not seal clicks or ringing metal.
    inhale_noise = filtered_air(2.3, seed + 3, 130, 1700, .2)
    inhale = sound(2.3, lambda t: inhale_noise[int(t*RATE)] *
                       (t/2.3)**2 * envelope(t, 2.3, .2, .08) * 1.7)
    spatial_add(channels, inhale, at=2.2, orbit=.5)
    # A single broadband shockwave with a falling bass transient and reflections.
    thunder = filtered_air(4, seed + 4, 35, 600, .11)
    snap = filtered_air(4, seed + 5, 300, 4800, .3)
    impact = sound(4, lambda t: envelope(t, 4, .003, 1) * (
        1.6 * snap[int(t*RATE)] * math.exp(-t*25) +
        2.5 * thunder[int(t*RATE)] * math.exp(-t*1.4) +
        .48 * math.sin(TAU*(42*t + 6*(1-math.exp(-t*9)))) * math.exp(-t*4)))
    spatial_add(channels, impact, at=4.6, gain=config['impact'], orbit=.11)
    spatial_add(channels, impact, at=4.73, gain=config['impact']*.17, orbit=.2, phase=2)
    spatial_add(channels, impact, at=4.91, gain=config['impact']*.09, orbit=.2, phase=-2)
    # A smooth suction gap before the flash. Wind never ducks for dialogue.
    for channel in channels:
        for i in range(len(channel)):
            t = i / RATE
            if 4.40 < t < 4.6:
                channel[i] *= 1 - .97 * min(1, (t-4.4)/.07)
            if t > 12.8:
                channel[i] *= max(0, 1-(t-12.8)/.65)
    # Retain the selected sustained level with headroom for separate dialogue.
    rms = math.sqrt(sum(v*v for c in channels for v in c[7*RATE:12*RATE])/(10*RATE))
    effect_gain = min(.095/rms, .78/max(abs(v) for c in channels for v in c))
    for channel in channels:
        for i in range(len(channel)):
            channel[i] *= effect_gain
    peak = max(abs(v) for c in channels for v in c)
    if peak > .88:
        for channel in channels:
            for i in range(len(channel)):
                channel[i] *= .88/peak
    return channels


def main():
    config = dict(id='04-annihilation-storm', low=85, high=1800, speed=.34,
                  bass=1.05, wind=1.3, grit=.55, pulse=1.45, impact=1.2, orbit=.3)
    channels = render(config)
    peak = max(abs(v) for channel in channels for v in channel)
    assert peak < 1 and all(math.isfinite(v) for c in channels for v in c)
    pcm = array('h', (round(v*32767) for pair in zip(*channels) for v in pair))
    if sys.byteorder != 'little': pcm.byteswap()
    target = ROOT/'static/audio/auction/annihilation-storm.wav'
    with wave.open(str(target), 'wb') as output:
        output.setparams((2, 2, RATE, RATE*DURATION, 'NONE', 'not compressed'))
        output.writeframes(pcm.tobytes())
    master = ROOT/'assets/audio/masters/auction/annihilation-storm.wav'
    master.write_bytes(target.read_bytes())
    record = dict(source='Original deterministic procedural synthesis; selected Annihilation Storm',
                  generator='scripts/render-prism-audio.py', sample_rate=RATE, channels=2, seconds=DURATION,
                  file=target.relative_to(ROOT).as_posix(), master=master.relative_to(ROOT).as_posix(),
                  sha256=hashlib.sha256(target.read_bytes()).hexdigest(), bytes=target.stat().st_size,
                  peak_dbfs=round(20*math.log10(peak), 2), embedded_dialogue=False, voice_ducking=False,
                  collapse_seconds=4.6, fade_seconds=12.8,
                  preview='assets/design/prism-sound/annihilation-storm-preview.wav',
                  preview_voice="Existing approved Gruk performance from Keenan's Delay Orc workshop")
    (ROOT/'assets/audio/prism-sound-source.json').write_text(json.dumps(record, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(record, indent=2))
    # Preserve this deterministic bed, then rebuild the selected final roar.
    (ROOT/'assets/audio/masters/auction/annihilation-storm-base.wav').write_bytes(target.read_bytes())
    subprocess.run(['node', str(ROOT/'scripts/render-prism-roar-previews.cjs'), '--apply'], check=True)

if __name__ == '__main__': main()
