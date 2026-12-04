"""Inside the built image: validate packaging and test against disposable SQL."""
from pathlib import Path
import runpy
import sys

sys.path.insert(0, '/app')
from gruk.database.seed import CATALOGUE, load_pictures
from gruk.database.setup import SCHEMA


def check_packaging(root):
    for name in ('tests', 'scripts', 'tmp', '.git', '.github', '.env',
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


def main():
    check_packaging(Path('/app'))
    assert SCHEMA.is_file()
    assert sum(url is not None for url, _ in load_pictures().values()) == sum(bool(item[5]) for item in CATALOGUE)
    # Reuse the same disposable-database runner as day-to-day development.
    runpy.run_path('/checks/scripts/test.py', run_name='__main__')
    print('Release image passed packaging checks.')


if __name__ == '__main__':
    main()
