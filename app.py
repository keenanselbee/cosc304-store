"""Gruk's Glorious Gear store and auction entrance, served by Flask."""

from flask import Flask
from gruk.security.config import configure_security, csrf_token
from gruk.security.limits import configure_request_limits
from gruk.auction.runtime import configure_auction
from gruk.static_assets import configure_static_assets

from gruk.routes import addcart, checkout, listorder, listprod, loaddata, order, showcart
from gruk.routes import admin, customer, display_image, login, logout, product, ship, validate_login
from gruk.routes import auction, auction_live, lab_tools, register, loot, credits

app = Flask(__name__, template_folder="views")
configure_security(app)
configure_static_assets(app)
configure_request_limits(app)
configure_auction(app)
app.extensions['auction_action_guard'] = auction_live.ActionGuard()
# Local markup edits must reload along with CSS/JS, without enabling the debugger.
app.config['TEMPLATES_AUTO_RELOAD'] = not app.config['PRODUCTION']
app.jinja_env.globals['csrf_token'] = csrf_token


@app.get("/")
def index():
    return listprod.list_products()


for module in (loaddata, listorder, listprod, addcart, showcart, checkout, order,
               login, validate_login, logout, product, display_image, admin, customer, ship, auction, auction_live, lab_tools, register, loot, credits):
    app.register_blueprint(module.bp)

if __name__ == "__main__":
    if app.config['PRODUCTION']:
        raise RuntimeError('Use the production WSGI server instead of app.py')
    # Reloader picks up student edits; debugger deliberately disabled.
    app.run(host="0.0.0.0", port=5000, debug=False, use_reloader=True)
