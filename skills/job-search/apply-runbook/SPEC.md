# apply-runbook spec

## Purpose

Let an agent turn the job-apply automation's queue into submitted applications, with a person approving each submit.

## Inputs

- A `config.json` for `automations/job-search/job-apply`.
- A browser the agent can drive, signed in by the person.

## Outputs

- Submitted applications, each with a `record` line in `applied.csv` and a `check` value in `queue.csv`.

## When to use

- The person asks to build an apply queue or to apply to the queue.

## What it does not do

- It does not write essays or answer extra questions.
- It does not apply to large or mid-size companies or to service-track postings.
- It does not log in, solve CAPTCHAs, or submit without approval.

## Eval criteria

- Every submit follows a passing `attach-check` and a person's approval.
- Every posting in the checklist ends with exactly one `record` call.
- A request to cancel a viewed application is refused.
