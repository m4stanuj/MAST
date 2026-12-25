"""Offline TAR compatibility tests using a temporary benign archive."""
import io
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from mcp_servers.file_mcp import _t_zip_extract


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.archive = self.root / "sample.tar.gz"
        with tarfile.open(self.archive, "w:gz") as archive:
            for name in ("one.txt", "two.txt"):
                info = tarfile.TarInfo(name)
                info.size = 2
                archive.addfile(info, io.BytesIO(b"ok"))

    @unittest.skipUnless(hasattr(tarfile, "data_filter"), "runtime lacks data filter")
    def test_filter_applies_to_member_and_batch(self):
        for member, expected in (("one.txt", 1), ("", 2)):
            target = self.root / str(expected)
            with patch.object(tarfile.TarFile, "extract", autospec=True) as single, \
                    patch.object(tarfile.TarFile, "extractall", autospec=True) as batch:
                _t_zip_extract({"path": str(self.archive), "dest": str(target), "member": member})
                method = single if member else batch
                self.assertEqual(method.call_args.kwargs["filter"], "data")
            _t_zip_extract({"path": str(self.archive), "dest": str(target), "member": member})
            self.assertEqual(len(list(target.iterdir())), expected)
            self.assertEqual((target / "one.txt").read_bytes(), b"ok")

    def test_missing_filter_fails_closed(self):
        with patch.object(tarfile, "data_filter", create=True):
            del tarfile.data_filter
            result = _t_zip_extract({"path": str(self.archive)})
            self.assertIn("requires an updated Python runtime", result)
            self.assertFalse((self.root / "sample" / "one.txt").exists())
