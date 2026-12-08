"""Job SOURCES: one scraper = a list of sources, chosen in config/scraper.json -> "pipeline".

    "pipeline": [
      {"type": "careers"},                                   # own careers page with job cards
      {"type": "persistent", "url": "...", "roles": [...]},  # page that asks for CVs, roles in its text
      {"type": "platform", "url": "...", "selectors": {...}},# company page on eJobs/BestJobs... (human decision)
      {"type": "anofm"}                                      # state employment portal, by CIF
    ]

Every source follows ONE contract:
  * returns the list of jobs it found;
  * returns [] only when the source clearly says "zero jobs";
  * RAISES SourceError when the page / API is no longer recognised. Unrecognised is never "zero".
Every source also owns a URL prefix: stale-job deletion for a source only touches URLs under its
prefix, and only when that source succeeded in this run.

No "pipeline" key = careers page + ANOFM.
"""

from __future__ import annotations

import logging
import re
import unicodedata
from dataclasses import dataclass, field

from bs4 import BeautifulSoup

from . import anofm, fetch
from .config import company, scraper
from .parse import parse_listing, slugify

log = logging.getLogger(__name__)

DEFAULT_PIPELINE = [{"type": "careers"}, {"type": "anofm"}]


class SourceError(RuntimeError):
    """A source could not be read as it was configured: nothing from it is uploaded or deleted."""


@dataclass
class SourceResult:
    kind: str
    prefix: str
    jobs: list = field(default_factory=list)
    error: str = ""

    @property
    def ok(self) -> bool:
        return not self.error


def pipeline() -> list[dict]:
    return scraper.get("pipeline") or DEFAULT_PIPELINE


# ---------- helpers ----------

def normalize(text: str) -> str:
    """Lowercase, no diacritics, single spaces: for comparing page text with stored evidence."""
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", text).strip().lower()


def page_text(html: str) -> str:
    soup = BeautifulSoup(html or "", "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    return normalize(soup.get_text(" "))


def _get_html(url: str, label: str) -> str:
    resp = fetch.get(url, label=label)
    if resp.status_code != 200:
        raise SourceError(f"{label}: HTTP {resp.status_code} for {url}")
    return resp.text


# ---------- persistent roles ----------

def persistent_jobs(spec: dict) -> list[dict]:
    """Roles named in the page's text (no job cards). Each role keeps its evidence: the exact
    phrase from the page. A role whose evidence is gone is dropped (it becomes stale). When NO
    evidence is left at all, the page changed: SourceError, nothing deleted."""
    url = spec["url"]
    text = page_text(_get_html(url, "persistent"))
    roles = spec.get("roles") or []
    if not roles:
        raise SourceError("persistent source has no roles configured")
    found = [r for r in roles if normalize(r.get("evidence", "")) in text]
    if not found:
        raise SourceError(f"persistent: none of the {len(roles)} role phrase(s) is on {url} any more")
    return [{"url": f"{url}#{slugify(r['title']) or 'job'}", "title": r["title"],
             **({"workmode": r["workmode"]} if r.get("workmode") else {})}
            for r in found]


# ---------- platform page ----------

def _company_words() -> list[str]:
    name = normalize(company.get("brand") or company.get("company") or "")
    name = re.sub(r"\b(s\.?r\.?l\.?|s\.?a\.?|srl|sa)\b", " ", name)
    return [w for w in re.findall(r"[a-z0-9]+", name) if len(w) > 2]


def platform_jobs(spec: dict) -> list[dict]:
    """Job cards of the company's page on a platform. Guard: the page must name the company,
    otherwise it may be another company's listing."""
    url = spec["url"]
    html = _get_html(url, "platform")
    text = page_text(html)
    missing = [w for w in _company_words() if w not in text]
    if missing:
        raise SourceError(f"platform: page does not name the company (missing: {', '.join(missing)})")
    items = parse_listing(html, spec.get("selectors"))
    marker = normalize(spec.get("emptyMarker", ""))
    if not items and marker and marker in text:
        return []  # the platform itself says the company has no jobs right now
    if not items:
        raise SourceError("platform: no job card recognised and no 'no jobs' text found")
    return [{**i, "source": spec.get("name", "platform")} for i in items]


# ---------- runner ----------

def _prefix(spec: dict, careers_prefix: str) -> str:
    kind = spec.get("type", "")
    if kind == "careers":
        return careers_prefix
    if kind == "anofm":
        return anofm.JOB_URL
    return spec.get("ownPrefix") or spec.get("url", "")


def run_sources(cif: str, careers_runner, careers_prefix: str) -> list[SourceResult]:
    """Run every source; a failing source is recorded, never fatal for the others."""
    results = []
    for spec in pipeline():
        kind = spec.get("type", "")
        try:
            if kind == "careers":
                jobs = careers_runner()
                if not jobs and not spec.get("allowEmpty"):
                    raise SourceError("careers: 0 jobs (a broken selector is likelier than no jobs)")
            elif kind == "anofm":
                jobs = anofm.fetch_jobs(cif)
            elif kind == "persistent":
                jobs = persistent_jobs(spec)
            elif kind == "platform":
                jobs = platform_jobs(spec)
            else:
                raise SourceError(f"unknown source type {kind!r}")
            results.append(SourceResult(kind, _prefix(spec, careers_prefix), jobs))
            log.info("source %-10s ok: %d job(s)", kind, len(jobs))
        except Exception as exc:  # noqa: BLE001 - one source must not stop the others
            results.append(SourceResult(kind, _prefix(spec, careers_prefix), error=str(exc)))
            log.warning("source %-10s FAILED: %s", kind, exc)
    return results
