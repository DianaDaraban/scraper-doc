"""TAROM (CIF 477647), Otopeni: the careers page https://www.tarom.ro/despre-noi/compania-tarom/cariere

The page links each recruitment announcement as a PDF ("Anunț de recrutare internă - 1 post -
Economist" -> https://new-api.tarom.ro/assets/pdf/anunt-recrutare-economist-df.pdf). Internal
recruitments count (decision 2027-01-01). The OUG 109/2011 selections (directors, board of
administration) are NOT jobs for peviitor and are never read.

The page never says whether an announcement is still open: the deadline is only in the PDF
("până la data de 14 ianuarie 2027 inclusiv"). So each PDF is read and a job is kept only while
its deadline has not passed; the deadline is sent as expirationdate. The PDF's URL is the job URL.
robots.txt (checked 2027-01-01): www.tarom.ro blocks /api/, /_version, /_nuxt/; new-api.tarom.ro
blocks /cp and /api/ -- the careers page and /assets/pdf/ are allowed.

Contract: see scraper/sources.py.
  * no announcement link on the careers page         -> SourceError (the page changed)
  * a PDF that cannot be read, or without a deadline -> SourceError (nothing is deleted)
  * every announcement past its deadline            -> [] (no open recruitment now)
"""

from __future__ import annotations

import html
import io
import re
import unicodedata
from datetime import date, datetime, timezone
from urllib.parse import urljoin

from . import fetch
from .parse import iso_z
from .sources import SourceError

LINK_RE = re.compile(r'<a\b[^>]*href=["\']([^"\']+\.pdf)["\'][^>]*>(.*?)</a>', re.S | re.I)
TAG_RE = re.compile(r"<[^>]+>")
MONTHS = {
    "ianuarie": 1, "februarie": 2, "martie": 3, "aprilie": 4, "mai": 5, "iunie": 6,
    "iulie": 7, "august": 8, "septembrie": 9, "octombrie": 10, "noiembrie": 11, "decembrie": 12,
}
DEADLINE_RE = re.compile(
    r"p\S{0,2}n\S?\s+la\s+data\s+de\s+(\d{1,2})\s*[./ ]\s*(" + "|".join(MONTHS) + r"|\d{1,2})\s*[./ ]\s*(\d{4})")
SEAT = "Otopeni"


def clean_text(fragment: str) -> str:
    return " ".join(html.unescape(TAG_RE.sub(" ", fragment or "")).split())


def plain(text: str) -> str:
    text = unicodedata.normalize("NFKD", text or "")
    return " ".join("".join(c for c in text if not unicodedata.combining(c)).lower().split())


def find_announcements(page: str, page_url: str) -> list[tuple[str, str]]:
    """(pdf url, link text) of every "Anunț de recrutare" link, in order, without duplicates."""
    found, seen = [], set()
    for href, raw in LINK_RE.findall(page):
        text = clean_text(raw)
        if not plain(text).startswith("anunt de recrutare"):
            continue  # application forms, GDPR consent, ... are not jobs
        url = urljoin(page_url, href)
        if url not in seen:
            seen.add(url)
            found.append((url, text))
    return found


def title_from(link_text: str) -> str:
    """'Anunț de recrutare internă - 2 posturi - Economist' -> 'Economist'."""
    parts = [p.strip() for p in re.split(r"\s+[-–]\s+", link_text) if p.strip()]
    return parts[-1] if len(parts) > 1 else link_text.strip()


def deadline_in(text: str) -> date | None:
    m = DEADLINE_RE.search(plain(text))
    if not m:
        return None
    day, month, year = m.groups()
    month_no = MONTHS.get(month) or int(month)
    try:
        return date(int(year), month_no, int(day))
    except ValueError:
        return None


def pdf_text(data: bytes) -> str:
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(data))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def fetch_jobs(spec: dict, today: date | None = None) -> list[dict]:
    today = today or date.today()
    resp = fetch.get(spec["url"], label="site")
    if resp.status_code != 200:
        raise SourceError(f"site: HTTP {resp.status_code} for the TAROM careers page")
    announcements = find_announcements(resp.text, spec["url"])
    if not announcements:
        raise SourceError("site: no 'Anunț de recrutare' link on the TAROM careers page -- the page changed")
    jobs = []
    for url, text in announcements:
        pdf = fetch.get(url, label="site")
        if pdf.status_code != 200:
            raise SourceError(f"site: HTTP {pdf.status_code} for {url}")
        try:
            body = pdf_text(pdf.content)
        except Exception as exc:  # noqa: BLE001 - any unreadable PDF is the same problem
            raise SourceError(f"site: cannot read the PDF {url} ({exc})") from exc
        deadline = deadline_in(body)
        if deadline is None:
            raise SourceError(f"site: no 'până la data de ...' deadline in {url}")
        if deadline < today:
            continue  # closed: it drops out, and stale deletion removes it from the index
        jobs.append({
            "url": url,
            "title": title_from(text),
            "location": [SEAT],
            "workmode": "on-site",
            "expirationdate": iso_z(datetime(deadline.year, deadline.month, deadline.day,
                                             23, 59, 59, tzinfo=timezone.utc)),
        })
    return jobs
