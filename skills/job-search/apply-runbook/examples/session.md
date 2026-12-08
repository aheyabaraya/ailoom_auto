# Example session (synthetic)

Person: Apply to today's queue.

Agent runs `python3 job_apply.py checklist --config config.json` and reads item 1: Example Automation Co, AI automation manager, wanted.

Agent opens `https://www.wanted.co.kr/wd/100001`, presses apply, sees the resume "Default resume" and no files, and runs:

`python3 job_apply.py attach-check --config config.json --site wanted --resume "Default resume" --seen ""`

Output: `attach-check: ok (wanted, 0 attachments)`

Agent: "Ready to submit to Example Automation Co with Default resume. Submit?"

Person: Yes.

Agent submits, sees an address ending in `/applied`, and runs:

`python3 job_apply.py record --config config.json --url https://www.wanted.co.kr/wd/100001 --result submitted`

Output: `record: https://www.wanted.co.kr/wd/100001 -> applied 2026-12-08`
