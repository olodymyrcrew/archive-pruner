# archive-pruner

Deletes archive files older than a chosen age while retaining the newest N
entries. Built for artifact directories such as `old/` or `abi-artifacts/`
where a short, bounded history is enough.

```sh
python -m src.archive_prune old/ --older-than 30d --keep 3 --dry-run
```

Remove `--dry-run` to unlink the selected files. `--json` prints a report
with the kept paths, the removed paths, and the reclaimed byte count.

Run the tests with `python -m unittest discover -s tests`.
