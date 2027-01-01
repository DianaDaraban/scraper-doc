# Instructions for AI agents (and people) using this repository

This repository is a factory for peviitor.ro company scrapers. Work from the branch
`unified-model`.

Read, in this order, before doing anything:
1. [`22-scraper-factory-runbook.md`](22-scraper-factory-runbook.md): the rules and the procedure.
2. [`21-unified-scraper-model.md`](21-unified-scraper-model.md): how the model works.
3. [`examples/README.md`](examples/README.md): every scraper made so far; start from the closest one.

Hard rules (details and reasons in chapter 22, §1):
- Only the company's own careers page (or its group's portal filtered to it). No job platforms.
- Check robots.txt first. Never work around robots.txt or a bot check.
- A job goes on a CIF only when the page makes it clearly that company's.
- CIF: digits only, 2–13, never zero-padded.
- Never copy personal data (e-mails, phones, names).
- The scraper must run on GitHub Actions.
- `site.py` raises `SourceError` on a page it does not recognise; `[]` only for a clear "no opening".
- Nothing is pushed, published or deleted without the owner's OK; the dry run always comes first.

Before proposing any change to `template/`: run `python -m pytest -q template/tests` (from
`template/`) and `python -m pytest -q tools/tests` (every example must still pass).
