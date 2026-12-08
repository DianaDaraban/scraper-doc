"""The unified model: sources, their contract, how run() combines them, the location rule."""

from datetime import date

import pytest

from scraper import anofm, api, company as company_validation, job_validator, main, sources
from scraper.validate import CanaryError

CAREERS = "https://firma.example.ro/cariere/"
REAL_FETCH_JOBS = anofm.fetch_jobs  # captured before the conftest fixture replaces it
ANOFM_URL = anofm.JOB_URL


class FakeResp:
    def __init__(self, text="", status=200, data=None):
        self.text, self.status_code, self._data = text, status, data

    def json(self):
        if self._data is None:
            raise ValueError("not json")
        return self._data


# ---------- persistent ----------

ROLES = [{"title": "Inginer geotehnist", "evidence": "ingineriei civile și geotehnice"},
         {"title": "Operator", "evidence": "operatorii"}]


def page(monkeypatch, html, status=200):
    monkeypatch.setattr(sources.fetch, "get", lambda url, label="": FakeResp(html, status))


def test_persistent_roles_found_get_fragment_urls(monkeypatch):
    page(monkeypatch, "<p>Încurajăm profesioniștii în domeniul ingineriei civile si geotehnice "
                      "cât și pe operatorii să depună CV-uri</p>")
    jobs = sources.persistent_jobs({"url": "https://x.ro/echipa", "roles": ROLES})
    assert [j["url"] for j in jobs] == ["https://x.ro/echipa#inginer-geotehnist", "https://x.ro/echipa#operator"]


def test_persistent_role_whose_phrase_is_gone_is_dropped(monkeypatch):
    page(monkeypatch, "<p>Căutăm operatorii harnici.</p>")
    assert [j["title"] for j in sources.persistent_jobs({"url": "https://x.ro/e", "roles": ROLES})] == ["Operator"]


def test_persistent_page_without_any_phrase_is_an_error_not_zero(monkeypatch):
    page(monkeypatch, "<p>Pagina a fost refăcută.</p>")
    with pytest.raises(sources.SourceError):
        sources.persistent_jobs({"url": "https://x.ro/e", "roles": ROLES})


def test_persistent_http_error_is_an_error(monkeypatch):
    page(monkeypatch, "", status=503)
    with pytest.raises(sources.SourceError):
        sources.persistent_jobs({"url": "https://x.ro/e", "roles": ROLES})


# ---------- platform ----------

SEL = {"jobArticle": [".job"], "jobTitle": ["h2"], "jobMeta": ["p"]}


def test_platform_page_of_another_company_is_refused(monkeypatch):
    monkeypatch.setitem(sources.company, "brand", "AGROTEX")
    page(monkeypatch, "<h1>Alta Firma</h1><div class='job'><h2><a href='/j/1'>Sofer</a></h2></div>")
    with pytest.raises(sources.SourceError, match="does not name the company"):
        sources.platform_jobs({"url": "https://www.ejobs.ro/company/x/1", "selectors": SEL})


def test_platform_empty_marker_means_zero_jobs(monkeypatch):
    monkeypatch.setitem(sources.company, "brand", "AGROTEX")
    page(monkeypatch, "<h1>Agrotex</h1><p>Nu are joburi active momentan</p>")
    spec = {"url": "https://www.ejobs.ro/company/x/1", "selectors": SEL, "emptyMarker": "nu are joburi active"}
    assert sources.platform_jobs(spec) == []


def test_platform_without_cards_or_marker_is_an_error(monkeypatch):
    monkeypatch.setitem(sources.company, "brand", "AGROTEX")
    page(monkeypatch, "<h1>Agrotex</h1><p>layout nou</p>")
    with pytest.raises(sources.SourceError):
        sources.platform_jobs({"url": "https://www.ejobs.ro/company/x/1", "selectors": SEL})


# ---------- anofm ----------

ROW = {"id": 3313947, "employer_tax_code": "27759232", "occupation": "MUNCITOR NECALIFICAT",
       "address_locality_name": "Prahova > MANECIU > MANECIU-UNGURENI", "work_regime_id": 1,
       "job_expiry_date": "2027-03-20", "contact_name": "X", "contact_email": "x@y.ro", "contact_phone": "07"}


def test_anofm_row_becomes_a_job_without_personal_data():
    [job] = anofm.to_jobs([ROW], "27759232", date(2026, 12, 8))
    assert job == {"url": f"{ANOFM_URL}3313947", "title": "MUNCITOR NECALIFICAT", "source": "ANOFM",
                   "location": ["Maneciu-Ungureni"], "workmode": "on-site", "expirationdate": "2027-03-20"}


def test_anofm_expired_and_foreign_rows_are_skipped_and_bucharest_is_normalised():
    rows = [{**ROW, "job_expiry_date": "2026-01-01"}, {**ROW, "employer_tax_code": "1"},
            {**ROW, "id": 2, "address_locality_name": "Bucuresti > BUCURESTI SECTORUL 1"}]
    [job] = anofm.to_jobs(rows, "27759232", date(2026, 12, 8))
    assert job["location"] == ["București"]


def test_anofm_unreadable_answer_raises(monkeypatch):
    monkeypatch.setattr(anofm.fetch, "get", lambda url, label="": FakeResp("<html>", 200))
    with pytest.raises(anofm.AnofmError):
        REAL_FETCH_JOBS("27759232")


def test_anofm_empty_rows_is_a_valid_zero(monkeypatch):
    monkeypatch.setattr(anofm.fetch, "get",
                        lambda url, label="": FakeResp("", 200, {"statusCode": 200, "rows": [], "total": 0}))
    assert REAL_FETCH_JOBS("2830353") == []


