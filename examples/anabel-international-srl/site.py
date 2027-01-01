"""ANABEL INTERNATIONAL SRL (CIF 7024406), Oradea: https://anabel-knitwear.com/careers/

The careers page is a WordPress page read through the REST API
(https://anabel-knitwear.com/wp-json/wp/v2/pages?slug=careers). Its "Current openings" section
is a list of <h4> titles, each followed by a short text with "<City>, Romania" and "Apply now".
Every opening gets a stable URL on the careers page: https://anabel-knitwear.com/careers/#<slug>
(the same URLs production used before, so nothing is published twice).

Contract: see scraper/sources.py.
  * no "Current openings" section, or "Apply now" buttons without any title -> SourceError
  * a "Current openings" section that really lists nothing                  -> []
"""

from __future__ import annotations

import html
import re

from . import fetch
from .parse import slugify
from .sources import SourceError

PAGE_API_URL = "https://anabel-knitwear.com/wp-json/wp/v2/pages?slug=careers"
MARKER = "current openings"
H4_RE = re.compile(r"<h4\b[^>]*>(.*?)</h4>", re.S | re.I)
CITY_RE = re.compile(
    r"([A-Za-z\u0102\u00c2\u00ce\u0218\u021a\u0103\u00e2\u00ee\u0219\u021b]"
    r"[\w\u0102\u00c2\u00ce\u0218\u021a\u0103\u00e2\u00ee\u0219\u021b.\- ]+),\s*Romania",
    re.I,
)
REMOTE_RE = re.compile(r"\b(remote|la distan[tț][aă]|work from home)\b", re.I)


def plain_text(fragment: str) -> str:
    return html.unescape(" ".join(re.sub(r"<[^>]+>", " ", fragment or "").split())).strip()


def opening_url(careers_url: str, title: str) -> str:
    return f"{careers_url}#{slugify(title) or 'job'}"


def find_openings(content: str | None, careers_url: str) -> list[dict] | None:
    """Openings of the page, or None when the page is not recognised (never [] by mistake)."""
    if not content:
        return None
    head = content.lower().find(MARKER)
    if head < 0:
        return None
    section = content[head:]
    matches = list(H4_RE.finditer(section))
    jobs, seen = [], set()
    for i, match in enumerate(matches):
        title = plain_text(match.group(1))
        if not title:
            continue
        url = opening_url(careers_url, title)
        if url in seen:
            continue
        seen.add(url)
        end = matches[i + 1].start() if i + 1 < len(matches) else len(section)
        card = plain_text(section[match.end():end])
        job = {"url": url, "title": title}
        if REMOTE_RE.search(card):
            job["workmode"] = "remote"  # the model writes "România" for remote jobs
        else:
            job["workmode"] = "on-site"
            city = CITY_RE.search(card)
            if city:
                job["location"] = [city.group(1).strip()]  # else: the seat, Oradea
        jobs.append(job)
    if not jobs and "apply now" in section.lower():
        return None
    return jobs


def fetch_jobs(spec: dict) -> list[dict]:
    resp = fetch.get(PAGE_API_URL, label="site")
    if resp.status_code != 200:
        raise SourceError(f"site: HTTP {resp.status_code} for {PAGE_API_URL}")
    try:
        pages = resp.json()
        content = (pages[0].get("content") or {}).get("rendered") or ""
    except (ValueError, IndexError, KeyError, TypeError, AttributeError) as exc:
        raise SourceError(f"site: the WordPress API answer changed ({exc})") from exc
    openings = find_openings(content, spec["url"])
    if openings is None:
        raise SourceError("site: no recognisable 'Current openings' section -- the page changed")
    return openings
