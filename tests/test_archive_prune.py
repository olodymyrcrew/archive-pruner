import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from io import StringIO
from pathlib import Path

from src.archive_prune import DurationError, list_archives, main, parse_duration, select_prune


def make_archive(root, name, age_days):
    path = Path(root) / name
    path.write_text("payload", encoding="utf-8")
    stamp = (datetime.now(timezone.utc) - timedelta(days=age_days)).timestamp()
    os.utime(path, (stamp, stamp))
    return path


class ParseDurationTest(unittest.TestCase):
    def test_days(self):
        self.assertEqual(parse_duration("30d"), timedelta(days=30))

    def test_weeks(self):
        self.assertEqual(parse_duration("2w"), timedelta(days=14))

    def test_hours(self):
        self.assertEqual(parse_duration("12h"), timedelta(hours=12))

    def test_rejects_unknown_unit(self):
        with self.assertRaises(DurationError):
            parse_duration("5y")

    def test_rejects_plain_number(self):
        with self.assertRaises(DurationError):
            parse_duration("30")


class ListArchivesTest(unittest.TestCase):
    def test_newest_first(self):
        with tempfile.TemporaryDirectory() as root:
            make_archive(root, "a.tar.gz", 10)
            make_archive(root, "b.tar.gz", 1)
            names = [item.name for item in list_archives(root)]
            self.assertEqual(names, ["b.tar.gz", "a.tar.gz"])

    def test_missing_directory(self):
        with self.assertRaises(NotADirectoryError):
            list_archives("/nonexistent/archive/root")


class SelectPruneTest(unittest.TestCase):
    def test_keep_applies_before_age_filter(self):
        with tempfile.TemporaryDirectory() as root:
            for name, age in (("0.tar", 90), ("1.tar", 80), ("2.tar", 5), ("3.tar", 1)):
                make_archive(root, name, age)
            ordered = list_archives(root)
            kept, candidates = select_prune(ordered, timedelta(days=30), 2)
            self.assertEqual([item.name for item in kept], ["3.tar", "2.tar"])
            self.assertEqual([item.name for item in candidates], ["1.tar", "0.tar"])

    def test_recent_files_survive(self):
        with tempfile.TemporaryDirectory() as root:
            make_archive(root, "old.tar", 40)
            make_archive(root, "new.tar", 1)
            ordered = list_archives(root)
            kept, candidates = select_prune(ordered, timedelta(days=30), 1)
            self.assertEqual([item.name for item in kept], ["new.tar"])
            self.assertEqual([item.name for item in candidates], ["old.tar"])


class MainTest(unittest.TestCase):
    def test_dry_run_keeps_files(self):
        with tempfile.TemporaryDirectory() as root:
            make_archive(root, "old.tar", 40)
            make_archive(root, "new.tar", 1)
            buffer = StringIO()
            with redirect_stdout(buffer):
                code = main([root, "--older-than", "30d", "--keep", "1", "--dry-run"])
            self.assertEqual(code, 0)
            self.assertTrue((Path(root) / "old.tar").exists())
            self.assertIn("would remove", buffer.getvalue())

    def test_real_run_deletes_candidates(self):
        with tempfile.TemporaryDirectory() as root:
            make_archive(root, "old.tar", 40)
            make_archive(root, "new.tar", 1)
            with redirect_stdout(StringIO()):
                code = main([root, "--older-than", "30d", "--keep", "1"])
            self.assertEqual(code, 0)
            self.assertFalse((Path(root) / "old.tar").exists())
            self.assertTrue((Path(root) / "new.tar").exists())

    def test_json_report(self):
        with tempfile.TemporaryDirectory() as root:
            make_archive(root, "old.tar", 40)
            make_archive(root, "new.tar", 1)
            buffer = StringIO()
            with redirect_stdout(buffer):
                main([root, "--older-than", "30d", "--keep", "1", "--dry-run", "--json"])
            report = json.loads(buffer.getvalue())
            self.assertEqual(report["keep"], 1)
            self.assertTrue(report["dry_run"])
            self.assertEqual(len(report["removed"]), 1)
            self.assertGreater(report["reclaimed_bytes"], 0)

    def test_bad_duration_exits_two(self):
        with tempfile.TemporaryDirectory() as root:
            self.assertEqual(main([root, "--older-than", "soon"]), 2)

    def test_negative_keep_exits_two(self):
        with tempfile.TemporaryDirectory() as root:
            self.assertEqual(main([root, "--keep=-1"]), 2)
