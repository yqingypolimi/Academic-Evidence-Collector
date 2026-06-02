# Scoring and Reporting

This document defines the MVP scoring logic and report outputs.

## Scoring Philosophy

Scores are triage aids, not final truth. They help prioritize human review. The final report may only use records that passed human review.

Each score must include evidence notes. A numeric score without a reason is invalid.

## Item Types

The workflow scores three item types:

- `paper`: journal paper, conference paper, preprint, or review article.
- `dataset`: Zenodo or other archived data/software artifact.
- `repository`: GitHub repository or Git-tracked code project.

## Dimensions

Use these dimensions for the MVP:

| Dimension | Weight | Applies to | Evidence examples |
|---|---:|---|---|
| Topic relevance | 35 | all | keyword matches in title, abstract, metadata, README, topics |
| Methodological usefulness | 25 | all | surrogate, emulator, Bayesian optimization, metamodel, calibration, optimization content |
| Source reliability | 15 | all | DOI, venue metadata, complete source metadata, repository license, archived DOI |
| Timeliness | 10 | all | publication date, update date, release date, retrieval date |
| Academic or software impact | 15 | all | citation count, venue signal, stars, forks, release activity |

## Score Bands

- `85-100`: high-priority candidate for human review.
- `75-84`: likely relevant; include in review sheet.
- `60-74`: uncertain; include if source diversity is useful.
- `<60`: low priority; keep in raw archive but exclude from default review sheet.

## Required Score Evidence

For each item, store:

- total score
- dimension scores
- matched keyword group
- short evidence note for every dimension
- source links used to justify the score

## Human Review Decisions

The human review sheet must support:

- `keep`: eligible for report generation.
- `exclude`: not used in final report, but retained in archive.
- `maybe`: retained as uncertain evidence and listed separately.

Final reports must not cite or summarize unreviewed records as accepted evidence.

## Report Outputs

### `reports/radar_report.md`

Main radar report. It should include:

- search profile summary
- source coverage summary
- number of raw, normalized, deduplicated, scored, and reviewed records
- hotspot themes
- selected papers
- selected datasets
- selected repositories
- evidence gaps and uncertainty
- reviewer notes

### `reports/evidence_table.csv`

Screening table for future review writing. Required columns:

- item_id
- item_type
- title_or_name
- year
- source
- url
- doi_or_identifier
- score
- decision
- review_note
- key_method
- hydrological_model
- calibration_or_optimization_role

### `reports/review_ready_summary.md`

Narrative synthesis for review planning. It should separate:

- confirmed themes
- methods and algorithms
- hydrological models and case domains
- benchmark gaps
- open-source code and data availability
- candidate review sections

### Optional HTML Poster

The optional HTML poster may reuse visual ideas from `academic-radar-poster`. If copied or adapted directly, preserve Apache-2.0 license attribution.

The poster is a presentation layer. It must not replace the evidence table or human-reviewed Markdown report.
