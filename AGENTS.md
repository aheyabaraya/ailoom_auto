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

## 6. Versions and the overview page

- Every change to a package raises its `version` in `catalog.json` (semver) and adds the same version as the top entry of its `CHANGELOG.md`. Example: `0.1.0` to `0.1.1` for a fix, `0.2.0` for a new option.
- A repository release raises `VERSION`, adds the same version at the top of the root `CHANGELOG.md`, and is tagged `v<VERSION>`.
- `docs/index.html` is the overview page for readers and reviewers. It is generated: run `python3 scripts/build_site.py` in the same PR as any change to the catalog, a package, or a graph. CI fails when it is stale.

## 7. Before a PR

Run `python3 scripts/check.py`, `python3 scripts/build_site.py --check`, and `python3 -m unittest discover tests`. Changes go through PRs; nobody pushes to `main`.
