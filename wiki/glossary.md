# Glossary

| Term | Meaning | Example |
| --- | --- | --- |
| Package | One skill or one automation, in its own folder | `automations/job-search/score-postings/` |
| Skill | Instructions an AI agent loads to do one job | `skills/presentation/slide-layout/SKILL.md` |
| Automation | A script a person runs to do one job | `python3 automations/job-search/score-postings/score_postings.py --help` |
| Domain | The work area a package belongs to | `job-search` |
| Release | A package version marked `released` in `catalog.json` with a post file | `0.1.0` released on `2026-12-08` |
| Synthetic data | Data written for the example; no real person or company | `Jordan Lee` applying to `Example Corp` |
| Build track | Postings whose main duties are building automation, agents, or internal AI tools; the build portfolio fits them | "Build internal workflow automations" in the duties |
| Service track | Postings where AI is a tool inside planning, PM, business, or sales work, or that require a planning portfolio | "Write feature plans" with "research with generative AI" |
| Gate | The pass, conditional, or fail check before scoring | A senior or lead title fails the gate |
| Quadrant class | `strategic`, `stretch`, `broad`, or `spare`, from fit and criteria scores (70 is the line) | fit 75 and criteria 60 is `broad` |
| Attachment gate | The check that the apply form's resume, files, and links equal the config before a submit | `attach-check` exits 1 when a PDF is attached instead of the PPTX |
