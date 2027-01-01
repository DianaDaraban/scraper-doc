"""tools/derive.py: the derived repo's own job-URL prefix."""

import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("derive", HERE.parent / "derive.py")
d = importlib.util.module_from_spec(spec)
spec.loader.exec_module(d)


def test_a_site_source_gives_its_own_prefix_not_the_careers_page():
    answers = {"career": "https://www.dsv.com/en/careers/job-search?query=&location=Romania",
               "pipeline": [{"type": "site", "url": "https://www.dsv.com/en/careers/job-search",
                             "ownPrefix": "https://www.dsv.com/en/careers/job-search/joboffer/"}]}
    assert d._site_prefix(answers) == "https://www.dsv.com/en/careers/job-search/joboffer/"


def test_no_site_source_falls_back_to_nothing():
    assert d._site_prefix({"pipeline": [{"type": "careers"}]}) == ""
