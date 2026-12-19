#!/usr/bin/env python3
r"""
grantscape_solidorgan.py  —  final precision pass: SOLID-ORGAN transplantation + pancreatic cancer
===================================================================================================
Refines the transplant exemplar to SOLID-ORGAN transplantation:
  * searches title+abstract only (no TERMS field);
  * keeps a record only if it carries a solid-organ transplant signal (organ-name + transplant/
    allograft/graft; allograft/allotransplant/xenotransplant; graft/transplant rejection/tolerance/
    survival/vasculopathy; donor organ; solid-organ transplant; islet/hepatocyte transplant);
  * EXCLUDES hematopoietic stem-cell/bone-marrow transplant (HSCT/GVHD) by design -> the HSCT
    question becomes moot;
  * drops tumor-engraftment/model artifacts (xenograft/PDX/cell line).
Pancreatic cancer filter is unchanged (validated at 78%).

Tested against the prior validation sample: ~76-83% precision on kept transplant records, 0 HSCT.

Usage:
  python grantscape_solidorgan.py            # paper outputs (below)
  python grantscape_solidorgan.py --trends   # ALSO regenerate the GrantScape app's
                                             # bundled Concept-Landscape CSVs (with FY trends)
Needs: requests. Run locally.
Outputs: solidorgan_institutes.csv, solidorgan_studysections.csv, solidorgan_mechanisms.csv,
         solidorgan_validation_sample.csv (50 per area).
With --trends also writes app-schema files for the Concept Landscape tab:
         transplant_by_ic.csv, transplant_by_studysection.csv,
         pancreaticcancer_by_ic.csv, pancreaticcancer_by_studysection.csv
         (columns: name, n_projects, pct_of_matched, FY2015..FY2023).

SEND ME BACK: the console summary, the retrieval date, and solidorgan_validation_sample.csv.
"""
import csv, random, re, sys, time, collections
import requests

TRENDS = "--trends" in sys.argv   # also regenerate the app's bundled Concept-Landscape CSVs

API = "https://api.reporter.nih.gov/v2/projects/search"
FY_RANGE = list(range(2015, 2024))
OPERATOR = "and"
SEED = 20261218
N_PER_AREA = 50
OFFSET_CAP = 14000
PAGE = 500
INCLUDE = ["ApplId", "FiscalYear", "AgencyIcAdmin", "FullStudySection", "ProjectTitle", "AbstractText"]

QUERIES = {"solid organ transplant": "transplant", "pancreatic cancer": "pancreatic cancer"}
MECHANISMS = {"R01": ["R01"], "K (K01/K08/K23/K99)": ["K01", "K08", "K23", "K99"],
              "R21": ["R21"], "R03": ["R03"]}

ORGAN = (r"(kidney|renal|liver|hepatic|heart|cardiac|lung|pulmonary|intestinal|intestine|cornea\w*|"
         r"islet|pancreas|pancreatic islet|uter(?:us|ine)|vascularized composite|composite[-\s]tissue)")
CORE_SOLID = re.compile(
    rf"{ORGAN}[-\s\w]{{0,15}}(transplant\w*|allograft|allotransplant|graft\b)"
    rf"|(transplant\w*|allograft)[-\s\w]{{0,15}}{ORGAN}"
    r"|\ballograft\b|\ballotransplant|\bxenotransplant"
    r"|(allograft|graft|transplant)[-\s]?(rejection|tolerance|survival|loss|vasculopathy|dysfunction|failure|acceptance)"
    r"|\b(donor organ|organ donor|deceased donor|living donor|donor (kidney|heart|liver|lung|graft))"
    r"|\bsolid[-\s]?organ transplant|\bislet transplant\w*|\bhepatocyte transplant\w*", re.I)
EXCLUDE_HSCT = re.compile(
    r"\b(hematopoiet\w*|haematopoiet\w*|bone[-\s]?marrow|stem[-\s]?cell transplant\w*|HSCT|HCT|allo[-\s]?HCT"
    r"|graft[-\s]?versus[-\s]?host|GVHD|graft[-\s]?vs[-\s]?host|myeloablativ\w*|cord blood transplant)\b", re.I)
