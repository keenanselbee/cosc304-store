"""One-run presentation overrides; saved normal settings stay untouched."""

START_SLUG = 'ronni-the-witch'


def effective_settings(settings):
    if settings.get('demo_mode', False):
        return dict(settings, bid_seconds=15, bid_extension_seconds=5, bid_max_seconds=30,
                    patron_threshold=400)
    return dict(settings)


def start_position(cursor, event_id):
    row = cursor.execute('''SELECT q.position FROM auction_event_item q
        JOIN auction_item i ON i.itemId=q.itemId WHERE q.eventId=? AND i.slug=?''',
        event_id, START_SLUG).fetchone()
    return row[0] if row else 1
