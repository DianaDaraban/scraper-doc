"""DSV GLOBAL BUSINESS SERVICES S.R.L. (CIF 27335130), Bucharest: DSV's careers site.

The job search filtered on Romania (https://www.dsv.com/en/careers/job-search?query=&location=Romania)
lists every DSV job in the country, and several DSV companies in Romania share it. A job counts
as DSV GBS only when its page says so clearly (decision 2027-01-01, "only clearly GBS"):
  * the job title contains "GBS", or
  * the job text names the "Shared Service(s) Center" or "Global Business Services".
A bare "DSV GBS" elsewhere is not enough: every DSV page carries "At DSV GBS, we do not use AI
to assess or select candidates". robots.txt of dsv.com (checked 2027-01-01) restricts nothing.

Contract: see scraper/sources.py.
  * the search page has no job link at all          -> SourceError (the page changed)
  * a job page answers other than 200 or 404        -> SourceError (nothing is deleted)
  * links found, none of them GBS                    -> [] (GBS simply has no opening now)
"""

from __future__ import annotations

import html
import re
from urllib.parse import urljoin

from . import fetch
from .sources import SourceError

BASE_URL = "https://www.dsv.com"
JOB_LINK_RE = re.compile(r'href="((?:https://www\.dsv\.com)?/en/careers/job-search/joboffer/v2/[^"?#]+)"')
H1_RE = re.compile(r"<h1[^>]*>(.*?)</h1>", re.S | re.I)
TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.S | re.I)
SCRIPT_STYLE_RE = re.compile(r"<(script|style)[^>]*>.*?</\1>", re.S | re.I)
TAG_RE = re.compile(r"<[^>]+>")
GBS_IN_TITLE_RE = re.compile(r"\bGBS\b")
GBS_IN_TEXT_RE = re.compile(r"shared services? cent(?:er|re)|global business services", re.I)
BUCHAREST_RE = re.compile(r"\b(Bucure[sș]ti|Bucharest)\b", re.I)


def clean_text(fragment: str) -> str:
    return " ".join(html.unescape(TAG_RE.sub(" ", fragment or "")).split())


def find_job_links(page: str) -> list[str]:
    return sorted({urljoin(BASE_URL, path) for path in JOB_LINK_RE.findall(page)})


def job_title(page: str) -> str:
    m = H1_RE.search(page)
    if m and clean_text(m.group(1)):
        return clean_text(m.group(1))
    m = TITLE_RE.search(page)
    if not m:
        return ""
    # "Customs Assistant, GBS Customs (M/F/D), Bucuresti, RO | DSV" -> without ", <city>, RO | DSV"
    title = re.sub(r"\s*\|\s*DSV\s*$", "", clean_text(m.group(1)))
    return re.sub(r",\s*[^,]+,\s*[A-Z]{2}$", "", title).strip()


def page_text(page: str) -> str:
    return clean_text(SCRIPT_STYLE_RE.sub(" ", page))


def is_gbs(title: str, text: str) -> bool:
    return bool(GBS_IN_TITLE_RE.search(title) or GBS_IN_TEXT_RE.search(text))


def workmode(text: str) -> str:
    lower = text.lower()
    if "fully remote" in lower or "100% remote" in lower:
        return "remote"
    if "hybrid" in lower:
        return "hybrid"
    return "on-site"


def parse_job(url: str, page: str) -> dict | None:
    """The job of one offer page, or None when it is not clearly DSV GBS."""
    title, text = job_title(page), page_text(page)
    if not title or not is_gbs(title, text):
        return None
    job = {"url": url, "title": title, "workmode": workmode(text)}
    if BUCHAREST_RE.search(text):
        job["location"] = ["București"]
    return job


def fetch_jobs(spec: dict) -> list[dict]:
    resp = fetch.get(spec["url"], label="site")
    if resp.status_code != 200:
        raise SourceError(f"site: HTTP {resp.status_code} for the DSV job search")
    links = find_job_links(resp.text)
    if not links:
        raise SourceError("site: no job offer link on the DSV job search -- the page changed")
    jobs = []
    for link in links:
        page = fetch.get(link, label="site")
        if page.status_code == 404:
            continue  # taken down between the list and now
        if page.status_code != 200:
            raise SourceError(f"site: HTTP {page.status_code} for {link}")
        job = parse_job(link, page.text)
        if job:
            jobs.append(job)
    return jobs
