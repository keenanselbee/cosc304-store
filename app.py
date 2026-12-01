"""Gruk's Glorious Gear store and auction entrance, served by Flask."""

from flask import Flask
from security import configure_security, csrf_token
from request_limits import configure_request_limits

from routes import addcart, checkout, listorder, listprod, loaddata, order, showcart
from routes import admin, customer, display_image, login, logout, product, ship, validate_login
from routes import auction, lab_tools

app = Flask(__name__, template_folder="views")
configure_security(app)
configure_request_limits(app)
app.jinja_env.globals['csrf_token'] = csrf_token


@app.get("/")
def index():
    return listprod.list_products()


for module in (loaddata, listorder, listprod, addcart, showcart, checkout, order,
               login, validate_login, logout, product, display_image, admin, customer, ship, auction, lab_tools):
    app.register_blueprint(module.bp)

if __name__ == "__main__":
    if app.config['PRODUCTION']:
        raise RuntimeError('Use the production WSGI server instead of app.py')
    # Reloader picks up student edits; debugger deliberately disabled.
    app.run(host="0.0.0.0", port=5000, debug=False, use_reloader=True)
