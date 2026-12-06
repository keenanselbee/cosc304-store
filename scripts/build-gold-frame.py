"""Create the small shared nine-slice frame from the preserved generated source."""
import hashlib
import json
import math
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'assets/design/gold-trim/frame-source-v2.png'
TARGET = ROOT / 'static/images/ui/aged-gold-frame.webp'


def build_frame():
    source = Image.open(SOURCE).convert('RGB').resize((384, 384), Image.Resampling.LANCZOS)
    image = Image.new('RGBA', (384, 384))
    pixels = image.load()
    # Keep the generated metal grain, but give the nine-slice a precise silhouette.
    # Mirror the 224px straight-edge tile so its two ends have identical colours.
    for y in range(384):
        for x in range(384):
            qx, qy = abs(x + .5 - 192) - 130, abs(y + .5 - 192) - 130
            distance = 60 - (math.hypot(max(qx, 0), max(qy, 0)) + min(max(qx, qy), 0))
            axis = x if abs(y - 192) >= abs(x - 192) else y
            phase = (axis - 80) % 224
            sample_x = 80 + min(phase, 223 - phase)
            sample_y = max(5, min(28, round(5 + distance)))
            pixels[x, y] = (*source.getpixel((sample_x, sample_y)), 255)
    # Supersample only the geometry. The source texture is kept sharp inside it.
    scale = 4
    alpha = Image.new('L', (384 * scale, 384 * scale))
    draw = ImageDraw.Draw(alpha)
    draw.rounded_rectangle((2*scale, 2*scale, 382*scale-1, 382*scale-1), radius=60*scale, fill=255)
    draw.rounded_rectangle((26*scale, 26*scale, 358*scale-1, 358*scale-1), radius=36*scale, fill=0)
    image.putalpha(alpha.resize(image.size, Image.Resampling.LANCZOS))
    return image


if __name__ == '__main__':
    image = build_frame()
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    image.save(TARGET, 'WEBP', lossless=True, method=6, exact=True)
    with Image.open(TARGET) as decoded:
        assert decoded.convert('RGBA').tobytes() == image.tobytes()
        assert decoded.getpixel((192, 192))[3] == 0
    print(json.dumps({'file': TARGET.relative_to(ROOT).as_posix(),
                      'bytes': TARGET.stat().st_size, 'size': image.size,
                      'sha256': hashlib.sha256(TARGET.read_bytes()).hexdigest()}))
