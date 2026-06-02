# Academic Radar Collector Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a reusable Codex skill and workflow that accurately discovers literature and related GitHub/Git evidence for a user-approved research topic, then produces a human-reviewed report for future review writing.

**Architecture:** The workflow is split into intake, collection, normalization, deduplication, scoring, human review, and report generation. Search is blocked until the user approves a search profile. Final reports are blocked until the user reviews the candidate evidence list.

**Tech Stack:** Python, YAML, JSONL, CSV, Markdown, public academic APIs, GitHub API, Git command-line metadata, Codex skill files.

---

## File Structure

- `academic-radar-collector/SKILL.md`: Codex skill instructions and workflow gates.
- `README.md`: Project purpose, MVP scope, keyword groups, and current status.
- `docs/implementation-plan.md`: This implementation plan.
- Future `scripts/collect.py`: Dispatch source-specific collectors.
- Future `scripts/sources/*.py`: arXiv, CrossRef, OpenAlex or Semantic Scholar, Zenodo, GitHub, and Git metadata collectors.
- Future `scripts/normalize.py`: Convert raw records to common paper, dataset, and repository records.
- Future `scripts/deduplicate.py`: Merge duplicate records while preserving evidence links.
- Future `scripts/score.py`: Apply explainable scoring.
- Future `scripts/make_review_sheet.py`: Generate human review sheets.
- Future `scripts/render_report.py`: Generate Markdown, CSV, and optional HTML poster reports.
- Future `examples/surrogate-hydro-calibration/search_profile.yaml`: Approved test profile.
- Future `tests/`: Unit tests for profile validation, normalization, deduplication, scoring, and report rendering.

## Phase 0: Pre-Search Human Review Design

- [ ] Define `search_profile.yaml` schema with topic, keyword groups, exclusions, time window, sources, thresholds, and report goal.
- [ ] Add validation rules that fail if topic, time window, source list, or keyword groups are missing.
- [ ] Add a workflow rule that no collector runs without an approved profile flag.
- [ ] Write tests that prove collection is blocked when `approved: false`.

Expected test command:

```powershell
python -m unittest discover -s tests -v
```

## Phase 1: Academic Source Collection

- [ ] Implement arXiv collection for keyword queries and date filters.
- [ ] Implement CrossRef collection for DOI and journal metadata.
- [ ] Implement OpenAlex or Semantic Scholar collection for citation and concept metadata.
- [ ] Implement Zenodo collection for datasets, software records, and DOI-backed artifacts.
- [ ] Store raw source outputs as JSONL with retrieval timestamps.

Expected test command:

```powershell
python -m pytest tests/test_collectors.py -q
```

## Phase 2: GitHub and Git Evidence Collection

- [ ] Implement GitHub repository search by keyword group.
- [ ] Capture repository URL, owner, stars, forks, topics, license, update time, README snippet, and linked papers where available.
- [ ] For human-approved repositories, collect Git metadata such as latest commit time, release tags, and default branch activity.
- [ ] Keep GitHub/Git records separate from papers until normalization.

Expected test command:

```powershell
python -m pytest tests/test_github_collectors.py -q
```

## Phase 3: Normalization and Deduplication

- [ ] Normalize raw records into `paper`, `dataset`, and `repository` item types.
- [ ] Preserve source identifiers including DOI, arXiv ID, OpenAlex ID, Semantic Scholar ID, Zenodo record ID, and GitHub URL.
- [ ] Deduplicate by DOI, arXiv ID, canonical URL, repository URL, and title similarity.
- [ ] Preserve all duplicate evidence links in each merged record.

Expected test command:

```powershell
python -m pytest tests/test_normalize.py tests/test_deduplicate.py -q
```

## Phase 4: Explainable Scoring

- [ ] Score topic relevance based on keyword-group matches in title, abstract, metadata, README, and topics.
- [ ] Score reliability based on source type, DOI presence, venue metadata, repository activity, and metadata completeness.
- [ ] Score timeliness using publication, release, update, or retrieval dates.
- [ ] Score impact using citation counts where available and GitHub activity for repositories.
- [ ] Score methodological usefulness for the review, especially whether the item discusses surrogate models, calibration, optimization, hydrological models, or named models such as SWAT, XAJ, HBV, and GR4J.
- [ ] Require every score to include a short evidence note.

Expected test command:

```powershell
python -m pytest tests/test_score.py -q
```

## Phase 5: Human Selection Review

- [ ] Generate `review/selection_decisions.csv` with columns for item ID, title, source, score, reason, decision, and reviewer note.
- [ ] Support decisions `keep`, `exclude`, and `maybe`.
- [ ] Block final report generation until all high-scoring records are reviewed or explicitly marked `maybe`.
- [ ] Record review timestamp and reviewer name if provided.

Expected test command:

```powershell
python -m pytest tests/test_review_gate.py -q
```

## Phase 6: Report Generation

- [ ] Generate `reports/radar_report.md` with source summary, trend directions, selected papers, selected repositories, selected datasets, and evidence gaps.
- [ ] Generate `reports/evidence_table.csv` for review-paper screening.
- [ ] Generate `reports/review_ready_summary.md` with human-reviewed themes and candidate sections.
- [ ] Optionally adapt the Apache-2.0 `academic-radar-poster` visual style for `reports/academic_radar_poster.html`, preserving attribution if copied.

Expected test command:

```powershell
python -m pytest tests/test_render_report.py -q
```

## Phase 7: Test Topic Run

- [ ] Create the test profile for `Surrogate based hydrological model calibration or optimization`.
- [ ] Include all confirmed core and expanded keyword groups.
- [ ] Use the time window from `2015-01-01` to present.
- [ ] Run collectors only after the profile is marked approved.
- [ ] Generate a review sheet and pause for human review.
- [ ] After human review, generate the final report artifacts.

Expected run command:

```powershell
python scripts/collect.py --profile examples/surrogate-hydro-calibration/search_profile.yaml
python scripts/normalize.py --run examples/surrogate-hydro-calibration
python scripts/deduplicate.py --run examples/surrogate-hydro-calibration
python scripts/score.py --run examples/surrogate-hydro-calibration
python scripts/make_review_sheet.py --run examples/surrogate-hydro-calibration
```

Final report command after human review:

```powershell
python scripts/render_report.py --run examples/surrogate-hydro-calibration
```

## Timeline

- Day 1: Finalize skill instructions, profile schema, and pre-search human review gate.
- Day 2: Implement arXiv, CrossRef, and OpenAlex or Semantic Scholar collectors.
- Day 3: Implement Zenodo, GitHub, and Git metadata collectors.
- Day 4: Implement normalization, deduplication, and explainable scoring.
- Day 5: Implement human review sheet and report rendering.
- Day 6: Run the surrogate hydrological calibration test profile and perform human review.
- Day 7: Revise scoring and reporting based on review feedback, then freeze v0.1.

## Completion Criteria

- A reusable skill exists and clearly enforces pre-search and pre-report human review.
- The test profile can be used to search for surrogate-based hydrological model calibration or optimization literature.
- Academic and GitHub/Git evidence can be collected, normalized, deduplicated, and scored.
- Reports are generated only from human-reviewed evidence.
- Tests cover profile approval, collection blocking, normalization, deduplication, scoring, review gating, and report rendering.
