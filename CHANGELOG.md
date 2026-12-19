# Changelog

## [Unreleased] — 2026-12-18
### Added
- `paper/` — exact analysis scripts, reproducibility documentation, and
  tool-validation results for the companion Research Letter. The paper's
  worked examples (solid-organ transplantation, pancreatic cancer) search
  title + abstract only, exclude the RePORTER concept-term field, and apply
  local keyword classifiers (solid-organ signal + HSCT exclusion; pancreatic-
  cancer terms). Retrieval date 2026-12-18; manual-review precision 66% /
  72%; aggregate counts reproduced within 0.3%.

### Notes
- The general-purpose puller (`scripts/pull_concept_landscape.py`) is unchanged
  and continues to search title + abstract + concept-term by design.
- Bundled transplant demo data (`data/transplant_by_ic.csv`,
  `data/transplant_by_studysection.csv`) still reflect the earlier broad query
  (NCI-led) and should be regenerated from the solid-organ cohort or relabeled
  so the live app matches the paper's corrected Table 1.
