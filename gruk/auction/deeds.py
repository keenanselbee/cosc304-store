"""Render a saved award as a deed. No SQL, settlement, or ownership decisions here."""
from datetime import datetime, timezone
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import json
from math import cos, pi, sin
from pathlib import Path
import re
from threading import BoundedSemaphore

from gruk.auction.contracts import AuctionError

STATIC = Path(__file__).resolve().parents[2] / 'static'
TEMPLATE = 'royal-parchment-v1'
COMPACT_TEMPLATE = 'royal-parchment-compact-v1'
TEMPLATES = {TEMPLATE, COMPACT_TEMPLATE}
DEED_FIELDS = {'template', 'artwork', 'title', 'subtitle', 'origin', 'contents', 'care'}
RENDER_SLOTS = BoundedSemaphore(2)
LAYOUTS = Path('/opt/gruk-deed-layouts')


def validate_content(content):
    """Validate catalogue copy before a round snapshots it; no implicit defaults."""
    if not isinstance(content, dict) or set(content) not in (DEED_FIELDS, DEED_FIELDS | {'delivery'}):
        raise ValueError('Deeds require the documented text, artwork, and template fields')
    if not isinstance(content['template'], str) or content['template'] not in TEMPLATES:
        raise ValueError('Unsupported deed template')
    for field, maximum in [('title', 80), ('subtitle', 100), ('origin', 180),
                           ('contents', 140), ('care', 140)]:
        value = content[field]
        if (not isinstance(value, str) or not value.strip() or len(value) > maximum
                or any(ord(char) < 32 for char in value)):
            raise ValueError(f'Invalid deed {field}')
    artwork = content['artwork']
    if not isinstance(artwork, str) or not re.fullmatch(
            r'images/auction/deeds/[a-z0-9-]+\.png', artwork):
        raise ValueError('Use preserved local deed artwork')
    if not (STATIC / artwork).is_file():
        raise ValueError('Missing deed artwork')
    if 'delivery' in content:
        if content['template'] != TEMPLATE:
            raise ValueError('Delivery notes require the original deed layout')
        delivery = content['delivery']
        limits = {'status': 32, 'stamp': 55, 'arrangement': 180, 'note': 90}
        if not isinstance(delivery, dict) or set(delivery) != set(limits):
            raise ValueError('Invalid deed delivery note')
        for field, maximum in limits.items():
            value = delivery[field]
            if (not isinstance(value, str) or not value.strip() or len(value) > maximum
                    or any(ord(char) < 32 for char in value)):
                raise ValueError('Invalid deed delivery ' + field)


def deed_details(result):
    """An accessible text view and PNG use exactly the same saved values."""
    content = result['item']['deed']
    validate_content(content)
    if result['outcome'] != 'sold' or not result.get('winner_id'):
        raise ValueError('Only a settled sold award has an ownership deed')
    awarded = datetime.fromtimestamp(result['settled_at'] / 1000, timezone.utc)
    gift = result.get('source') == 'admin_grant'
    return dict(content, owner=result['winner_name'], lot=result.get('award_id', result['round_id']) if gift else result['round_id'],
                paid=result['charge'], deed_id=result['deed_id'],
                sample=result.get('sample', False) is True,
                grant=gift,
                awarded=f'{awarded:%B} {awarded.day}, {awarded.year}')


def render_deed(result, *, variant='png'):
    """Bound rendering work; cached images are only served after route authorization."""
    if variant not in ('png', 'preview', 'display'):
        raise ValueError('Unsupported deed image variant')
    details = deed_details(result)
    if not RENDER_SLOTS.acquire(blocking=False):
        raise AuctionError('deed_busy', 'Gruk is signing other deeds. Try again shortly.', 503, 2)
    try:
        return _render_image(json.dumps(details, sort_keys=True, ensure_ascii=False), variant)
    finally:
        RENDER_SLOTS.release()


