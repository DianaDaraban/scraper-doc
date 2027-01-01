"""E-VORTECH careers page (ported from the previous scraper's tests; the 180-day rule is gone)."""

import pytest

from scraper import site
from scraper.sources import SourceError

CAREERS = "https://www.e-vortech.com/career"

PAGE = """<html><body><nav><h3>Navigare</h3></nav><h2>Poziții deschise</h2><section>
<div><h3 class="font-display">Dealer Live Casino</h3><p>Studio Live·București·Full-time, ture (24/7)</p>
<a href="/cdn-cgi/l/email-protection#abc">Aplică</a></div>
<div><h3 class="font-display">Team Lead Dealeri</h3><p>Studio Live·București·Full-time</p>
<a href="/cdn-cgi/l/email-protection#def">Aplică</a></div>
<div><h3 class="font-display">IT Operations Support</h3><p>IT·Cluj-Napoca·Full-time</p>
<a href="/cdn-cgi/l/email-protection#123">Aplică</a></div>
</section><footer><h3>Contact</h3></footer></html>"""


class Resp:
    def __init__(self, text, status=200):
        self.text, self.status_code = text, status


def test_every_role_of_the_section_with_the_same_urls():
    jobs = site.find_jobs(PAGE, CAREERS)
    assert [j["url"] for j in jobs] == [
        f"{CAREERS}#dealer-live-casino",
        f"{CAREERS}#team-lead-dealeri",
        f"{CAREERS}#it-operations-support",
    ]


def test_menu_and_footer_headings_are_not_roles():
    titles = [j["title"] for j in site.find_jobs(PAGE, CAREERS)]
    assert "Navigare" not in titles and "Contact" not in titles


def test_a_new_role_is_picked_up_without_changing_the_code():
    page = PAGE.replace("</section>", "<div><h3>Casino Host</h3><p>Studio·București</p></div></section>")
    assert f"{CAREERS}#casino-host" in [j["url"] for j in site.find_jobs(page, CAREERS)]


def test_city_comes_from_the_role_line():
    jobs = site.find_jobs(PAGE, CAREERS)
    assert jobs[0]["location"] == ["București"]
    assert jobs[2]["location"] == ["Cluj-Napoca"]
    assert all(j["workmode"] == "on-site" for j in jobs)


def test_the_role_line_city_wins_over_a_city_in_the_description():
    page = PAGE.replace("<p>IT·Cluj-Napoca·Full-time</p>", "<p>IT·Cluj-Napoca·Full-time</p><p>Deplasari la Arad.</p>")
    assert site.find_jobs(page, CAREERS)[2]["location"] == ["Cluj-Napoca"]


def test_no_email_link_is_read():
    assert "email-protection" not in repr(site.find_jobs(PAGE, CAREERS))


def test_slug_strips_diacritics():
    assert site.slugify("Șef Tură Dealeri") == "sef-tura-dealeri"


def test_missing_section_is_an_error(monkeypatch):
    monkeypatch.setattr(site.fetch, "get", lambda url, label="": Resp("<html>redesign</html>"))
    with pytest.raises(SourceError):
        site.fetch_jobs({"url": CAREERS})


def test_empty_section_is_an_error_not_zero_jobs(monkeypatch):
    monkeypatch.setattr(site.fetch, "get", lambda url, label="": Resp("<h2>Poziții deschise</h2><section></section>"))
    with pytest.raises(SourceError):
        site.fetch_jobs({"url": CAREERS})


def test_fetch_jobs_reads_the_page(monkeypatch):
    monkeypatch.setattr(site.fetch, "get", lambda url, label="": Resp(PAGE))
    assert len(site.fetch_jobs({"url": CAREERS})) == 3


def test_http_error_is_an_error(monkeypatch):
    monkeypatch.setattr(site.fetch, "get", lambda url, label="": Resp("", 503))
    with pytest.raises(SourceError):
        site.fetch_jobs({"url": CAREERS})
