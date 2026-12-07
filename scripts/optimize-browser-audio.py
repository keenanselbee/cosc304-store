"""Export browser MP3 copies with CS's LAME VBR quality-2 recipe.

Pass --ffmpeg PATH to an FFmpeg build with libmp3lame. Originals are never
rewritten. Rebuild after editing WAVs or either authored audio manifest.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import wave

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / 'static'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ffmpeg', default='ffmpeg')
    args = parser.parse_args()
    manifest = {}
    for source in sorted((STATIC / 'audio').rglob('*.wav')):
        target = source.with_suffix('.mp3')
        subprocess.run([args.ffmpeg, '-hide_banner', '-loglevel', 'error', '-y',
                        '-i', str(source), '-map_metadata', '-1', '-c:a', 'libmp3lame',
                        '-q:a', '2', '-write_xing', '1', str(target)], check=True)
        with wave.open(str(source)) as audio:
            rate, channels, frames = audio.getframerate(), audio.getnchannels(), audio.getnframes()
        # Check gapless metadata using seekable input. LAME can leave a few
        # padding samples; reject drift over 5 ms rather than a whole MP3 frame.
        decoded = subprocess.run([args.ffmpeg, '-hide_banner', '-loglevel', 'error',
                                  '-i', str(target), '-f', 'f64le', '-acodec', 'pcm_f64le',
                                  '-'], check=True, stdout=subprocess.PIPE).stdout
        decoded_frames = len(decoded) // (channels * 8)
        if abs(decoded_frames - frames) > rate * .005:
            raise ValueError(f'Decoded extent changed: {source.name}')
        if target.stat().st_size >= source.stat().st_size:
            raise ValueError(f'No size saving: {source.name}')
        manifest[source.relative_to(STATIC).as_posix()] = {
            'file': target.relative_to(STATIC).as_posix(),
            'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
            'sha256': hashlib.sha256(target.read_bytes()).hexdigest(),
            'sample_rate': rate, 'channels': channels, 'frames': frames,
            'decoded_frames': decoded_frames,
            'source_bytes': source.stat().st_size, 'bytes': target.stat().st_size,
        }

    def browser(value):
        if isinstance(value, dict):
            return {key: browser(item) for key, item in value.items()}
        if isinstance(value, list):
            return [browser(item) for item in value]
        if isinstance(value, str) and value.startswith('/static/'):
            entry = manifest.get(value.removeprefix('/static/'))
            if entry:
                return '/static/' + entry['file']
        return value

    for folder in ('auction', 'shop'):
        source = STATIC / 'audio' / folder / 'manifest.json'
        target = source.with_name('browser-manifest.json')
        target.write_text(json.dumps(browser(json.loads(source.read_text(encoding='utf-8'))), indent=2) + '\n', encoding='utf-8')
    (STATIC / 'browser-audio.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    before = sum(entry['source_bytes'] for entry in manifest.values())
    after = sum(entry['bytes'] for entry in manifest.values())
    print(f'{len(manifest)} WAVs: {before:,} -> {after:,} bytes ({100*(1-after/before):.1f}% smaller)')


if __name__ == '__main__':
    main()
