"""TAROM careers page: internal recruitments as PDFs, kept only until their deadline."""

from datetime import date
from pathlib import Path

import pytest

from scraper import site
from scraper.sources import SourceError

CAREERS = "https://www.tarom.ro/despre-noi/compania-tarom/cariere"
PDF1 = "https://new-api.tarom.ro/assets/pdf/anunt-recrutare-economist-df.pdf"
PDF2 = "https://new-api.tarom.ro/assets/pdf/anunt-recrutare-economist-2-posturi-df.pdf"
FIX = Path(__file__).resolve().parent / "fixtures"
OPEN_PDF = (FIX / "tarom-open.pdf").read_bytes()          # "... până la data de 14 ianuarie 2027 inclusiv"
NO_DEADLINE_PDF = (FIX / "tarom-nodeadline.pdf").read_bytes()

PAGE = f"""<html><body><h2>Cariere</h2>
<a href="{PDF1}">Anunț de recrutare internă - 1 post - Economist</a>
<a href="{PDF2}">Anunț de recrutare internă - 2 posturi - Economist</a>
<a href="{PDF1}">Anunț de recrutare internă - 1 post - Economist</a>
<a href="https://new-api.tarom.ro/assets/media/2025/01/Anexa-1c-Cerere-participare-selectie.pdf">Cerere de participare la sesiunile de selecție</a>
<a href="https://new-api.tarom.ro/assets/media/2025/01/Anexa-2-Acord.pdf">Acordul pentru prelucrarea datelor cu caracter personal</a>
<a href="https://www.tarom.ro/anunt-de-selectie-oug109-2011">Anunț de selecție OUG 109/2011</a>
</body></html>"""


class Resp:
    def __init__(self, text="", status=200, content=b""):
        self.text, self.status_code, self.content = text, status, content


def routes(mapping):
    return lambda url, label="": mapping.get(url, Resp(PAGE))


def test_only_recruitment_announcements_without_forms_or_director_selection():
    assert [u for u, _ in site.find_announcements(PAGE, CAREERS)] == [PDF1, PDF2]


def test_title_from_the_link_text():
    assert site.title_from("Anunț de recrutare internă - 2 posturi - Economist") == "Economist"


@pytest.mark.parametrize("text, expected", [
    ("Dosarele se depun până la data de 14 ianuarie 2027 inclusiv", date(2027, 1, 14)),
    ("se depun pana la data de 3 martie 2027", date(2027, 3, 3)),
    ("se depun pân? la data de 14.01.2027", date(2027, 1, 14)),
    ("fara termen", None),
])
def test_deadline_in_the_announcement(text, expected):
    assert site.deadline_in(text) == expected


def test_reads_a_real_pdf():
    assert site.deadline_in(site.pdf_text(OPEN_PDF)) == date(2027, 1, 14)


def test_open_announcements_are_jobs_until_their_deadline(monkeypatch):
    monkeypatch.setattr(site.fetch, "get", routes({PDF1: Resp(content=OPEN_PDF), PDF2: Resp(content=OPEN_PDF)}))
    jobs = site.fetch_jobs({"url": CAREERS}, today=date(2027, 1, 14))
    assert [j["url"] for j in jobs] == [PDF1, PDF2]
    assert jobs[0] == {"url": PDF1, "title": "Economist", "location": ["Otopeni"], "workmode": "on-site",
                       "expirationdate": "2027-01-14T23:59:59.000Z"}


def test_after_the_deadline_the_announcement_is_no_longer_a_job(monkeypatch):
    monkeypatch.setattr(site.fetch, "get", routes({PDF1: Resp(content=OPEN_PDF), PDF2: Resp(content=OPEN_PDF)}))
    assert site.fetch_jobs({"url": CAREERS}, today=date(2027, 1, 15)) == []


def test_a_pdf_without_deadline_is_an_error(monkeypatch):
    monkeypatch.setattr(site.fetch, "get", routes({PDF1: Resp(content=OPEN_PDF), PDF2: Resp(content=NO_DEADLINE_PDF)}))
    with pytest.raises(SourceError, match="deadline"):
        site.fetch_jobs({"url": CAREERS}, today=date(2027, 1, 2))


def test_an_unreadable_pdf_is_an_error(monkeypatch):
    monkeypatch.setattr(site.fetch, "get", routes({PDF1: Resp(content=b"not a pdf"), PDF2: Resp(content=OPEN_PDF)}))
    with pytest.raises(SourceError, match="cannot read"):
        site.fetch_jobs({"url": CAREERS}, today=date(2027, 1, 2))


def test_a_pdf_http_error_is_an_error(monkeypatch):
    monkeypatch.setattr(site.fetch, "get", routes({PDF1: Resp(status=503), PDF2: Resp(content=OPEN_PDF)}))
    with pytest.raises(SourceError):
        site.fetch_jobs({"url": CAREERS}, today=date(2027, 1, 2))


def test_careers_page_without_announcements_is_an_error(monkeypatch):
    monkeypatch.setattr(site.fetch, "get", lambda url, label="": Resp("<html>redesign</html>"))
    with pytest.raises(SourceError):
        site.fetch_jobs({"url": CAREERS})
