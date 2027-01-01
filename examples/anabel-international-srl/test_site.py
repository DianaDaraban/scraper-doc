"""ANABEL openings (ported from the previous tests/test_openings.py)."""

import re
import unicodedata

import pytest

from scraper import main, site
from scraper.sources import SourceError

PREFIX = "https://anabel-knitwear.com/careers/"

SAMPLE_OPENINGS = """
<h2>Current openings.</h2>
<div class="card"><h4>Linking Operator</h4><p>Oradea, Romania</p>
<p><a href="https://anabel-knitwear.com/contact">Apply now</a></p></div>
<div class="card"><h4>Knitter operator</h4><p>Oradea, Romania</p>
<p><a href="https://anabel-knitwear.com/contact">Apply now</a></p></div>
"""
SAMPLE_HTML = "<html><body><h2>Who We Are</h2><h4>Not a job title</h4>" + SAMPLE_OPENINGS + "</body></html>"


def _old_build_job_url(title):
    """The URL builder production used before: every URL in the index must stay identical."""
    ascii_title = unicodedata.normalize("NFKD", title or "").encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_title.lower()).strip("-")
    return f"{PREFIX}#{slug or 'job'}"


@pytest.mark.parametrize("title", [
    "Linking Operator", "Knitter operator", "Operator Tricotaje", "Sef de schimb",
    "Șef de producție", "Țesător / Operator", "Inginer Mecanic (Mentenanță)",
    "Muncitor necalificat - Oradea", "Coordonator Calitate & Aprovizionare", "", "!!!",
])
def test_opening_url_matches_the_url_production_used_before(title):
    assert site.opening_url(PREFIX, title) == _old_build_job_url(title)


def test_parses_the_openings_section_only():
    jobs = site.find_openings(SAMPLE_HTML, PREFIX)
    assert [j["title"] for j in jobs] == ["Linking Operator", "Knitter operator"]
    assert jobs[0] == {"url": PREFIX + "#linking-operator", "title": "Linking Operator",
                       "workmode": "on-site", "location": ["Oradea"]}


def test_city_comes_from_the_card_text():
    assert site.find_openings("<h2>Current openings</h2><h4>Operator</h4><p>Arad, Romania</p>",
                              PREFIX)[0]["location"] == ["Arad"]


def test_duplicate_titles_become_one_job():
    html = SAMPLE_OPENINGS + "<h4>Linking Operator</h4><p>Oradea, Romania</p>"
    assert len(site.find_openings(html, PREFIX)) == 2


@pytest.mark.parametrize("content", [None, "", "<h4>Operator</h4>", "<h2>Altceva</h2>"])
def test_unrecognised_page_is_none_not_empty(content):
    assert site.find_openings(content, PREFIX) is None


def test_layout_change_with_apply_buttons_but_no_titles_is_none():
    assert site.find_openings("<h2>Current openings</h2><div><a>Apply now</a></div>", PREFIX) is None


def test_genuinely_empty_section_is_an_empty_list():
    assert site.find_openings("<h2>Current openings</h2><p>No openings at the moment.</p>", PREFIX) == []


def test_location_rule_remote_romania_on_site_city_or_seat():
    page = ("<p>Current openings</p><h4>Operator</h4><p>Oradea, Romania</p>"
            "<h4>Contabil</h4><p>Program normal</p><h4>Designer</h4><p>Remote position</p>")
    jobs = {j["title"]: main._to_job_model(j, "7024406", "ANABEL") for j in site.find_openings(page, PREFIX)}
    assert jobs["Operator"]["location"] == ["Oradea"]
    assert jobs["Contabil"]["location"] == ["Oradea"]
    assert jobs["Designer"]["location"] == ["România"] and jobs["Designer"]["workmode"] == "remote"


class Resp:
    def __init__(self, payload=None, status=200):
        self._payload, self.status_code, self.text = payload, status, ""

    def json(self):
        if self._payload is None:
            raise ValueError("not JSON")
        return self._payload


def test_fetch_jobs_reads_the_wordpress_api(monkeypatch):
    monkeypatch.setattr(site.fetch, "get", lambda url, label="": Resp([{"content": {"rendered": SAMPLE_HTML}}]))
    assert len(site.fetch_jobs({"url": PREFIX})) == 2


def test_changed_page_is_an_error(monkeypatch):
    monkeypatch.setattr(site.fetch, "get", lambda url, label="": Resp([{"content": {"rendered": "<h2>New</h2>"}}]))
    with pytest.raises(SourceError, match="Current openings"):
        site.fetch_jobs({"url": PREFIX})


def test_api_error_is_an_error(monkeypatch):
    monkeypatch.setattr(site.fetch, "get", lambda url, label="": Resp(None, 500))
    with pytest.raises(SourceError):
        site.fetch_jobs({"url": PREFIX})


def test_no_page_in_the_api_answer_is_an_error(monkeypatch):
    monkeypatch.setattr(site.fetch, "get", lambda url, label="": Resp([]))
    with pytest.raises(SourceError):
        site.fetch_jobs({"url": PREFIX})