def _text_box(draw, scale, text, box, size, minimum=20, italic=False, weight=500, top_aligned=False,
             baseline=None):
    from PIL import ImageFont
    ink = '#321411'
    left, top, right, bottom = [int(value * scale) for value in box]
    name = 'EBGaramond-Italic.ttf' if italic else 'EBGaramond.ttf'
    for points in range(size, minimum - 1, -1):
        font = ImageFont.truetype(str(STATIC / 'fonts/eb-garamond' / name), points * scale)
        font.set_variation_by_axes([weight])
        lines, line = [], ''
        for word in str(text).split():
            candidate = f'{line} {word}'.strip()
            if line and draw.textbbox((0, 0), candidate, font=font)[2] > right - left:
                lines.append(line)
                line = word
            else:
                line = candidate
        lines.append(line)
        block = '\n'.join(lines)
        bounds = draw.multiline_textbbox((0, 0), block, font=font, spacing=6 * scale)
        width, height = bounds[2] - bounds[0], bounds[3] - bounds[1]
        if width <= right - left and height <= bottom - top:
            if baseline is not None and len(lines) == 1:
                # Descenders must not push names such as Wabbajack above Ronni.
                baseline_bounds = draw.textbbox((0, baseline * scale), block, font=font, anchor='ls')
                if baseline_bounds[1] < top or baseline_bounds[3] > bottom:
                    continue
                draw.text((left + (right - left - width) / 2 - bounds[0], baseline * scale),
                          block, font=font, fill=ink, anchor='ls')
                return
            draw.multiline_text((left + (right - left - width) / 2 - bounds[0],
                                 top + (0 if top_aligned else (bottom - top - height) / 2) - bounds[1]),
                                block, font=font, fill=ink, align='center', spacing=6 * scale)
            return
    raise ValueError('Deed text does not fit its frame')


@lru_cache(maxsize=2)
def _layout(saved):
    from PIL import Image
    key = sha256(Path(__file__).read_bytes() + saved.encode()).hexdigest()
    files = [LAYOUTS / (key + suffix) for suffix in ('-full.bmp', '-preview.bmp')]
    if all(file.is_file() for file in files):
        layers = []
        for file in files:
            with Image.open(file) as image:
                layers.append(image.convert('RGB'))
        return tuple(layers)
    return _paint_layout(saved)


