---
name: academic-radar-collector
description: >
  Use when the user wants to build a reusable academic radar, literature monitoring,
  review evidence collection, or research source discovery workflow. This skill
  requires a pre-search human review gate: confirm the topic, keyword groups,
  exclusions, source list, and time window before running any search. It then
  supports collection from academic sources, Zenodo, GitHub, and Git metadata,
  followed by deduplication, scoring, human selection review, and report generation.
---

# Academic Radar Collector

## Non-Negotiable Gate

Do not search, collect, score, summarize, or generate final reports until the user has approved a search profile.

The approved search profile must include:

- Research topic.
- Included keyword groups.
- Optional exclusion keywords.
- Time window.
- Source list.
- Human review criteria.
- Report goal.

If any of these fields are missing, ask the user to confirm them before proceeding.

## Default MVP Profile

Topic:

`Surrogate based hydrological model calibration or optimization`

Time window:

`2015-01-01` to present.

Sources:

- arXiv
- CrossRef
- OpenAlex or Semantic Scholar
- Zenodo
- GitHub Search
- Git repository metadata for human-approved repositories

Do not automatically collect X or LinkedIn in the MVP. Manual links supplied by the user may be included as evidence records.

## Keyword Groups

Use both groups unless the user removes terms during the pre-search review.

Core group:

- surrogate-based hydrological model calibration
- surrogate-assisted hydrological model optimization
- hydrological model calibration surrogate model
- hydrological model optimization emulator

Expanded group:

- Bayesian optimization hydrological model calibration
- Gaussian process surrogate hydrological calibration
- machine learning surrogate hydrological model calibration
- deep learning surrogate hydrological model optimization
- multi-objective calibration hydrological model surrogate
- SWAT calibration surrogate optimization
- XAJ model calibration surrogate optimization
- HBV model calibration surrogate optimization

## Workflow

### 1. Search Profile Review

Create or update `search_profile.yaml` from the user request. Present it to the user for approval. Stop here until the user confirms.

### 2. Collection

After approval, collect raw records from each enabled source. Store raw records by source so later audits can distinguish API metadata from derived summaries.

### 3. Normalization

Normalize records into three item types:

- `paper`
- `dataset`
- `repository`

Every normalized record must preserve source URL, retrieval time, title/name, date, authors or maintainers where available, and source-specific identifiers.

### 4. Deduplication

Deduplicate by DOI, arXiv ID, canonical URL, repository URL, and title similarity. Preserve duplicate source links as evidence rather than discarding them silently.

### 5. Scoring

Score each record with explicit evidence:

- Topic relevance.
- Source reliability.
- Timeliness.
- Academic or software impact.
- Methodological usefulness for the review.

Do not assign a score without a short reason and source-backed evidence.

### 6. Human Selection Review

Generate a review sheet with `keep`, `exclude`, and `maybe` decisions. Stop until the user reviews the candidate list.

### 7. Report Generation

Only after human selection review, generate:

- `radar_report.md`
- `evidence_table.csv`
- `review_ready_summary.md`
- Optional `academic_radar_poster.html`

## Output Standard

Never fabricate papers, repositories, datasets, DOIs, citations, metrics, or experimental results. If a field is unavailable, mark it as missing and keep the source record for human review.
