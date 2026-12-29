import sqlite3
import tempfile
import unittest
import zipfile
from pathlib import Path

from scripts.backup_restore import create_backup, restore_backup


class BackupRestoreTests(unittest.TestCase):
    def test_roundtrip_keeps_sqlite_and_extra_files(self) -> None:
        with tempfile.TemporaryDirectory() as temp_name:
            root = Path(temp_name)
            source = root / "data"
            source.mkdir()
            database = source / "store.db"
            with sqlite3.connect(database) as connection:
                connection.execute("CREATE TABLE entries (value TEXT)")
                connection.execute("INSERT INTO entries VALUES ('kept')")
            (source / "notes.txt").write_text("safe", encoding="utf-8")

            archive = root / "backup.zip"
            target = root / "restored"
            create_backup(source, archive)
            restore_backup(archive, target)

            with sqlite3.connect(target / "store.db") as connection:
                row = connection.execute("SELECT value FROM entries").fetchone()
            self.assertEqual(row[0], "kept")
            self.assertEqual((target / "notes.txt").read_text(encoding="utf-8"), "safe")

    def test_restore_refuses_non_empty_target_without_force(self) -> None:
        with tempfile.TemporaryDirectory() as temp_name:
            root = Path(temp_name)
            source = root / "data"
            source.mkdir()
            (source / "notes.txt").write_text("safe", encoding="utf-8")
            archive = root / "backup.zip"
            target = root / "restored"
            target.mkdir()
            (target / "existing.txt").write_text("keep", encoding="utf-8")
            create_backup(source, archive)

            with self.assertRaises(FileExistsError):
                restore_backup(archive, target)

    def test_restore_rejects_path_traversal(self) -> None:
        with tempfile.TemporaryDirectory() as temp_name:
            root = Path(temp_name)
            archive = root / "bad.zip"
            with zipfile.ZipFile(archive, "w") as bundle:
                bundle.writestr("manifest.json", '{"format": 1}')
                bundle.writestr("../escape.txt", "blocked")

            with self.assertRaises(ValueError):
                restore_backup(archive, root / "target")


if __name__ == "__main__":
    unittest.main()
