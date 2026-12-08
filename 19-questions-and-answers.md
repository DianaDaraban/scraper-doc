# 19 — Questions and Answers

## Ask anything

If you are a scraper volunteer and something is unclear, open a new [GitHub Issue](https://github.com/peviitor-ro/scraper-doc/issues/new/choose) and ask. There are no silly questions: the more questions we collect, the clearer these guidelines become.

Before opening a new issue, you can also [browse existing questions](https://github.com/peviitor-ro/scraper-doc/issues).

## What happens next

1. A maintainer answers in the issue.
2. The answer is added to the relevant Markdown file in this repo, or to this file if it is a general question.
3. The issue stays as the audit trail that explains why the documentation changed.

## How to ask a useful question

- Say which doc and section, or which step, you are following.
- Say what you expected and what actually happened.
- Paste the exact error message or the wording that was unclear.
- Include the language/runtime and OS if they matter.
- Remove API keys, tokens, passwords, CVs, candidate data, and other personal data from examples.

The [question issue template](https://github.com/peviitor-ro/scraper-doc/issues/new/choose) asks for these details for you.

## Where to ask

- [Open a new question issue](https://github.com/peviitor-ro/scraper-doc/issues/new/choose)
- [Onboard a new team member](https://github.com/peviitor-ro/scraper-doc/issues/new?template=onboarding.md)
- [See all issues](https://github.com/peviitor-ro/scraper-doc/issues)

## Private and security matters

Do **not** open a public issue for security problems, leaked credentials, or anything involving personal data. Use [SECURITY.md](SECURITY.md) instead. If you are unsure whether a question is sensitive, use the private contact options there.

## Open questions from the unified model (chapter 21)

1. **Platform sources.** May an individual scraper read a company's page on eJobs/BestJobs when the
   general scraper missed the company? How does this fit [09 — Source of truth](09-source-of-truth.md),
   and how are duplicates with the general scrapers avoided?
2. **Platform terms.** Are the terms of use and robots.txt of these platforms checked, and by whom?
3. **180-day rule.** Generation-1 scrapers dropped jobs older than 180 days. Pages without a date make
   every job look new, so chapter 21 drops the rule. Should it stay anywhere?
4. **`scraperFile` for general scrapers.** Which general scraper uploads which platform's jobs, and
   which value goes into `scraperFile` for each?
