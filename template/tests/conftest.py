from pathlib import Path

import pytest

_FIXTURES = Path(__file__).parent / "fixtures"

# A generic example selector cascade. The template's config/scraper.json ships
# {{PLACEHOLDER}} selectors, so tests pass their own explicitly.
EXAMPLE_SELECTORS = {
    "jobArticle": [".job", "[class*='job']", ".vacancy, .position, .listing-item"],
    "jobTitle": [".job__title", "h1, h2, h3, h4", "[itemprop='title'], [aria-label]", "a"],
    "jobMeta": [".job__meta", "p, .meta, [class*='deadline']"],
}


@pytest.fixture
def selectors():
    return EXAMPLE_SELECTORS


@pytest.fixture
def fixture_html():
    """Return the text of a fixture file under tests/fixtures/."""
    def _load(name: str) -> str:
        return (_FIXTURES / name).read_text(encoding="utf-8")
    return _load


@pytest.fixture(autouse=True)
def anofm_source_uses_the_mockable_search(monkeypatch):
    """The 'anofm' source calls anofm.fetch_jobs (strict: raises when ANOFM is unreadable).
    The template's older tests mock main.search_anofm; route the source through it so they keep
    working and no test reaches the network. tests/test_sources.py tests fetch_jobs itself."""
    from scraper import anofm, main
    monkeypatch.setattr(anofm, "fetch_jobs", lambda cif, today=None: main.search_anofm(cif))


@pytest.fixture(autouse=True)
def no_post_scrape_check_in_generic_tests(monkeypatch):
    """The template's generic run() tests fake an index that stays empty after upload.
    tests/test_sources.py turns the post-scrape check back on with a fake index that remembers."""
    from scraper import main
    monkeypatch.setitem(main.scraper, "postScrapeCheck", False)


@pytest.fixture(autouse=True)
def generic_tests_use_the_default_pipeline(monkeypatch):
    """The generic run() tests exercise careers + ANOFM, whatever this company's own
    config/scraper.json pipeline is (a derived repo may read a persistent page or a platform).
    tests/test_sources.py and tests/test_config_pipeline.py set or read the real pipeline."""
    from scraper import main, sources
    monkeypatch.setitem(main.scraper, "pipeline", list(sources.DEFAULT_PIPELINE))
