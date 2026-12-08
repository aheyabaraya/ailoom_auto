# How to release a package

1. The package passes `python3 scripts/check.py` and its tests.
2. In `catalog.json`, raise `version`, set `status` to `released`, and set `released` to today's date. Example: `"released": "2026-12-08"`.
3. Add a line to the package's `CHANGELOG.md`.
4. Add `posts/<YYYY>/<MM-DD>-<name>.md` with `## X` (English) and `## Threads` (Korean), each with the package link.
5. Merge the PR. Then post. Add the post links to the catalog entry's `posts` in a follow-up PR.
