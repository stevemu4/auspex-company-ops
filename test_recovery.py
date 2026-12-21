import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from recovery_manifest import REQUIRED, inventory, compare

class Recovery(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for name in REQUIRED:
            p = self.root / name
            p.parent.mkdir(parents=True, exist_ok=True)
            if name != "xhs.sqlite":
                p.write_text("test")
        db = sqlite3.connect(self.root / "xhs.sqlite")
        db.executescript("create table notes(push_status text);insert into notes values ('pending'),('ok')")
        db.close()

    def test_inventory(self):
        files, pending = inventory(self.root)
        self.assertEqual(len(files), len(REQUIRED))
        self.assertEqual(pending, 1)

    def test_missing_assets(self):
        for name in REQUIRED:
            p = self.root / name
            content = p.read_bytes()
            p.unlink()
            with self.assertRaisesRegex(ValueError, name):
                inventory(self.root)
            p.write_bytes(content)

    def test_reject_link(self):
        (self.root / "alias").symlink_to(self.root / "batch.id")
        with self.assertRaisesRegex(ValueError, "unsupported entry"):
            inventory(self.root)

    def test_reject_incomplete_sqlite(self):
        (self.root / "xhs.sqlite-wal").write_bytes(b"partial")
        with self.assertRaisesRegex(ValueError, "consistent"):
            inventory(self.root)

    def test_detect_mixed_versions(self):
        sample = {"build": "one", "files": {"gallery/index.json": "A"}}
        compare(sample, sample)
        for other in ({"build": "two", "files": sample["files"]},
                      {"build": "one", "files": {"gallery/index.json": "B"}}):
            with self.assertRaisesRegex(ValueError, "mismatch"):
                compare(sample, other)

if __name__ == "__main__":
    unittest.main()
