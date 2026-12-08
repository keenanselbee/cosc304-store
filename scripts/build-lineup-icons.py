"""Append the approved BFG crop without recompressing the original ten icons.

The checked-in sheet is the source for those icons. Lossless output preserves
their decoded RGBA pixels exactly, including on repeated builds.
"""
from pathlib import Path
import hashlib
import re
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ITEMS = ROOT / 'static/images/auction/items'
FILES = ('thundergrumble', 'affectionate-cube', 'unobtainium', 'demon-fruit',
         'ronni-talking-doll-left', 'seven-wish-orbs', 'necronomicon',
         'wabbajack', 'holy-grail', 'astral-prism', 'big-friendly-greeting-device')
CELL = 80  # Crisp at a 36 CSS-pixel display size, including high-density screens.


def main():
    target = ROOT / 'static/images/auction/lineup-icons.webp'
    with Image.open(target) as source:
        if source.size not in ((CELL * 10, CELL), (CELL * 11, CELL)):
            raise ValueError('Expected the existing ten- or eleven-icon sheet')
        original = source.convert('RGBA').crop((0, 0, CELL * 10, CELL))
    atlas = Image.new('RGBA', (CELL * len(FILES), CELL))
    atlas.paste(original, (0, 0))
    with Image.open(ITEMS / 'big-friendly-greeting-device.png') as source:
        icon = source.convert('RGBA').crop((0, 260, 1254, 960))
    icon.thumbnail((CELL - 8, CELL - 8), Image.Resampling.LANCZOS)
    atlas.alpha_composite(icon, (CELL * 10 + (CELL - icon.width) // 2,
                                 (CELL - icon.height) // 2))
    temporary = target.with_suffix('.tmp.webp')
    atlas.save(temporary, 'WEBP', lossless=True, exact=True, method=6)
    with Image.open(temporary) as result:
        if result.convert('RGBA').crop((0, 0, CELL * 10, CELL)).tobytes() != original.tobytes():
            raise ValueError('Original icon pixels changed; existing sheet retained')
    temporary.replace(target)
    # Sheet dimensions changed, so an old cached ten-cell image cannot be used.
    css = ROOT / 'static/css/auction-live.css'
    version = hashlib.sha256(target.read_bytes()).hexdigest()[:16]
    content = css.read_text(encoding='utf-8')
    content = re.sub(r"lineup-icons\.webp(?:\?v=[a-zA-Z0-9-]+)?", f'lineup-icons.webp?v={version}', content)
    css.write_text(content, encoding='utf-8')
    print(f'{target.relative_to(ROOT)}: {target.stat().st_size:,} bytes')
    print('Original ten icons are pixel-identical.')


if __name__ == '__main__':
    main()
