"""Prepare the existing ODBC pool before production workers accept traffic."""


def post_worker_init(worker):
    from gruk.database.connection import get_connection
    if worker.wsgi.config.get('AUCTION_BACKEND') != 'sql':
        return
    from gruk.auction.deed_queue import revision
    # lru_cache permits concurrent initial misses. Hash public artwork once
    # before a gallery burst can make every thread repeat the same disk work.
    revision()
    connections = []
    try:
        # Hold distinct sessions until the pool has one per request thread.
        # SQL Server password verification belongs at startup, not in the first
        # simultaneous classroom poll. No application data is read or changed.
        for _ in range(worker.cfg.threads):
            connections.append(get_connection(autocommit=True))
    finally:
        for connection in connections:
            connection.close()
