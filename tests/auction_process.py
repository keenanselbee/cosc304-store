"""Real HTTP/process helpers, restricted to the integration runner's disposable SQL."""
from http.cookiejar import CookieJar
import json
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import build_opener, HTTPCookieProcessor, Request


class AuctionServer:
    def __init__(self):
        if not re.fullmatch(r'test_run_[0-9a-f]{32}', os.getenv('DB_NAME', '')):
            raise RuntimeError('Process checks require scripts/test.py and disposable SQL')
        with socket.socket() as reservation:
            reservation.bind(('127.0.0.1', 0))
            self.port = reservation.getsockname()[1]
        self.url = f'http://127.0.0.1:{self.port}'
        self.environment = dict(os.environ, FLASK_SECRET_KEY=secrets.token_hex(32))
        self.process = None
        self.log = tempfile.TemporaryFile()

    def start(self):
        if self.process is not None:
            raise RuntimeError('Stop the previous process before restarting')
        launcher = Path(__file__).resolve().parents[1] / 'scripts' / 'run-sql-auction.py'
        self.process = subprocess.Popen(
            [sys.executable, str(launcher), '--port', str(self.port)],
            env=self.environment, stdout=self.log, stderr=subprocess.STDOUT)
        until = time.monotonic() + 25
        probe = HttpSession(self.url)
        while time.monotonic() < until:
            if self.process.poll() is not None:
                self.log.seek(0)
                detail = self.log.read().decode('utf-8', errors='replace')[-3000:]
                for key, value in self.environment.items():
                    if value and any(word in key.upper() for word in ('PASSWORD', 'SECRET', 'TOKEN')):
                        detail = detail.replace(value, '<redacted>')
                raise AssertionError('SQL auction process exited during startup: ' + detail)
            try:
                if probe.request('/login')[0] == 200:
                    return self.process.pid
            except (URLError, TimeoutError):
                pass
            time.sleep(0.1)
        raise AssertionError('SQL auction process did not become ready')

    def stop(self, crash=False):
        if self.process is not None:
            process, self.process = self.process, None
            if process.poll() is None:
                process.kill() if crash else process.terminate()
                try:
                    process.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=10)
                    raise AssertionError('SQL auction process did not shut down')

    def close(self):
        try:
            self.stop()
        finally:
            self.log.close()


class HttpSession:
    def __init__(self, url):
        self.url = url
        self.opener = build_opener(HTTPCookieProcessor(CookieJar()))
        self.csrf = None

    def request(self, path, data=None, *, form=False, csrf=True):
        headers = {}
        if data is not None:
            headers['Content-Type'] = 'application/x-www-form-urlencoded' if form else 'application/json'
            if csrf and self.csrf:
                headers['X-CSRF-Token'] = self.csrf
            data = (urlencode(data) if form else json.dumps(data)).encode()
        try:
            response = self.opener.open(Request(self.url + path, data=data, headers=headers), timeout=10)
        except HTTPError as error:
            response = error
        with response:
            return response.status, response.read()

    def json(self, path, data=None, **kwargs):
        status, content = self.request(path, data, **kwargs)
        return status, json.loads(content)

    def login(self, username, password):
        status, page = self.request('/login')
        if status != 200:
            raise AssertionError('Login page unavailable')
        token = re.search(rb'name="csrf_token" value="([^"]+)"', page).group(1).decode()
        status, page = self.request('/validateLogin',
                                    dict(username=username, password=password, csrf_token=token),
                                    form=True, csrf=False)
        if status != 200 or b'class="nav-logout"' not in page:
            raise AssertionError('Disposable account could not sign in')
        self.csrf = re.search(rb'name="csrf_token" value="([^"]+)"', page).group(1).decode()

    def state(self):
        status, state = self.json('/auction/live/state')
        if status != 200:
            raise AssertionError(f'Auction state returned {status}')
        return state
