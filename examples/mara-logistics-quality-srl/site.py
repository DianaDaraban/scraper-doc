"""MARA LOGISTICS QUALITY S.R.L. (CIF 26214199): https://maralogistics.ro/pozitii-disponibile/

The careers page is a WordPress page (id 3625) built with Elementor: every posting is a tab,
<div id="elementor-tab-title-7621" class="elementor-tab-title elementor-tab-desktop-title">Title</div>.
The page is read through the WordPress REST API (the same content, as JSON). The page has no
link per job, so the tab anchor makes each URL unique:
https://maralogistics.ro/pozitii-disponibile/#elementor-tab-title-7621 (the previous scraper's URLs).

The ads name no city: the location is the company seat (defaultLocation, Cernica).

Contract: see scraper/sources.py. No job tab at all -> the page changed -> SourceError.
"""

from __future__ import annotations

import html
import re

from . import fetch
from .sources import SourceError

PAGE_API_URL = "https://maralogistics.ro/wp-json/wp/v2/pages/3625"
JOB_TAB_RE = re.compile(
    r'<div id="(elementor-tab-title-\d+)" class="elementor-tab-title elementor-tab-desktop-title"[^>]*>(.*?)</div>',
    re.S,
)


def clean_text(fragment: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", fragment)).split())


def find_jobs(content: str, careers_url: str) -> list[dict]:
    """One job per desktop tab (the mobile copies of the same tabs are ignored)."""
    jobs, seen = [], set()
    for tab_id, raw_title in JOB_TAB_RE.findall(content):
        title = clean_text(raw_title)
        if not title or tab_id in seen:
            continue
        seen.add(tab_id)
        jobs.append({"url": f"{careers_url}#{tab_id}", "title": title, "workmode": "on-site"})
    return jobs


def fetch_jobs(spec: dict) -> list[dict]:
    resp = fetch.get(PAGE_API_URL, label="site")
    if resp.status_code != 200:
        raise SourceError(f"site: HTTP {resp.status_code} for {PAGE_API_URL}")
    try:
        content = resp.json()["content"]["rendered"]
    except (ValueError, KeyError, TypeError) as exc:
        raise SourceError(f"site: the WordPress API answer changed ({exc})") from exc
    jobs = find_jobs(content, spec["url"])
    if not jobs:
        raise SourceError("site: no Elementor job tab on the careers page -- the page changed")
    return jobs
