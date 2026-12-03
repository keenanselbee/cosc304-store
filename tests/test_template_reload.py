"""Local template edits must not keep obsolete HTML paired with new styles."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from flask import render_template
from jinja2 import FileSystemLoader
from app import app


class TemplateReloadTests(unittest.TestCase):
    def test_local_template_edit_replaces_cached_markup_without_debugger(self):
        self.assertFalse(app.debug)
        self.assertTrue(app.jinja_env.auto_reload)
        with TemporaryDirectory() as directory:
            template = Path(directory) / 'probe.html'
            template.write_text('<svg>old effect</svg>', encoding='utf-8')
            with patch.object(app.jinja_env, 'loader', FileSystemLoader(directory)), app.test_request_context('/'):
                try:
                    self.assertIn('<svg>', render_template('probe.html'))
                    old_time = template.stat().st_mtime
                    template.write_text('<img class="sprite">', encoding='utf-8')
                    os.utime(template, (old_time + 2, old_time + 2))
                    self.assertEqual(render_template('probe.html'), '<img class="sprite">')
                finally:
                    app.jinja_env.cache.clear()
