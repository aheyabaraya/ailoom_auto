# How to release a package

1. The package passes `python3 scripts/check.py` and its tests.
2. Run `python3 scripts/manifest.py --write` and replace the TODO line in the package's `CHANGELOG.md` with what changed.
3. In `catalog.json`, set `status` to `released` and `released` to today's date. Example: `"released": "2026-12-08"`.
4. Add `posts/<YYYY>/<MM-DD>-<name>.md` with `## X` (English) and `## Threads` (Korean), each with the package link.
5. Merge the PR. Then post. Add the post links to the catalog entry's `posts` in a follow-up PR.
