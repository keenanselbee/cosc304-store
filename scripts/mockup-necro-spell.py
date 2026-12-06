"""Offline auditions from approved Necro takes. Never changes runtime audio."""
import array
import hashlib
import json
import math
from pathlib import Path
import sys
import wave

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'assets/design/necro-spell'
RATE = 24000


def read(path):
    with wave.open(str(path), 'rb') as wav:
        assert (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) == (1, 2, RATE)
        samples = array.array('h', wav.readframes(wav.getnframes()))
    if sys.byteorder != 'little':
        samples.byteswap()
    return [x / 32768 for x in samples]


def layer(out, source, start, speed, gain):
    offset = round(start * RATE)
    for i in range(min(round(len(source) / speed), len(out) - offset)):
        p = i * speed
        j = int(p)
        if j + 1 >= len(source):
            break
        out[offset + i] += (source[j] * (1 - p + j) + source[j + 1] * (p - j)) * gain


def spell(source, chorus=False):
    out = [0.0] * round(1.32 * RATE)
    layer(out, source, 0, .87, 1)
    layer(out, source, .025, .54, .23 if chorus else .12)
    layer(out, source, .045, 1.035, .15 if chorus else .055)
    if chorus:
        layer(out, source, .085, .73, .18)
    # Bake short, decaying reflections into the file, not the browser graph.
    dry = out[:]
    for delay, gain in ((.105, .17), (.213, .10), (.331, .06)):
        layer(out, dry, delay, 1, gain * (1.2 if chorus else .7))
    for i, value in enumerate(out):
        edge = min(1, i / 100, (len(out) - 1 - i) / (RATE * .12))
        out[i] = math.tanh(value * 1.65) * edge
    return out


def write(name, samples):
    assert all(math.isfinite(x) for x in samples)
    peak = max(abs(x) for x in samples)
    rms = math.sqrt(sum(x*x for x in samples) / len(samples))
    # Match full-cue RMS across auditions with conservative peak headroom.
    gain = min(.115 / rms, .70 / peak)
    samples = [x * gain for x in samples]
    pcm = array.array('h', (round(x * 32767) for x in samples))
    if sys.byteorder != 'little':
        pcm.byteswap()
    target = OUT / name
    with wave.open(str(target), 'wb') as wav:
        wav.setparams((1, 2, RATE, 0, 'NONE', 'not compressed'))
        wav.writeframes(pcm.tobytes())
    return dict(file=name, seconds=len(samples)/RATE,
                peak=round(max(abs(x) for x in samples), 5),
                rms=round(math.sqrt(sum(x*x for x in samples)/len(samples)), 5),
                sha256=hashlib.sha256(target.read_bytes()).hexdigest())


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    paths = [OUT / f'source-{word}.wav'
             for word in ('break', 'unmake')]
    originals = [read(path) for path in paths]
    versions = [('current.wav', originals),
                ('a-command.wav', [spell(x) for x in originals]),
                ('b-legion.wav', [spell(x, True) for x in originals])]
    records = []
    for name, words in versions:
        cue = [0.0] * (RATE * 3)
        for at, word in zip((0, 1.4), words):
            layer(cue, word, at, 1, 1)
        records.append(write(name, cue))
    (OUT / 'manifest.json').write_text(json.dumps(dict(
        source='Approved Delay Orc Unbound legion warning and omen takes, reused from current runtime files',
        selected='A. Command; approved for both audience possession and possessed Gruk',
        note='Stylized vocalizations paired with BREAK / UNMAKE captions, not literal spoken English. Review only.',
        timing='BREAK at 0; UNMAKE at 1.4 seconds. Both end before the existing collapse cue.',
        inputs=[dict(file=str(p.relative_to(ROOT)), sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in paths],
        files=records), indent=2) + '\n', encoding='utf8')
    print(json.dumps(records, indent=2))


if __name__ == '__main__':
    main()
