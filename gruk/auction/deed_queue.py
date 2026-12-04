"""Small SQL deed queue. No Pillow work, account changes or financial locks."""
from contextlib import contextmanager
from functools import lru_cache
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from uuid import uuid4

from gruk.auction.contracts import AuctionError
from gruk.auction.deeds import STATIC, deed_details
from gruk.database.connection import get_connection, close_connection

MAX_PENDING = 32
MAX_BYTES = 16 * 1024 * 1024
LEASE_SECONDS = 30
VARIANTS = ('preview', 'display', 'png')


@contextmanager
def transaction():
    connection = get_connection()
    cursor = None
    try:
        cursor = connection.cursor()
        yield cursor
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        close_connection(connection, cursor)


def lock(cursor):
    # Never make settlement wait for a cache operation. If admission is busy or
    # full, the worker discovers the committed award later; ownership is intact.
    return cursor.execute('''DECLARE @r int;
        EXEC @r=sys.sp_getapplock @Resource='auction-deed-queue', @LockMode='Exclusive',
            @LockOwner='Transaction', @LockTimeout=0;
        SELECT @r;''').fetchone()[0] >= 0


def row(cursor, award_id, variant):
    result = cursor.execute('''SELECT jobId,status,renderKey,byteCount,errorCode,
        CASE WHEN updatedAt<=DATEADD(second,-60,SYSUTCDATETIME()) THEN 1 ELSE 0 END
        FROM auction_deed_render WHERE (awardId=? OR (awardId IS NULL AND ? IS NULL)) AND variant=?''',
        award_id, award_id, variant).fetchone()
    return dict(zip(('id', 'status', 'key', 'bytes', 'error', 'retry'), result)) if result else None


def admit(cursor, award_id, variant, *, replace=False):
    if variant not in VARIANTS:
        raise ValueError('Unsupported deed variant')
    if not lock(cursor):
        return False
    existing = row(cursor, award_id, variant)
    if existing and (not replace or existing['status'] in ('pending', 'working')):
        return True
    if cursor.execute("SELECT COUNT(*) FROM auction_deed_render WHERE status IN ('pending','working')").fetchone()[0] >= MAX_PENDING:
        return False
    if existing:
        cursor.execute('''UPDATE auction_deed_render SET status='pending',attempts=0,
            renderKey=NULL,byteCount=NULL,errorCode=NULL,leaseToken=NULL,leaseExpiresAt=NULL,
            updatedAt=SYSUTCDATETIME() WHERE jobId=?''', existing['id'])
    else:
        cursor.execute("INSERT INTO auction_deed_render(awardId,variant,status) VALUES (?,?,'pending')", award_id, variant)
    return True


def preview(cursor, result):
    if result.get('deed_id') and str(result.get('winner_id', '')).startswith('customer:'):
        admit(cursor, result['award_id'], 'preview')


def sample_result():
    from gruk.database.auction_catalogue import load_catalogue
    item = next(item for item in load_catalogue() if item['slug'] == 'thundergrumble')
    return dict(item=item, outcome='sold', winner_id='sample', winner_name='Sample Collector',
                round_id=1, charge=25, settled_at=1796256000000, deed_id='SAMPLE-THUNDERGRUMBLE')


def cache_directory():
    return Path(os.environ.get('DEED_CACHE_DIR', '/var/cache/gruk-deeds'))


@lru_cache(maxsize=1)
def revision():
    # Content/style changes invalidate derived images without a schema migration.
    # Called outside all financial transactions; each process hashes once.
    digest = sha256()
    root = Path(__file__).resolve().parents[2]
    files = [Path(__file__).with_name('deeds.py'), root / 'requirements.lock']
    files += sorted((STATIC / 'images/auction/deeds').glob('*.png'))
    files += sorted((STATIC / 'fonts/eb-garamond').glob('*.ttf'))
    for file in files:
        digest.update(file.name.encode())
        with file.open('rb') as source:
            for block in iter(lambda: source.read(1024 * 1024), b''):
                digest.update(block)
    return digest.hexdigest()


def render_key(result, variant):
    if variant not in VARIANTS:
        raise ValueError('Unsupported deed variant')
    saved = json.dumps(deed_details(result), sort_keys=True, ensure_ascii=False)
    return sha256((revision() + variant + saved).encode()).hexdigest()


def artifact(key):
    if not isinstance(key, str) or not re.fullmatch('[0-9a-f]{64}', key):
        raise ValueError('Invalid derived deed key')
    return cache_directory() / (key + '.image')


