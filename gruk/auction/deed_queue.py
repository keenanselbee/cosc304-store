"""Small SQL deed queue. No Pillow work, account changes or financial locks."""
from contextlib import contextmanager
from functools import lru_cache
from hashlib import sha256
import json
import os
from pathlib import Path
import re

from gruk.auction.contracts import AuctionError
from gruk.auction.deeds import STATIC, deed_details
from gruk.database.connection import get_connection, close_connection

# Fit the approved 144-preview/36-download burst without repeated admission
# retries. Waiting rows are small; the three rendering/memory slots stay fixed.
MAX_PENDING = 192
MAX_WORKING = 3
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
    return dict(item=item, sample=True, outcome='sold', winner_id='sample', winner_name='Sample Collector',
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
    if job and job['status'] in ('pending', 'working'):
        # Retrying an admitted job must not compete with the renderer's claim
        # lock. Lease recovery belongs to the worker; the request is read-only.
        # A full PNG can still need more than one second under classroom load.
        # Do not spend its final bounded retry early just because work started.
        retry = (1 if job['status'] == 'working' else 2) if variant == 'preview' else 4
        raise AuctionError('deed_busy', 'Gruk is preparing this deed. Try again shortly.', 503, retry)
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
        admit(cursor, award_id, variant, replace=True)
        pending = cursor.execute("SELECT COUNT(*) FROM auction_deed_render WHERE status IN ('pending','working')").fetchone()[0]
    # Bounded browser attempts must span a cold classroom burst, while an
    # ordinary single-image request can retry promptly.
    retry = 1 if pending <= MAX_WORKING else 2 if variant == 'preview' else 4
    raise AuctionError('deed_busy', 'Gruk is preparing this deed. Try again shortly.', 503, retry)


def claim_jobs(maximum):
    if type(maximum) is not int or not 1 <= maximum <= MAX_WORKING:
        raise ValueError('Use the available bounded renderer slots')
    with transaction() as cursor:
        # Keep claim/recovery under the same global lock, without holding it
        # across several driver trips while otherwise-free children wait.
        # Unlike settlement/admission, the background claimant can briefly wait
        # its turn rather than starve while new gallery requests arrive.
        jobs = cursor.execute('''SET NOCOUNT ON;
            DECLARE @result int,@slots int;
            DECLARE @claimed TABLE(jobId bigint,awardId bigint,variant varchar(16),leaseToken uniqueidentifier);
            EXEC @result=sys.sp_getapplock @Resource='auction-deed-queue', @LockMode='Exclusive',
                @LockOwner='Transaction', @LockTimeout=250;
            IF @result>=0
            BEGIN
                UPDATE auction_deed_render SET status=CASE WHEN attempts>=3 THEN 'failed' ELSE 'pending' END,
                    leaseToken=NULL,leaseExpiresAt=NULL,errorCode='lease_expired',updatedAt=SYSUTCDATETIME()
                    WHERE status='working' AND leaseExpiresAt<=SYSUTCDATETIME();
                SELECT @slots=?-COUNT(*) FROM auction_deed_render WHERE status='working';
                IF @slots>? SET @slots=?;
                IF @slots>0
                BEGIN
                    WITH next_jobs AS (
                        SELECT TOP (@slots) * FROM auction_deed_render WHERE status='pending'
                        ORDER BY CASE WHEN variant='preview' THEN 0 ELSE 1 END,createdAt,jobId)
                    UPDATE next_jobs SET status='working',attempts=attempts+1,
                        leaseToken=NEWID(),leaseExpiresAt=DATEADD(second,?,SYSUTCDATETIME()),updatedAt=SYSUTCDATETIME()
                        OUTPUT INSERTED.jobId,INSERTED.awardId,INSERTED.variant,INSERTED.leaseToken INTO @claimed;
                END;
            END;
            SELECT j.jobId,j.awardId,j.variant,j.leaseToken,a.resultSnapshot FROM @claimed j
                LEFT JOIN auction_award a ON a.awardId=j.awardId
                    AND a.customerId IS NOT NULL AND a.deedId IS NOT NULL
                ORDER BY j.jobId;''', MAX_WORKING, maximum, maximum, LEASE_SECONDS).fetchall()
        return [dict(id=job[0], award_id=job[1], variant=job[2], token=str(job[3]), snapshot=job[4]) for job in jobs]


def claim():
    jobs = claim_jobs(1)
    return jobs[0] if jobs else None


def source(job):
    if job['award_id'] is None:
        return sample_result()
    # Immutable award content travels with the claim, avoiding a second SQL
    # checkout for every child. Parse outside the claim transaction.
    saved = job['snapshot']
    if not saved:
        raise ValueError('Missing supported human award')
    return dict(json.loads(saved), award_id=job['award_id'])


def finish(job, key, temporary=None, error=None):
    with transaction() as cursor:
        # Completing a claimed job cannot increase the queue or claim a second
        # slot. Lock its row, not admission: a busy gallery must not discard a
        # finished image and leave a rendering slot idle until lease expiry.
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
        cursor.execute('''SET NOCOUNT ON;
            DECLARE @result int,@room int;
            EXEC @result=sys.sp_getapplock @Resource='auction-deed-queue', @LockMode='Exclusive',
                @LockOwner='Transaction', @LockTimeout=0;
            IF @result>=0
            BEGIN
                SELECT @room=?-COUNT(*) FROM auction_deed_render WHERE status IN ('pending','working');
                IF @room>0
                    INSERT INTO auction_deed_render(awardId,variant,status)
                        SELECT TOP (@room) a.awardId,'preview','pending' FROM auction_award a
                        WHERE a.customerId IS NOT NULL AND a.deedId IS NOT NULL AND NOT EXISTS
                            (SELECT 1 FROM auction_deed_render j WHERE j.awardId=a.awardId AND j.variant='preview')
                        ORDER BY a.awardId DESC;
            END;''', MAX_PENDING)