def _paint_layout(saved):
    # Pillow is needed only for exports; normal showcase/account startup stays light.
    from PIL import Image, ImageDraw, ImageFont, ImageOps

    details = json.loads(saved)
    compact = details['template'] == COMPACT_TEMPLATE
    scale = 2
    with Image.open(STATIC / f'images/auction/deeds/{details["template"]}.png') as source:
        canvas = source.convert('RGBA').resize((2048, 3072), Image.Resampling.LANCZOS)
    draw = ImageDraw.Draw(canvas)
    ink, burgundy, gold = '#321411', '#642633', '#a26727'

    # Preserve each approved item's shape and alpha, centered in the art column.
    with Image.open(STATIC / details['artwork']) as source:
        art = source.convert('RGBA')
        # Some square exports contain nearly invisible pixels at the canvas edges.
        # Measure visible artwork so a narrow staff is not scaled as a square.
        bounds = art.getchannel('A').point(lambda alpha: 255 if alpha > 24 else 0).getbbox()
        if bounds:
            art = art.crop(bounds)
        delivery = details.get('delivery')
        narrow = art.width / art.height < .5
        if compact:
            # Fit visible artwork below the ownership frame, beside WHAT YOU GET.
            art_size, center_x, center_y = (260, 340), 230, 960
        else:
            # Saved original deeds, tall weapons and delivery notes keep their layout.
            art_size = (250 if not narrow else 290, 450 if delivery else 930)
            center_x, center_y = (255 if narrow else 230), (760 if narrow else 625)
            if delivery:
                center_x = 210  # Centre the orbs between the left border and ownership frame.
        artwork_name = Path(details['artwork']).stem
        if artwork_name in ('wabbajack-v1', 'thundergrumble-v1'):
            art_size = tuple(value * .92 for value in art_size)
            if artwork_name == 'thundergrumble-v1' and not compact:
                center_x = 230  # Leave breathing room beside the ownership frame.
        elif artwork_name == 'ronni-the-witch-v1':
            art_size = tuple(value * 1.12 for value in art_size)
        elif artwork_name == 'big-friendly-greeting-device-v1':
            # Lossless transforms point the muzzle up with the handle on the right.
            art = art.transpose(Image.Transpose.ROTATE_270).transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            if compact:
                art_size = (280, 400)
        art = ImageOps.contain(art, tuple(round(value * scale) for value in art_size), Image.Resampling.LANCZOS)
        canvas.alpha_composite(art, (int(center_x * scale - art.width / 2),
                                     int(center_y * scale - art.height / 2)))

    if delivery:
        # Gruk circles the assurance in ink; a slightly uneven, overlapping loop
        # follows the wide text without touching the orbs or delivery notes.
        loop = []
        for step in range(125):
            angle = step * 2 * pi / 120
            wobble = 1.8 * sin(3 * angle) + sin(7 * angle)
            loop.append(((230 + (143 + wobble) * cos(angle)) * scale,
                         (848 + (63 + wobble) * sin(angle) - 3 * cos(angle)) * scale))
        draw.line(loop, fill=ink, width=4 * scale, joint='curve')
        _text_box(draw, scale, delivery['stamp'], (111, 815, 346, 886), 25, 20, weight=700)
        _text_box(draw, scale, delivery['arrangement'], (105, 917, 355, 1071), 24, 18, italic=True)
        _text_box(draw, scale, delivery['note'], (105, 1084, 355, 1155), 23, 18, italic=True)

    _text_box(draw, scale, details['title'], (100, 280, 924, 395) if compact else (330, 280, 950, 395),
             88, 48, italic=True, weight=700, baseline=365)
    _text_box(draw, scale, details['subtitle'], (120, 402, 904, 480) if compact else (345, 402, 945, 480),
             44, 28, italic=True, baseline=453)
    owner_offset = -148 if compact else 0
    for y in (609, 668):
        draw.line(((396 + owner_offset) * scale, y * scale,
                   (924 + owner_offset) * scale, y * scale), fill=gold, width=scale)

    for heading, field, y in [('WHERE GRUK GOT IT', 'origin', 780),
                               ('WHAT YOU GET', 'contents', 930),
                               ('CARE INSTRUCTIONS', 'care', 1060)]:
        # Slightly irregular ribbons match the ink and imperfect stationery.
        draw.polygon([(430 * scale, y * scale), (906 * scale, (y - 3) * scale),
                      (896 * scale, (y + 18) * scale), (908 * scale, (y + 37) * scale),
                      (425 * scale, (y + 40) * scale), (435 * scale, (y + 20) * scale)], fill=burgundy)
        font = ImageFont.truetype(str(STATIC / 'fonts/eb-garamond/EBGaramond.ttf'), 29 * scale)
        font.set_variation_by_axes([700])
        draw.text((665 * scale, (y + 17) * scale), heading, font=font, fill='#fff0ca', anchor='mm')
        _text_box(draw, scale, details[field], (385, y + 56, 945, y + 131), 32, 24,
                 italic=True, top_aligned=True)

    if details['sample']:
        _text_box(draw, scale, 'SAMPLE - NOT AN AWARD', (160, 1459, 864, 1480), 21, 18, weight=600)
    canvas = canvas.convert('RGB')
    return canvas, canvas.resize((512, 768), Image.Resampling.LANCZOS)


