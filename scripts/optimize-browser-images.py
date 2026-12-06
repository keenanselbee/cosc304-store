"""Build browser copies; never alter source/deed PNG artwork.

Run with the project's Pillow installation. Checked-in copies ship in the image;
encoding never runs in an HTTP request or during application startup.
"""
from concurrent.futures import ThreadPoolExecutor
import ast
import hashlib
import json
from pathlib import Path
import re

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / 'static'
BACKGROUND = 'images/auction/backgrounds/auction-room.png'
MANIFEST = STATIC / 'browser-images.json'
PREVIOUS = json.loads(MANIFEST.read_text(encoding='utf-8')) if MANIFEST.is_file() else {}


def character_sources():
    selected = set()
    characters = (STATIC / 'js/auction-character-art.js').read_text(encoding='utf-8')
    selected.update('images/auction/characters/' + name
                    for name in re.findall(r'"file":"([^"]+)"', characters))
    gruk = (STATIC / 'js/auction-gruk.js').read_text(encoding='utf-8')
    poses = gruk.split('const poses = {', 1)[1].split('\n  };', 1)[0]
    for name, settings in re.findall(r"'([^']+)': \{([^}]+)\}", poses):
        file = re.search(r"file: '([^']+)'", settings)
        selected.add('images/auction/gruk/' + (file[1] if file else name + '.png'))
    selected.update('images/auction/gruk/' + name + '.png' for name in ('juice-reach', 'juice-drink'))
    return selected


def sources():
    selected = {BACKGROUND, 'images/gruk.png'} | character_sources()
    # Include literal template/CSS/JS artwork, including already-rewritten WebP
    # paths, while keeping archived art and deed masters outside this selection.
    for directory, suffixes in ((ROOT / 'views', ('.html',)),
                                (STATIC / 'css', ('.css',)), (STATIC / 'js', ('.js',))):
        for code in directory.rglob('*'):
            if code.suffix not in suffixes:
                continue
            for filename in re.findall(r'images/[a-zA-Z0-9_./-]+\.(?:png|webp)', code.read_text(encoding='utf-8')):
                original = Path(filename).with_suffix('.png').as_posix()
                if not original.startswith('images/favicon/') and (STATIC / original).is_file():
                    selected.add(original)
    # These paths are assembled in JS rather than written as literal URLs.
    selected.update(path.relative_to(STATIC).as_posix()
                    for path in (STATIC / 'images/auction/reactions').glob('*.png'))
    selected.update('images/auction/items/gruk-orange-juice' + stage + '.png'
                    for stage in ('', '-75', '-50', '-25'))
    shop = json.loads((ROOT / 'gruk/database/shop-catalogue.json').read_text(encoding='utf-8'))
    for item in shop:
        if item['category'] != 'Past Stock':
            selected.update(item[key] for key in ('image', 'gruk_image') if item.get(key))
    # The original eight products live in the seed; the content catalogue extends
    # that list. Read the literal without importing database/password machinery.
    seed = ast.parse((ROOT / 'gruk/database/seed.py').read_text(encoding='utf-8'))
    initial = next(node.value for node in seed.body if isinstance(node, ast.Assign)
                   and any(isinstance(target, ast.Name) and target.id == 'CATALOGUE' for target in node.targets))
    for number, _, _, category, _, stem in ast.literal_eval(initial):
        if stem and category != 'Past Stock' and number not in {item['id'] for item in shop}:
            selected.update('images/products/' + stem + suffix for suffix in ('.png', '-gruk.png'))
    for item in json.loads((ROOT / 'gruk/database/auction-catalogue.json').read_text(encoding='utf-8')):
        selected.add(item['image'])
    return sorted(selected)


def compact_size(source):
    if source.startswith('images/products/'):
        return 512 if source.endswith('-gruk.png') else 896
    if source in {'images/auction/items/lightning-orb-sheet.png',
                  'images/auction/items/wabbajack-magic.png',
                  'images/auction/items/wabbajack-blast.png',
                  'images/auction/items/necronomicon-smoke.png'}:
        return 1024
    if source.startswith('images/auction/items/ronni-talking-doll'):
        return 768
    if source.startswith('images/auction/items/gruk-orange-juice'):
        return 384
    return None


def browser_size(source, original):
    # Audience art can reach ~350 CSS pixels in front seats; 768 retains detail
    # at common laptop scaling. Gruk is much smaller and uses 512px copies.
    maximum = compact_size(source) or (768 if source.startswith('images/auction/characters/') else
               512 if source.startswith('images/auction/gruk/') else
               256 if source.startswith('images/auction/reactions/') or source == 'images/elf-ear-bloody.png' else
               768 if source.startswith('images/auction/lanterns/') else None)
    if maximum and max(original.size) > maximum:
        original = original.copy()
        original.thumbnail((maximum, maximum), Image.Resampling.LANCZOS)
    return original


def encode(source):
    path = STATIC / source
    assert path.suffix == '.png', 'Only derive from PNG originals: ' + source
    target = path.with_suffix('.webp')
    lossless = source == BACKGROUND
    source_hash = hashlib.sha256(path.read_bytes()).hexdigest()
    previous = PREVIOUS.get(source)
    recipe = 'webp-q90-compact-v3' if compact_size(source) else 'webp-q90-sized-v2'
    sized = bool(compact_size(source)) or source.startswith(('images/auction/characters/', 'images/auction/gruk/', 'images/auction/reactions/', 'images/auction/lanterns/')) or source == 'images/elf-ear-bloody.png'
    if previous and (previous.get('recipe') == recipe or not sized) and previous['source_sha256'] == source_hash and target.is_file() \
            and previous['sha256'] == hashlib.sha256(target.read_bytes()).hexdigest():
        return source, previous
    original = Image.open(path).convert('RGBA')
    browser = browser_size(source, original)
    # No cropping: normalized placement and original silhouette remain registered.
    browser.save(target, 'WEBP', lossless=lossless, quality=100 if lossless else 90,
                  method=6, exact=True, icc_profile=original.info.get('icc_profile', b''))
    decoded = Image.open(target).convert('RGBA')
    assert decoded.size == browser.size, source
    assert decoded.info.get('icc_profile', b'') == original.info.get('icc_profile', b''), source
    assert decoded.getchannel('A').tobytes() == browser.getchannel('A').tobytes(), source
    if lossless:
        assert decoded.tobytes() == original.tobytes(), 'Background must remain pixel-identical'
    assert target.stat().st_size < path.stat().st_size, 'No saving: ' + source
    record = {'file': target.relative_to(STATIC).as_posix(),
              'source_sha256': source_hash,
              'sha256': hashlib.sha256(target.read_bytes()).hexdigest(),
              'lossless': lossless, 'size': list(browser.size), 'source_size': list(original.size), 'recipe': recipe}
    print(source + ': ' + str(path.stat().st_size) + ' -> ' + str(target.stat().st_size), flush=True)
    return source, record


if __name__ == '__main__':
    with ThreadPoolExecutor(max_workers=2) as pool:
        manifest = dict(pool.map(encode, sources()))
    MANIFEST.write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    print(f'Validated {len(manifest)} browser copies; original PNGs unchanged.')
