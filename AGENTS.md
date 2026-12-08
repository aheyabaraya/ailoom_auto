# ailoom_auto: rules for agents

This repository is public. Everything you commit can be read by anyone.

1. Read [`docs/TREE.md`](docs/TREE.md) before adding or moving anything.
2. One package per folder: `skills/<domain>/<name>/` or `automations/<domain>/<name>/`. Start from `templates/`.
3. Every package is in `catalog.json` with the same id as its folder.
4. Synthetic data only. No real names, emails, phone numbers, resumes, company data, job applications, or private repository contents.
5. No secrets. Config files name environment variables; they never hold values.
6. Files are in English. Post text in `posts/` may be Korean for Threads.
7. Run `python3 scripts/check.py` and `python3 -m unittest discover tests` before a PR. Changes go through PRs, never straight to `main`.
