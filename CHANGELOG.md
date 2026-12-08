# Changelog

Repository releases, newest first. Package versions are in `catalog.json` and each package's `CHANGELOG.md`.

## 0.2.2 (2026-12-09)

- Glossary: build track, service track, gate, quadrant class, attachment gate (used by job-search/job-apply and job-search/apply-runbook).

## 0.2.1 (2026-12-08)

- Removed one sentence each from AGENTS.md, scripts/manifest.py, and wiki/decisions/README.md.

## 0.2.0 (2026-12-08)

- One generated page per package (docs/packages/<domain>/<name>.html) with toggles for about, inputs and outputs, graph nodes, dependencies, files, changelog, and manifest row; the index links them.
- Version manifest (manifest.csv, scripts/manifest.py): every changed file needs a raised version and a changelog line; CI checks against the PR's base.

## 0.1.0 (2026-12-08)

- Repository rules (privacy, writing, building small, licenses), tree layout, templates, wiki, overview page, versioning, and CI. No packages yet.