TX_DROP = re.compile(r"\b(xenograft|patient[-\s]?derived xenograft|\bPDX\b|transplantable tumou?r"
                     r"|tumou?r transplant|transplanted tumou?r|cell[-\s]?line)\b", re.I)
PANC_KEEP = re.compile(
    r"pancrea(tic|s)[\w\s,\-]{0,20}(cancer|carcinoma|adenocarcinoma|tumou?r|neoplas|malignan|ductal)"
    r"|pancreatic ductal|\bPDAC\b|pancreatic intraepithelial neoplasia|\bPanIN\b", re.I)


def keep_solid(t):
    return bool(CORE_SOLID.search(t)) and not EXCLUDE_HSCT.search(t) and not TX_DROP.search(t)


def keep_pancreatic(t):
    return bool(PANC_KEEP.search(t))


KEEPERS = {"solid organ transplant": keep_solid, "pancreatic cancer": keep_pancreatic}


def _post(body, retries=4):
    for a in range(1, retries + 1):
        try:
            r = requests.post(API, json=body, timeout=90); r.raise_for_status(); return r.json()
        except Exception:
            if a == retries: raise
            time.sleep(1.5 * a)


def pull(text, activity):
    def page(off):
        return _post({"criteria": {
            "advanced_text_search": {"operator": OPERATOR, "search_field": "projecttitle,abstracttext",
                                     "search_text": text},
            "fiscal_years": FY_RANGE, "activity_codes": activity, "agencies": ["NIH"]},
            "include_fields": INCLUDE, "offset": off, "limit": PAGE})
    first = page(0); total = (first.get("meta") or {}).get("total", 0)
    recs = list(first.get("results") or []); off = PAGE; trunc = False
    while len(recs) < total:
        if off > OFFSET_CAP: trunc = True; break
        recs += page(off).get("results") or []; off += PAGE; time.sleep(0.4)
    return recs, total, trunc


def ic_of(r):
    a = r.get("agency_ic_admin")
    return (a.get("abbreviation") or a.get("name") or "") if isinstance(a, dict) else (a or "")


def ss_of(r):
    f = r.get("full_study_section")
    return f.get("name") if isinstance(f, dict) and f.get("name") else "(none / special-emphasis)"


def ss_label_app(r):
    # RePORTER's full_study_section name already carries the "[SRG]" suffix
    # (e.g. "...Study Section[TTT]"), so use it as-is to match the bundled CSVs.
    f = r.get("full_study_section")
    if isinstance(f, dict) and f.get("name"):
        return f["name"]
    return "(not assigned / special emphasis)"


