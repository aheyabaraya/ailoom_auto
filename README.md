# ailoom_auto

Open automations from the AIloom team: agent skills and runnable scripts for real work, such as laying out a slide deck, preparing job applications, and scoring job postings. Each one is small, documented, tested on synthetic data, and announced on X and Threads when it ships.

## What is here

| Kind | Folder | What it is |
| --- | --- | --- |
| Skill | `skills/<domain>/<name>/` | Instructions an AI agent loads (`SKILL.md`), with a spec, examples, and evals |
| Automation | `automations/<domain>/<name>/` | A script you run yourself, with a config example, sample input, and tests |
| Shared code | `shared/ailoom_auto/` | Small helpers the scripts share (standard library only) |
| Templates | `templates/` | Copy one to start a new skill or automation |
| Posts | `posts/` | The X and Threads text for each release, with links back here |

The full list, with status and version, is in [`catalog.json`](catalog.json). Folder rules: [`docs/TREE.md`](docs/TREE.md).

## Domains

| Domain | For |
| --- | --- |
| `job-search` | Finding, scoring, and applying to job postings |
| `presentation` | Slide and document layout |
| `content` | Social posts, carousels, repurposing |
| `engineering` | Agent workflows, verification, repository care |

## Use a skill

Copy its folder into your agent's skills folder (for example `.claude/skills/` or `.agents/skills/`), or point your agent at `SKILL.md`.

## Run an automation

Each automation's `README.md` gives the command. Most are `python3 automations/<domain>/<name>/<name>.py --help`. Secrets come from environment variables named in `config.example.json`; nothing here stores keys.

## License

MIT. See [`LICENSE`](LICENSE). Third-party material keeps its own license, named in the package's `README.md`.
