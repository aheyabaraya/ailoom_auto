# Tree rules

```text
ailoom_auto/
  README.md                 what the repository is; points here and to catalog.json
  AGENTS.md                 rules for agents (short)
  CONTRIBUTING.md           how to add, change, and release a package
  LICENSE                   MIT for everything without its own license
  catalog.json              one entry per package (the source for the README table and posts)
  skills/<domain>/<name>/   agent skills
  automations/<domain>/<name>/  runnable scripts
  shared/ailoom_auto/       helpers used by two or more automations
  templates/skill/          copy to start a skill
  templates/automation/     copy to start an automation
  posts/<YYYY>/<MM-DD>-<id>.md  release posts for X and Threads
  docs/                     these rules, the release flow, privacy rules
  scripts/check.py          the repository check
  tests/                    tests for scripts/ and shared/
```

## Names

- Domains and package names are lowercase kebab-case: `job-search/score-postings`.
- A package id is `<domain>/<name>` and matches its folder.
- A new domain needs a row in the README's domain table and a `README.md` in both `skills/<domain>/` and `automations/<domain>/`.

## Skill package

| File | Required | Holds |
| --- | --- | --- |
| `SKILL.md` | yes | Frontmatter `name` and `description`, then the instructions an agent follows. At most 200 lines |
| `SPEC.md` | yes | Purpose, inputs, outputs, when to use, what it does not do, eval criteria |
| `CHANGELOG.md` | yes | Versions, newest first |
| `examples/` | yes | At least one synthetic input and the expected output |
| `evals/README.md` | yes | Cases that show it works and one that shows it refuses or fails safely |
| `references/` | no | Longer material the skill links to |

## Automation package

| File | Required | Holds |
| --- | --- | --- |
| `README.md` | yes | What it does, the exact command, inputs, outputs, limits, cost if it calls an API |
| `<name>.py` | yes | The script. `--help` works. Standard library first; any dependency is listed in `requirements.txt` with exact pins |
| `config.example.json` | if configurable | Settings, with secrets as environment variable names only |
| `examples/` | yes | Synthetic input and the output it produces |
| `tests/` | yes | Tests that run without network or keys |

## Catalog entry

```json
{"id": "job-search/score-postings", "kind": "automation", "title": "Score job postings against a profile",
 "status": "draft", "version": "0.1.0", "hosts": ["cli"], "inputs": ["postings.csv", "profile.json"],
 "outputs": ["scores.csv"], "released": null, "posts": []}
```

`status` is `draft`, `released`, or `retired`. `hosts` names where it runs (`claude-code`, `codex`, `cursor`, `grok`, `cli`).

## Release

1. The package passes the check and its tests.
2. Bump `version`, set `status: released` and `released: <date>` in `catalog.json`, write the changelog line.
3. Add `posts/<YYYY>/<MM-DD>-<name>.md` with the X text (English) and the Threads text (Korean), each with the package link.
4. Merge, then post. Add the post URLs to the catalog entry's `posts` in a follow-up PR.
