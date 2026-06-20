"""Prune archive files by age while preserving the newest entries."""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

DEFAULT_PATTERN = "*"
UNIT_SECONDS = {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800}
DURATION_RE = re.compile(r"^(?P<value>\d+)(?P<unit>[smhdw])$")


class DurationError(ValueError):
    """Raised when an age expression such as ``30d`` cannot be parsed."""


def parse_duration(text):
    """Convert a compact age expression into a timedelta."""
    match = DURATION_RE.match(text.strip().lower())
    if match is None:
        raise DurationError(f"unsupported duration: {text!r}")
    value = int(match.group("value"))
    return timedelta(seconds=value * UNIT_SECONDS[match.group("unit")])


def list_archives(directory, pattern=DEFAULT_PATTERN):
    """Return files in *directory* ordered newest first."""
    root = Path(directory)
    if not root.is_dir():
        raise NotADirectoryError(str(root))
    files = [item for item in root.glob(pattern) if item.is_file()]
    return sorted(files, key=lambda item: (item.stat().st_mtime, item.name), reverse=True)


def select_prune(ordered, older_than, keep):
    """Split *ordered* into kept paths and age-qualified prune candidates."""
    if keep < 0:
        raise ValueError("keep must be zero or greater")
    cutoff = datetime.now(timezone.utc).timestamp() - older_than.total_seconds()
    kept = ordered[:keep]
    candidates = [item for item in ordered[keep:] if item.stat().st_mtime < cutoff]
    return kept, candidates


def prune(candidates, dry_run=False):
    """Unlink *candidates* unless *dry_run* is set and return a report list."""
    removed = []
    for item in candidates:
        size = item.stat().st_size
        if not dry_run:
            item.unlink()
        removed.append({"path": str(item), "bytes": size})
    return removed


def build_parser():
    parser = argparse.ArgumentParser(
        prog="archive-prune",
        description="Delete archives older than a given age, keeping the newest entries.",
    )
    parser.add_argument("directory", help="directory holding the archives")
    parser.add_argument("--older-than", default="30d", help="age threshold, e.g. 30d or 12h")
    parser.add_argument("--keep", type=int, default=3, help="number of newest files to retain")
    parser.add_argument("--pattern", default=DEFAULT_PATTERN, help="glob used to find archives")
    parser.add_argument("--dry-run", action="store_true", help="report without deleting")
    parser.add_argument("--json", action="store_true", dest="as_json", help="emit a JSON report")
    return parser


def run(args):
    try:
        older_than = parse_duration(args.older_than)
    except DurationError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.keep < 0:
        print("error: --keep must be zero or greater", file=sys.stderr)
        return 2
    try:
        archives = list_archives(args.directory, args.pattern)
    except NotADirectoryError:
        print(f"error: not a directory: {args.directory}", file=sys.stderr)
        return 2
    kept, candidates = select_prune(archives, older_than, args.keep)
    removed = prune(candidates, dry_run=args.dry_run)
    report = {
        "directory": str(Path(args.directory)),
        "older_than": args.older_than,
        "keep": args.keep,
        "dry_run": args.dry_run,
        "kept": [str(item) for item in kept],
        "removed": removed,
        "reclaimed_bytes": sum(entry["bytes"] for entry in removed),
    }
    if args.as_json:
        print(json.dumps(report, indent=2))
    else:
        verb = "would remove" if args.dry_run else "removed"
        for entry in removed:
            print(f"{verb} {entry['path']}")
        print(f"{len(kept)} kept, {len(removed)} {verb}, {report['reclaimed_bytes']} bytes")
    return 0


def main(argv=None):
    return run(build_parser().parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
