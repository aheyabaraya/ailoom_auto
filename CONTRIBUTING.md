# Contributing

1. Copy `templates/skill/` or `templates/automation/` to `skills/<domain>/<name>/` or `automations/<domain>/<name>/`.
2. Fill every required file ([`docs/TREE.md`](docs/TREE.md)). Use synthetic data in examples.
3. Add the catalog entry with `status: draft`.
4. Run `python3 scripts/check.py` and the tests. Open a PR with what it does, how you tested it, and what it does not do.
5. To release, follow the release steps in `docs/TREE.md`.

Never commit secrets, personal data, or anything from a private repository.
