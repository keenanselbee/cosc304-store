"""Keep saved award IDs and legacy round IDs in distinct URL namespaces."""
from flask import url_for


def award_url(result, endpoint):
    if result.get('award_id') is not None:
        return url_for('auction_live.award_' + endpoint, award_id=result['award_id'])
    return url_for('auction_live.' + endpoint, round_id=result['round_id'])
