#!/usr/bin/env python3
"""Remove from the peviitor index the jobs of individual scrapers being retired.

    python tools/withdraw.py                      # every scraper in the plan, DRY RUN (lists only)
    python tools/withdraw.py --repo agrotex-srl-python-scraper
    python tools/withdraw.py --repo agrotex-srl-python-scraper --delete

Reads tools/withdraw-plan.json. For each scraper: reads the CIF's jobs
(GET /v1/scraper/jobs/?cif=<cif>&rows=500), keeps only those whose URL is on the scraper's
hosts, and with --delete removes them (DELETE /v1/scraper/jobs/delete/) and reads the index
again to confirm. Jobs on any other host (the company's own site, another source) are never
touched. Standard library only.

Order for each retired scraper:
  1. stop it first (delete or archive the repo, or disable its Scrape workflow): otherwise the
     next 06:00 UTC run uploads the jobs again;
  2. run this script, first without --delete, then with it;
  3. fix scraperFile in the admin panel.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

API = "https://api.peviitor.ro/v1"
PLAN = Path(__file__).resolve().parent / "withdraw-plan.json"
UA = {"User-Agent": "job_seeker_ro_spider", "Content-Type": "application/json"}


class IndexError_(RuntimeError):
    """The index answer could not be read: nothing is deleted."""


def http(method: str, url: str, body: dict | None = None) -> tuple[int, dict]:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read().decode("utf-8") or "{}"
            return resp.status, json.loads(raw)
    except urllib.error.HTTPError as exc:
        try:
            return exc.code, json.loads(exc.read().decode("utf-8") or "{}")
        except ValueError:
            return exc.code, {}


def jobs_for_cif(cif: str, call=http) -> list[str]:
    """URLs of the CIF's jobs. 404 'No jobs for CIF' = none. Anything unreadable raises."""
    status, body = call("GET", f"{API}/scraper/jobs/?cif={cif}&rows=500")
    if status == 404 and str(body.get("error", "")).startswith("No jobs for CIF"):
        return []
    if status == 200 and body.get("success") is True and isinstance(body.get("data"), list):
        return [j.get("url", "") for j in body["data"] if isinstance(j, dict) and j.get("url")]
    raise IndexError_(f"unexpected index answer for CIF {cif}: HTTP {status} {body}")


def on_hosts(urls: list[str], hosts: list[str]) -> list[str]:
    wanted = {h.lower().removeprefix("www.") for h in hosts}
    return [u for u in urls if urlparse(u).netloc.lower().removeprefix("www.") in wanted]


def withdraw(entry: dict, delete: bool, call=http, out=print) -> int:
    """Returns how many jobs are still on the scraper's hosts after the run (0 = clean)."""
    cif, hosts = str(entry["cif"]), entry["hosts"]
    all_urls = jobs_for_cif(cif, call)
    mine = on_hosts(all_urls, hosts)
    out(f"{entry['repo']} (CIF {cif}): {len(all_urls)} job(s) in the index, "
        f"{len(mine)} on {', '.join(hosts)}")
    for u in mine:
        out(f"    {u}")
    if not mine or not delete:
        return len(mine)
    for u in mine:
        status, body = call("DELETE", f"{API}/scraper/jobs/delete/", {"url": u})
        if status not in (200, 204, 404):
            out(f"    ! delete failed for {u}: HTTP {status} {body}")
    left = on_hosts(jobs_for_cif(cif, call), hosts)
    out(f"    after delete: {len(left)} left on those hosts")
    return len(left)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--repo", action="append", help="only this scraper (repeatable)")
    ap.add_argument("--batch", type=int, help="only the scrapers of this batch (1 = first 31, 2 = found on 2027-01-01, 3 = blocked by robots.txt, 4 = TAROM director selections, 5 = GTS ANOFM jobs, 6 = ANABEL under CIF 07024406, 7 = Hendrickson ANOFM jobs)")
    ap.add_argument("--delete", action="store_true", help="really delete (default: list only)")
    args = ap.parse_args(argv)
    plan = json.loads(PLAN.read_text(encoding="utf-8"))["scrapers"]
    if args.repo:
        unknown = set(args.repo) - {e["repo"] for e in plan}
        if unknown:
            print(f"not in the plan: {', '.join(sorted(unknown))}")
            return 2
        plan = [e for e in plan if e["repo"] in args.repo]
    if args.batch:
        plan = [e for e in plan if e.get("batch", 1) == args.batch]
    if args.delete and not args.repo and not args.batch:
        print("--delete needs --repo or --batch: retire only scrapers you have already stopped.")
        return 2
    print("DELETE MODE" if args.delete else "DRY RUN: nothing is deleted")
    left = 0
    for entry in plan:
        try:
            left += withdraw(entry, args.delete)
        except IndexError_ as exc:
            print(f"{entry['repo']}: {exc} -- skipped, nothing deleted")
            left += 1
    return 0 if (not args.delete or left == 0) else 1


if __name__ == "__main__":
    sys.exit(main())
