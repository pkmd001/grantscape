# Companion-paper analysis (reproducibility)

This folder holds the exact scripts that generated the funded-project tallies
reported in the companion Research Letter (*Where Does My Science Fit at NIH?
Keyword-Based Mapping of Institute Funding, Study-Section Routing, and Portfolio
Momentum*, under review at *Surgery*). It is intentionally separate from the
general-purpose tool in [`../scripts/pull_concept_landscape.py`](../scripts/pull_concept_landscape.py):
the general tool searches title + abstract + the RePORTER **concept-term**
field, whereas the paper's two worked examples deliberately exclude the
concept-term field and apply local keyword classifiers. That difference is the
paper's methodological point — tag-based (concept-term) matching inflates
false positives — so the two live side by side rather than one replacing the
other.

## Data source and query
- **API:** NIH RePORTER v2 Project Search (`https://api.reporter.nih.gov/v2/projects/search`)
- **Search field:** `projecttitle,abstracttext` only (concept-term field **excluded**)
- **Operator:** `and`  ·  **Agency:** NIH  ·  **Fiscal years:** 2015–2023
- **Primary mechanism:** R01. Secondary (Supplemental Table S2): career-development
  K (K01/K08/K23/K99), R21, R03.
- **Unit of analysis:** funded **project-year record** — a multiyear award
  contributes one record per fiscal year; records are **not** deduplicated to
  unique core projects, so counts characterize funded portfolio activity, not
  unique awards.
- **Retrieval date:** 2026-12-18  ·  **Sampling seed:** 20261218

## Local classifiers (applied to title + abstract)
- **Solid-organ transplant** — kept if a record carries an organ-specific
  transplant signal (kidney/renal, liver/hepatic, heart/cardiac, lung, islet,
  pancreas, intestine, cornea, uterus, vascularized composite transplant;
  allograft/allotransplant/xenotransplant; graft or transplant
  rejection/tolerance/survival/vasculopathy; donor organ; solid-organ
  transplant; islet/hepatocyte transplant). **Excludes** hematopoietic
  stem-cell / bone-marrow transplantation (HSCT/GVHD) by design, and drops
  tumor-engraftment artifacts (xenograft/PDX/cell line).
- **Pancreatic cancer** — kept if a record names a pancreatic-cancer term
  (pancreatic cancer / carcinoma / adenocarcinoma, PDAC, PanIN).

## Scripts
| file | purpose |
|---|---|
| `grantscape_solidorgan.py` | Pulls and classifies both exemplars; writes `solidorgan_institutes.csv`, `solidorgan_studysections.csv`, `solidorgan_mechanisms.csv`, and a seed-fixed `solidorgan_validation_sample.csv` (50 projects per area). Produces the numbers in Tables 1, 2, and Supplemental Table S2. |
| `grantscape_validation.py` | Manual-scoring protocol for the 50/area sample — administering-IC concordance, study-section concordance, and keyword relevance against each project's RePORTER page. |
| `grantscape_consistency_check.py` | Independent re-retrieval used to confirm aggregate reproducibility (institute counts within 0.3%). |

Each script is argument-free and runs locally (requires `requests`); RePORTER
must be reachable from the machine.

## Results reported in the paper
- **Solid-organ transplant** (n = 1,718 R01 project-years): NIDDK 563 (33%),
  NHLBI 459 (27%), NIAID 354 (21%).
- **Pancreatic cancer** (n = 2,025): NCI 1,773 (88%), NIGMS 80 (4%), NIDDK 69 (3%).
- **Tool validation** (Supplemental Table S4): on the seed-fixed 50/area sample,
  manual-review precision was 66% (solid-organ transplant) and 72% (pancreatic
  cancer); a fresh retrieval reproduced institute counts within 0.3%; residual
  off-topic records were spread across institutes and did not change the
  institute rankings.

Institute-wide FY2025 competing-RPG applications, awards, and success rates used
alongside these counts are from the NIH Data Book, Table #205-A, and are not
produced by these scripts.
