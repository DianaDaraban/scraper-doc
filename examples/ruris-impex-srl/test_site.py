"""RURIS careers page (ported from the previous scraper's 31 tests; the 180-day rule is gone)."""

import pytest

from scraper import site
from scraper.sources import SourceError

CAREERS = "https://www.ruris.ro/cariere/"

PAGE = """<!doctype html><html><body><section class="bb white pp manuals">
<h2>Cariere</h2><div class="row"><div class="col-md-12 desc">
<p><b data-olk-copy-source="MessageBody">Cariere la RURIS</b><br />&Icirc;ți dorești să faci parte dintr-o echipă care dezvoltă utilaje?</p>
<p>Căutăm colegi noi. Mai jos găsești pozițiile disponibile.</p>
<p><br /><b>Sudor MIG/MAG</b><br /><b>Departament:</b> Producție | <b>Locație:</b> Craiova | <b>Posturi disponibile:</b> 1<br /><b>Responsabilități</b></p>
<ul><li>Execută lucrări de sudură MIG/MAG conform documentației tehnice</li></ul>
<p><b>Vopsitor</b><br /><b>Departament:</b> Producție | <b>Locație:</b> Craiova | <b>Posturi disponibile:</b> 2<br /><b>Responsabilități</b></p>
<ul><li>Prepară vopselele și grundurile conform rețetelor</li></ul>
<p><b><br /></b><br /><b>Consilier V&acirc;nzări Magazin</b><br /><b>Departament:</b> Comercial | <b>Locații:</b> Sibiu (1 post), Oradea (2 posturi)<br /><b>Responsabilități</b></p>
<ul><li>Promovează și vinde produsele RURIS &icirc;n magazin</li></ul>
<p><b>Agent V&acirc;nzări</b><br /><b>Departament:</b> Comercial | <b>Locații:</b> Constanța, Buzău, Bacău, Sibiu, Timișoara<br /><b>Responsabilități</b></p>
<ul><li>Identifică și atrage clienți noi &icirc;n zona alocată</li></ul>
<p>Dacă vrei să faci parte din echipa RURIS, trimite CV-ul la <a href="mailto:cariere@ruris.ro">cariere@ruris.ro</a> sau la <a href="tel:+40735152691">0735 152 691</a>.</p>
</div></div></section></body></html>"""


class Resp:
    def __init__(self, text, status=200):
        self.text, self.status_code = text, status


@pytest.fixture
def jobs():
    return site.find_jobs(PAGE, CAREERS)


def test_clean_text_decodes_entities():
    assert site.clean_text("<b>Consilier V&acirc;nz&acirc;ri</b>") == "Consilier Vânzâri"


def test_strip_accents_and_slugify():
    assert site.strip_accents("Timișoara") == "Timisoara"
    assert site.slugify("Sudor MIG/MAG") == "sudor-mig-mag"


def test_normalize_locality():
    assert site.normalize_locality("Constanta") == "Constanța"
    assert site.normalize_locality("Buzau") == "Buzău"


def test_parse_localities_drops_counts():
    assert site.parse_localities("Sibiu (1 post), Oradea (2 posturi)") == ["Sibiu", "Oradea"]


def test_four_postings_with_their_titles(jobs):
    assert [j["title"] for j in jobs] == [
        "Sudor MIG/MAG", "Vopsitor", "Consilier Vânzări Magazin", "Agent Vânzări"]


def test_locations_one_two_and_five_cities(jobs):
    assert jobs[0]["location"] == ["Craiova"]
    assert jobs[1]["location"] == ["Craiova"]
    assert jobs[2]["location"] == ["Sibiu", "Oradea"]
    assert jobs[3]["location"] == ["Constanța", "Buzău", "Bacău", "Sibiu", "Timișoara"]


def test_same_urls_as_the_previous_scraper(jobs):
    assert [j["url"] for j in jobs] == [
        f"{CAREERS}#sudor-mig-mag",
        f"{CAREERS}#vopsitor",
        f"{CAREERS}#consilier-vanzari-magazin",
        f"{CAREERS}#agent-vanzari",
    ]
    assert all(j["workmode"] == "on-site" for j in jobs)


def test_no_personal_data_in_any_job(jobs):
    text = repr(jobs)
    assert "@" not in text and "0735" not in text


def test_intro_is_not_a_job(jobs):
    assert not any("Cariere la RURIS" in j["title"] for j in jobs)


def test_posting_without_locality_is_skipped():
    page = PAGE.replace("<b>Locație:</b> Craiova", "<b>Locație:</b> ")
    assert len(site.find_jobs(page, CAREERS)) == 2


def test_empty_page_has_no_postings():
    assert site.find_jobs("<html><body></body></html>", CAREERS) == []


def test_fetch_jobs_reads_the_page_with_the_browser_user_agent(monkeypatch):
    seen = {}

    def get(url, label="", headers=None):
        seen["ua"] = (headers or {}).get("User-Agent", "")
        return Resp(PAGE)

    monkeypatch.setattr(site.fetch, "get", get)
    assert len(site.fetch_jobs({"url": CAREERS})) == 4
    assert seen["ua"].startswith("Mozilla/5.0")


def test_a_403_is_retried_then_the_page_is_read(monkeypatch):
    answers = [Resp("", 403), Resp("", 403), Resp(PAGE)]
    pauses = []
    monkeypatch.setattr(site.fetch, "get", lambda url, label="", headers=None: answers.pop(0))
    monkeypatch.setattr(site, "_sleep", pauses.append)
    assert len(site.fetch_jobs({"url": CAREERS})) == 4
    assert pauses == [15, 30]


def test_403_on_every_attempt_is_an_error_not_zero_jobs(monkeypatch):
    calls = []

    def get(url, label="", headers=None):
        calls.append(url)
        return Resp("", 403)

    monkeypatch.setattr(site.fetch, "get", get)
    monkeypatch.setattr(site, "_sleep", lambda s: None)
    with pytest.raises(SourceError, match="403"):
        site.fetch_jobs({"url": CAREERS})
    assert len(calls) == 5


def test_other_http_errors_are_not_retried_here(monkeypatch):
    calls = []

    def get(url, label="", headers=None):
        calls.append(url)
        return Resp("", 404)

    monkeypatch.setattr(site.fetch, "get", get)
    with pytest.raises(SourceError):
        site.fetch_jobs({"url": CAREERS})
    assert len(calls) == 1


def test_changed_page_is_an_error_not_zero_jobs(monkeypatch):
    monkeypatch.setattr(site.fetch, "get", lambda url, label="", headers=None: Resp("<html>redesign</html>"))
    with pytest.raises(SourceError):
        site.fetch_jobs({"url": CAREERS})
