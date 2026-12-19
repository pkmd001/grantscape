#!/usr/bin/env python3
r"""
grantscape_validation.py  —  quantitative tool-validation sampler (Reviewer 2.1 / Reviewer-3 §3.1)
===================================================================================================
Draws a reproducible random sample of 50 funded R01 project records per area and writes a
check sheet so you can quantify the tool's accuracy three ways:

  (A) Administering-IC concordance   -> does the tool's IC match the RePORTER project page?
  (B) Study-section concordance      -> does the tool's study section match the page?
  (C) Keyword relevance (the key one)-> is each project substantively about the queried domain?

It also prints an AGGREGATE-VERIFICATION tally (top institutes per area) so you can confirm the
Table 1 counts reproduce on a fresh pull.

No arguments. Needs: requests  (pip install requests). Run locally (api.reporter.nih.gov must be reachable).
Output: grantscape_validation_sample.csv  (100 rows: 50 per area), next to this script.

HOW TO USE THE OUTPUT
  1. Open grantscape_validation_sample.csv. For each row, click reporter_url and confirm:
       - institute_extracted matches the "Administering IC" on the page  -> put 1 or 0 in IC_ok
       - study_section_extracted matches the "Study Section" on the page  -> put 1 or 0 in SS_ok
       - the project is substantively about the area                      -> put 1 or 0 in relevant
  2. (Optional) paste 2-3 representative abstracts per area into RePORTER Matchmaker and CSR ART
     and note whether the leading institutes/study sections agree.
  3. Send me the per-area totals (e.g., "transplant: IC 50/50, SS 48/50, relevant 46/50") and the
     retrieval date printed below, and I'll write the Supplemental Tool-Validation section + Table S4
     and finalize Response 2.1.
"""
import csv, json, random, time
import requests

API = "https://api.reporter.nih.gov/v2/projects/search"
FY_RANGE = list(range(2015, 2024))          # FY2015-2023, as in the paper
ACTIVITY = ["R01"]
OPERATOR = "and"
SEED = 20261218                             # fixed for reproducibility
N_PER_AREA = 50
CONCEPTS = {"organ transplant": "organ transplant",
            "pancreatic cancer": "pancreas cancer"}   # label -> exact query text used in the paper
INCLUDE = ["ApplId", "FiscalYear", "AgencyIcAdmin", "FullStudySection",
           "ProjectTitle", "AbstractText", "ProjectNum"]
PAGE = 500


def _post(body, retries=4):
    for a in range(1, retries + 1):
        try:
            r = requests.post(API, json=body, timeout=90)
            r.raise_for_status()
            return r.json()
        except Exception:
            if a == retries:
                raise
            time.sleep(1.5 * a)


def pull(text):
    def page(off):
        return _post({"criteria": {
            "advanced_text_search": {"operator": OPERATOR,
                "search_field": "projecttitle,abstracttext,terms", "search_text": text},
            "fiscal_years": FY_RANGE, "activity_codes": ACTIVITY, "agencies": ["NIH"]},
            "include_fields": INCLUDE, "offset": off, "limit": PAGE})
    first = page(0)
    total = (first.get("meta") or {}).get("total", 0)
    recs = list(first.get("results") or [])
    off = PAGE
    while len(recs) < total:
        recs += page(off).get("results") or []
        off += PAGE
        time.sleep(0.4)
    return recs, total


def ic_of(r):
    a = r.get("agency_ic_admin")
    return (a.get("abbreviation") or a.get("name") or "") if isinstance(a, dict) else (a or "")


def ss_of(r):
    f = r.get("full_study_section")
    if isinstance(f, dict) and f.get("name"):
        return f["name"]
    return r.get("study_section_name") or "(none / special-emphasis)"


def main():
    random.seed(SEED)
    rows = []
    print(f"Retrieval date: record it and send it to me (for Supplemental Methods).\n")
    for label, text in CONCEPTS.items():
        recs, total = pull(text)
        print(f"[{label}] query='{text}'  total funded R01 project-year records = {total}")
        # aggregate verification: top institutes
        from collections import Counter
        ic_counts = Counter(ic_of(r) for r in recs if ic_of(r))
        top = "; ".join(f"{i} {c} ({round(100*c/len(recs))}%)" for i, c in ic_counts.most_common(4))
        print(f"    top institutes (confirm vs Table 1): {top}")
        sample = random.sample(recs, min(N_PER_AREA, len(recs)))
        for r in sample:
            appl = r.get("appl_id") or r.get("ApplId") or ""
            abstract = (r.get("abstract_text") or "").replace("\n", " ").strip()
            rows.append({
                "area": label,
                "appl_id": appl,
                "fiscal_year": r.get("fiscal_year"),
                "core_project_num": r.get("project_num") or "",
                "institute_extracted": ic_of(r),
                "study_section_extracted": ss_of(r),
                "reporter_url": f"https://reporter.nih.gov/project-details/{appl}",
                "title": (r.get("project_title") or "").replace("\n", " ").strip(),
                "abstract": abstract[:1200],
                "IC_ok": "", "SS_ok": "", "relevant": "",
            })
        print(f"    sampled {len(sample)} for manual review\n")
        time.sleep(0.4)

    cols = ["area", "appl_id", "fiscal_year", "core_project_num", "institute_extracted",
            "study_section_extracted", "reporter_url", "title", "abstract",
            "IC_ok", "SS_ok", "relevant"]
    out = "grantscape_validation_sample.csv"
    with open(out, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {out}  ({len(rows)} rows).")
    print("\nAfter marking IC_ok / SS_ok / relevant (1 or 0), send me per-area totals, e.g.:")
    print("  organ transplant:  IC 50/50, SS 48/50, relevant 46/50")
    print("  pancreatic cancer: IC 50/50, SS 49/50, relevant 47/50")
    print("  + the retrieval date, and any notable discrepancies.")


if __name__ == "__main__":
    main()
