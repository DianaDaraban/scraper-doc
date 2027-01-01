"""DSV GBS jobs on dsv.com: only the ones clearly marked GBS / Shared Service Center."""

import pytest

from scraper import site
from scraper.sources import SourceError

SEARCH = "https://www.dsv.com/en/careers/job-search?query=&location=Romania"
V2 = "https://www.dsv.com/en/careers/job-search/joboffer/v2/"
AI_NOTE = "<p>At DSV GBS, we do not use AI to assess or select candidates.</p>"

LIST = f"""
<a href="/en/careers/job-search/joboffer/v2/customs-assistant-gbs-customs-m-f-d-bucuresti-136168-en_GB">x</a>
<a href="/en/careers/job-search/joboffer/v2/customs-assistant-gbs-customs-m-f-d-bucuresti-136168-en_GB">dup</a>
<a href="/en/careers/job-search/joboffer/v2/business-support-assistant-road-bucuresti-136267-en_GB">y</a>
<a href="/en/careers/other-page">no</a>
"""

GBS_PAGE = f"""<html><head><title>Customs Assistant, GBS Customs (M/F/D), Bucuresti, RO | DSV</title>
<script>var x = "fully remote";</script></head><body>
<h1>Customs Assistant, GBS Customs (M/F/D)</h1><p>Bucuresti, Bucuresti, RO, 020335</p>
<p>Cooperate with stakeholders across the DSV International Shared Service Center.</p>
<ul><li>Hybrid mode: 3 days in the office and 2 days from home</li></ul>{AI_NOTE}</body></html>"""

ROAD_PAGE = f"""<html><head><title>Business Support Assistant, Road Operations (M/F/D), Bucuresti, RO | DSV</title></head>
<body><h1>Business Support Assistant, Road Operations (M/F/D)</h1><p>Bucuresti, Bucuresti, RO, 020335</p>
<p>Support the road transport departments.</p>{AI_NOTE}</body></html>"""


class Resp:
    def __init__(self, text="", status=200):
        self.text, self.status_code = text, status


def test_job_links_are_full_urls_without_duplicates():
    assert site.find_job_links(LIST) == [
        V2 + "business-support-assistant-road-bucuresti-136267-en_GB",
        V2 + "customs-assistant-gbs-customs-m-f-d-bucuresti-136168-en_GB",
    ]


def test_gbs_job_is_kept_with_title_city_and_hybrid():
    job = site.parse_job(V2 + "a", GBS_PAGE)
    assert job == {"url": V2 + "a", "title": "Customs Assistant, GBS Customs (M/F/D)",
                   "workmode": "hybrid", "location": ["București"]}


def test_the_ai_note_alone_does_not_make_a_job_gbs():
    assert site.parse_job(V2 + "b", ROAD_PAGE) is None


def test_shared_service_center_in_the_text_is_enough():
    page = ROAD_PAGE.replace("Support the road", "Part of our Shared Services Centre. Support the road")
    assert site.parse_job(V2 + "b", page) is not None


def test_title_falls_back_to_the_title_tag_without_city():
    page = GBS_PAGE.replace("<h1>Customs Assistant, GBS Customs (M/F/D)</h1>", "")
    assert site.job_title(page) == "Customs Assistant, GBS Customs (M/F/D)"


def test_script_text_is_not_read_as_workmode():
    page = GBS_PAGE.replace("<ul><li>Hybrid mode: 3 days in the office and 2 days from home</li></ul>", "")
    assert site.parse_job(V2 + "a", page)["workmode"] == "on-site"


def pages(mapping):
    def get(url, label=""):
        return mapping[url] if url in mapping else Resp(LIST)
    return get


def test_fetch_jobs_keeps_only_gbs(monkeypatch):
    monkeypatch.setattr(site.fetch, "get", pages({
        V2 + "customs-assistant-gbs-customs-m-f-d-bucuresti-136168-en_GB": Resp(GBS_PAGE),
        V2 + "business-support-assistant-road-bucuresti-136267-en_GB": Resp(ROAD_PAGE),
    }))
    jobs = site.fetch_jobs({"url": SEARCH})
    assert [j["title"] for j in jobs] == ["Customs Assistant, GBS Customs (M/F/D)"]


def test_no_gbs_opening_is_a_clear_zero(monkeypatch):
    monkeypatch.setattr(site.fetch, "get", pages({
        V2 + "customs-assistant-gbs-customs-m-f-d-bucuresti-136168-en_GB": Resp(ROAD_PAGE),
        V2 + "business-support-assistant-road-bucuresti-136267-en_GB": Resp(ROAD_PAGE),
    }))
    assert site.fetch_jobs({"url": SEARCH}) == []


def test_a_taken_down_offer_is_skipped(monkeypatch):
    monkeypatch.setattr(site.fetch, "get", pages({
        V2 + "customs-assistant-gbs-customs-m-f-d-bucuresti-136168-en_GB": Resp(GBS_PAGE),
        V2 + "business-support-assistant-road-bucuresti-136267-en_GB": Resp("", 404),
    }))
    assert len(site.fetch_jobs({"url": SEARCH})) == 1


def test_an_offer_page_error_stops_the_source(monkeypatch):
    monkeypatch.setattr(site.fetch, "get", pages({
        V2 + "customs-assistant-gbs-customs-m-f-d-bucuresti-136168-en_GB": Resp("", 503),
        V2 + "business-support-assistant-road-bucuresti-136267-en_GB": Resp(ROAD_PAGE),
    }))
    with pytest.raises(SourceError):
        site.fetch_jobs({"url": SEARCH})


def test_search_page_without_links_is_an_error(monkeypatch):
    monkeypatch.setattr(site.fetch, "get", lambda url, label="": Resp("<html>redesign</html>"))
    with pytest.raises(SourceError):
        site.fetch_jobs({"url": SEARCH})
