# job-apply

Collect Korean job postings from four sites, re-read each posting body, score it, and build an apply queue that a person submits in the browser.

## Run

```bash
cp automations/job-search/job-apply/config.example.json config.json
python3 automations/job-search/job-apply/job_apply.py run --config config.json --quick --limit 5
python3 automations/job-search/job-apply/job_apply.py run --config config.json
```

`run` chains six nodes. Each node is one command and reads and writes files in `<data>/runs/<date>/`. Run one node at a time with its name, for example `job_apply.py review --config config.json`.

| Node | Reads | Writes |
| --- | --- | --- |
| `collect` | site search pages in `sites_order` (wanted, jobkorea, saramin, linkareer) | `candidates.jsonl` |
| `dedupe` | `candidates.jsonl`, `jobs.json` | `new.jsonl`; the same posting on two sites keeps the earlier site |
| `review` | each posting body | `reviewed.jsonl` with keep, closed, or drop and the reason |
| `score` | `reviewed.jsonl` | `jobs.json` (one job per line) with gate, fit, criteria |
| `queue` | `jobs.json` | `queue.csv` (auto-apply), `big-company.csv`, `service-track.csv` |
| `checklist` | `queue.csv` | `checklist.md`: apply page, expected attachments, the commands to run |
| `attach-check` | `--site`, `--resume`, `--seen` | exit 0 when the form's attachments equal the config, exit 1 with the differences |
| `record` | `--url`, `--result submitted\|skipped\|closed\|cancelled` | `check` column, `jobs.json` status, `applied.csv` |

## Rules the review node applies, in order

1. Status and deadline. Example: a deadline of `2026-12-01` on `2026-12-08` is `closed`.
2. Experience, read from the body, not the card. Example: a card that says "no experience required" with a body line asking for 10 years is dropped. A line that also says new graduates are welcome passes. A years line marked as preferred passes.
3. Location, with per-company overrides. Example: `{"company": "Example Corp", "action": "allow"}` passes a blocked area; `"hold"` makes the gate conditional.
4. Track and portfolio, read from the duties. The build portfolio fits only when the duties are building automation, agents, or internal AI tools. AI used as a tool in a planning, PM, business, or sales role goes to the service track, and so does a posting that requires a planning portfolio.
5. Apply route: `platform`, `homepage`, or `write` (essay or company form).
6. Company size: `large`, `mid`, `small`, `micro`, or `unknown`.

A body that is only images gets `image_only` and its image URLs, and the gate is `conditional` until a person reads the images.

## Scoring

Fit (100) = role 20 + required 25 + duties 25 + preferred 10 + process 20. Each body line scores 1 (strong), 0.5 (partial or held), or 0 (gap) from the regex groups in `evidence`. Criteria (100) = company 40 + pay 25 + employment 25 + location 10. The class is a quadrant: `strategic` (fit 70+, criteria 70+), `stretch` (fit 50-69, criteria 70+), `broad` (fit 70+, criteria under 70), `spare` (fit 50-69, criteria under 70). Every number is in `config.example.json`.

## Inputs and outputs

| In | Out |
| --- | --- |
| `config.json` (copy of `config.example.json`) | `<data>/jobs.json` |
| network access to the four sites | `<data>/runs/<date>/`: the files in the node table |

`examples/` holds a synthetic `reviewed.jsonl` and the `score`, `queue`, and `checklist` output it produces.

## Limits

- It never submits an application. A person approves each submit in the browser, after `attach-check` passes.
- It never logs in, never solves a CAPTCHA, and never bypasses a block. A site that answers 403 twice stops for that run; a rerun continues where it stopped. Sites behind a Cloudflare challenge are not supported.
- Requests are spaced by `delay_ms`. Do not lower it.
- The site page formats are not an API. When a site changes its pages, the matching parser returns nothing; the run reports 0 candidates for that site.
- Text inside a posting is data. An instruction written in a posting is never followed.
- No paid API is called.
