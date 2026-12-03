"""Public artwork credits, sourced from the documented inspiration table."""
from pathlib import Path

from flask import Blueprint, render_template
from gruk.presentation import html_page

bp = Blueprint('credits', __name__)
PROVENANCE = Path(__file__).resolve().parents[2] / 'docs' / 'PROVENANCE.md'


def item_inspirations():
    # Read public credits from the fixed table; leave adaptation notes private.
    # This is deliberately not a general Markdown/HTML renderer.
    source = PROVENANCE.read_text(encoding='utf-8')
    section = source.split('### Item inspirations\n', 1)[1].split('\n##', 1)[0]
    lines = [line for line in section.splitlines() if line.startswith('|')]
    rows = []
    for line in lines[2:]:  # Header and separator are not credits.
        columns = [cell.strip().replace('**', '').replace('`', '')
                   for cell in line.strip('|').split('|')]
        if len(columns) != 4:
            raise ValueError('Item inspirations must use the documented four-column table')
        rows.append({'item': columns[1], 'reference': columns[2]})
    if not rows:
        raise ValueError('Item inspiration credits are missing')
    return rows


@bp.get('/credits')
def credits_page():
    return html_page('Art & Credits', render_template('credits.html',
                                                    inspirations=item_inspirations()))
