"""ANOFM as a job SOURCE: the state employment portal's public postings, by CIF.

Used when a company has no careers page of its own (or none worth reading) and the
general scraper did not pick it up. Same call the individual ANOFM scrapers use:

    GET https://mediere.anofm.ro/api/entity/vw_public_job_posting?rowCount=250&employer_tax_code=<cif>

Only the title, the link and the place are taken (GDPR, guide 16). The posting also carries a
contact name, e-mail and phone: they are never read into a job.

Unlike ``main.search_anofm`` (a best-effort add-on that returns [] on any error), ``fetch_jobs``
RAISES when the answer is not a well-formed ANOFM answer. In ANOFM-only mode an empty list is a real
answer (the postings expired) and leads to deleting our stale jobs, so "could not read" must never
look like "zero postings".
"""

from __future__ import annotations

import logging
from datetime import date

from . import fetch

log = logging.getLogger(__name__)

URL = "https://mediere.anofm.ro/api/entity/vw_public_job_posting?rowCount=250&employer_tax_code={cif}"
JOB_URL = "https://mediere.anofm.ro/app/module/mediere/job/"

# ANOFM work_regime_id -> peviitor workmode
WORKMODE_BY_REGIME = {
    1: "on-site",  # Sediu
    2: "remote",   # La domiciliu
    3: "remote",   # Telemuncă
    4: "hybrid",   # Hibrid: sediu + telemuncă
    5: "hybrid",   # Hibrid: sediu + la domiciliu
    6: "remote",   # Hibrid: telemuncă + la domiciliu (no office days)
}

# ANOFM writes localities in capitals, without diacritics
LOCALITY_FIXES = {"TARGU JIU": "Târgu Jiu", "IASI": "Iași"}


class AnofmError(RuntimeError):
    """The ANOFM answer could not be read as a list of postings."""


def clean_location(raw: str | None) -> str | None:
    """'Prahova > MANECIU > MANECIU-UNGURENI' -> 'Maneciu-Ungureni'; Bucharest sectors -> 'București'."""
    locality = (raw or "").split(">")[-1].strip()
    if not locality:
        return None
    if locality.upper().startswith("BUCURESTI"):
        return "București"
    return LOCALITY_FIXES.get(locality.upper(), locality.title())


def to_jobs(rows: list, cif: str, today: date | None = None) -> list[dict]:
    """Active postings of this CIF as jobs (url, title, location, workmode, expirationdate)."""
    today = today or date.today()
    jobs = []
    for row in rows:
        if not isinstance(row, dict) or str(row.get("employer_tax_code")) != str(cif):
            continue
        if not row.get("id") or not (row.get("occupation") or "").strip():
            continue
        expiry = row.get("job_expiry_date")
        try:
            if expiry and date.fromisoformat(str(expiry)[:10]) < today:
                continue
        except ValueError:
            expiry = None  # unreadable date: keep the posting, drop the date
        job = {
            "url": f"{JOB_URL}{row['id']}",
            "title": row["occupation"].strip(),
            "source": "ANOFM",
        }
        place = clean_location(row.get("address_locality_name"))
        if place:
            job["location"] = [place]
        workmode = WORKMODE_BY_REGIME.get(row.get("work_regime_id"))
        if workmode:
            job["workmode"] = workmode
        if expiry:
            job["expirationdate"] = str(expiry)[:10]
        jobs.append(job)
    return jobs


def fetch_jobs(cif: str, today: date | None = None) -> list[dict]:
    resp = fetch.get(URL.format(cif=cif), label="anofm")
    if resp.status_code != 200:
        raise AnofmError(f"ANOFM answered HTTP {resp.status_code}")
    try:
        body = resp.json()
    except ValueError as exc:
        raise AnofmError("ANOFM answer is not JSON") from exc
    rows = body.get("rows") if isinstance(body, dict) else None
    if body.get("statusCode") != 200 or not isinstance(rows, list):
        raise AnofmError("ANOFM answer has no rows list")
    jobs = to_jobs(rows, cif, today)
    log.info("ANOFM: %d row(s), %d active posting(s)", len(rows), len(jobs))
    return jobs
