# Design notes

## Selection order

Archives are ordered by modification time (descending) and then by name
(descending) so that ties resolve deterministically. The first `--keep`
entries are retained unconditionally; only the remainder is filtered by
`--older-than`. This ordering matters when a directory receives several
artifacts in the same second, which happens routinely in CI.

## Age source

Age is derived from `st_mtime` rather than from the file name. Artifact names
often carry a build identifier instead of a date, and mtimes survive ordinary
copies on most filesystems.

## Dry runs

`--dry-run` executes the full scan and selection pipeline but skips the
`unlink` call, so the reported byte count matches a real run. The JSON report
is emitted in both modes, which makes it usable from a wrapper script that
diffs the plan against a previous run.

## Limits

The tool does not follow symlinks and does not recurse into subdirectories.
Both behaviours are deliberate: pruning should be restricted to the directory
named on the command line.
