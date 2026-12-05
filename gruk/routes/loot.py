"""Preview acquired item artwork. Public catalogue images remain public."""
from io import BytesIO
from pathlib import Path
from flask import Blueprint, abort, current_app, send_file
from werkzeug.utils import secure_filename
from gruk.database.connection import get_connection
from gruk.security.auth import current_user, require_login

bp = Blueprint('loot', __name__)


def local_artwork(image_url):
    if not image_url or not image_url.startswith(('images/', '/static/images/')):
        return None
    relative = image_url.removeprefix('/static/')
    root = (Path(current_app.static_folder) / 'images').resolve()
    path = (Path(current_app.static_folder) / relative).resolve()
    if path.is_relative_to(root) and path.suffix.lower() in ('.png', '.jpg', '.jpeg', '.webp') and path.is_file():
        return path
    return None


def artwork_available(image_url, has_image):
    return bool(local_artwork(image_url) or has_image)


def item_artwork(product_id):
    response = require_login()
    if response is not None:
        return response
    if not 0 < product_id <= 2147483647:
        abort(404)
    connection = get_connection()
    try:
        row = connection.cursor().execute('''SELECT p.productName,p.productImageURL,p.productImage
            FROM product p WHERE p.productId=? AND EXISTS (
                SELECT 1 FROM orderproduct op JOIN ordersummary o ON o.orderId=op.orderId
                WHERE op.productId=p.productId AND o.customerId=?)''', product_id, current_user()['id']).fetchone()
    finally:
        connection.close()
    if not row:
        abort(404)
    name, image_url, image_data = row
    path = local_artwork(image_url)
    stem = secure_filename(name.lower().replace(' ', '-')) or f'item-{product_id}'
    if path:
        response = send_file(path, as_attachment=False, download_name=stem + path.suffix.lower())
    else:
        data = bytes(image_data or b'')
        if data.startswith(b'\x89PNG\r\n\x1a\n'):
            extension, mime = '.png', 'image/png'
        elif data.startswith(b'\xff\xd8\xff'):
            extension, mime = '.jpg', 'image/jpeg'
        else:
            abort(404)
        response = send_file(BytesIO(data), mimetype=mime, as_attachment=False, download_name=stem + extension)
    response.headers['Cache-Control'] = 'private, no-store'
    return response


@bp.get('/loot/items/<int:product_id>/download')
def download(product_id):
    response = require_login()
    if response is not None:
        return response
    abort(410, description='Item image downloads have been retired. View your item in Loot.')


@bp.get('/loot/items/<int:product_id>/image')
def preview(product_id):
    return item_artwork(product_id)
