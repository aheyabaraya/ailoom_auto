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
  docs/                     these tree rules, writing examples, and the generated pages (index.html, packages/<domain>/<name>.html)
  manifest.csv              content hash and version per unit (scripts/manifest.py)
  VERSION                   the repository version (semver)
  CHANGELOG.md              repository releases, newest first
  wiki/                     glossary, public decisions about this repository, how-tos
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
| `CHANGELOG.md` | yes | Versions, newest first; the top version equals the catalog version |
| `<name>.py` | yes | The script. `--help` works. Standard library first; any dependency is listed in `requirements.txt` with exact pins |
| `config.example.json` | if configurable | Settings, with secrets as environment variable names only |
| `examples/` | yes | Synthetic input and the output it produces |
| `tests/` | yes | Tests that run without network or keys |

## Catalog entry

```json
{"id": "job-search/score-postings", "kind": "automation", "title": "Score job postings against a profile",
 "status": "draft", "version": "0.1.0", "hosts": ["cli"], "inputs": ["postings.csv", "profile.json"],
 "outputs": ["scores.csv"], "dependencies": [], "released": null, "posts": []}
```

`status` is `draft`, `released`, or `retired`. `hosts` names where it runs (`claude-code`, `codex`, `cursor`, `grok`, `cli`).

## Release

See [`wiki/how-to/release.md`](../wiki/how-to/release.md).

## Graph automation (multi-step agent flows)

Use this layout only when a job has several model steps and at least one step is judged before the next starts. A single-step job stays a plain automation.

```text
automations/<domain>/<name>/
  graph/graph.json        entry node and node order             (source, hand-edited)
  graph/nodes.json        one entry per node                    (source, hand-edited)
  graph/edges.json        where each judgment sends work        (source, hand-edited)
  nodes/<node>/context/   the model context of one node, one file per role
  schemas/<node>.schema.json  the output of one node
  checks.py               one check per node output
  run.py                  reads the three graph files and runs them
  tests/
```

| Rule | Example |
| --- | --- |
| The three graph files are the only source of the graph; code reads them and never repeats the node order | `run.py` builds the flow from `nodes.json` and `edges.json` |
| A node entry names its kind (`step` or `judgment`), whether it calls a model, its context files, and its output schema, each file pinned by sha256 | `{"node_id": "draft", "kind": "step", "model": true, "context": ["nodes/draft/context/worker.md"], "schema": "schemas/draft.schema.json", "sha256": {...}}` |
| A node's context holds only what that node needs, with one file per role (`shared.md`, `worker.md`, `judge.md`) | the judge of `draft` reads `judge.md`, not `worker.md` |
| A node reads earlier outputs by path, at their latest revision; it never copies them | `outputs/outline.r2.json` |
| A rework writes a new revision of the same output | `draft.r1.json`, then `draft.r2.json` |
| A judgment has two edges only: accept (to the next node) and return (to the node it judged) | `{"from": "draft_judgment", "verdict": "accept", "to": "layout"}` |
| Code, not the model, records which earlier output a node used, as its sha256 | `"outline_sha256": "…"` |
| A change to the graph files, a context file, or a schema rebuilds the package page in the same PR | the PR diff shows both |

Keep it small: start with the fewest nodes that do the job. Add a node only when one step's output needs its own check.
