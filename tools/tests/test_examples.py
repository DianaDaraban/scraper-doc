"""Every company in examples/ must still derive into a working repository.

For each examples/<company>/answers.json: the answers pass tools/derive.py's checks, the
repository derives cleanly, and the company's own tests (tests/test_site.py) pass on the
current template. Run it after every change to template/.
"""

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = sorted(p.parent for p in (ROOT / "examples").glob("*/answers.json"))

sys.path.insert(0, str(ROOT / "tools"))
import derive  # noqa: E402


@pytest.mark.parametrize("company", EXAMPLES, ids=[p.name for p in EXAMPLES])
def test_example_derives_and_its_own_tests_pass(company, tmp_path):
    answers = json.loads((company / "answers.json").read_text(encoding="utf-8"))
    assert derive.check(answers) == []
    assert answers["repo"] == company.name + "-python-scraper"
    out = tmp_path / answers["repo"]
    derive.derive(answers, out, company)
    if not (company / "test_site.py").exists():
        return  # careers / persistent only: nothing company-specific to test
    for dep in answers.get("dependencies", []):
        pytest.importorskip(dep.split(">")[0].split("=")[0])
    res = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                          "tests/test_site.py"], cwd=out, capture_output=True, text=True)
    assert res.returncode == 0, res.stdout[-2000:] + res.stderr[-2000:]
