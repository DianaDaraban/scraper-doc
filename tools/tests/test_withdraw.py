import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import withdraw as w  # noqa: E402

ENTRY = {"repo": "x-srl-python-scraper", "cif": "123", "hosts": ["www.ejobs.ro", "mediere.anofm.ro"]}


class FakeIndex:
    def __init__(self, urls, status=200):
        self.urls, self.status, self.deleted = list(urls), status, []

    def __call__(self, method, url, body=None):
        if method == "GET":
            if self.status != 200:
                return self.status, {}
            if not self.urls:
                return 404, {"error": "No jobs for CIF 123", "code": 404}
            return 200, {"success": True, "total": len(self.urls), "data": [{"url": u} for u in self.urls]}
        self.deleted.append(body["url"])
        self.urls.remove(body["url"])
        return 200, {}


URLS = ["https://www.ejobs.ro/user/locuri-de-munca/a/1", "https://ejobs.ro/user/locuri-de-munca/b/2",
        "https://mediere.anofm.ro/app/module/mediere/job/9", "https://firma.ro/cariere/#sudor"]


def test_dry_run_lists_but_deletes_nothing():
    idx = FakeIndex(URLS)
    assert w.withdraw(ENTRY, delete=False, call=idx, out=lambda *_: None) == 3
    assert idx.deleted == []


def test_delete_touches_only_the_scraper_hosts_and_confirms():
    idx = FakeIndex(URLS)
    assert w.withdraw(ENTRY, delete=True, call=idx, out=lambda *_: None) == 0
    assert idx.urls == ["https://firma.ro/cariere/#sudor"]  # the company's own page is kept


def test_no_jobs_is_a_normal_answer():
    assert w.withdraw(ENTRY, delete=True, call=FakeIndex([]), out=lambda *_: None) == 0


def test_unreadable_index_deletes_nothing():
    idx = FakeIndex(URLS, status=500)
    with pytest.raises(w.IndexError_):
        w.withdraw(ENTRY, delete=True, call=idx, out=lambda *_: None)
    assert idx.deleted == []


def test_delete_without_repo_is_refused():
    assert w.main(["--delete"]) == 2


def test_plan_is_well_formed():
    import json
    plan = json.loads(w.PLAN.read_text(encoding="utf-8"))["scrapers"]
    assert len(plan) == 52 and len({e["repo"] for e in plan}) == 52
    assert [e.get("batch", 1) for e in plan].count(3) == 1  # SOLO FINTECH (robots.txt)
    assert [e.get("batch", 1) for e in plan].count(4) == 1  # TAROM director selections only
    assert [e.get("batch", 1) for e in plan].count(5) == 1  # GTS TELECOM: its ANOFM jobs only
    assert [e.get("batch", 1) for e in plan].count(6) == 1  # ANABEL: jobs under the padded CIF 07024406
    assert [e.get("batch", 1) for e in plan].count(7) == 1  # HENDRICKSON: its ANOFM jobs only
    for e in plan:
        assert e["cif"].isdigit() and 2 <= len(e["cif"]) <= 13 and e["hosts"]