@lru_cache(maxsize=2)
def _render_image(saved, variant):
    from PIL import Image, ImageDraw, ImageFont, PngImagePlugin
    import zlib
    details = json.loads(saved)
    fixed = {key: value for key, value in details.items() if key in DEED_FIELDS | {'delivery', 'sample'}}
    base, preview = _layout(json.dumps(fixed, sort_keys=True, ensure_ascii=False))
    canvas = base.copy()
    draw = ImageDraw.Draw(canvas)
    scale, ink = 2, '#321411'
    compact = details['template'] == COMPACT_TEMPLATE
    delivery = details.get('delivery')
    owner_font = ImageFont.truetype(str(STATIC / 'fonts/eb-garamond/EBGaramond.ttf'), 48)
    missing = bytes(owner_font.getmask('\uffff'))
    if any(not char.isspace() and bytes(owner_font.getmask(char)) == missing
           for char in details['owner']):
        raise AuctionError('deed_font', 'This name needs another deed font. The full text deed is still available.', 422)
    owner_offset = -148 if compact else 0
    # Two owner lines handle the maximum 24-character public name without clipping.
    _text_box(draw, scale, 'Granted to: ' + details['owner'], (392 + owner_offset, 537, 929 + owner_offset, 602), 39, 23)
    price = ('Host gift | No ears charged' if details['grant'] else
             f"Lot {details['lot']:02d}   |   Paid: {details['paid']} ears")
    _text_box(draw, scale, price, (392 + owner_offset, 617, 929 + owner_offset, 660), 35, 23)
    _text_box(draw, scale, 'Awarded: ' + details['awarded'], (392 + owner_offset, 678, 929 + owner_offset, 723), 33, 23)
    # Owned deeds use the full footer; samples reserve space for their watermark.
    reference_box = (160, 1483, 864, 1502) if details['sample'] else (160, 1464, 864, 1501)
    _text_box(draw, scale, 'Deed ' + details['deed_id'], reference_box,
              17 if details['sample'] else 24, 15 if details['sample'] else 19)
    output = BytesIO()
    if variant in ('preview', 'display'):
        # Keep identical layout and award details across formats. Only popup/Loot
        # previews shrink; the full-page WebP never needs an intermediate PNG.
        image = canvas
        if variant == 'preview':
            image = preview.copy()
            # Only personalized regions need resampling. Padding keeps the
            # Lanczos edge identical to resampling the complete canvas.
            for left, top, right, bottom in ((384+owner_offset, 528, 936+owner_offset, 732), (132, 1450, 892, 1512)):
                region = canvas.crop(((left-8)*2, (top-8)*2, (right+8)*2, (bottom+8)*2))
                width, height = (right-left)//2, (bottom-top)//2
                region = region.resize((width+8, height+8), Image.Resampling.LANCZOS)
                image.paste(region.crop((4, 4, width+4, height+4)), (left//2, top//2))
        image.save(output, format='WEBP', quality=90 if variant == 'preview' else 96, method=0 if variant == 'preview' else 4)
        return output.getvalue()
    metadata = PngImagePlugin.PngInfo()
    metadata.add_itxt('Description', '\n'.join([
        "Gruk's Glorious Gear - Deed of Ownership",
        *(['SAMPLE - NOT AN AWARD'] if details['sample'] else []),
        *[f'{key}: {details[key]}' for key in ('title', 'subtitle', 'owner', 'lot', 'paid',
                                             'awarded', 'deed_id', 'grant', 'origin', 'contents', 'care')],
        *([f'{key}: {value}' for key, value in details['delivery'].items() if key != 'status'] if delivery else []),
        ('Signed: Gruk Bargaintusk. No refunds.' if compact else
         'Gruk did fancy bits. Signed: Gruk Bargaintusk. No refunds.')]))
    canvas.save(output, format='PNG', pnginfo=metadata, compress_level=1, compress_type=zlib.Z_HUFFMAN_ONLY)
    return output.getvalue()


def compile_layouts():
    """Build only public stationery; personalized awards never enter the image."""
    from gruk.database.auction_catalogue import load_catalogue
    LAYOUTS.mkdir(parents=True, exist_ok=True)
    for item in load_catalogue():
        if not item.get('deed'):
            continue
        saved = json.dumps(dict(item['deed'], sample=False), sort_keys=True, ensure_ascii=False)
        key = sha256(Path(__file__).read_bytes() + saved.encode()).hexdigest()
        # Internal public backgrounds trade image-layer disk space for cheap
        # loading during a cold burst. Export formats and pixels are unchanged.
        for image, suffix in zip(_paint_layout(saved), ('-full.bmp', '-preview.bmp')):
            image.save(LAYOUTS / (key + suffix), format='BMP')


if __name__ == '__main__':
    compile_layouts()
