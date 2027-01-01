"""RURIS IMPEX SRL (CIF 5045437): https://www.ruris.ro/cariere/

The careers page lists its postings as paragraphs inside <div class="col-md-12 desc">: a bold
title, then "Departament: ... | Locație/Locații: ...". Every posting lives on the same page, so
its unique URL is https://www.ruris.ro/cariere/#<slug of the title> (the same URLs the previous
scraper used, so nothing is duplicated in the index). Everything after "Dacă vrei să faci parte"
(how to send a CV, e-mail, phone) is never read.

ruris.ro sometimes answers GitHub's runners with 403 Forbidden and lets them in a few minutes
later, so a 403 is retried here with long pauses (fetch.py does not retry 4xx). After the last
attempt it is a SourceError: nothing is deleted and the workflow opens an Issue.

Contract: see scraper/sources.py. No posting found -> the page changed -> SourceError.
"""

from __future__ import annotations

import html
import logging
import re
import time
import unicodedata

from . import fetch
from .sources import SourceError

log = logging.getLogger(__name__)

# The browser-like User-Agent the previous scraper used on this site.
USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 "
              "(compatible; peviitor-ruris-scraper)")
ATTEMPTS_ON_403 = 5
PAUSE_ON_403_SEC = 15  # 15, 30, 45, 60 s
_sleep = time.sleep  # replaced in tests

KNOWN_LOCALITIES = {
    "craiova": "Craiova",
    "sibiu": "Sibiu",
    "oradea": "Oradea",
    "constanta": "Constanța",
    "buzau": "Buzău",
    "bacau": "Bacău",
    "timisoara": "Timișoara",
}
INTRO_TITLES = {"cariere la ruris", "cariere"}
TAG_RE = re.compile(r"<[^>]+>")
DESC_RE = re.compile(r'<div class="col-md-12 desc">(.*?)</div>', re.S | re.I)
PARAGRAPH_RE = re.compile(r"<p[^>]*>(.*?)</p>", re.S | re.I)
BOLD_RE = re.compile(r"<b[^>]*>(.*?)</b>", re.S | re.I)
LOCALE_RE = re.compile(
    r"Loca[țt]i(?:e|i):\s*(.*?)(?:\s*\|\s*Posturi|\s+Responsabilit[ăa][țt]i|$)",
    re.I | re.S,
)


def clean_text(fragment: str) -> str:
    """Strip HTML tags, decode entities and collapse whitespace."""
    if not isinstance(fragment, str):
        return ""
    return " ".join(html.unescape(TAG_RE.sub(" ", fragment)).split())


def strip_accents(text: str) -> str:
    text = unicodedata.normalize("NFKD", text)
    return "".join(c for c in text if not unicodedata.combining(c))


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", strip_accents(text).lower()).strip("-")


def normalize_locality(raw: str) -> str:
    """Keep the official Romanian spelling for the known cities."""
    value = clean_text(raw).strip()
    return KNOWN_LOCALITIES.get(strip_accents(value).lower(), value)


def parse_localities(raw: str) -> list[str]:
    """Split "Sibiu (1 post), Oradea (2 posturi)" into city names."""
    localities: list[str] = []
    for part in raw.split(","):
        city = clean_text(re.sub(r"\([^)]*\)", "", part)).strip(" |.-")
        if not city:
            continue
        city = normalize_locality(city)
        if city not in localities:
            localities.append(city)
    return localities


def find_jobs(page: str, careers_url: str) -> list[dict]:
    """One job per posting paragraph (title + Departament + Locație)."""
    block = DESC_RE.search(page)
    if not block:
        return []
    # GDPR: everything after the "how to apply" paragraph is left out.
    content = re.split(r"Dacă vrei să faci parte", block.group(1), maxsplit=1, flags=re.I)[0]
    jobs, seen = [], set()
    for match in PARAGRAPH_RE.finditer(content):
        plain = clean_text(match.group(1))
        if "Departament:" not in plain or not LOCALE_RE.search(plain):
            continue
        title = next((clean_text(b.group(1)) for b in BOLD_RE.finditer(match.group(1))
                      if clean_text(b.group(1))), "")
        if not title or title.lower() in INTRO_TITLES:
            continue
        localities = parse_localities(LOCALE_RE.search(plain).group(1))
        if not localities:
            continue
        url = f"{careers_url}#{slugify(title)}"
        if url in seen:
            continue
        seen.add(url)
        jobs.append({"url": url, "title": title, "location": localities, "workmode": "on-site"})
    return jobs


def _get_page(url: str):
    for attempt in range(1, ATTEMPTS_ON_403 + 1):
        resp = fetch.get(url, label="site", headers={"User-Agent": USER_AGENT})
        if resp.status_code != 403 or attempt == ATTEMPTS_ON_403:
            return resp
        pause = PAUSE_ON_403_SEC * attempt
        log.warning("site: 403 from %s (attempt %d/%d) -- retrying in %ds",
                    url, attempt, ATTEMPTS_ON_403, pause)
        _sleep(pause)
    return resp  # not reached


def fetch_jobs(spec: dict) -> list[dict]:
    url = spec["url"]
    resp = _get_page(url)
    if resp.status_code != 200:
        raise SourceError(f"site: HTTP {resp.status_code} for {url}")
    jobs = find_jobs(resp.text, url)
    if not jobs:
        raise SourceError("site: no posting (title + Departament + Locație) found -- the page changed")
    return jobs
