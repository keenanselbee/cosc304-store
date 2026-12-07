"""Pack the existing item artwork into one small, transparent preview atlas.

No rendering or encoding happens in requests. Sources remain untouched.
"""
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ITEMS = ROOT / 'static/images/auction/items'
FILES = ('thundergrumble', 'affectionate-cube', 'unobtainium', 'demon-fruit',
         'ronni-talking-doll-left', 'seven-wish-orbs', 'necronomicon',
         'wabbajack', 'holy-grail', 'astral-prism')
CELL = 80  # Crisp at a 36 CSS-pixel display size, including high-density screens.


def main():
    atlas = Image.new('RGBA', (CELL * len(FILES), CELL))
    for index, name in enumerate(FILES):
        with Image.open(ITEMS / (name + '.webp')) as source:
            icon = source.convert('RGBA')
        alpha = icon.getchannel('A')
        # The staff has almost-transparent stray pixels far outside its silhouette.
        # Ignore those when measuring the face crop; retain the original alpha.
        bounds = alpha.point(lambda value: 255 if value > 16 else 0).getbbox() if name == 'wabbajack' else alpha.getbbox()
        icon = icon.crop(bounds)
        # Preserve the recognisable blade/head at icon size rather than reducing
        # a long shaft to a nearly invisible one-pixel line.
        if name in ('thundergrumble', 'wabbajack'):
            fraction = .72 if name == 'thundergrumble' else .33
            icon = icon.crop((0, 0, icon.width, round(icon.height * fraction)))
        icon.thumbnail((CELL - 12, CELL - 8), Image.Resampling.LANCZOS)
        atlas.alpha_composite(icon, (index * CELL + (CELL - icon.width) // 2,
                                     (CELL - icon.height) // 2))
    target = ROOT / 'static/images/auction/lineup-icons.webp'
    atlas.save(target, 'WEBP', quality=90, method=6)
    print(f'{target.relative_to(ROOT)}: {target.stat().st_size:,} bytes')


if __name__ == '__main__':
    main()
