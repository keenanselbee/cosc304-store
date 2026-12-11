"""The credits source is the only documentation allowed in the runtime image."""
import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest


spec = importlib.util.spec_from_file_location(
    'check_release', Path(__file__).resolve().parents[1] / 'scripts/check-release.py')
check_release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_release)


class PackagingTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory(prefix='gruk-packaging-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.docs = self.root / 'docs'
        self.docs.mkdir()
        (self.docs / 'PROVENANCE.md').write_text('Public credits', encoding='utf-8')

    def test_public_provenance_is_allowed(self):
        check_release.check_packaging(self.root)

    def test_missing_credits_source_is_rejected(self):
        (self.docs / 'PROVENANCE.md').unlink()
        with self.assertRaisesRegex(RuntimeError, 'docs/PROVENANCE.md'):
            check_release.check_packaging(self.root)

    def test_other_documentation_is_rejected(self):
        for name in ('architecture.md', 'history'):
            with self.subTest(name=name):
                entry = self.docs / name
                if name == 'history':
                    entry.mkdir()
                else:
                    entry.write_text('Not runtime content', encoding='utf-8')
                try:
                    with self.assertRaisesRegex(RuntimeError, f'docs/{name}'):
                        check_release.check_packaging(self.root)
                finally:
                    entry.rmdir() if entry.is_dir() else entry.unlink()

    def test_audio_workshop_is_not_runtime_content(self):
        (self.root / 'delay-orc').mkdir()
        with self.assertRaisesRegex(RuntimeError, 'Unexpected packaged file: delay-orc'):
            check_release.check_packaging(self.root)

    def test_private_configuration_is_still_rejected(self):
        (self.root / '.env').write_text('Test fixture only', encoding='utf-8')
        with self.assertRaisesRegex(RuntimeError, 'Unexpected packaged file: .env'):
            check_release.check_packaging(self.root)
