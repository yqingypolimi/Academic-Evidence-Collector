# Academic Evidence Collector

Academic Evidence Collector is a human-reviewed workflow for building a review-ready evidence base from a researcher-approved search profile. It collects papers, preprints, datasets, software archives, and code repositories from structured academic and open-source sources, then normalizes, deduplicates, screens, scores, and exports the results for manual review.

The project is designed for literature-review preparation, technical landscape tracking, and reproducible evidence collection. It emphasizes source traceability, human approval before search, and explicit handling of uncertain or missing metadata.

## Key Features

- Human-reviewed search profiles before any collection starts.
- Multi-source academic collection from arXiv, CrossRef, OpenAlex, Semantic Scholar, Zenodo, and targeted publisher or venue searches.
- Code and repository collection from GitHub/Git-style sources, with support for manual seed URLs.
- User-provided seed titles and URLs that cannot silently disappear because of ranking, API limits, or unsupported hosts.
- Normalization and deduplication across papers, preprints, datasets, software archives, and repositories.
- Publication-status classification for journal articles, conference papers, preprints, datasets, software archives, repositories, and unknown records requiring review.
- Source-grounded per-item digests explaining what each paper or artifact appears to do, based only on collected metadata such as title, abstract, DOI, venue, source, and URL.
- Post-screening rules that separate likely relevant candidates from excluded records while preserving exclusion reasons.
- Incremental search state in `search_manifest.json`, so repeated runs can continue from the last successful search window.
- Review outputs in JSONL, CSV, Markdown, and a filterable HTML dashboard.

## Workflow

```text
Draft search profile
        |
        v
Human review and approval
        |
        v
Collect from academic, repository, archive, and seed sources
        |
        v
Normalize, deduplicate, classify, and score
        |
        v
Post-screen against topic boundaries
        |
        v
Generate evidence table, review sheet, summaries, and HTML dashboard
        |
        v
Human include / maybe / exclude decisions
```

The central rule is simple: collection must not start until the search profile has been reviewed and approved by a human.

## Quick Start

Run the test suite:

```powershell
python -m unittest discover -s tests -v
```

Approve a profile after human review:

```powershell
python -m scripts.approve_profile --profile examples/surrogate-hydro-calibration/search_profile.yaml --reviewer "Reviewer Name"
```

Run collection for an approved profile:

```powershell
python -m scripts.collect --profile examples/surrogate-hydro-calibration/search_profile.yaml --run-dir examples/surrogate-hydro-calibration
```

Run the HydroAgent / LLM hydrology example:

```powershell
python -m scripts.collect --profile examples/hydroagent-llm-hydrology/search_profile.yaml --run-dir examples/hydroagent-llm-hydrology
```

## Project Structure

```text
academic_radar_collector/
  pipeline.py              # normalize, deduplicate, classify, score, screen, and render outputs
  profile.py               # load and validate search profiles

scripts/
  approve_profile.py       # mark a reviewed profile as approved
  collect.py               # run the collection and reporting workflow
  sources/                 # source collectors and seed handling

docs/
  implementation-plan.md
  search-profile-human-review.md
  source-policy.md
  scoring-and-reporting.md

examples/
  surrogate-hydro-calibration/
  hydroagent-llm-hydrology/

tests/
  test_*.py
```

## Search Profiles

A search profile defines the evidence boundary:

- topic title and rationale
- keyword groups
- exclusion concepts
- source list
- time window
- review thresholds
- approval status and reviewer metadata
- optional seed records for must-check papers, repositories, or URLs

The profile approval gate prevents accidental broad searches before the user confirms what should and should not count.

## Outputs

Each run directory can contain:

```text
raw/*.jsonl                                  # raw source records
raw/source_errors.jsonl                      # source failures and API errors
raw/seed_audit.jsonl                         # status of user-provided seed titles and URLs
normalized/items.jsonl                       # normalized records after time-window filtering
normalized/deduped_items.jsonl               # deduplicated records
scored/items_scored.jsonl                    # main review candidates
scored/items_excluded_by_post_screen.jsonl   # excluded records with reasons
review/selection_decisions.csv               # human review sheet
reports/evidence_table.csv                   # review-ready evidence table
reports/review_ready_summary.md              # compact review summary
reports/review_dashboard.html                # filterable human-review dashboard
search_manifest.json                         # incremental search state and run history
run_summary.json                             # latest run summary
```

