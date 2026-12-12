import importlib.util
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
spec = importlib.util.spec_from_file_location('backup_drill', ROOT / 'scripts/backup_drill.py')
backup_drill = importlib.util.module_from_spec(spec)
spec.loader.exec_module(backup_drill)


class BackupDrillTest(unittest.TestCase):
    def test_the_site_starts_on_a_copy_without_changing_it(self):
        with tempfile.TemporaryDirectory() as folder:
            copy = Path(folder) / 'accounts.sqlite3'
            backup_drill.start_site(copy)   # Starting the site once creates every table, as on the real server.
            before = copy.read_bytes()
            self.assertEqual(backup_drill.main([str(copy)]), 0)
            self.assertEqual(copy.read_bytes(), before)

    def test_a_copy_without_the_account_tables_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            copy = Path(folder) / 'empty.sqlite3'
            sqlite3.connect(copy).close()
            with self.assertRaises(SystemExit):
                backup_drill.main([str(copy)])

    def test_backups_are_checked_and_restarted_by_the_reliable_health_check(self):
        drill = (ROOT / '.github/workflows/backup-drill.yml').read_text(encoding='utf-8')
        self.assertIn('scripts/backup_drill.py accounts.sqlite3', drill)
        self.assertIn('rm -rf accounts.sqlite3', drill)
        health = (ROOT / '.github/workflows/data-health.yml').read_text(encoding='utf-8')
        self.assertIn('workflows/backup.yml/dispatches', health)
        self.assertIn('actions: write', health)


if __name__ == '__main__':
    unittest.main()
