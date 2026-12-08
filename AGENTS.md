# ailoom_auto: rules

This repository is public. It holds finished outputs only: agent skills and runnable automations, and the posts that announce them. Planning, decisions about the team, and work tracking live in the team's private repository, never here.

## 1. Never include

| Never | Example of what is refused | Write instead |
| --- | --- | --- |
| Personal information | A real name, email, phone number, address, resume, account handle | `Jordan Lee`, `jordan@example.com` (made up, clearly fake) |
| Environment details | An environment variable value, a token, a local path such as a home folder, a hostname, a machine name | The variable name only: `OPENAI_API_KEY` in `config.example.json` |
| Internal names | Private repository names, team role names, internal issue or decision numbers | A plain description: "the job-search workflow" |
| Real third-party data | Real job postings, company documents, applicant lists, customer data | Synthetic data written for the example |

If you are not sure whether something is private, leave it out and ask in the PR.

## 2. Write unambiguously

- Use one plain case that anyone recognizes. Example: "score 20 job postings against a profile", not "process inputs".
- Give every rule an example. Rule: "Dates are ISO." Example: `2026-12-08`.
- One term, one meaning. Define it once in [`wiki/glossary.md`](wiki/glossary.md) and use only that word.
- Short sentences. One instruction per sentence. No "etc.", "and so on", or "as needed".
- Say what happens when input is missing or wrong. Example: "If `profile.json` is missing, exit with code 2 and print the missing file name."

More examples: [`docs/WRITING.md`](docs/WRITING.md).

## 3. Build small

- Build the smallest thing that does the job today. No options nobody asked for.
- A value or a one-line formula stays inline. Do not wrap it in a chain of functions.

  ```python
  # Write this
  RATE = 0.033
  fee = round(amount * RATE)

  # Not this
  def get_rate(): return 0.033
  def apply_rate(x, r): return x * r
  def round_fee(x): return round(x)
  fee = round_fee(apply_rate(amount, get_rate()))
  ```

- Make a function only when the same steps run in two places, or when a name explains steps that are not obvious.
- Move code to `shared/` only when a second package needs it.
- One package does one job. Split it when its README needs two "What it does" sentences.
- Delete what is unused. A removed feature goes in the changelog, not in a comment.

## 4. Dependencies and licenses

- The Python standard library needs no entry (PSF license).
- Add a third-party package only when it replaces more code than it adds. Pin the exact version in the package's `requirements.txt`.
- Check its license before adding it. Allowed: MIT, BSD-2-Clause, BSD-3-Clause, Apache-2.0, ISC, PSF-2.0. Not allowed: GPL, AGPL, LGPL, SSPL, unlicensed code, or a license you cannot find.
- Record each one in the package's `catalog.json` entry. Example: `{"name": "openpyxl", "version": "3.1.5", "license": "MIT", "source": "https://pypi.org/project/openpyxl/"}`. `scripts/check.py` refuses a pinned package without an allowed license.
- Copied code or text from elsewhere keeps its license and author notice, and the package README names it.

## 5. Where things go

- Layout: [`docs/TREE.md`](docs/TREE.md). Every package is listed in `catalog.json`.
- Knowledge about the repository: [`wiki/`](wiki/index.md) (glossary, public decisions about this repository, how-tos).
- Files are in English. Only `posts/` may hold Korean (Threads).

## 6. Versions and pages

Prose in rules and skills cannot all be reviewed by eye, so every byte change is versioned, and CI checks it.

- `manifest.csv` holds one row per unit: the repository (rules, docs, wiki, templates, scripts, tests, workflows) and each package. A row records a content hash and the unit's version.
- After any change, run `python3 scripts/manifest.py --write`. It raises the patch version of each changed unit (in `catalog.json` for a package, `VERSION` for the repository) and adds a changelog entry with a TODO line. Replace the TODO with what changed. Raise the minor or major version by hand when the change is bigger. Example: a new option in `score-postings` goes from `0.1.0` to `0.2.0`.
- CI fails when a unit changed and its version did not rise, when `manifest.csv` is stale, or when a changelog still says TODO.
- Each package has its own page, `docs/packages/<domain>/<name>.html`, and `docs/index.html` links them. Run `python3 scripts/build_site.py` in the same PR; CI fails when a page is stale.
- A repository release is tagged `v<VERSION>`.

## 7. Before a PR

Run `python3 scripts/manifest.py --write`, `python3 scripts/build_site.py`, then `python3 scripts/check.py`, `python3 scripts/manifest.py --check`, and `python3 -m unittest discover tests`. Changes go through PRs; nobody pushes to `main`.
