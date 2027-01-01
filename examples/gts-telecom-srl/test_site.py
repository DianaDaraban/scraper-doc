"""GTS Telecom careers pages (ported from the previous scraper's tests; ANOFM and the
180-day rule are gone)."""

import pytest

from scraper import site
from scraper.sources import SourceError

LIST_URL = "https://www.gts.ro/ro/roluri-disponibile"
J1 = "https://www.gts.ro/ro/jobs/senior-network-security-delivery-engineer"
J2 = "https://www.gts.ro/ro/jobs/linux-system-administrator"

LIST = f"""<table>
<tr><td><a href="/ro/jobs/senior-network-security-delivery-engineer">Senior Network &amp; Security Delivery Engineer</a></td>
<td><a href="/ro/jobs/senior-network-security-delivery-engineer">Aplică acum</a></td></tr>
<tr><td><a href="{J2}">Linux System Administrator</a></td><td><a href="{J2}">Aplică acum</a></td></tr>
</table><a href="/ro/contact">Contact</a>"""

SITE_PAGE = """<html><head>
<script type="application/ld+json">{"@context":"https://schema.org","@graph":[
{"@type":"WebPage","name":"x"},
{"@type":"JobPosting","title":"Senior Network &amp;amp; Security Delivery Engineer",
"datePosted":"2021-01-20T10:06:58+0200","validThrough":"2022-12-31",
"jobLocation":{"@type":"Place","address":{"@type":"PostalAddress","addressLocality":"Bucuresti"}}}
]}</script></head><body>...</body></html>"""


class Resp:
    def __init__(self, text="", status=200):
        self.text, self.status_code = text, status


def routes(mapping):
    return lambda url, label="": mapping.get(url, Resp(LIST))


def test_links_relative_or_absolute_once_each():
    assert site.job_links(LIST) == [J1, J2]


def test_clean_location():
    assert site.clean_location("Municipiul București > Sector 5 > BUCURESTI SECTORUL 5") == "București"
    assert site.clean_location("Bucuresti") == "București"
    assert site.clean_location("CLUJ-NAPOCA") == "Cluj-Napoca"


def test_old_job_is_kept_with_a_decoded_title():
    job = site.parse_job(J1, SITE_PAGE)  # datePosted 2021: no 180-day rule any more
    assert job == {"url": J1, "title": "Senior Network & Security Delivery Engineer",
                   "workmode": "on-site", "location": ["București"]}


def test_telecommute_is_remote():
    page = SITE_PAGE.replace('"datePosted"', '"jobLocationType":"TELECOMMUTE","datePosted"')
    assert site.parse_job(J1, page)["workmode"] == "remote"


def test_job_page_without_jobposting_is_an_error():
    with pytest.raises(SourceError):
        site.parse_job(J1, "<html>redesign</html>")


def test_fetch_jobs_reads_every_role(monkeypatch):
    monkeypatch.setattr(site.fetch, "get", routes({J1: Resp(SITE_PAGE), J2: Resp(SITE_PAGE)}))
    assert [j["url"] for j in site.fetch_jobs({"url": LIST_URL})] == [J1, J2]


def test_a_taken_down_job_page_is_skipped(monkeypatch):
    monkeypatch.setattr(site.fetch, "get", routes({J1: Resp(SITE_PAGE), J2: Resp(status=403)}))
    assert [j["url"] for j in site.fetch_jobs({"url": LIST_URL})] == [J1]


def test_every_job_page_blocked_is_an_error_not_zero_jobs(monkeypatch):
    monkeypatch.setattr(site.fetch, "get", routes({J1: Resp(status=403), J2: Resp(status=403)}))
    with pytest.raises(SourceError, match="blocked"):
        site.fetch_jobs({"url": LIST_URL})


def test_list_page_without_links_is_an_error(monkeypatch):
    monkeypatch.setattr(site.fetch, "get", lambda url, label="": Resp("<html>redesign</html>"))
    with pytest.raises(SourceError):
        site.fetch_jobs({"url": LIST_URL})


def test_no_personal_data_in_jobs(monkeypatch):
    page = SITE_PAGE.replace("...", "office@gts.ro 0312200200")
    monkeypatch.setattr(site.fetch, "get", routes({J1: Resp(page), J2: Resp(page)}))
    text = repr(site.fetch_jobs({"url": LIST_URL}))
    assert "@gts.ro" not in text and "0312200200" not in text
