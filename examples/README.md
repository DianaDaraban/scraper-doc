# Registry of company scrapers

Every scraper made with this factory. Each folder holds `answers.json` (input of
`tools/derive.py`) and, for `site` sources, the company's own `site.py` and `test_site.py`.
`python tools/derive.py examples/<folder>/answers.json ../<folder>-python-scraper` rebuilds the
whole repository. `pytest tools/tests` checks that all of them still build and pass.

Repository of each: `https://github.com/peviitor-scrapers/<folder>-python-scraper`

| Folder | CIF | Source | Notes / decisions |
|---|---|---|---|
| alero-hylt-srl | 39040710 | site: WPBakery tabs on hyltmed.ro | one job per tab, `#anchor` URLs |
| ruris-impex-srl | 5045437 | site: paragraphs Departament / Locație | 403 from runners now and then: retried 15/30/45/60 s |
| mara-logistics-quality-srl | 26214199 | site: WordPress API, Elementor tabs | ads name no city: seat Cernica |
| star-assembly-srl | 31875758 | site: Mercedes-Benz portal search API | group portal, filtered on Star Assembly |
| dsv-global-business-services-srl | 27335130 | site: dsv.com job search + job pages | only jobs clearly GBS / Shared Service Center |
| e-vortech-holdings-srl | 52284673 | site: h3 roles of "Poziții deschise" | city from the role line |
| avirom-poultry-two-srl | 44107883 | site: Carmistin portal, JSON-LD | group portal: only jobs at the seat, Frâncești; closed ("Închis") skipped |
| compania-nationala-de-transporturi-aeriene-romane-tarom-sa | 477647 | site: careers page PDFs | internal recruitments yes, OUG 109/2011 director selections no; kept until the PDF deadline; needs pypdf |
| gts-telecom-srl | 4419886 | site: roles list + JSON-LD job pages | ANOFM dropped and withdrawn |
| anabel-international-srl | 7024406 | site: WordPress API, h4 list | was filed under 07024406 by the old model: withdrawn, duplicate company reported |
| ald-automotive-srl | 17043227 | site: Ayvens Romania careers page | no Workday CXS API; "LPSC" jobs are LeasePlan Service Center (another CIF) |
| hendrickson-romania-srl | 10405877 | site: table Location / Position | ANOFM dropped and withdrawn |
| spiact-craiova-sa | 14452049 | site: WordPress API, h1 list | one URL per position (the old one shared a URL) |
| gt-ground-engineering-construction-services-srl | 27759232 | persistent: roles named on the join-us page | first scraper built new on the model |

## Retired (do not rebuild)

| Company | Why |
|---|---|
| 47 scrapers on platforms (`tools/withdraw-plan.json`, batches 1–2) | only own careers pages (2026-12-09) |
| SOLO FINTECH SRL (44884006) | its only source, `/api/*`, is disallowed by robots.txt |
| HIDROELECTRICA SA – SH Cluj (13346961) | hidroelectrica.ro does not answer GitHub Actions; no manual runs |

## Checked, no scraper

Looked at, and deliberately not built. Check again only if the careers page changes.

| Company | CIF | Why (date) |
|---|---|---|
| COMELECTRO IMPORT EXPORT SRL (paletiambalaje.ro) | 1301796 | /cariera/ only asks for a CV and names no role (2027-01-01) |

## To do

| Company | What |
|---|---|
| LeasePlan Service Center (CIF to check) | new scraper for the "LPSC" jobs of the Ayvens page |
