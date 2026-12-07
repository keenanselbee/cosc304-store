"""Content-versioned browser code without disabling useful static-file caching."""
from hashlib import sha256
import json
import mimetypes
from pathlib import Path
from flask import request


def configure_static_assets(app):
    # Minimal Linux images need not provide a system MIME database for WebP.
    mimetypes.add_type('image/webp', '.webp')
    mimetypes.add_type('audio/mpeg', '.mp3')
    root = Path(app.static_folder).resolve()
    production = app.config.get('PRODUCTION', False)
    versions = {}
    manifest = root / 'browser-images.json'
    browser_images = json.loads(manifest.read_text(encoding='utf-8')) if manifest.is_file() else {}

    @app.after_request
    def public_asset_cache(response):
        # Only successful public static files. HTML, state and private deeds
        # retain their route-owned policy. Short TTLs bound unversioned art
        # updates without a new asset-versioning or CDN-purge system.
        if production and request.endpoint == 'static' and request.method in ('GET', 'HEAD') and response.status_code in (200, 206, 304):
            filename = (request.view_args or {}).get('filename', '')
            if filename.endswith('.json'):
                response.headers['Cache-Control'] = 'no-cache'
            elif Path(filename).suffix.lower() in ('.webp', '.png', '.ico', '.svg', '.jpg', '.mp3', '.woff', '.woff2', '.ttf', '.css', '.js'):
                response.headers['Cache-Control'] = 'public, max-age=300'
        return response
    # SQL image bytes remain authoritative. Known originals can use the same
    # offline browser copies; custom/replaced BLOBs never inherit stale artwork.
    app.extensions['browser_image_variants'] = {
        entry['source_sha256']: root / entry['file'] for entry in browser_images.values()
        if entry.get('source_sha256')
    }

    def version(filename):
        cached = versions.get(filename)
        if production:
            return cached[1] if cached else None
        path = (root / filename).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            return None
        stat = path.stat()
        stamp = (stat.st_mtime_ns, stat.st_size)
        if cached is None or cached[0] != stamp:
            versions[filename] = (stamp, sha256(path.read_bytes()).hexdigest()[:16])
        return versions[filename][1]

    # Immutable production images hash once per worker, never per request.
    if production:
        for extension in ('*.css', '*.js'):
            for path in root.rglob(extension):
                if path.is_file() and path.resolve().is_relative_to(root):
                    versions[path.relative_to(root).as_posix()] = (None, sha256(path.read_bytes()).hexdigest()[:16])

    @app.url_defaults
    def browser_asset_version(endpoint, values):
        filename = values.get('filename', '')
        if endpoint == 'static' and filename in browser_images:
            values['filename'] = browser_images[filename]['file']
        if endpoint == 'static' and isinstance(filename, str) and filename.endswith(('.css', '.js')):
            revision = version(filename)
            if revision:
                values['v'] = revision
