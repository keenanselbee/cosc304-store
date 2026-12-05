"""Content-versioned browser code without disabling useful static-file caching."""
from hashlib import sha256
from pathlib import Path


def configure_static_assets(app):
    root = Path(app.static_folder).resolve()
    production = app.config.get('PRODUCTION', False)
    versions = {}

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
        if endpoint == 'static' and isinstance(filename, str) and filename.endswith(('.css', '.js')):
            revision = version(filename)
            if revision:
                values['v'] = revision
