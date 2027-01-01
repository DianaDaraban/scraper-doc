#!/usr/bin/env python3
"""Turn template/ into a new company scraper repository.

    python tools/derive.py answers.json OUTPUT_DIR

answers.json (the factory writes it; a human can too):
{
  "company": "LEGAL NAME SRL", "brand": "Brand", "cif": "12345678",
  "website": "https://firma.ro", "career": "https://firma.ro/cariere",
  "city": "București",                       # company seat: on-site jobs without a city get it
  "owner": "peviitor-scrapers", "repo": "firma-srl-python-scraper",
  "pipeline": [{"type": "careers"}],
  "careers": {"sitemap": "", "jobUrlPrefix": "", "selectors": {"jobArticle": "", "jobTitle": "", "jobMeta": ""}},
  "staleJobDeletion": true,
  "dependencies": ["pypdf>=4.0"]             # optional: extra packages a site.py needs
}
Only a "careers" source needs the "careers" block. Nothing is pushed or published: the script
prints the commands a human runs afterwards.

If the folder of answers.json also holds site.py, test_site.py or fixtures/ (as every folder of
examples/ does), they are copied in: scraper/site.py, tests/test_site.py, tests/fixtures/.
So `python tools/derive.py examples/<company>/answers.json ../<repo>` rebuilds that company's
whole repository.
"""

from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "template"
PLACEHOLDER = re.compile(r"\{\{([A-Z_]+)\}\}")
KEEP_AS_IS = {"PLACEHOLDER", "TOKEN"}  # used in prose/tests about placeholders themselves
SOURCE_TYPES = {"careers", "persistent", "site"}  # only the company's own careers pages


def _site_prefix(a: dict) -> str:
    """The job-URL prefix of a single "site" source (its jobs may live outside the careers page)."""
    prefixes = [src.get("ownPrefix", "") for src in a.get("pipeline", []) if src.get("type") == "site"]
    return prefixes[0] if len(prefixes) == 1 else ""


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def check(a: dict) -> list[str]:
    problems = []
    for key in ("company", "cif", "city", "owner", "repo", "pipeline"):
        if not a.get(key):
            problems.append(f"missing '{key}'")
    if a.get("cif") and not re.fullmatch(r"\d{2,13}", str(a["cif"])):
        problems.append("cif must have 2-13 digits")
    kinds = [s.get("type") for s in a.get("pipeline", [])]
    for k in kinds:
        if k not in SOURCE_TYPES:
            problems.append(f"unknown source type {k!r}: only the company's own careers pages "
                            "(careers, persistent, site) are scraped")
    if "careers" in kinds and not a.get("career"):
        problems.append("a 'careers' source needs 'career' (the careers page URL)")
    for s in a.get("pipeline", []):
        if s.get("type") == "site" and not (s.get("url") and s.get("ownPrefix")):
            problems.append("a 'site' source needs 'url' and 'ownPrefix'")
        if s.get("type") == "persistent" and not s.get("url"):
            problems.append(f"a '{s['type']}' source needs 'url'")
        if s.get("type") == "persistent" and not s.get("roles"):
            problems.append("a 'persistent' source needs 'roles'")
    return problems


def mapping(a: dict) -> dict[str, str]:
    c = a.get("careers", {})
    sel = c.get("selectors", {})
    return {
        "COMPANY_NAME": a["company"], "COMPANY_BRAND": a.get("brand") or a["company"],
        "CIF": str(a["cif"]), "WEBSITE_URL": a.get("website", ""), "CAREER_URL": a.get("career", ""),
        "SITEMAP_URL": c.get("sitemap", ""),
        # prefix of the company's own job URLs; the careers page itself when there is no other
        "JOB_URL_PREFIX": c.get("jobUrlPrefix") or _site_prefix(a) or a.get("career", ""),
        "DEFAULT_CITY": a["city"],
        "SELECTOR_JOB_ARTICLE": sel.get("jobArticle", ""), "SELECTOR_JOB_TITLE": sel.get("jobTitle", ""),
        "SELECTOR_JOB_META": sel.get("jobMeta", ""),
        "GITHUB_OWNER": a["owner"], "GITHUB_REPO": a["repo"],
    }


def derive(a: dict, out: Path, company_dir: Path | None = None) -> None:
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"{out} exists and is not empty")
    shutil.copytree(TEMPLATE, out, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", "*.egg-info"))
    values = mapping(a)
    for path in out.rglob("*"):
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        new = PLACEHOLDER.sub(lambda m: m.group(0) if m.group(1) in KEEP_AS_IS
                              else values.get(m.group(1), m.group(0)), text)
        if new != text:
            path.write_text(new, encoding="utf-8")

    cfg_path = out / "config" / "scraper.json"
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    cfg["pipeline"] = a["pipeline"]
    cfg["staleJobDeletion"] = bool(a.get("staleJobDeletion", True))
    cfg["selectors"] = {k: [s for s in v if s] for k, v in cfg["selectors"].items()}
    cfg_path.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    py = out / "pyproject.toml"
    text = re.sub(r'^name = ".*"$', f'name = "{slugify(a["repo"])}"',
                  py.read_text(encoding="utf-8"), flags=re.M)
    extra = [d for d in a.get("dependencies", []) if d]
    if extra:
        text = text.replace('    "playwright>=1.40",\n]', '    "playwright>=1.40",\n'
                            + "".join(f'    "{d}",\n' for d in extra) + "]", 1)
        req = out / "requirements.txt"
        req.write_text(req.read_text(encoding="utf-8").rstrip("\n") + "\n"
                       + "".join(f"{d}\n" for d in extra), encoding="utf-8")
    py.write_text(text, encoding="utf-8")

    if company_dir is not None:  # the company's own code, kept next to its answers.json
        for name, dest in (("site.py", out / "scraper" / "site.py"),
                           ("test_site.py", out / "tests" / "test_site.py")):
            if (company_dir / name).is_file():
                shutil.copyfile(company_dir / name, dest)
        if (company_dir / "fixtures").is_dir():
            shutil.copytree(company_dir / "fixtures", out / "tests" / "fixtures", dirs_exist_ok=True)

    left = sorted({m.group(1) for p in out.rglob("*") if p.is_file()
                   for m in PLACEHOLDER.finditer(p.read_text(encoding="utf-8", errors="ignore"))
                   if m.group(1) not in KEEP_AS_IS})
    if left:
        raise SystemExit(f"placeholders left unfilled: {', '.join(left)}")


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    answers_path = Path(sys.argv[1])
    answers = json.loads(answers_path.read_text(encoding="utf-8"))
    problems = check(answers)
    if problems:
        raise SystemExit("Nothing was done:\n- " + "\n- ".join(problems))
    out = Path(sys.argv[2])
    derive(answers, out, answers_path.resolve().parent)
    o, r = answers["owner"], answers["repo"]
    print(f"Derived into {out}. Sources: {', '.join(s['type'] for s in answers['pipeline'])}.")
    print("Next, by a human:")
    print(f"  cd {out} && pip install -e '.[dev]' && pytest -q && python -m scraper.main --dry-run")
    print(f"  create the PUBLIC repo {o}/{r} on GitHub, then: git init -b main && git add -A && "
          f"git commit -m 'feat: initial scraper' && git remote add origin https://github.com/{o}/{r}.git && "
          "git push -u origin main")
    print("  topics: job-seeker-ro-spider, peviitor-ro (no GitHub Pages)")


if __name__ == "__main__":
    main()
