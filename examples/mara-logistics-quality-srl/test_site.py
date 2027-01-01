"""MARA Logistics careers tabs (ported from the previous scraper's tests)."""

import pytest

from scraper import site
from scraper.sources import SourceError

CAREERS = "https://maralogistics.ro/pozitii-disponibile/"

CONTENT = """
<div class="elementor-tabs-wrapper" role="tablist">
  <div id="elementor-tab-title-7621" class="elementor-tab-title elementor-tab-desktop-title" aria-selected="true" data-tab="1">Referent Customer</div>
  <div id="elementor-tab-title-7622" class="elementor-tab-title elementor-tab-desktop-title" data-tab="2"><span>Sofer &amp; curier</span></div>
</div>
<div id="elementor-tab-title-7621" class="elementor-tab-title elementor-tab-mobile-title" data-tab="1">Referent Customer</div>
"""


class Resp:
    def __init__(self, payload=None, status=200, text=""):
        self._payload, self.status_code, self.text = payload, status, text

    def json(self):
        if self._payload is None:
            raise ValueError("not JSON")
        return self._payload


def test_desktop_tabs_only_with_clean_titles_and_the_same_urls():
    jobs = site.find_jobs(CONTENT, CAREERS)
    assert [(j["url"], j["title"]) for j in jobs] == [
        (f"{CAREERS}#elementor-tab-title-7621", "Referent Customer"),
        (f"{CAREERS}#elementor-tab-title-7622", "Sofer & curier"),
    ]
    assert all(j["workmode"] == "on-site" for j in jobs)


def test_no_tabs_means_no_jobs():
    assert site.find_jobs("<p>Nu avem pozitii deschise</p>", CAREERS) == []


def test_fetch_jobs_reads_the_wordpress_api(monkeypatch):
    seen = []

    def get(url, label=""):
        seen.append(url)
        return Resp({"content": {"rendered": CONTENT}})

    monkeypatch.setattr(site.fetch, "get", get)
    assert len(site.fetch_jobs({"url": CAREERS})) == 2
    assert seen == [site.PAGE_API_URL]


def test_changed_page_is_an_error_not_zero_jobs(monkeypatch):
    monkeypatch.setattr(site.fetch, "get", lambda url, label="": Resp({"content": {"rendered": "<p>redesign</p>"}}))
    with pytest.raises(SourceError):
        site.fetch_jobs({"url": CAREERS})


def test_changed_api_answer_is_an_error(monkeypatch):
    monkeypatch.setattr(site.fetch, "get", lambda url, label="": Resp({"unexpected": True}))
    with pytest.raises(SourceError):
        site.fetch_jobs({"url": CAREERS})


def test_http_error_is_an_error(monkeypatch):
    monkeypatch.setattr(site.fetch, "get", lambda url, label="": Resp(None, 503))
    with pytest.raises(SourceError):
        site.fetch_jobs({"url": CAREERS})
