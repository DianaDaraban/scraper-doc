# 21 — Unified Scraper Model

> **Status: proposal.** This chapter describes the model in [`template/`](template/). Chapters
> [08](08-scraper-architecture.md), [12](12-scraper-template.md) and [18](18-scraper-components.md)
> describe three different repository layouts; this model is meant to replace them with one.
> Open points are listed at the end and in [19 — Questions and answers](19-questions-and-answers.md).

## Why one model

A company publishes its jobs in one of a few ways: job cards on its own careers page, a page
that only asks for CVs, a company page on a job platform, or postings on the state portal
(ANOFM). Building a different scraper shape for each case is what made the existing repos drift
apart. In this model **every scraper has the same code and workflows**; what changes is the list
of **sources** in `config/scraper.json`.

Safety features built in: dry run by default on manual runs, ANAF company validation, live URL
checks, the canary, an Issue opened automatically when a run fails and closed when it passes again.

## Sources

```json
"pipeline": [
  {"type": "careers"},
  {"type": "persistent", "url": "https://company.example.ro/join-us",
   "roles": [{"title": "Civil engineer", "evidence": "civil and geotechnical engineering"}]},
  {"type": "platform", "name": "ejobs", "url": "https://www.ejobs.ro/company/example/123",
   "selectors": {"jobArticle": ["..."], "jobTitle": ["..."], "jobMeta": ["..."]},
   "emptyMarker": "no active jobs"},
  {"type": "anofm"}
]
```

| Type | When | Job URL | Where its jobs come from |
|---|---|---|---|
| `careers` | own careers page with job cards | the job's own link, or `careers#slug` | listing + sitemap (`sources` block) |
| `persistent` | page that asks for CVs, no cards | `page#role-slug` | roles named in the page text, each kept with the exact phrase (`evidence`) |
| `platform` | company page on eJobs/BestJobs/…, **human decision** | the platform's job link | job cards on that page |
| `anofm` | always, next to any other source | `mediere.anofm.ro/.../job/<id>` | public ANOFM API, filtered by CIF |

No `pipeline` key means `careers` + `anofm`.

### One contract for every source

- It returns the jobs it found.
- It returns an empty list **only** when the source clearly says there are no jobs
  (ANOFM answers with no rows; a platform page shows its "no jobs" text).
- It **raises** when the page or API is no longer recognised. *Unrecognised is never "zero jobs".*
  A `careers` source with zero cards counts as unrecognised (a broken selector is far more likely
  than a company without jobs).
- It owns a URL prefix. Stale jobs are deleted per source, only under that prefix.

### When a source fails

1. The other sources still run.
2. Their jobs are uploaded and their stale jobs deleted.
3. The failed source deletes nothing: its jobs stay in the index.
4. The run ends with an error, so the workflow opens its Issue.
5. If **every** source fails, nothing is written at all.

## Rules applied to every job

- **Location:** remote job → no location; on-site job → the city found in the job, otherwise
  the company seat (`defaultLocation`). Never a `"România"` fallback. ANOFM localities are
  official and kept as given (`"Prahova > MANECIU > MANECIU-UNGURENI"` → `Maneciu-Ungureni`).
- **Fields:** only title, link, place, work mode, expiry date ([16 — GDPR](16-gdpr-data-minimization.md)).
  ANOFM postings also carry a contact name, e-mail and phone: they are never read.
- **Post-scrape check:** after the upload, every uploaded URL must be visible in
  `GET /v1/scraper/jobs/?cif=<cif>`. If not, the run fails.

## Choosing the sources for a new company

Checks done before writing anything (the read-only API answers were verified on 2026-12-08):

- Jobs in the index: `GET /v1/scraper/jobs/?cif=<cif>&rows=500`. `200` = jobs exist;
  `404 {"error": "No jobs for CIF …"}` = zero jobs; `400` = invalid CIF.
  `/v1/search/` is not usable here: it ignores the `cif` parameter.
- Postings on ANOFM: `GET https://mediere.anofm.ro/api/entity/vw_public_job_posting?rowCount=100&employer_tax_code=<cif>`.

| Situation | Decision |
|---|---|
| Careers page with job cards | `careers` + `anofm` |
| Page that only asks for CVs | `persistent` + `anofm` |
| Jobs in the index from a general scraper (ANOFM or a platform) | does **not** block: look for the careers page anyway |
| No careers page, jobs in the index, empty `scraperFile` | no individual scraper; note the general scraper in `scraperFile` ✋ |
| No careers page, `scraperFile` filled | stop |
| No careers page, no jobs in the index, ANOFM postings | the general scraper missed the company: `anofm` only |
| No careers page, no jobs anywhere, nothing found by a manual platform check | `shouldScrape: false` ✋ |
| Company page on a platform, no jobs in the index from other sources | `platform` (+ `anofm`), human decision ✋ |

✋ = done by a person in the admin panel. Scrapers and tools never write `scraperFile` or
`shouldScrape`.

## Repository layout

```text
config/          company.json, scraper.json (sources, selectors, defaultLocation)
scraper/         main.py (run), sources.py (source types + runner), anofm.py, parse.py,
                 fetch.py, validate.py, api.py, ...
tests/           test_sources.py (contract, combination rules, location rule), ...
docs/            GitHub Pages preview, jobs.md
.github/
  workflows/     scrape.yml, tests.yml, automation-health-summary.yml,
                 job-deep-validate.yml, job-recovery-from-disaster.yml
  scripts/       health_summary.py
```

The workflows are **self-contained**: every step is in the repository's own files, no workflow
is called from another repository. A change in some other repo can never change how a scraper
runs; the price is that a fix has to be applied to each scraper (one patch per repo).

The GitHub Pages preview and the README keep the generation-1 look (badges, "About this scraper").
Test reports are kept as workflow **artifacts**, not committed HTML pages.

## Not done yet

- A derivation script (`setup.py`) that turns `template/` into a new repository.
- Moving existing scrapers onto the model (first pilots: ANABEL INTERNATIONAL, AGROTEX, GRJOBRAZVY).

## Open points

1. Platform sources and [09 — Source of truth](09-source-of-truth.md): reading jobs from a
   platform page, and duplicates with the general scrapers.
2. Terms of use / robots.txt of eJobs, BestJobs and similar platforms.
3. The 180-day age rule of the generation-1 scrapers: dropped here, because pages without a date
   make every job look new.
4. Which general scraper uploads which platform's jobs (needed to fill `scraperFile`).
