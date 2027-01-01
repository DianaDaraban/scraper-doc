"""E-VORTECH HOLDINGS S.R.L. (CIF 52284673), București: https://www.e-vortech.com/career

The careers page lists its roles in the "Poziții deschise" section, one <h3> per role, then a
line such as "Studio Live·București·Full-time, ture (24/7)", a description and an "Aplică" link.
Roles have no page of their own, so each URL is a stable fragment on the careers page:
https://www.e-vortech.com/career#<slug of the title> (the previous scraper's URLs).
Every <h3> of the section is a role (the previous scraper only knew three titles by name).
The "Aplică" links are obfuscated e-mail addresses: never read (GDPR).
robots.txt (checked 2027-01-01): "Allow: /" for every crawler; only named AI bots are blocked.

Contract: see scraper/sources.py. No "Poziții deschise" section, or a section without any
role -> SourceError: nothing is deleted and a person checks the page.
"""

from __future__ import annotations

import html
import re
import unicodedata

from . import fetch
from .parse import ROMANIAN_CITIES
from .sources import SourceError

SECTION_MARK = "Poziții deschise"
H3_RE = re.compile(r"<h3[^>]*>(.*?)</h3>", re.S | re.I)
TAG_RE = re.compile(r"<[^>]+>")
CITIES = sorted({c for c in ROMANIAN_CITIES} | {"București"}, key=len, reverse=True)


def clean_text(fragment: str) -> str:
    return " ".join(html.unescape(TAG_RE.sub(" ", fragment or "")).split())


def slugify(title: str) -> str:
    text = unicodedata.normalize("NFKD", title)
    text = "".join(c for c in text if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def open_section(page: str) -> str | None:
    start = page.find(SECTION_MARK)
    if start < 0:
        return None
    end = page.find("</section>", start)
    return page[start:end if end > 0 else len(page)]


def city_in(text: str) -> str | None:
    """The first known city in the text (the role line comes right after the title)."""
    best = None
    for city in CITIES:
        m = re.search(rf"(?<!\w){re.escape(city)}(?!\w)", text, re.I)
        if m and (best is None or m.start() < best[0]):
            best = (m.start(), city)
    if best is None:
        return None
    return "București" if best[1].lower() in ("bucharest", "bucuresti") else best[1]


def find_jobs(page: str, careers_url: str) -> list[dict]:
    section = open_section(page)
    if section is None:
        return []
    heads = list(H3_RE.finditer(section))
    jobs, seen = [], set()
    for i, head in enumerate(heads):
        title = clean_text(head.group(1))
        if not title:
            continue
        url = f"{careers_url}#{slugify(title)}"
        if url in seen:
            continue
        seen.add(url)
        end = heads[i + 1].start() if i + 1 < len(heads) else len(section)
        job = {"url": url, "title": title, "workmode": "on-site"}
        city = city_in(clean_text(section[head.end():end]))
        if city:
            job["location"] = [city]
        jobs.append(job)
    return jobs


def fetch_jobs(spec: dict) -> list[dict]:
    url = spec["url"]
    resp = fetch.get(url, label="site")
    if resp.status_code != 200:
        raise SourceError(f"site: HTTP {resp.status_code} for {url}")
    if open_section(resp.text) is None:
        raise SourceError(f'site: no "{SECTION_MARK}" section on the careers page -- the page changed')
    jobs = find_jobs(resp.text, url)
    if not jobs:
        raise SourceError(f'site: the "{SECTION_MARK}" section has no role -- check the page')
    return jobs
