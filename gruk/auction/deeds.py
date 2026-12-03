"""Render a saved award as a deed. No SQL, settlement, or ownership decisions here."""
from datetime import datetime, timezone
from functools import lru_cache
from io import BytesIO
import json
from pathlib import Path
import re
from threading import BoundedSemaphore

from gruk.auction.contracts import AuctionError

STATIC = Path(__file__).resolve().parents[2] / 'static'
TEMPLATE = 'royal-parchment-v1'
DEED_FIELDS = {'template', 'artwork', 'title', 'subtitle', 'origin', 'contents', 'care'}
RENDER_SLOTS = BoundedSemaphore(2)


def validate_content(content):
    """Validate catalogue copy before a round snapshots it; no implicit defaults."""
    if not isinstance(content, dict) or set(content) != DEED_FIELDS:
        raise ValueError('Deeds require the documented text, artwork, and template fields')
    if content['template'] != TEMPLATE:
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


def deed_details(result):
    """An accessible text view and PNG use exactly the same saved values."""
    content = result['item']['deed']
    validate_content(content)
    if result['outcome'] != 'sold' or not result.get('winner_id'):
        raise ValueError('Only a settled sold award has an ownership deed')
    awarded = datetime.fromtimestamp(result['settled_at'] / 1000, timezone.utc)
    return dict(content, owner=result['winner_name'], lot=result['round_id'],
                paid=result['charge'], deed_id=result['deed_id'],
                grant=result.get('source') == 'admin_grant',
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


@lru_cache(maxsize=4)
def _render_image(saved, variant):
    # Pillow is needed only for exports; normal showcase/account startup stays light.
    from PIL import Image, ImageDraw, ImageFont, ImageOps, PngImagePlugin

    details = json.loads(saved)
    scale = 2
    with Image.open(STATIC / 'images/auction/deeds/royal-parchment-v1.png') as source:
        canvas = source.convert('RGBA').resize((2048, 3072), Image.Resampling.LANCZOS)
    draw = ImageDraw.Draw(canvas)
    ink, burgundy, gold = '#321411', '#642633', '#a26727'
    owner_font = ImageFont.truetype(str(STATIC / 'fonts/eb-garamond/EBGaramond.ttf'), 48)
    missing = bytes(owner_font.getmask('\uffff'))
    if any(not char.isspace() and bytes(owner_font.getmask(char)) == missing
           for char in details['owner']):
        raise AuctionError('deed_font', 'This name needs another deed font. The full text deed is still available.', 422)

    def text_box(text, box, size, minimum=20, italic=False, weight=500, top_aligned=False):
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
                draw.multiline_text((left + (right - left - width) / 2 - bounds[0],
                                     top + (0 if top_aligned else (bottom - top - height) / 2) - bounds[1]),
                                    block, font=font, fill=ink, align='center', spacing=6 * scale)
                return
        raise ValueError('Deed text does not fit its frame')

    # Keep the approved sword shape and alpha; no generated sale-specific artwork.
    with Image.open(STATIC / details['artwork']) as source:
        art = source.convert('RGBA')
        bounds = art.getchannel('A').getbbox()
        if bounds:
            art = art.crop(bounds)
        art = ImageOps.contain(art, (290 * scale, 930 * scale), Image.Resampling.LANCZOS)
        canvas.alpha_composite(art, (int(255 * scale - art.width / 2),
                                     int(760 * scale - art.height / 2)))

    text_box(details['title'], (330, 280, 950, 395), 88, 48, italic=True, weight=700)
    text_box(details['subtitle'], (345, 402, 945, 480), 44, 28, italic=True)
    # Two owner lines handle the maximum 24-character public name without clipping.
    text_box('Granted to: ' + details['owner'], (392, 537, 929, 602), 39, 23)
    price = ('Host gift | No ears charged' if details['grant'] else
             f"Lot {details['lot']:02d}   |   Paid: {details['paid']} ears")
    text_box(price, (392, 617, 929, 660), 35, 23)
    text_box('Awarded: ' + details['awarded'], (392, 678, 929, 723), 33, 23)
    for y in (609, 668):
        draw.line((396 * scale, y * scale, 924 * scale, y * scale), fill=gold, width=scale)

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
        text_box(details[field], (385, y + 56, 945, y + 131), 32, 24,
                 italic=True, top_aligned=True)

    text_box('REHEARSAL - SIMULATED AWARD', (160, 1459, 864, 1480), 21, 18, weight=600)
    text_box('Deed ' + details['deed_id'], (160, 1483, 864, 1502), 17, 15)
    output = BytesIO()
    if variant in ('preview', 'display'):
        # Keep identical layout and award details across formats. Only popup/Loot
        # previews shrink; the full-page WebP never needs an intermediate PNG.
        image = canvas.convert('RGB')
        if variant == 'preview':
            image = image.resize((1024, 1536), Image.Resampling.LANCZOS)
        image.save(output, format='WEBP', quality=90 if variant == 'preview' else 96, method=4)
        return output.getvalue()
    metadata = PngImagePlugin.PngInfo()
    metadata.add_itxt('Description', '\n'.join([
        "Gruk's Glorious Gear - Deed of Ownership", 'REHEARSAL - SIMULATED AWARD',
        *[f'{key}: {details[key]}' for key in ('title', 'subtitle', 'owner', 'lot', 'paid',
                                             'awarded', 'deed_id', 'grant', 'origin', 'contents', 'care')],
        'Gruk did fancy bits. Signed: Gruk Bargaintusk. No refunds.']))
    canvas.convert('RGB').save(output, format='PNG', pnginfo=metadata)
    return output.getvalue()