def emit_app(basename, kept):
    # write GrantScape Concept-Landscape CSVs (name, n_projects, pct_of_matched, FY2015..FY2023)
    yrs = list(range(2015, 2024))
    n = len(kept) or 1
    ic_tot = collections.Counter(); ic_yr = collections.defaultdict(collections.Counter)
    ss_tot = collections.Counter(); ss_yr = collections.defaultdict(collections.Counter)
    for r in kept:
        i = ic_of(r); s = ss_label_app(r); y = r.get("fiscal_year")
        if i: ic_tot[i] += 1; ic_yr[i][y] += 1
        ss_tot[s] += 1; ss_yr[s][y] += 1
    with open(f"{basename}_by_ic.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh); w.writerow(["institute", "n_projects", "pct_of_matched"] + [f"FY{y}" for y in yrs])
        for i, c in ic_tot.most_common():
            w.writerow([i, c, round(100 * c / n, 1)] + [ic_yr[i].get(y, 0) for y in yrs])
    with open(f"{basename}_by_studysection.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh); w.writerow(["study_section", "n_projects", "pct_of_matched"] + [f"FY{y}" for y in yrs])
        for s, c in ss_tot.most_common():
            w.writerow([s, c, round(100 * c / n, 1)] + [ss_yr[s].get(y, 0) for y in yrs])
    print(f"wrote {basename}_by_ic.csv and {basename}_by_studysection.csv (n={len(kept)})")


def text_of(r):
    return f"{r.get('project_title') or ''} {r.get('abstract_text') or ''}"


def main():
    random.seed(SEED)
    print(f"grantscape_solidorgan.py  build 2026-12-19  (--trends supported)  |  trends={TRENDS}")
    if not TRENDS:
        print("   (run with  --trends  to also write transplant_by_ic.csv / transplant_by_studysection.csv)")
    print("Retrieval date: record it and send it to me (for Supplemental Methods).\n")
    ic_rows, ss_rows, mech_rows, sample_rows = [], [], [], []
    kept_r01 = {}
    for label, text in QUERIES.items():
        keep = KEEPERS[label]
        recs, total, trunc = pull(text, ["R01"])
        kept = [r for r in recs if keep(text_of(r))]
        kept_r01[label] = kept
        pct = round(100 * len(kept) / len(recs)) if recs else 0
        print(f"[{label}] query='{text}' (title+abstract) raw R01={total} retrieved={len(recs)}"
              f"{' [TRUNCATED]' if trunc else ''} -> kept={len(kept)} ({pct}%)")
        icc = collections.Counter(ic_of(r) for r in kept if ic_of(r)); n = sum(icc.values()) or 1
        print("    top institutes: " + "; ".join(f"{i} {c} ({round(100*c/n)}%)" for i, c in icc.most_common(5)))
        for i, c in icc.most_common():
            ic_rows.append({"area": label, "institute": i, "n": c, "pct": round(100*c/n, 1)})
        ssc = collections.Counter(ss_of(r) for r in kept); nss = sum(ssc.values()) or 1
        for s, c in ssc.most_common(12):
            ss_rows.append({"area": label, "study_section": s, "n": c, "pct": round(100*c/nss, 1)})
        for r in random.sample(kept, min(N_PER_AREA, len(kept))):
            appl = r.get("appl_id") or ""
            sample_rows.append({"area": label, "appl_id": appl, "fiscal_year": r.get("fiscal_year"),
                "institute_extracted": ic_of(r), "study_section_extracted": ss_of(r),
                "reporter_url": f"https://reporter.nih.gov/project-details/{appl}",
                "title": (r.get("project_title") or "").replace("\n", " ").strip(),
                "abstract": (r.get("abstract_text") or "").replace("\n", " ").strip()[:1200], "relevant": ""})
        print(); time.sleep(0.4)

    for label, text in QUERIES.items():
        keep = KEEPERS[label]
        for mech, codes in MECHANISMS.items():
            if mech == "R01":
                kept = kept_r01[label]
            else:
                recs, total, trunc = pull(text, codes); kept = [r for r in recs if keep(text_of(r))]; time.sleep(0.4)
            icc = collections.Counter(ic_of(r) for r in kept if ic_of(r)); n = sum(icc.values()) or 1
            mech_rows.append({"area": label, "mechanism": mech, "activity_codes": "|".join(codes),
                "n_kept": len(kept),
                "top_institutes": "; ".join(f"{i} {c} ({round(100*c/n)}%)" for i, c in icc.most_common(3))})
            print(f"[{label}] {mech}: kept={len(kept)}")

    def write(path, rows, cols):
        with open(path, "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, fieldnames=cols); w.writeheader(); w.writerows(rows)
        print("wrote", path)
    write("solidorgan_institutes.csv", ic_rows, ["area", "institute", "n", "pct"])
    write("solidorgan_studysections.csv", ss_rows, ["area", "study_section", "n", "pct"])
    write("solidorgan_mechanisms.csv", mech_rows, ["area", "mechanism", "activity_codes", "n_kept", "top_institutes"])
    write("solidorgan_validation_sample.csv", sample_rows,
          ["area", "appl_id", "fiscal_year", "institute_extracted", "study_section_extracted",
           "reporter_url", "title", "abstract", "relevant"])
    if TRENDS:
        print("\n--trends: regenerating GrantScape Concept-Landscape CSVs (with FY2015-2023 trends)")
        for label, base in (("solid organ transplant", "transplant"),
                            ("pancreatic cancer", "pancreaticcancer")):
            emit_app(base, kept_r01[label])
        print("Drop transplant_by_ic.csv and transplant_by_studysection.csv into data/ to replace "
              "the stale bundled files (pancreaticcancer_* are optional, if you add it as a bundled concept).")

    print("\nSend me: console summary, retrieval date, and solidorgan_validation_sample.csv.")


if __name__ == "__main__":
    main()