def image(result, *, variant='png', sample=False):
    """Only call after fresh route ownership/admin authorization, even for a hit."""
    award_id = None if sample else result['award_id']
    key = render_key(result, variant)
    with transaction() as cursor:
        job = row(cursor, award_id, variant)
    if job and job['status'] == 'ready' and job['key'] == key:
        try:
            # Open before eviction can unlink the path; send_file owns the handle.
            source = artifact(key).open('rb')
            if os.fstat(source.fileno()).st_size == job['bytes']:
                return source
            source.close()
        except FileNotFoundError:
            pass
    if job and job['status'] == 'failed' and job['key'] in (None, key):
        if job['error'] == 'deed_font':
            raise AuctionError('deed_font', 'This name needs another deed font. The full text deed is still available.', 422)
        if not job['retry']:
            raise AuctionError('deed_busy', 'The deed needs another attempt. Its full text is available.', 503, 60)
    with transaction() as cursor:
        admitted = admit(cursor, award_id, variant, replace=True)
    raise AuctionError('deed_busy', 'Gruk is preparing this deed. Try again shortly.', 503, 2 if admitted else 5)


def claim():
    with transaction() as cursor:
        if not lock(cursor):
            return None
        cursor.execute('''UPDATE auction_deed_render SET status=CASE WHEN attempts>=3 THEN 'failed' ELSE 'pending' END,
            leaseToken=NULL,leaseExpiresAt=NULL,errorCode='lease_expired',updatedAt=SYSUTCDATETIME()
            WHERE status='working' AND leaseExpiresAt<=SYSUTCDATETIME()''')
        if cursor.execute("SELECT TOP (1) jobId FROM auction_deed_render WHERE status='working'").fetchone():
            return None  # One rendering slot across processes, not one per web worker.
        job = cursor.execute('''SELECT TOP (1) jobId,awardId,variant FROM auction_deed_render
            WHERE status='pending' ORDER BY CASE WHEN variant='preview' THEN 0 ELSE 1 END,createdAt,jobId''').fetchone()
        if not job:
            return None
        token = str(uuid4())
        cursor.execute('''UPDATE auction_deed_render SET status='working',attempts=attempts+1,
            leaseToken=?,leaseExpiresAt=DATEADD(second,?,SYSUTCDATETIME()),updatedAt=SYSUTCDATETIME()
            WHERE jobId=?''', token, LEASE_SECONDS, job[0])
        return dict(id=job[0], award_id=job[1], variant=job[2], token=token)


def source(job):
    if job['award_id'] is None:
        return sample_result()
    with transaction() as cursor:
        saved = cursor.execute('''SELECT resultSnapshot FROM auction_award
            WHERE awardId=? AND customerId IS NOT NULL AND deedId IS NOT NULL''', job['award_id']).fetchone()
    if not saved:
        raise ValueError('Missing supported human award')
    return dict(json.loads(saved[0]), award_id=job['award_id'])


def finish(job, key, temporary=None, error=None):
    with transaction() as cursor:
        # Completing a claimed job cannot increase the queue or claim a second
        # slot. Lock its row, not admission: a busy gallery must not discard a
        # finished image and leave the only rendering slot idle until lease expiry.
        active = cursor.execute('''SELECT attempts FROM auction_deed_render WITH (UPDLOCK,ROWLOCK) WHERE jobId=?
            AND status='working' AND leaseToken=? AND leaseExpiresAt>SYSUTCDATETIME()''', job['id'], job['token']).fetchone()
        if not active:
            return False  # A late/duplicate worker can never publish or change a new lease.
        size = None
        if temporary is not None:
            size = temporary.stat().st_size
            if not 0 < size <= MAX_BYTES:
                raise ValueError('Derived deed exceeds its file budget')
            os.replace(temporary, artifact(key))
        status = 'ready' if temporary is not None else 'failed' if active[0] >= 3 or error == 'deed_font' else 'pending'
        cursor.execute('''UPDATE auction_deed_render SET status=?,renderKey=?,byteCount=?,errorCode=?,
            leaseToken=NULL,leaseExpiresAt=NULL,updatedAt=SYSUTCDATETIME() WHERE jobId=?''',
            status, key, size, error, job['id'])
        return True


def recover_previews():
    # Overflow admission never blocks a financial transaction. Recover its
    # committed preview intent from the immutable award, without a time cutoff.
    with transaction() as cursor:
        if not lock(cursor):
            return
        room = MAX_PENDING - cursor.execute("SELECT COUNT(*) FROM auction_deed_render WHERE status IN ('pending','working')").fetchone()[0]
        if room > 0:
            cursor.execute('''INSERT INTO auction_deed_render(awardId,variant,status)
                SELECT TOP (?) a.awardId,'preview','pending' FROM auction_award a
                WHERE a.customerId IS NOT NULL AND a.deedId IS NOT NULL AND NOT EXISTS
                    (SELECT 1 FROM auction_deed_render j WHERE j.awardId=a.awardId AND j.variant='preview')
                ORDER BY a.awardId DESC''', room)
