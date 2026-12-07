"""Regression for capped gthread admission when initial headers arrive later."""
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import unittest


@unittest.skipIf(os.name == 'nt', 'Gunicorn production checks run in the Linux image')
class GunicornAdmissionTests(unittest.TestCase):
    def test_origin_connection_survives_the_old_two_second_idle_window(self):
        """A tunnel may reuse an idle socket after the old origin timeout."""
        with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryFile() as log:
            Path(directory, 'idle_app.py').write_text(
                "def app(environ, start_response):\n"
                " start_response('200 OK', [('Content-Length', '2')])\n"
                " return [b'OK']\n")
            with socket.socket() as reservation:
                reservation.bind(('127.0.0.1', 0))
                port = reservation.getsockname()[1]
            child = subprocess.Popen([sys.executable, '-m', 'gunicorn', '--chdir', directory,
                '--bind', f'127.0.0.1:{port}', '--workers', '1', '--threads', '2',
                '--keep-alive', '120', 'idle_app:app'], stdout=log, stderr=subprocess.STDOUT)
            try:
                until = time.monotonic() + 15
                while True:
                    try:
                        client = socket.create_connection(('127.0.0.1', port), timeout=3)
                        break
                    except OSError:
                        self.assertIsNone(child.poll(), 'Gunicorn exited before readiness')
                        self.assertLess(time.monotonic(), until)
                        time.sleep(.05)
                with client:
                    for attempt in range(2):
                        if attempt:
                            time.sleep(3)
                        client.sendall(b'GET / HTTP/1.1\r\nHost: localhost\r\n\r\n')
                        response = b''
                        while not response.endswith(b'\r\n\r\nOK'):
                            chunk = client.recv(4096)
                            self.assertTrue(chunk, 'Origin closed the reusable socket')
                            response += chunk
                        self.assertTrue(response.startswith(b'HTTP/1.1 200'))
            finally:
                child.terminate()
                try:
                    child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()

    def test_full_connection_limit_still_reads_already_accepted_sockets(self):
        with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryFile() as log:
            Path(directory, 'burst_app.py').write_text(
                "def app(environ, start_response):\n"
                " start_response('200 OK', [('Content-Length', '2')])\n"
                " return [b'OK']\n")
            with socket.socket() as reservation:
                reservation.bind(('127.0.0.1', 0))
                port = reservation.getsockname()[1]
            child = subprocess.Popen([sys.executable, '-m', 'gunicorn', '--chdir', directory,
                '--bind', f'127.0.0.1:{port}', '--workers', '1', '--threads', '2',
                '--worker-connections', '8', '--keep-alive', '0', 'burst_app:app'],
                stdout=log, stderr=subprocess.STDOUT)
            clients = []
            try:
                until = time.monotonic() + 15
                while True:
                    try:
                        with socket.create_connection(('127.0.0.1', port), timeout=.2):
                            break
                    except OSError:
                        self.assertIsNone(child.poll(), 'Gunicorn exited before readiness')
                        self.assertLess(time.monotonic(), until)
                        time.sleep(.05)
                time.sleep(.25)
                # Fill admission before sending headers. Version 23 could stop
                # polling these sockets once nr_conns reached the cap.
                clients = [socket.create_connection(('127.0.0.1', port), timeout=3) for _ in range(8)]
                time.sleep(.5)
                for client in clients:
                    client.sendall(b'GET / HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n')
                for index, client in enumerate(clients):
                    response = b''
                    while not response.endswith(b'\r\n\r\nOK'):
                        try:
                            chunk = client.recv(4096)
                        except TimeoutError:
                            log.seek(0)
                            self.fail(f'Connection {index} stalled after {response!r}: {log.read().decode()}')
                        if not chunk:
                            break
                        response += chunk
                    self.assertTrue(response.startswith(b'HTTP/1.1 200'), response[:100])
                    self.assertTrue(response.endswith(b'OK'))
            finally:
                for client in clients:
                    client.close()
                child.terminate()
                try:
                    child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()
