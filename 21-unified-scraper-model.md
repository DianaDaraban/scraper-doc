# 21 — Unified Scraper Model

> **Status: working model.** This fork exists to create company scrapers quickly, with clear rules
> and few tokens. The model is [`template/`](template/); new repositories come from
> [`tools/derive.py`](tools/derive.py).

## Decisions (coordinator, 2026-12-09)

| Topic | Rule |
|---|---|
| What is scraped | **Only the company's own careers pages.** No ANOFM, eJobs, BestJobs or other platform: aggregation and search are the platform's job. Existing individual scrapers on platforms are deleted. |
| Group careers portal | The careers portal of the group a company belongs to, filtered to that company, counts as its own careers page (e.g. Carmistin for AVIROM POULTRY TWO, Mercedes-Benz for STAR ASSEMBLY). |
| Stale jobs | The scraper deletes the jobs that disappeared from its page. |
| Location | Remote job → `["România"]`. On-site job → the city in the job, otherwise the company seat. |
| Salary | Kept exactly as the page writes it (`1-7300` stays `1-7300`). |
| CIF | 2 to 13 digits. |
| Age of a job | No age limit (there is no 180-day rule). |
| GitHub Pages | None. `docs/jobs.md` is readable directly on GitHub. |
| Base | Self-healing selectors, canary, ANAF validation, live URL checks, dry run by default: kept. |
| robots.txt / bot checks | Checked first. A disallowed only source means no scraper; a bot check is never bypassed (2027-01-01). |
| Precision | A job goes on a CIF only when the page makes it clearly that company's (shared portals need a marker, e.g. DSV GBS, not Ayvens "LPSC"). |
| CIF in the API | Exactly as the index stores it: never zero-padded (2027-01-01). |
| Which announcements are jobs | Internal recruitments yes; OUG 109/2011 director and board selections no (2027-01-01). |
| Where it runs | GitHub Actions only: a site that blocks Actions gets no scraper (2027-01-01). |
| scraperFile | The repository URL; the scraper sends it with the company core on every real run (2027-01-01). |

## Sources

A scraper is a list of sources in `config/scraper.json` → `pipeline`. No `pipeline` key means
`careers`.

```json
"pipeline": [
  {"type": "careers"},
  {"type": "persistent", "url": "https://company.example.ro/join-us",
   "roles": [{"title": "Operator", "evidence": "pe operatorii"}]}
]
```

| Type | When | Job URL |
|---|---|---|
| `careers` | the careers page lists job cards | the job's own link, or `careers#slug` |
| `persistent` | the careers page only asks for CVs and names the roles in its text | `page#role-slug` |
| `site` | the careers page needs its own code (WordPress API, JSON-LD, a group portal's API) | whatever the page uses; `ownPrefix` says which URLs are this source's |

`site`: the company-specific code lives in one file, `scraper/site.py` (`fetch_jobs(spec)`), under
the same contract as the other sources. Everything else (validation, upload, deletion, checks) stays
template code.

`persistent`: each role keeps `evidence`, the exact phrase from the page (diacritics and case do
not matter). A role whose phrase is gone is deleted as stale. If no phrase is left at all, the page
changed: error, nothing deleted.

### One contract for every source

- It returns the jobs it found.
- It returns an empty list only when the page clearly says there are no jobs.
- It **raises** when the page is no longer recognised. *Unrecognised is never "zero jobs".*
  A `careers` source with zero cards counts as unrecognised.
- It owns a URL prefix: stale jobs are deleted per source, only under that prefix.

### When a source fails

The other sources still run; their jobs are uploaded and their stale jobs deleted. The failed
source deletes nothing. The run ends with an error, so the workflow opens its Issue. If every
source fails, nothing is written.

## Checks on every run

- ANAF company validation; inactive company → its jobs are removed, no scrape.
- Every job URL is opened live before upload.
- **Post-scrape check:** every uploaded URL must be visible in `GET /v1/scraper/jobs/?cif=<cif>`.

## Choosing what to do for a company

Read-only checks: `GET /v1/scraper/jobs/?cif=<cif>&rows=500` → `200` jobs exist, `404 "No jobs for
CIF …"` zero jobs, `400` invalid CIF. (`/v1/search/` ignores `cif`.)

| Situation | Decision |
|---|---|
| Careers page with job cards | individual scraper, `careers` |
| Careers page that only asks for CVs, roles named | individual scraper, `persistent` |
| Careers page that only asks for CVs and names **no** role | no individual scraper: there is no job to show (record it in `examples/README.md`, "Checked, no scraper") |
| Jobs in the index from a general scraper | does not block: look for the careers page anyway |
| No careers page | no individual scraper; jobs, if any, come from the general scrapers |
| No careers page and nothing found anywhere | `shouldScrape: false` ✋ |

✋ = done by a person in the admin panel. `shouldScrape` is only set there. `scraperFile` is sent
by the scraper itself (the repository URL), because a save in the admin panel does not reach the index.

## New scraper, step by step

The full procedure, with every rule and pitfall, is [chapter 22](22-scraper-factory-runbook.md).

1. Write `examples/<company>/answers.json` (company, CIF, seat city, careers URL, `pipeline`, repo
   name), plus `site.py` / `test_site.py` for a `site` source.
2. `python tools/derive.py examples/<company>/answers.json ../<repo>` — refuses incomplete answers
   and leftover placeholders, and copies the company's `site.py` and tests in.
3. In the new folder: `pip install -e ".[dev]"`, `pytest -q`, `python -m scraper.main --dry-run`.
4. Only after a good dry run: create the public repo in `peviitor-scrapers`, push, set the topics
   `job-seeker-ro-spider` and `peviitor-ro`. No GitHub Pages site.

## Repository layout

```text
config/          company.json, scraper.json (pipeline, selectors, defaultLocation)
scraper/         main.py (run), sources.py (source types + runner), parse.py, fetch.py,
                 self_healing.py, validate.py, api.py, ...
tests/           test_sources.py, test_config_pipeline.py, ...
docs/            jobs.md, company.json (written by each real run, readable on GitHub)
.github/
  workflows/     scrape.yml, tests.yml, automation-health-summary.yml,
                 job-deep-validate.yml, job-recovery-from-disaster.yml
  scripts/       health_summary.py
```

The workflows are self-contained: no workflow is called from another repository.