# ---------- location rule ----------

def test_location_rule(monkeypatch):
    monkeypatch.setitem(main.scraper, "defaultLocation", ["Oradea"])
    assert main._location({"location": [], "workmode": "remote"}) is None
    assert main._location({"location": ["Cluj-Napoca"]}) == ["Cluj-Napoca"]
    assert main._location({"location": []}) == ["Oradea"]
    assert main._location({"location": ["Maneciu-Ungureni"], "source": "ANOFM"}) == ["Maneciu-Ungureni"]


def test_location_never_falls_back_to_romania(monkeypatch):
    monkeypatch.setitem(main.scraper, "defaultLocation", [])
    assert main._location({"location": ["Nowhere"]}) is None


# ---------- run(): combining sources ----------

@pytest.fixture
def world(monkeypatch, tmp_path):
    """A fake index that remembers uploads, so the post-scrape check sees real state."""
    monkeypatch.chdir(tmp_path)
    index = {f"{CAREERS}old/", f"{ANOFM_URL}1"}
    log = {"upserts": [], "deleted": []}

    def upsert(jobs):
        log["upserts"].append(jobs)
        index.update(j["url"] for j in jobs)

    def delete(url):
        log["deleted"].append(url)
        index.discard(url)

    monkeypatch.setattr(main, "OWN_URL_PREFIX", CAREERS)
    monkeypatch.setattr(api, "query_solr", lambda cif: {"numFound": len(index), "docs": [{"url": u} for u in index]})
    monkeypatch.setattr(api, "upsert_jobs", upsert)
    monkeypatch.setattr(api, "delete_job_by_url", delete)
    monkeypatch.setattr(api, "upsert_company", lambda doc: None)
    monkeypatch.setattr(job_validator, "validate_by_content",
                        lambda url, **kw: {"url": url, "status": "active", "httpStatus": 200, "title": None, "error": None})
    monkeypatch.setattr(company_validation, "validate_and_get_company",
                        lambda **kw: {"status": "active", "company": "FIRMA SRL", "cif": "12345678", "address": ""})
    monkeypatch.setitem(main.scraper, "staleJobDeletion", True)
    monkeypatch.setitem(main.scraper, "postScrapeCheck", True)
    monkeypatch.setitem(main.scraper, "pipeline", [{"type": "careers"}, {"type": "anofm"}])
    return log


def anofm_returns(monkeypatch, jobs=None, error=None):
    def fake(cif, today=None):
        if error:
            raise anofm.AnofmError(error)
        return jobs or []
    monkeypatch.setattr(anofm, "fetch_jobs", fake)


def test_both_sources_work_and_each_deletes_only_its_own_stale_jobs(monkeypatch, world):
    monkeypatch.setattr(main, "scrape_careers", lambda: [{"url": f"{CAREERS}new/", "title": "Sudor"}])
    anofm_returns(monkeypatch, [{"url": f"{ANOFM_URL}2", "title": "Operator", "source": "ANOFM"}])
    assert main.run() == 2
    assert sorted(world["deleted"]) == sorted([f"{ANOFM_URL}1", f"{CAREERS}old/"])


def test_failed_careers_page_still_uploads_anofm_deletes_nothing_of_its_own_and_fails(monkeypatch, world):
    monkeypatch.setattr(main, "scrape_careers", lambda: [])  # broken page
    anofm_returns(monkeypatch, [{"url": f"{ANOFM_URL}2", "title": "Operator", "source": "ANOFM"}])
    with pytest.raises(CanaryError, match="careers"):
        main.run()
    assert world["upserts"][0][0]["url"] == f"{ANOFM_URL}2"
    assert f"{CAREERS}old/" not in world["deleted"]       # the careers source failed: its jobs stay
    assert world["deleted"] == [f"{ANOFM_URL}1"]           # ANOFM worked: its expired job goes


def test_unreadable_anofm_keeps_anofm_jobs_and_uploads_the_careers_jobs(monkeypatch, world):
    monkeypatch.setattr(main, "scrape_careers", lambda: [{"url": f"{CAREERS}new/", "title": "Sudor"}])
    anofm_returns(monkeypatch, error="HTTP 502")
    with pytest.raises(CanaryError, match="anofm"):
        main.run()
    assert world["deleted"] == [f"{CAREERS}old/"]


def test_every_source_failing_writes_nothing(monkeypatch, world):
    monkeypatch.setattr(main, "scrape_careers", lambda: [])
    anofm_returns(monkeypatch, error="down")
    with pytest.raises(CanaryError, match="every source failed"):
        main.run()
    assert world["upserts"] == [] and world["deleted"] == []


def test_anofm_only_with_zero_postings_is_valid_and_cleans_up(monkeypatch, world):
    monkeypatch.setitem(main.scraper, "pipeline", [{"type": "anofm"}])
    anofm_returns(monkeypatch, [])
    assert main.run() == 0
    assert world["deleted"] == [f"{ANOFM_URL}1"] and world["upserts"] == []


def test_post_scrape_check_fails_when_the_index_does_not_show_the_upload(monkeypatch, world):
    monkeypatch.setattr(main, "scrape_careers", lambda: [{"url": f"{CAREERS}new/", "title": "Sudor"}])
    anofm_returns(monkeypatch, [])
    monkeypatch.setattr(api, "upsert_jobs", lambda jobs: None)  # API swallowed the upload
    with pytest.raises(RuntimeError, match="post-scrape check"):
        main.run()
