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
- Standard library first. Add a dependency only when it replaces more code than it adds, and pin it.
- Move code to `shared/` only when a second package needs it.
- One package does one job. Split it when its README needs two "What it does" sentences.
- Delete what is unused. A removed feature goes in the changelog, not in a comment.

## 4. Where things go

- Layout: [`docs/TREE.md`](docs/TREE.md). Every package is listed in `catalog.json`.
- Knowledge about the repository: [`wiki/`](wiki/index.md) (glossary, public decisions about this repository, how-tos).
- Files are in English. Only `posts/` may hold Korean (Threads).

## 5. Before a PR

Run `python3 scripts/check.py` and `python3 -m unittest discover tests`. Changes go through PRs; nobody pushes to `main`.
