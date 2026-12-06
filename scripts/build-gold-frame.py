"""Create the small shared nine-slice frame from the preserved generated source."""
import hashlib
import json
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'assets/design/gold-trim/frame-source-v2.png'
TARGET = ROOT / 'static/images/ui/aged-gold-frame.webp'


if __name__ == '__main__':
    image = Image.open(SOURCE).convert('RGBA')
    image = image.resize((384, 384), Image.Resampling.LANCZOS)
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    image.save(TARGET, 'WEBP', lossless=True, method=6, exact=True)
    with Image.open(TARGET) as decoded:
        assert decoded.convert('RGBA').tobytes() == image.tobytes()
        assert decoded.getpixel((192, 192))[3] == 0
    print(json.dumps({'file': TARGET.relative_to(ROOT).as_posix(),
                      'bytes': TARGET.stat().st_size, 'size': image.size,
                      'sha256': hashlib.sha256(TARGET.read_bytes()).hexdigest()}))
