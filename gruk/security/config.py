"""Session configuration and CSRF helpers shared by the store."""
from datetime import timedelta
import os
import secrets
from ipaddress import ip_address
from flask import abort, request, session
from werkzeug.exceptions import BadRequest

DEVELOPMENT_SECRET = 'cosc304-local-lab-session-secret'


class TunnelHeaders:
    """Trust Cloudflare headers only in the explicitly configured private deployment."""
    def __init__(self, app):
        self.app = app

    def __call__(self, environ, start_response):
        try:
            visitor = str(ip_address(environ.get('HTTP_CF_CONNECTING_IP', '')))
            if environ.get('HTTP_X_FORWARDED_PROTO') != 'https':
                raise ValueError('HTTPS required')
        except ValueError:
            return BadRequest('Use the HTTPS website through Cloudflare.')(environ, start_response)
        environ['REMOTE_ADDR'] = visitor
        environ['wsgi.url_scheme'] = 'https'
        return self.app(environ, start_response)


def configure_security(app):
    mode = os.getenv('APP_ENV', 'development')
    if mode not in ('development', 'production'):
        raise ValueError('APP_ENV must be development or production')
    production = mode == 'production'
    tunnel = os.getenv('TRUST_CLOUDFLARE_TUNNEL') == '1'
    if tunnel and not production:
        raise ValueError('Tunnel header trust is only for the private production deployment')
    secret = os.getenv('FLASK_SECRET_KEY', DEVELOPMENT_SECRET if not production else '')
    hosts = [host.strip() for host in os.getenv('TRUSTED_HOSTS', '').split(',') if host.strip()]
    if production and (len(secret) < 32 or secret == DEVELOPMENT_SECRET or not hosts):
        raise ValueError('Production requires a random FLASK_SECRET_KEY (32+ characters) and TRUSTED_HOSTS')
    app.config.update(
        SECRET_KEY=secret, PRODUCTION=production, ALLOW_DATABASE_RESET=not production,
        RATE_LIMIT_ENABLED=production,
        SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SECURE=production,
        SESSION_COOKIE_SAMESITE='Lax', PERMANENT_SESSION_LIFETIME=timedelta(hours=4),
        # Background assets/polls must not reissue an older signed session after
        # an entrance choice, login or logout. Refresh only when state changes.
        SESSION_REFRESH_EACH_REQUEST=False,
        MAX_CONTENT_LENGTH=32 * 1024, MAX_FORM_MEMORY_SIZE=16 * 1024, MAX_FORM_PARTS=32,
        TRUSTED_HOSTS=hosts or ['localhost', '127.0.0.1', '[::1]'],
    )
    if tunnel:
        # Production Compose publishes no app ports and places cloudflared on a
        # private ingress network. Never enable this on a directly exposed app.
        app.wsgi_app = TunnelHeaders(app.wsgi_app)

    @app.after_request
    def response_security(response):
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
        response.headers['Content-Security-Policy'] = (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: https:; media-src 'self'; connect-src 'self'; "
            "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'")
        # HTML contains per-visitor identities/tokens and must not be shared by caches.
        if response.mimetype == 'text/html' or request.method != 'GET':
            response.headers['Cache-Control'] = 'no-store'
        return response


def csrf_token():
    if 'csrf_token' not in session:
        session['csrf_token'] = secrets.token_urlsafe(32)
    return session['csrf_token']


def csrf_field():
    return f'<input type="hidden" name="csrf_token" value="{csrf_token()}">'


def require_csrf():
    expected = session.get('csrf_token', '')
    supplied = request.headers.get('X-CSRF-Token') or request.form.get('csrf_token', '')
    if not expected or not secrets.compare_digest(expected.encode(), supplied.encode()):
        abort(403, description='Your form has expired. Reload the page and try again.')
