"""Inside the built image: validate packaging and test against disposable SQL."""
from pathlib import Path
import runpy
import sys

sys.path.insert(0, '/app')
from gruk.database.seed import load_pictures
from gruk.database.setup import SCHEMA


def main():
    for name in ('docs', 'tests', 'scripts', 'tmp', '.git', '.github', '.env',
                 '.env.production', 'login_credentials.md', 'assets/design', 'assets/audio/masters'):
        if (Path('/app') / name).exists():
            raise RuntimeError(f'Unexpected packaged file: {name}')
    assert SCHEMA.is_file()
    assert sum(url is not None for url, _ in load_pictures().values()) == 8
    # Reuse the same disposable-database runner as day-to-day development.
    runpy.run_path('/checks/scripts/test.py', run_name='__main__')
    print('Release image passed packaging checks.')


if __name__ == '__main__':
    main()
