"""Resize the generated aligned poses and curse icon, preserving their alpha."""
import json
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'assets/design/gruk-aftermath'

def build():
    report = []
    for name, target, size in [
        ('resting', 'gruk-aftermath-resting.webp', 768),
        ('speaking', 'gruk-aftermath-speaking.webp', 768),
        ('curse-rune', 'auction/reactions/winner-curse-v1.webp', 128),
    ]:
        approved = SOURCE / f'{name}-approved.webp'
        file = ROOT / 'static/images' / target
        if approved.exists():
            # Preserve user-edited browser poses byte for byte on future builds.
            with Image.open(approved) as image:
                assert max(image.size) <= size
                dimensions = image.size
            file.write_bytes(approved.read_bytes())
            report.append(dict(file=file.relative_to(ROOT).as_posix(), size=dimensions, bytes=file.stat().st_size))
            continue
        image = Image.open(SOURCE / f'{name}.png').convert('RGBA')
        # Same canvas for both poses, never independently crop their silhouettes.
        image.thumbnail((size, size), Image.Resampling.LANCZOS)
        image.save(file, 'WEBP', quality=90, method=6, exact=True)
        report.append(dict(file=file.relative_to(ROOT).as_posix(), size=image.size, bytes=file.stat().st_size))
    (SOURCE / 'browser-assets.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report))

if __name__ == '__main__':
    build()
