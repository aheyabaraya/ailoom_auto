# ailoom_auto

Free, open automations for everyday work: AI agent skills and small scripts you can run yourself. Each one does one job, ships with a synthetic example and tests, and is announced on X and Threads when it is released.

Example jobs: lay out a 10-slide deck, score 20 job postings against a profile, turn one article into a week of posts.

## What is here

| Kind | Folder | Use it by |
| --- | --- | --- |
| Skill | `skills/<domain>/<name>/` | Copying the folder into your agent's skills folder (for example `.claude/skills/`) |
| Automation | `automations/<domain>/<name>/` | Running the script its README shows |
| Release post | `posts/<YYYY>/` | Reading what changed and why |

Every package, with its status and version, is in [`catalog.json`](catalog.json).

## Domains

| Domain | For | Example |
| --- | --- | --- |
| `job-search` | Finding, scoring, and applying to job postings | Score 20 postings on fit, pay, and location |
| `presentation` | Slide and document layout | Lay out a 10-slide deck from an outline |
| `content` | Social posts and carousels | Turn one article into five posts |
| `engineering` | Agent workflows and repository care | Check a repository before a release |

## What is not here

No personal data, no keys, and no real company or applicant data. Settings name environment variables; you supply the values.

## For contributors

- Rules: [`AGENTS.md`](AGENTS.md) (privacy, writing, building small)
- Layout: [`docs/TREE.md`](docs/TREE.md); writing examples: [`docs/WRITING.md`](docs/WRITING.md)
- Wiki: [`wiki/index.md`](wiki/index.md); how to contribute: [`CONTRIBUTING.md`](CONTRIBUTING.md)

## License

MIT, see [`LICENSE`](LICENSE). Third-party material keeps its own license, named in the package README.
