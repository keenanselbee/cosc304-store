"""Inside the built image: validate packaging and test against disposable SQL."""
from pathlib import Path
import json
import os
import runpy
import sys

sys.path.insert(0, '/app')
from gruk.database.seed import CATALOGUE, load_pictures
from gruk.database.setup import SCHEMA


def check_packaging(root):
    for name in ('tests', 'scripts', 'tmp', 'delay-orc', '.git', '.github', '.env',
                 '.env.production', 'login_credentials.md', 'assets/design', 'assets/audio/masters'):
        if (root / name).exists():
            raise RuntimeError(f'Unexpected packaged file: {name}')
    docs = root / 'docs'
    provenance = docs / 'PROVENANCE.md'
    if docs.is_symlink() or provenance.is_symlink() or not provenance.is_file():
        raise RuntimeError('Missing regular packaged file: docs/PROVENANCE.md')
    for entry in docs.iterdir():
        if entry.name != 'PROVENANCE.md':
            raise RuntimeError(f'Unexpected packaged file: docs/{entry.name}')


def check_browser_audio(root):
    static = root / 'static'
    assert not list((static / 'audio').rglob('*.wav')), 'Editing WAV sources must not ship'
    exports = json.loads((static / 'browser-audio.json').read_text())
    assert exports and all((static / entry['file']).is_file() for entry in exports.values())
    def check_audio_urls(value):
        if isinstance(value, dict):
            for child in value.values():
                check_audio_urls(child)
        elif isinstance(value, list):
            for child in value:
                check_audio_urls(child)
        elif isinstance(value, str) and value.startswith('/static/audio/'):
            assert value.endswith('.mp3') and (static / value.removeprefix('/static/')).is_file(), value
    for folder in ('auction', 'shop'):
        check_audio_urls(json.loads((static / 'audio' / folder / 'browser-manifest.json').read_text()))


def main():
    check_packaging(Path('/app'))
    check_browser_audio(Path('/app'))
    assert SCHEMA.is_file()
    assert sum(url is not None for url, _ in load_pictures().values()) == sum(bool(item[5]) for item in CATALOGUE)
    from gruk.auction.deeds import LAYOUTS
    from gruk.database.auction_catalogue import load_catalogue
    from PIL import Image
    layers = list(LAYOUTS.glob('*.bmp'))
    assert len(layers) == 2 * sum(bool(item.get('deed')) for item in load_catalogue())
    for file in layers:
        with Image.open(file) as image:
            assert image.size == ((512, 768) if file.name.endswith('-preview.bmp') else (2048, 3072))
            image.verify()
    # The shipped Linux image must exercise real session reuse and the native
    # memory regression, even if a developer's local driver does not pool.
    os.environ['REQUIRE_ODBC_POOL'] = '1'
    # Reuse the same disposable-database runner as day-to-day development.
    runpy.run_path('/checks/scripts/test.py', run_name='__main__')
    print('Release image passed packaging checks.')


if __name__ == '__main__':
    main()
