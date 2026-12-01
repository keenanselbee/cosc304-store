"""Process one order as an all-or-nothing shipment."""

from flask import Blueprint, current_app, request
from gruk.database.connection import get_connection
from gruk.presentation import escape_html, html_page
from gruk.routes.lab_tools import require_admin_tools_access, tools_csrf

bp = Blueprint("ship", __name__)
bp.before_request(require_admin_tools_access)


@bp.route("/ship", methods=["GET", "POST"])
def ship_order():
    raw_order_id = (request.form if request.method == 'POST' else request.args).get("orderId", "")

    # --------------------------------
    # check the order id
    navigation = '<p><a href="/">Back to Shop</a></p>'
    try:
        order_id = int(raw_order_id)
        if order_id <= 0 or order_id > 2147483647:
            raise ValueError()
    except ValueError:
        return html_page("Shipment Processing", "<p>Invalid order ID</p>" + navigation), 400

    if request.method == 'GET':
        return html_page('Confirm Shipment', f'''<h1>Ship order {order_id}?</h1>
            <p>This creates a shipment and deducts stock from warehouse 1.</p>
            <form method="post" action="/ship">
              <input type="hidden" name="csrf_token" value="{tools_csrf()}">
              <input type="hidden" name="orderId" value="{order_id}">
              <button type="submit">Confirm shipment</button>
            </form>{navigation}''')

    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor()
        # Serialize shipments for this order until commit/rollback. The unique
        # shipment.orderId index also protects against duplicate inserts in SQL.
        exists = cursor.execute('''SELECT orderId FROM ordersummary WITH (UPDLOCK, HOLDLOCK)
                                   WHERE orderId=?''', order_id).fetchone()
        if exists is None:
            raise ValueError("Order not found or has no items")
        previous = cursor.execute('SELECT shipmentId FROM shipment WHERE orderId=?', order_id).fetchone()
        if previous is not None:
            connection.rollback()
            return html_page("Shipment Processing", f'''<h1>Order {order_id} already shipped</h1>
                <p>Shipment {previous[0]} is already recorded. No inventory changed.</p>'''
                + navigation), 409
        query = """SELECT productId, quantity
                    FROM orderproduct
                    WHERE orderId = ?
                    ORDER BY productId"""
        cursor.execute(query, [order_id])
        products = cursor.fetchall()
        if not products:
            raise ValueError("Order not found or has no items")

        # keep the shipment and stock changes in one transaction
        query = """INSERT INTO shipment (shipmentDate, shipmentDesc, warehouseId, orderId)
                   OUTPUT INSERTED.shipmentId VALUES (GETDATE(), ?, 1, ?)"""
        cursor.execute(query, [f"Order {order_id}", order_id])
        shipment_id = cursor.fetchone()[0]

        rows = []
        for product_id, quantity in products:
            if quantity is None or quantity <= 0:
                raise ValueError(f"Invalid quantity for product {product_id}")

            # only subtract stock when enough is available
            query = """UPDATE productinventory SET quantity = quantity - ?
                       WHERE productId = ? AND warehouseId = 1 AND quantity >= ?"""
            cursor.execute(query, [quantity, product_id, quantity])
            if cursor.rowcount != 1:
                raise ValueError(f"Not enough stock for product {product_id} in warehouse 1")

            # show the stock before and after this shipment
            query = """SELECT quantity FROM productinventory
                       WHERE productId = ? AND warehouseId = 1"""
            cursor.execute(query, [product_id])
            new_inventory = cursor.fetchone()[0]
            previous_inventory = new_inventory + quantity
            rows.append(f"<tr><td>{product_id}</td><td>{quantity}</td>"
                        f"<td>{previous_inventory}</td><td>{new_inventory}</td></tr>")

        output = (f"<h1>Order {order_id} shipped</h1>"
                  f"<p>Shipment {shipment_id} from warehouse 1</p>"
                  '<table border="1"><tr><th>Product ID</th><th>Quantity shipped</th>'
                  '<th>Previous inventory</th><th>New inventory</th></tr>'
                  + "".join(rows) + "</table>" + navigation)
        connection.commit()
        return html_page("Shipment Processing", output)
    except ValueError as error:
        if connection is not None:
            connection.rollback()
        return html_page("Shipment Processing",
                         f"<p>{escape_html(error)}</p><p>No shipment changes saved</p>" + navigation), 400
    except Exception:
        if connection is not None:
            connection.rollback()
        current_app.logger.exception("Unable to process shipment")
        return html_page("Shipment Processing",
                         "<p>Unable to process shipment</p>" + navigation), 500
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()
    # --------------------------------
