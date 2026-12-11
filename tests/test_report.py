import json
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from src.archive_prune import main


class ReportShapeTest(unittest.TestCase):
    def test_report_has_stable_keys(self):
        with tempfile.TemporaryDirectory() as root:
            (Path(root) / "artifact.tar").write_text("x", encoding="utf-8")
            buffer = StringIO()
            with redirect_stdout(buffer):
                main([root, "--older-than", "0d", "--keep", "0", "--dry-run", "--json"])
            report = json.loads(buffer.getvalue())
            self.assertEqual(
                sorted(report),
                [
                    "directory",
                    "dry_run",
                    "keep",
                    "kept",
                    "older_than",
                    "reclaimed_bytes",
                    "removed",
                ],
            )
            self.assertEqual(report["removed"][0]["path"], str(Path(root) / "artifact.tar"))
