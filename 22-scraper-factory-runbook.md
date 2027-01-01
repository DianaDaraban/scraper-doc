# 22 — Scraper factory runbook

> How anyone, with any AI agent or none, makes a new company scraper or migrates an old one.
> Chapter [21](21-unified-scraper-model.md) explains the model; this chapter is the procedure.
> Every rule here comes from a real case (January 2027); the case is named so it can be checked.

## 0. What you need

- This repository: `git clone -b unified-model https://github.com/DianaDaraban/scraper-doc.git`
- Python 3.12+, `git`, a GitHub account that can create repositories in
  [`peviitor-scrapers`](https://github.com/peviitor-scrapers).
- Read-only access to `https://api.peviitor.ro` (no key needed for reading).
- Once: `pip install -r template/requirements.txt pytest requests-mock pypdf` (the factory's own tests
  build every example, so they need the scraper's packages).

What lives where:

| Path | What it is |
|---|---|
| `template/` | the model: every new repository is a copy of it |
| `tools/derive.py` | `answers.json` → a complete repository (checks the answers, fills the placeholders) |
| `examples/<company>/` | every scraper made so far: `answers.json`, `site.py`, `test_site.py` — the reference implementations |
| `tools/withdraw.py` + `tools/withdraw-plan.json` | removes from the index the jobs of retired scrapers (dry run by default) |
| `tools/tests/` | `pytest tools/tests` proves every example still builds and passes on the current template |

**The pilot project to copy is `template/` plus the example closest to your company** (see §3).

## 1. The rules (non-negotiable)

| # | Rule | Why / case |
|---|---|---|
| 1 | Only the company's **own careers page** (or its group's portal, filtered to the company). Never ANOFM, eJobs, BestJobs, 9to5, OLX, LinkedIn… | coordinator, 2026-12-09 |
| 2 | **robots.txt first.** If the only source is disallowed, no scraper. Never work around it (no headless browser, no other path to the same data). | SOLO FINTECH: `/api/*` disallowed → repo deleted |
| 3 | **Never bypass a bot check** (JS challenge, CAPTCHA, Cloudflare). If it happens now and then, the run fails safely and retries the next day. | ANABEL: WordPress API sometimes answers with a JS challenge |
| 4 | **Precision over coverage.** A job goes on a CIF only when the page makes it clearly that company's. Shared portals need a clear marker. | DSV: only jobs marked GBS / Shared Service Center; ALD: "LPSC" jobs are LeasePlan Service Center, another CIF |
| 5 | **CIF exactly as the index stores it:** digits only, 2–13 digits, **never zero-padded**. | RURIS 5045437, TAROM 477647, ANABEL 7024406 (the old model filed ANABEL under 07024406 and created a duplicate company) |
| 6 | A job is "open" only by what the page says. No age rule (there is no 180-day rule). If the page never says, use the deadline it gives (a PDF included). | TAROM: deadline read from each announcement PDF |
| 7 | Not jobs for peviitor: board / director selections under OUG 109/2011. Internal recruitments **are** jobs. | TAROM, decision 2027-01-01 |
| 8 | GDPR: never copy e-mails, phones, names or "Apply" links that are e-mail addresses. | E-VORTECH, SPIACT, GTS |
| 9 | The scraper must run **on GitHub Actions**. A site that blocks Actions = no scraper (nobody runs scrapers by hand). | Hidroelectrica SH Cluj: repo deleted |
| 10 | Every job has **its own stable URL**. Jobs without a page get `careers-page#slug`. Keep the URLs the index already has. | SPIACT: every job had the same URL, only one survived |
| 11 | Location: remote → `["România"]`; on-site → the job's city, else the company seat. Salary exactly as written. | coordinator |
| 12 | `scraperFile` = the repository URL `https://github.com/peviitor-scrapers/<repo>`. The scraper sends it with the company core on every real run (saving it in the admin panel does not reach the index). | decision 2027-01-01 |
| 13 | Nothing is pushed, deleted or published without the owner's OK. A **dry run** always comes first. | always |

## 2. Before building: look at the company (read-only)

```text
GET https://api.peviitor.ro/v1/firme/company/?cif=<CIF>          # the company record, scraperFile
GET https://api.peviitor.ro/v1/scraper/jobs/?cif=<CIF>&rows=500  # 200 = jobs, 404 "No jobs for CIF" = none
GET https://<site>/robots.txt
```

Write down: the careers URL, the seat city (ANAF), what the careers page shows, which jobs are
already in the index **and their exact URLs** (a migration must keep them).

## 3. Pick the source type and the closest example

| The careers page… | Source | Closest example in `examples/` |
|---|---|---|
| lists job cards with links | `careers` (no code) | — (template default) |
| only asks for CVs and names **no** role | **no scraper** (record it in the registry) | — |
| only asks for CVs and names roles in its text | `persistent` (no code) | `gt-ground-engineering-construction-services-srl` |
| WordPress page, jobs in tabs / headings, read through `wp-json` | `site` | `mara-logistics-quality-srl` (Elementor tabs), `anabel-international-srl` (h4 list), `spiact-craiova-sa` (h1 list) |
| WPBakery tabs on the page | `site` | `alero-hylt-srl` |
| paragraphs with Departament / Locație | `site` | `ruris-impex-srl` (also: retry on 403) |
| a section with h3 roles + a role line with the city | `site` | `e-vortech-holdings-srl` |
| list page + one page per job with JSON-LD JobPosting | `site` | `gts-telecom-srl`, `avirom-poultry-two-srl` (group portal, filter by seat) |
| a group portal's public search API | `site` | `star-assembly-srl` (Mercedes-Benz) |
| a table Location / Position / Description | `site` | `hendrickson-romania-srl` |
| links to PDF announcements, deadline in the PDF | `site` + `dependencies` | `compania-nationala-de-transporturi-aeriene-romane-tarom-sa` |
| a shared multi-company site, jobs need a marker | `site` | `dsv-global-business-services-srl`, `ald-automotive-srl` |

`site.py` contract (the same for every source): return the jobs found; return `[]` **only** when
the page clearly says there is no opening; **raise `SourceError`** when the page is not recognised
(a changed page must never look like "zero jobs", or every job would be deleted).

## 4. New scraper, step by step

1. Make `examples/<repo-without--python-scraper>/answers.json` (copy the closest example and edit).
   For `site`, also write `site.py` and `test_site.py` there (start from the closest example).
2. Check it: `python -m pytest -q tools/tests` (your example is included automatically).
3. Build the repository: `python tools/derive.py examples/<company>/answers.json ../<repo>`
4. In `../<repo>`: `pip install -e ".[dev]"`, `pytest -q`, `python -m scraper.main --dry-run`.
   Read the summary: `source … ok: N job(s)`, `new` / `updated` / `gone`. Every `gone` URL must really
   be gone from the site (open it).
5. Show the dry run to the owner. Only after an OK: create the **public** repo
   `peviitor-scrapers/<repo>` (empty: no README, license or .gitignore), then
   `git init -b main && git add -A && git commit -m "feat: <company> scraper" &&
   git remote add origin https://github.com/peviitor-scrapers/<repo>.git && git push -u origin main`
6. On GitHub: topics `job-seeker-ro-spider` and `peviitor-ro` (the Tests workflow fails without
   them). Check **Tests** is green, run **Scrape** once with dry run unticked.
7. Commit the example to this repository (`examples/<company>/`), so the next person has it.

## 5. Migrating an old scraper (gen 1, flat `scraper.py`, or an older model)

Same as §4, plus:

- Read the old code and keep its job URLs (the tests must prove the URLs are unchanged).
- Drop what the rules forbid: platform sources (ANOFM…), the 180-day rule, GitHub Pages.
- Jobs the old scraper put in the index that the new one will not own (other hosts, a wrong CIF)
  are removed with `tools/withdraw.py` (§6), not by hand.
- Deliver it as one commit on top of the repo's current `main`
  (`git format-patch --binary -1`), applied with `git am --3way --ignore-whitespace`
  (`--keep-cr` when the old files have Windows line endings, e.g. TAROM).
- After the push: fix the topics, then the first real Scrape updates `scraperFile` in the index.

## 6. Retiring a scraper and withdrawing its jobs

1. Stop it first: delete the repository (or disable its Scrape workflow), or the next scheduled run
   uploads the jobs again.
2. Add it to `tools/withdraw-plan.json` (repo, CIF, the hosts its jobs came from, a new batch
   number) and update the count in `tools/tests/test_withdraw.py`.
3. `python tools/withdraw.py --batch N` (dry run: lists what would go), then
   `python tools/withdraw.py --batch N --delete`. It re-reads the index and prints what is left.
4. The company record's `scraperFile` then points to a deleted repo: report it to the API team
   (the admin panel's save does not reach the index).

## 7. Pitfalls already met

| Symptom | Cause | Fix |
|---|---|---|
| `SOLR has 0 jobs` but the index has them | CIF zero-padded | fixed in the template; check the CIF in the answers |
| `test_topics` fails, `got: []` | repository topics not set | set `job-seeker-ro-spider`, `peviitor-ro` |
| push rejected `fetch first` | the Scrape workflow committed `docs/` meanwhile | `git stash -u`, `git pull --rebase origin main`, `git push`, `git stash drop` |
| `previous rebase directory .git/rebase-apply still exists` | an earlier `git am` stopped | `git am --abort`, then apply the patches **in order**, one at a time |
| `git am` waits for input | `git am` typed without a file | Ctrl+C, `git am --abort` |
| E2E fails with HTML instead of JSON | the site's bot check (intermittent) | never bypass it; re-run later |
| run fails with 403 now and then | the site blocks cloud runners sometimes | retry in `site.py` with long pauses (RURIS) |
| a job is deleted that is still on the page | — | cannot happen any more: stale deletion uses what the source found, not what passed the live URL check |

## 8. The registry

`examples/README.md` lists every scraper made so far, its source and the decisions taken for it.
Keep it current: one line per company.
