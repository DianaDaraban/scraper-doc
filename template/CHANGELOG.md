# Changelog

## [0.1.0] - 2026-12-08

### Added
- Unified scraper model: one scraper = a list of sources in `config/scraper.json` -> `pipeline`
  (`careers`, `persistent`, `platform`, `anofm`); default `careers` + `anofm`.
- One contract for every source: jobs, `[]` only for a clear "zero", an error when unrecognised.
- A failing source does not stop the others; it deletes nothing; the run fails so an Issue opens.
- Stale-job deletion per source, under each source's own URL prefix.
- Location rule: remote -> empty, on-site -> city found else company seat, never "România".
- ANOFM as a strict source (no contact data read).
- Post-scrape check against `/v1/scraper/jobs/?cif=`.
- Self-contained workflows (scrape, tests with an HTML report artifact, weekly health summary):
  no workflow is called from another repository.
