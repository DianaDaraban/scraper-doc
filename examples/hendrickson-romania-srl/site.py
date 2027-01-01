"""HENDRICKSON ROMANIA SRL (CIF 10405877), Sibiu: Hendrickson's careers page for Romania,
https://www.hendrickson-intl.com/en-eu/work-for-us/europe-job-pages/work-for-us-romania

The page is an HTML table Location / Position / Description; the Description links to the job
description (https://www.hendrickson-intl.com/en-eu/resources/literature/eu-jobs/...), which is
the job URL. Rows commented out in the HTML are not active and are never read. Only rows whose
location is in Romania count. The ANOFM source was dropped (only own careers pages).
robots.txt (checked 2027-01-01): only one product page is disallowed.

Contract: see scraper/sources.py.
  * no table at all                          -> SourceError (the page changed)
  * a table without any Romanian row         -> [] (no opening in Romania right now)
"""

from __future__ import annotations

import html
import re

from . import fetch
from .sources import SourceError

BASE = "https://www.hendrickson-intl.com"
COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
TABLE_RE = re.compile(r"<table\b", re.I)
ROW_RE = re.compile(r"<tr\b[^>]*>(.*?)</tr>", re.S | re.I)
CELL_RE = re.compile(r"<t[dh]\b[^>]*>(.*?)</t[dh]>", re.S | re.I)
LINK_RE = re.compile(r"<a\b[^>]*href=[\"']([^\"']+)[\"']", re.I)
COR_CODE_RE = re.compile(r"^\s*\d{4,6}\s*[-–]\s*")


def clean(fragment: str) -> str:
    return html.unescape(" ".join(re.sub(r"<[^>]+>", " ", fragment or "").split())).strip()


def find_jobs(page: str, page_url: str) -> list[dict] | None:
    """Jobs of the table; None when the page has no table at all."""
    page = COMMENT_RE.sub("", page)
    if not TABLE_RE.search(page):
        return None
    jobs, seen = [], set()
    for row in ROW_RE.findall(page):
        cells = [clean(c) for c in CELL_RE.findall(row)]
        if len(cells) < 2 or "romania" not in cells[0].lower():
            continue
        title = COR_CODE_RE.sub("", cells[1]).strip()
        if not title or title.lower() in ("position", "location"):
            continue
        links = LINK_RE.findall(row)
        url = links[0] if links else page_url
        if url.startswith("/"):
            url = BASE + url
        if url in seen:
            continue
        seen.add(url)
        job = {"url": url, "title": title, "workmode": "on-site"}
        city = re.sub(r",\s*Romania$", "", cells[0], flags=re.I).strip()
        if city:
            job["location"] = [city]
        jobs.append(job)
    return jobs


def fetch_jobs(spec: dict) -> list[dict]:
    resp = fetch.get(spec["url"], label="site")
    if resp.status_code != 200:
        raise SourceError(f"site: HTTP {resp.status_code} for the Hendrickson Romania page")
    jobs = find_jobs(resp.text, spec["url"])
    if jobs is None:
        raise SourceError("site: no jobs table on the Hendrickson Romania page -- the page changed")
    return jobs
