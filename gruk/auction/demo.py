"""One-run presentation overrides; saved normal settings stay untouched."""

ORDER = ('ronni-the-witch', 'seven-wish-orbs', 'wabbajack',
         'holy-grail', 'affectionate-cube', 'unobtainium', 'devil-fruit',
         'necronomicon', 'astral-prism')


def effective_settings(settings):
    if settings.get('demo_mode', False):
        return dict(settings, bid_seconds=15, bid_extension_seconds=5, bid_max_seconds=30)
    return dict(settings)


def position_sql(settings):
    if not settings.get('demo_mode', False):
        return 'q.position'
    # Fixed authored identifiers, never request input. Future items precede Prism.
    ranks = [(slug, 10000 if slug == 'astral-prism' else index + 1)
             for index, slug in enumerate(ORDER)]
    return 'CASE i.slug ' + ' '.join(f"WHEN '{slug}' THEN {rank}" for slug, rank in ranks) + ' ELSE 100+q.position END'
