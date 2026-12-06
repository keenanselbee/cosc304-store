"""Pack generated VFX into aligned 4x4 browser atlases; never run at request time."""
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'assets/design/prism-vfx'
TARGET = ROOT / 'static/images/auction/items'


def atlas(name, cell):
    source_name = 'prism-tendrils' if name == 'prism-tethers' else name
    source = Image.open(SOURCE / f'{source_name}.png').convert('RGBA')
    sheet = Image.new('RGBA', (cell * 4, cell * 4))
    for index in range(16):
        x, y = index % 4, index // 4
        frame = source.crop((round(x * source.width / 4), round(y * source.height / 4),
                             round((x + 1) * source.width / 4), round((y + 1) * source.height / 4)))
        if name in ('annihilation-mass', 'prism-fragments'):
            bounds = frame.getchannel('A').point(lambda value: 255 if value > 12 else 0).getbbox()
            if bounds:
                frame = frame.crop(bounds)
        else:
            # Fade only the cell perimeter before adding transparent gutters.
            # Generated soft wisps must not expose a hard square crop in motion.
            edge = Image.new('L', frame.size)
            edge.putdata([round(255 * min(1, min(x, y, frame.width-1-x, frame.height-1-y) /
                (min(frame.size) * .12))) for y in range(frame.height) for x in range(frame.width)])
            frame.putalpha(ImageChops.multiply(frame.getchannel('A'), edge))
        if name == 'prism-tethers':
            frame = frame.resize((cell, cell), Image.Resampling.LANCZOS)
        else:
            frame.thumbnail((round(cell * .86), round(cell * .86)), Image.Resampling.LANCZOS)
        sheet.alpha_composite(frame, (x * cell + (cell-frame.width)//2, y * cell + (cell-frame.height)//2))
    file = TARGET / f'{name}-sheet.webp'
    sheet.save(file, 'WEBP', quality=88, method=6, exact=True)
    decoded = Image.open(file).convert('RGBA')
    assert decoded.getchannel('A').tobytes() == sheet.getchannel('A').tobytes()
    return dict(file=str(file.relative_to(ROOT)).replace('\\', '/'), size=list(sheet.size),
                bytes=file.stat().st_size, decoded_mib=sheet.width*sheet.height*4/1024**2,
                sha256=hashlib.sha256(file.read_bytes()).hexdigest())


def favicon():
    source = Image.open(ROOT / 'assets/design/gruk-favicon.png').convert('RGBA')
    source = source.crop(source.getchannel('A').getbbox())
    target = ROOT / 'static/images/favicon'
    target.mkdir(exist_ok=True)
    for size in (16, 32, 48, 180):
        copy = source.copy()
        copy.thumbnail((size-2, size-2), Image.Resampling.LANCZOS)
        icon = Image.new('RGBA', (size, size))
        icon.alpha_composite(copy, ((size-copy.width)//2, (size-copy.height)//2))
        icon.save(target / f'gruk-grin-{size}.png', optimize=True)
    source.thumbnail((256, 256), Image.Resampling.LANCZOS)
    icon = Image.new('RGBA', (256, 256))
    icon.alpha_composite(source, ((256-source.width)//2, (256-source.height)//2))
    icon.save(target / 'gruk-grin.ico', sizes=[(16,16),(32,32),(48,48)])


def seam_glow():
    # One registered overlay pulses in opacity. Never redraw/reposition the metal.
    source = Image.open(SOURCE / 'prism-seam-glow.png').convert('RGBA')
    source.thumbnail((256, 256), Image.Resampling.LANCZOS)
    file = TARGET / 'prism-seam-glow.webp'
    source.save(file, 'WEBP', quality=94, method=6, exact=True)
    return dict(file=file.relative_to(ROOT).as_posix(), size=list(source.size),
                bytes=file.stat().st_size, decoded_mib=source.width*source.height*4/1024**2,
                sha256=hashlib.sha256(file.read_bytes()).hexdigest())


if __name__ == '__main__':
    report = [atlas(name, cell) for name, cell in [('annihilation-mass',384),
        ('annihilation-ribbons',256), ('prism-tethers',128), ('prism-fragments',128), ('prism-electricity',128)]]
    report.append(seam_glow())
    favicon()
    (SOURCE / 'browser-assets.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, indent=2))
