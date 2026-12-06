"""Bake cool, unlit sprite variants. Originals, registration and alpha stay intact.

Run explicitly with the project's Pillow installation; never during startup or a
request. Selection follows the same character/Gruk sources as browser images.
"""
import hashlib
import importlib.util
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / 'static'
SPEC = importlib.util.spec_from_file_location('browser_images', Path(__file__).with_name('optimize-browser-images.py'))
BROWSER_IMAGES = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BROWSER_IMAGES)
# Retain a little material colour, suppress the painted warm highlights, and
# replace them with cool ambient/sphere light. One fixed matrix for every pose.
SATURATION = .18
GAINS = (.28, .36, .50)
LUMA = (.2126, .7152, .0722)
# Open up costume/face highlights against the dark room without lifting black.
# Apply identically to every pose and race, baked before WebP encoding.
CONTRAST = 1.42
SHADOW_PIVOT = 8
CONTRAST_LUT = [max(0, min(255, round(SHADOW_PIVOT + (value - SHADOW_PIVOT) * CONTRAST)))
                for value in range(256)]
MATRIX = tuple(value for channel, gain in enumerate(GAINS)
               for value in (*[gain * ((1 - SATURATION) * weight + (SATURATION if channel == i else 0))
                               for i, weight in enumerate(LUMA)], 0))


def encode(source):
    path = STATIC / source
    target = path.parent / 'dark' / path.with_suffix('.webp').name
    target.parent.mkdir(parents=True, exist_ok=True)
    original = BROWSER_IMAGES.browser_size(source, Image.open(path).convert('RGBA'))
    result = original.convert('RGB').convert('RGB', MATRIX).point(CONTRAST_LUT * 3).convert('RGBA')
    result.putalpha(original.getchannel('A'))
    result.save(target, 'WEBP', quality=90, method=6, exact=True,
                icc_profile=original.info.get('icc_profile', b''))
    decoded = Image.open(target).convert('RGBA')
    assert decoded.size == original.size, source
    assert decoded.getchannel('A').tobytes() == original.getchannel('A').tobytes(), source
    return {'source': source, 'file': target.relative_to(STATIC).as_posix(),
            'source_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
            'sha256': hashlib.sha256(target.read_bytes()).hexdigest(),
            'size': list(original.size), 'bytes': target.stat().st_size}


if __name__ == '__main__':
    sources = sorted(BROWSER_IMAGES.character_sources())
    with ThreadPoolExecutor(max_workers=2) as pool:
        records = list(pool.map(encode, sources))
    log_path = ROOT / 'docs/lab10-asset-prompts.json'
    log = json.loads(log_path.read_text(encoding='utf-8'))
    log['astral_prism_finale']['dark_characters'] = {
        'date': '2026-12-06',
        'tool': 'Pillow; deterministic colour matrix, explicitly approved by user',
        'process': 'Original PNGs unchanged. WebP quality 90, method 6; matching browser sprite dimensions (audience 768px, Gruk 512px) and exact resized alpha. No AI redraw or new image prompt.',
        'recipe': {'saturation': SATURATION, 'rgb_gains': GAINS, 'luma': LUMA,
                   'contrast': CONTRAST, 'shadow_pivot': SHADOW_PIVOT},
        'generator': 'scripts/build-finale-character-art.py',
        'validation': 'Every output decoded and checked for identical dimensions and alpha against its resized source. Original PNGs unchanged.',
        'files': records,
    }
    log_path.write_text(json.dumps(log, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'Validated {len(records)} dark sprites; {sum(r["bytes"] for r in records):,} bytes total. Originals unchanged.')
