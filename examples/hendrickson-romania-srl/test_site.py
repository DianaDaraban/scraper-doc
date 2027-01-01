"""Hendrickson Romania careers table (ported from the previous tests; ANOFM is gone)."""

import pytest

from scraper import site
from scraper.sources import SourceError

PAGE_URL = "https://www.hendrickson-intl.com/en-eu/work-for-us/europe-job-pages/work-for-us-romania"
SAP = "https://www.hendrickson-intl.com/en-eu/resources/literature/eu-jobs/ro-sap-business-analyst-sibiu-romania"

PAGE = f"""<table><tr><th>Location</th><th>Position</th><th>Description</th></tr>
<tr><td>Sibiu, Romania</td><td>SAP Business Analyst</td><td><a href="/en-eu/resources/literature/eu-jobs/ro-sap-business-analyst-sibiu-romania">Download</a></td></tr>
<!-- <tr><td>Sibiu, Romania</td><td>Old job</td><td><a href="/en-eu/old">x</a></td></tr> -->
<tr><td>Wroclaw, Poland</td><td>Other</td><td><a href="/en-eu/pl">x</a></td></tr>
<tr><td>Sibiu, Romania</td><td>722312 - OPERATOR MASINI</td><td></td></tr>
</table>"""


class Resp:
    def __init__(self, text="", status=200):
        self.text, self.status_code = text, status


def test_only_active_romanian_rows_with_the_same_url():
    jobs = site.find_jobs(PAGE, PAGE_URL)
    assert jobs[0] == {"url": SAP, "title": "SAP Business Analyst", "workmode": "on-site", "location": ["Sibiu"]}
    assert [j["title"] for j in jobs] == ["SAP Business Analyst", "OPERATOR MASINI"]


def test_a_row_without_link_uses_the_page_and_drops_the_cor_code():
    assert site.find_jobs(PAGE, PAGE_URL)[1]["url"] == PAGE_URL


def test_commented_rows_are_not_jobs():
    assert "Old job" not in [j["title"] for j in site.find_jobs(PAGE, PAGE_URL)]


def test_a_table_without_romania_is_a_clear_zero():
    assert site.find_jobs("<table><tr><td>Wroclaw, Poland</td><td>Other</td></tr></table>", PAGE_URL) == []


def test_no_table_is_none():
    assert site.find_jobs("<html>redesign</html>", PAGE_URL) is None


def test_fetch_jobs(monkeypatch):
    monkeypatch.setattr(site.fetch, "get", lambda url, label="": Resp(PAGE))
    assert len(site.fetch_jobs({"url": PAGE_URL})) == 2


def test_changed_page_is_an_error(monkeypatch):
    monkeypatch.setattr(site.fetch, "get", lambda url, label="": Resp("<html>redesign</html>"))
    with pytest.raises(SourceError):
        site.fetch_jobs({"url": PAGE_URL})


def test_http_error_is_an_error(monkeypatch):
    monkeypatch.setattr(site.fetch, "get", lambda url, label="": Resp("", 503))
    with pytest.raises(SourceError):
        site.fetch_jobs({"url": PAGE_URL})
