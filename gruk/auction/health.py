"""Shared SQL scheduler health. Public responses never include database errors."""
from datetime import timedelta
from gruk.database.connection import get_connection

STALE_SECONDS = 3


def available(room, now):
    return (room.get('heartbeatAt') is not None and room.get('failedAt') is None
            and now - timedelta(seconds=STALE_SECONDS) <= room['heartbeatAt'] <= now)


def require_healthy():
    connection = get_connection()
    try:
        row = connection.execute('''SELECT h.heartbeatAt,h.failedAt,SYSUTCDATETIME()
            FROM auction_room r JOIN auction_event e ON e.eventId=r.eventId
            LEFT JOIN auction_scheduler_state h ON h.eventId=r.eventId WHERE e.isOpen=1''').fetchone()
        if not row or not available(dict(heartbeatAt=row[0], failedAt=row[1]), row[2]):
            raise RuntimeError('Auction scheduler is unavailable')
    finally:
        connection.close()


def failed():
    connection = get_connection()
    try:
        connection.execute('''UPDATE h SET failedAt=SYSUTCDATETIME(),errorCode='scheduler_failed'
            FROM auction_scheduler_state h JOIN auction_event e ON e.eventId=h.eventId WHERE e.isOpen=1''')
        connection.commit()
    finally:
        connection.close()
