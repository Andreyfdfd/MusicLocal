import hashlib
import tempfile
import unittest
from pathlib import Path
from musiclocal.update_core import ReleaseResult, REPOSITORY
from musiclocal.update_download import verify_installer

class InstallerVerificationTests(unittest.TestCase):
    def test_valid_and_modified(self):
        data = b'MZtest installer'
        version = '999.0.0'
        name = f'MusicLocal-{version}-Setup.exe'
        result = ReleaseResult(status='available', version=version,
            installer_url=f'https://github.com/{REPOSITORY}/releases/download/v{version}/{name}',
            sha256=hashlib.sha256(data).hexdigest())
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/name
            path.write_bytes(data)
            verify_installer(path, result)
            path.write_bytes(data+b'changed')
            with self.assertRaises(ValueError):
                verify_installer(path, result)
            other = path.with_name('other.exe')
            other.write_bytes(data)
            with self.assertRaises(ValueError):
                verify_installer(other, result)
