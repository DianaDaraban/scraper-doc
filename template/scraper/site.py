"""Company-specific source: the one file written for each company whose careers page needs its
own code (a WordPress API, JSON-LD, a group portal's search API...). Used by the "site" source:

    "pipeline": [{"type": "site", "url": "<the careers page>", "ownPrefix": "<prefix of its job URLs>"}]

Contract (the same for every source, see sources.py):
  * return the list of jobs found: dicts with at least "url" and "title"
    (optional: "location" [cities], "workmode", "salary" exactly as written, "expirationdate");
  * return [] only when the page clearly says there are no jobs;
  * raise SourceError when the page or API is no longer what this code expects.
    Unrecognised is never "zero jobs": a changed page must not delete the jobs in the index.
Fetch with fetch.get(url, label="site"): retries, politeness and the User-Agent are handled there.
"""

from __future__ import annotations

from .sources import SourceError


def fetch_jobs(spec: dict) -> list[dict]:
    raise SourceError("site source: scraper/site.py is not written for this company yet")
