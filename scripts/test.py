"""Run integration tests in a new disposable database on the local SQL server."""
import argparse
import os
from pathlib import Path
import secrets
import sys
import time
import unittest
from uuid import uuid4


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pattern', default='test_*.py', help='For example: test_checkout.py')
    args = parser.parse_args()
    if os.getenv('APP_ENV', 'development') != 'development':
        raise RuntimeError('Run tests in the local development or CI environment')
    database = 'test_run_' + uuid4().hex
    os.environ.update(DB_NAME=database, GRUK_PASSWORD='Test!' + secrets.token_urlsafe(24))
    # Local execution uses /app; image verification mounts checks separately at /checks.
    sys.path.insert(0, str(Path.cwd()))
    from gruk.database.connection import get_connection
    from gruk.database.setup import setup_database

    for attempt in range(60):
        try:
            connection = get_connection('master', autocommit=True)
            connection.close()
            break
        except Exception:
            if attempt == 59:
                raise RuntimeError('Test SQL Server did not become ready') from None
            time.sleep(2)
    try:
        setup_database(database)
        suite = unittest.defaultTestLoader.discover(
            str(Path(__file__).resolve().parents[1] / 'tests'), pattern=args.pattern)
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        if not result.testsRun:
            raise RuntimeError('No tests matched the requested pattern')
        if not result.wasSuccessful():
            raise SystemExit(1)
    finally:
        # This name is generated here, never taken from user configuration.
        connection = get_connection('master', autocommit=True)
        try:
            if connection.execute('SELECT DB_ID(?)', database).fetchone()[0] is not None:
                connection.execute(f'ALTER DATABASE [{database}] SET SINGLE_USER WITH ROLLBACK IMMEDIATE')
                connection.execute(f'DROP DATABASE [{database}]')
        finally:
            connection.close()
    print(f'Passed {result.testsRun} tests; disposable database removed.')


if __name__ == '__main__':
    main()
