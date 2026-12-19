#!/usr/bin/env python3
r"""
grantscape_consistency_check.py — field-provenance & completeness check
=================================================================================
Non-circular validation for the Surgery revision (Reviewer 2.1). For each example
area (FY2015-2023, R01), it reports, straight from the RePORTER Project Search API:

  * total matched funded R01s
  * % with an administering Institute/Center present  (agency_ic_admin) + distinct ICs
  * % whose review falls in an assigned STANDING study section, vs a special-
    emphasis panel (SEP), vs none  (full_study_section.name / srg_code)
  * distinct standing study sections

This documents that the tool reads RePORTER's own structured fields and quantifies
completeness (the share with a standing-section assignment) — no manual review,
nothing circular.

Requires: requests.  Run:  python grantscape_consistency_check.py
Output: printed summary + revision_consistency_check.csv
=================================================================================
"""
import csv, time, collections, argparse
import requests

API = "https://api.reporter.nih.gov/v2/projects/search"
FY = list(range(2015, 2024)); ACTS = ["R01"]; MAXREC = 20000; PAGE = 500
CONCEPTS = {"organ transplant": "organ transplant", "pancreas cancer": "pancreas cancer"}
INCLUDE = ["AgencyIcAdmin", "StudySection", "FullStudySection"]


def post(b, retries=4):
    for a in range(1, retries + 1):
        try:
            r = requests.post(API, json=b, timeout=90); r.raise_for_status(); return r.json()
        except Exception:
            if a == retries: raise
            time.sleep(1.5 * a)


def query(text):
    def page(o):
        return post({"criteria": {
            "advanced_text_search": {"operator": "and",
                "search_field": "projecttitle,abstracttext,terms", "search_text": text},
            "fiscal_years": FY, "activity_codes": ACTS, "agencies": ["NIH"]},
            "include_fields": INCLUDE, "offset": o, "limit": PAGE})
    first = page(0); total = (first.get("meta") or {}).get("total", 0)
    recs = list(first.get("results") or []); o = PAGE
    while len(recs) < min(total, MAXREC):
        recs += page(o).get("results") or []; o += PAGE; time.sleep(0.4)
    return recs, total


def admin_ic(r):
    a = r.get("agency_ic_admin"); return (a or {}).get("abbreviation") if isinstance(a, dict) else a


def section(r):
    f = r.get("full_study_section")
    if not isinstance(f, dict): return (None, None)
    return (f.get("name"), f.get("srg_code"))


def classify(name, code):
    """None = no section; 'sep' = special-emphasis panel; 'standing' = standing study section."""
    if not name: return None
    if "special emphasis" in name.lower(): return "sep"
    if code and str(code).upper().startswith("Z"): return "sep"
    return "standing"


def main():
    argparse.ArgumentParser().parse_args()
    rows = []
    for label, text in CONCEPTS.items():
        recs, total = query(text); n = len(recs) or 1
        ic_present = sum(1 for r in recs if admin_ic(r))
        cls = [classify(*section(r)) for r in recs]
        standing = cls.count("standing"); sep = cls.count("sep"); none = cls.count(None)
        d_ic = len({admin_ic(r) for r in recs if admin_ic(r)})
        d_sec = len({section(r)[0] for r in recs if classify(*section(r)) == "standing"})
        print(f"[{label}] n={total}")
        print(f"   administering IC present: {ic_present}/{n} ({round(100*ic_present/n,1)}%); distinct ICs: {d_ic}")
        print(f"   standing study section: {standing}/{n} ({round(100*standing/n,1)}%); "
              f"SEP: {sep} ({round(100*sep/n,1)}%); none: {none} ({round(100*none/n,1)}%); "
              f"distinct standing sections: {d_sec}")
        rows.append({"area": label, "n": total,
                     "admin_IC_present_pct": round(100 * ic_present / n, 1), "distinct_ICs": d_ic,
                     "standing_section_pct": round(100 * standing / n, 1),
                     "SEP_pct": round(100 * sep / n, 1), "no_section_pct": round(100 * none / n, 1),
                     "distinct_standing_sections": d_sec})
    with open("revision_consistency_check.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    print("Wrote revision_consistency_check.csv")


if __name__ == "__main__":
    main()
