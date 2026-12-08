# Writing examples

Each pair shows a sentence to avoid and the sentence to write.

| Avoid | Write | Why |
| --- | --- | --- |
| "Handle the data appropriately." | "Drop rows where `salary` is empty." | Says exactly what happens |
| "Use a recent version." | "Use Python 3.12 or newer." | A number, not a judgment |
| "Supports various formats." | "Reads `.csv` and `.xlsx`." | Lists the formats |
| "It may fail sometimes." | "Fails with code 2 when `postings.csv` has no `title` column." | Names the condition and the result |
| "Score the posting, etc." | "Score the posting on fit, pay, and location." | No open list |
| "A job ad (posting, listing, JD)" | "A posting" (defined in the glossary) | One word for one thing |

## Examples in packages

- Make the example a common, everyday case: a mid-level designer applying to 20 postings, a 10-slide deck, a week of posts.
- Use clearly fake names and companies: `Jordan Lee`, `Example Corp`, `example.com`.
- Show the input and the exact output the package produces for it.
