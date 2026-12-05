"""List saved orders and their items for the authorized customer."""

from flask import Blueprint, current_app, request, abort, url_for
from gruk.database.connection import get_connection, close_connection
from gruk.auction.links import award_url
from gruk.presentation import escape_html, format_currency, html_page, image_source
from gruk.routes.loot import artwork_available, local_artwork
from gruk.security.auth import current_user, require_login

bp = Blueprint("listorder", __name__)


@bp.get("/listorder")
def list_orders():
    response = require_login()
    if response is not None:
        return response
    user = current_user()
    page_text = request.args.get('page', '1')
    if not page_text.isascii() or not page_text.isdigit() or len(page_text) > 5 or not 1 <= int(page_text) <= 10000:
        abort(400, description='Invalid order page.')
    page = int(page_text)
    own_orders = not user['is_admin'] or request.args.get('mine') == '1'
    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor()

        sql = """
            SELECT o.orderId, o.orderDate, o.customerId,
                   COALESCE(c.firstName,c.userid COLLATE DATABASE_DEFAULT), c.lastName, o.totalAmount
            FROM ordersummary o
            LEFT JOIN customer c ON o.customerId = c.customerId"""
        parameters = []
        if own_orders:
            sql += ' WHERE o.customerId = ?'
            parameters.append(user['id'])
        sql += ' ORDER BY o.orderId DESC OFFSET ? ROWS FETCH NEXT 26 ROWS ONLY'
        parameters.append((page - 1) * 25)
        # One extra row determines whether another bounded page exists.
        orders = cursor.execute(sql, parameters).fetchall()
        has_next = len(orders) > 25
        orders = orders[:25]

        output = ['<h1>Loot</h1><p><a href="#winnings">Auction winnings</a> · <a href="#purchases">Purchases</a></p>',
                  '<h2 id="purchases">Purchases</h2>']
        if user['is_admin']:
            output.append('<p><a href="/listorder?mine=1">My purchases</a> · <a href="/listorder">All customer orders</a></p>')

        if not orders:
            output.append("<p>No orders yet</p>")

        for order_id, order_date, customer_id, first, last, total in orders:
            customer_name = f"{first or ''} {last or ''}".strip()
            display_date = order_date.strftime('%Y-%m-%d %H:%M') if hasattr(order_date, 'strftime') else order_date

            output.append(
                '<table border="1">'
                "<tr><th>Order ID</th><th>Date</th><th>Customer ID</th>"
                "<th>Customer</th><th>Total</th></tr>"
                f"<tr><td>{order_id}</td>"
                f"<td>{escape_html(display_date)}</td>"
                f"<td>{escape_html(customer_id)}</td>"
                f"<td>{escape_html(customer_name)}</td>"
                f"<td>{format_currency(total)}</td></tr>"
                "</table>")

            # use the price from the order not the current product price
            sql = """
                SELECT p.productId, p.productName, op.quantity, op.price, p.productImageURL,
                    CASE WHEN p.productImage IS NULL THEN 0 ELSE 1 END
                FROM orderproduct op
                JOIN product p ON op.productId = p.productId
                WHERE op.orderId = ?
                ORDER BY p.productId"""
            items = cursor.execute(sql, order_id).fetchall()

            output.append("<h3>Products</h3>")

            if not items:
                output.append("<p>No items</p>")
            else:
                output.append(
                    '<table border="1">'
                    "<tr><th>Product ID</th><th>Name</th><th>Quantity</th>"
                    '<th>Price</th><th>Item total</th><th class="loot-artwork">Artwork</th></tr>')

                for product_id, product_name, quantity, price, image_url, has_image in items:
                    artwork = 'No artwork available'
                    if artwork_available(image_url, has_image):
                        source = url_for('loot.preview', product_id=product_id)
                        if user['is_admin'] and customer_id != user['id']:
                            # These catalogue images are already public. Keep the
                            # personal Loot preview endpoint ownership-restricted.
                            source = image_source(image_url) if local_artwork(image_url) else url_for('display_image.display_image', id=product_id)
                        artwork = f'<img class="loot-thumbnail" src="{escape_html(source)}" alt="{escape_html(product_name)}">'
                    output.append(
                        f"<tr><td>{product_id}</td>"
                        f"<td>{escape_html(product_name)}</td>"
                        f"<td>{quantity}</td>"
                        f"<td>{format_currency(price)}</td>"
                        f'<td>{format_currency(quantity * price)}</td><td class="loot-artwork">{artwork}</td></tr>')

                output.append("</table>")

            output.append("<hr>")

        # The order rows are fully read. Release this session before winnings
        # and template context open their own SQL reads; simultaneous galleries
        # should not need two pooled connections per request.
        close_connection(connection, cursor)
        connection = cursor = None

        if page > 1:
            output.append(f'<p><a href="{escape_html(url_for("listorder.list_orders", page=page-1, mine=int(own_orders)))}">Previous orders</a></p>')
        if has_next:
            output.append(f'<p><a href="{escape_html(url_for("listorder.list_orders", page=page+1, mine=int(own_orders)))}">More orders</a></p>')
        winnings = ['<h2 id="winnings">Auction winnings</h2>']
        if (current_app.config.get('AUCTION_BACKEND') == 'sql' or
                (current_app.config.get('AUCTION_BACKEND') == 'rehearsal' and not current_app.config['PRODUCTION'])):
            actor = {'id': f'customer:{user["id"]}'}
            wins = current_app.extensions['auction_backend'].get_winnings(actor)
            if not wins:
                winnings.append('<p>No winnings yet.</p>')
            gallery, other_awards = [], []
            for win in reversed(wins):
                label = escape_html(win['item']['name'])
                if win['outcome'] == 'sold' and win.get('deed_id'):
                    link = award_url(win, 'deed')
                    preview = award_url(win, 'deed_preview')
                    gallery.append(f'<div class="auction-deed-card"><a href="{escape_html(link)}" '
                                   f'aria-label="Open {label} deed, award {win.get("award_id", win["round_id"])}">'
                                   f'<img data-deed-preview="{escape_html(preview)}" width="512" height="768" '
                                   f'decoding="async" alt="{label} deed" hidden>'
                                   '<span class="deed-preview-status" role="status">Open deed</span></a>'
                                   '<button class="button button-secondary deed-preview-retry" type="button" hidden>Retry preview</button></div>')
                    continue
                other_awards.append(f'<div class="auction-win-row"><div class="auction-win-copy"><strong>{label}</strong>')
                if win['outcome'] == 'vanished':
                    other_awards.append('<span class="auction-win-price">Vanished, not charged. No collectible.</span></div>')
                else:
                    price = 'Host gift, no charge' if win.get('source') == 'admin_grant' else f'Paid {win["charge"]} ears'
                    other_awards.append(f'<span class="auction-win-price">{price}</span></div>')
                if win['outcome'] == 'sold' and current_app.config.get('AUCTION_BACKEND') == 'sql':
                    image = award_url(win, 'download')
                    other_awards.append(f'<img class="loot-thumbnail" src="{escape_html(image)}" alt="{label}">')
                other_awards.append('</div>')
            if gallery:
                winnings.append('<div class="auction-deed-gallery">' + ''.join(gallery) + '</div>')
            winnings.extend(other_awards)
        else:
            winnings.append('<p>No winnings yet. Live bidding is not available yet.</p>')
        return html_page("Loot", "".join(output[:1] + winnings + output[1:]))
    except Exception:
        # Log the actual error in the terminal; do not display credentials to users.
        current_app.logger.exception("Unable to list orders")
        return html_page("Order List Error", "<h1>Unable to retrieve orders.</h1>"), 500
    finally:
        close_connection(connection, cursor)
