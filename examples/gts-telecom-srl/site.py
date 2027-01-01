"""GTS TELECOM SRL (CIF 4419886), București: https://www.gts.ro/ro/roluri-disponibile

The "Roluri disponibile" page links every open role twice (title and "Aplică acum") to
https://www.gts.ro/ro/jobs/<slug>; each job page has a JSON-LD @graph with a JobPosting.
Only the company's own site is read (the ANOFM source was dropped, decision 2026-12-09).
validThrough is not used: the site leaves it at an old date (2022-12-31) on open roles.
robots.txt (checked 2027-01-01): nothing is disallowed.

Contract: see scraper/sources.py.
  * no /ro/jobs/ link on the list page                 -> SourceError (the page changed)
  * a job page taken down (403/404)                    -> skipped, as before
  * every job page taken down, or another HTTP error    -> SourceError (a block, not "no jobs")
  * a job page without JobPosting                       -> SourceError
"""

from __future__ import annotations

import html
import json
import re
from urllib.parse import urljoin

from . import fetch
from .sources import SourceError

BASE = "https://www.gts.ro"
LINK_RE = re.compile(r'href="((?:https://www\.gts\.ro)?/ro/jobs/[^"?#]+)"')
JSONLD_RE = re.compile(r'<script[^>]*type="application/ld\+json"[^>]*>([\s\S]*?)</script>', re.I)
TAKEN_DOWN = (403, 404, 410)


def clean_text(value) -> str:
    # html.unescape twice: the site double-encodes some titles ("&amp;amp;").
    return " ".join(html.unescape(html.unescape(str(value or ""))).split())


def clean_location(raw: str) -> str:
    value = clean_text(raw).split(" > ")[-1].strip()
    if value.upper().replace("Ș", "S").replace("Ş", "S").startswith("BUCURESTI"):
        return "București"
    return value.title() if value.isupper() else value


def job_links(page: str) -> list[str]:
    links: list[str] = []
    for href in LINK_RE.findall(page):
        url = urljoin(BASE, href)
        if url not in links:
            links.append(url)
    return links


def job_posting(page: str) -> dict | None:
    for raw in JSONLD_RE.findall(page):
        try:
            data = json.loads(raw)
        except ValueError:
            continue
        items = data.get("@graph", [data]) if isinstance(data, dict) else data
        for item in items if isinstance(items, list) else []:
            if isinstance(item, dict) and item.get("@type") == "JobPosting":
                return item
    return None


def parse_job(url: str, page: str) -> dict:
    posting = job_posting(page)
    if posting is None:
        raise SourceError(f"site: no JobPosting on {url} -- the job page changed")
    title = clean_text(posting.get("title"))
    if not title:
        raise SourceError(f"site: JobPosting without a title on {url}")
    location = posting.get("jobLocation") or {}
    if isinstance(location, list):
        location = location[0] if location else {}
    address = location.get("address") if isinstance(location, dict) else {}
    city = clean_location((address or {}).get("addressLocality", "")) if isinstance(address, dict) else ""
    remote = str(posting.get("jobLocationType", "")).upper() == "TELECOMMUTE"
    job = {"url": url, "title": title, "workmode": "remote" if remote else "on-site"}
    if city:
        job["location"] = [city]
    return job


def fetch_jobs(spec: dict) -> list[dict]:
    resp = fetch.get(spec["url"], label="site")
    if resp.status_code != 200:
        raise SourceError(f"site: HTTP {resp.status_code} for {spec['url']}")
    links = job_links(resp.text)
    if not links:
        raise SourceError("site: no /ro/jobs/ link on 'Roluri disponibile' -- the page changed")
    jobs, taken_down = [], 0
    for url in links:
        page = fetch.get(url, label="site")
        if page.status_code in TAKEN_DOWN:
            taken_down += 1
            continue
        if page.status_code != 200:
            raise SourceError(f"site: HTTP {page.status_code} for {url}")
        jobs.append(parse_job(url, page.text))
    if taken_down == len(links):
        raise SourceError(f"site: all {len(links)} job pages answered 403/404 -- blocked, not 'no jobs'")
    return jobs