The HTML dashboard uses Chinese interface labels for manual review while preserving original English paper titles, DOI strings, source names, venue names, publication-status enums, and years.

## Example: Surrogate Hydrological Calibration

The first example profile searches for surrogate-based hydrological model calibration or optimization.

Scope:

- Time window: 2015-01-01 to present.
- Academic sources: arXiv, CrossRef, OpenAlex or Semantic Scholar, Zenodo.
- Code sources: GitHub Search and Git repository metadata.
- Human review required before final report generation.

Latest completed run:

- Raw records: 60.
- Normalized records after time-window filtering: 60.
- Deduplicated and scored candidates: 38.
- Source errors: none in the latest run.
- Publication-status distribution: 19 peer-reviewed journal articles, 7 preprints, 1 conference paper, 4 datasets, 1 software archive, and 6 unknown records requiring review.

## Example: HydroAgent / LLM / Agent-Based Hydrology

The second approved profile searches for HydroAgent, LLM reasoning, and agent-based hydrology.

Scope:

- Time window: 2025-01-01 to present.
- Sources: arXiv, CrossRef, OpenAlex, Semantic Scholar, venue-targeted CrossRef/OpenAlex, Zenodo, GitHub/Git metadata, and user-provided seed records.
- Venue-targeted groups: AGU/Wiley, Elsevier, MDPI, Frontiers, HESS/GMD, Water Resources Research, Journal of Hydrology, and Nature Portfolio venues.

Latest completed run:

- Raw records: 200.
- Normalized records after the 2025-present window: 199.
- Deduplicated records before post-screening: 76.
- Main human-review candidates after post-screening: 26.
- Post-screen excluded records: 50, written with explicit exclusion reasons.
- Seed audit records: 8 user-provided titles or URLs checked; all 8 were found or retained.
- Source errors: Semantic Scholar returned HTTP 429; general GitHub search failed locally, but user-provided GitHub/GitCode seed URLs were retained as manual repository records.

Important retrieved or retained evidence includes:

- `Large Language Models as Calibration Agents in Hydrological Modeling: Feasibility and Limitations`, retrieved as a peer-reviewed AGU/Wiley item in *Geophysical Research Letters* with DOI `10.1029/2025GL120043`.
- User-provided title seeds for hydrological analysis, hydropower operation, disaster assessment, flash-flood identification, and groundwater inverse modeling.
- User-provided GitHub/GitCode repository URLs, retained as manual repository records.

## Reuse Strategy

The workflow reuses ideas from existing academic-search and review-writing skills:

- `nature-academic-search`: multi-source routing, DOI-aware metadata collection, venue-targeted search, and citation verification concepts.
- `academic-research-suite`: systematic review documentation, inclusion/exclusion transparency, evidence-level labeling, and source-quality limitations.

It does not rely on generic web search as the core collector. Structured source records and durable evidence files are preferred wherever possible.

## Known Limitations

- Per-item digests are metadata-grounded summaries, not full-paper readings.
- If an abstract is missing, the digest explicitly records `title+metadata` and `abstract_missing`.
- Different upstream APIs support different date filters. The manifest stores full timestamps, while some sources only accept date-level windows.
- Semantic Scholar and other public APIs may rate-limit requests.
- X and LinkedIn are treated as manual or credentialed OSINT sources, not automatic scrapers.
- Some Git/GitCode-style repository URLs are retained as manual URL evidence when direct repository metadata cannot be fetched automatically.

## Development Notes

Run all tests:

```powershell
python -m unittest discover -s tests -v
```

The test suite covers:

- profile validation and approval gating
- collector parsing
- seed retention and seed audit behavior
- target venue classification
- publication-status classification
- HydroAgent / LLM-hydrology post-screening
- repository deduplication by URL
- review decision preservation
- incremental search-window state

## License

No license has been selected yet.
