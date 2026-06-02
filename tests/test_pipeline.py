import csv
import json
from pathlib import Path
import tempfile
import unittest

from academic_radar_collector.pipeline import (
    deduplicate_items,
    enrich_items_for_review,
    filter_items_by_profile,
    merge_review_decisions,
    normalize_records,
    post_screen_items_for_profile,
    render_reports,
    resolve_search_window,
    score_items,
    update_search_state,
    write_review_sheet,
)
from academic_radar_collector.profile import validate_search_profile


ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "examples" / "surrogate-hydro-calibration" / "search_profile.yaml"


class PipelineTests(unittest.TestCase):
    def test_normalize_deduplicate_score_and_render(self):
        profile = validate_search_profile(PROFILE)
        raw_records = [
            {
                "source": "arxiv",
                "identifier": "2401.12345",
                "title": "Surrogate calibration for hydrological models",
                "abstract": "Bayesian optimization accelerates rainfall-runoff model calibration.",
                "url": "https://arxiv.org/abs/2401.12345",
                "published_at": "2024-01-01",
                "authors": ["Alice"],
            },
            {
                "source": "crossref",
                "identifier": "10.1000/example",
                "doi": "10.1000/example",
                "title": "Surrogate calibration for hydrological models",
                "abstract": "Bayesian optimization accelerates rainfall-runoff model calibration.",
                "url": "https://doi.org/10.1000/example",
                "published_at": "2024-01-01",
                "authors": ["Alice"],
            },
            {
                "source": "github",
                "identifier": "owner/surrogate-hydro",
                "title": "owner/surrogate-hydro",
                "abstract": "Surrogate optimization for hydrological model calibration",
                "url": "https://github.com/owner/surrogate-hydro",
                "updated_at": "2024-01-01T00:00:00Z",
                "stars": 42,
            },
        ]

        items = normalize_records(raw_records)
        deduped = deduplicate_items(items)
        scored = score_items(deduped, profile)

        self.assertEqual(len(deduped), 2)
        self.assertGreaterEqual(scored[0]["score"], 60)
        self.assertIn("score_notes", scored[0])

        with tempfile.TemporaryDirectory() as temp_dir:
            run_dir = Path(temp_dir)
            review_path = write_review_sheet(scored, run_dir)
            report_paths = render_reports(scored, run_dir, profile)

            with review_path.open("r", encoding="utf-8", newline="") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(rows[0]["decision"], "maybe")
            self.assertTrue(report_paths["radar_report"].exists())
            self.assertTrue(report_paths["evidence_table"].exists())
            self.assertTrue(report_paths["review_ready_summary"].exists())
            self.assertTrue(report_paths["review_dashboard"].exists())
            dashboard = report_paths["review_dashboard"].read_text(encoding="utf-8")
            self.assertIn("人工审核台账", dashboard)
            self.assertIn("期刊/来源", dashboard)
            self.assertIn("年份", dashboard)

    def test_jsonl_roundtrip_shape_for_scored_items(self):
        profile = validate_search_profile(PROFILE)
        items = normalize_records(
            [
                {
                    "source": "zenodo",
                    "identifier": "123",
                    "doi": "10.5281/zenodo.123",
                    "title": "Code for surrogate hydrological calibration",
                    "abstract": "Software archive for model calibration.",
                    "url": "https://zenodo.org/records/123",
                    "published_at": "2023-01-01",
                }
            ]
        )
        scored = score_items(items, profile)
        encoded = json.dumps(scored[0])
        decoded = json.loads(encoded)

        self.assertEqual(decoded["item_type"], "dataset")
        self.assertIn("score", decoded)

    def test_repository_dedup_keeps_same_name_different_urls(self):
        items = normalize_records(
            [
                {
                    "source": "gitcode_seed_url",
                    "identifier": "HydroAgent",
                    "title": "HydroAgent",
                    "url": "https://gitcode.com/dlut-water/HydroAgent",
                },
                {
                    "source": "gitcode_seed_url",
                    "identifier": "HydroAgent",
                    "title": "HydroAgent",
                    "url": "https://gitcode.com/m0_50105947/HydroAgent",
                },
            ]
        )

        deduped = deduplicate_items(items)

        self.assertEqual(len(deduped), 2)

    def test_irrelevant_dataset_does_not_score_as_high_priority_from_query_alone(self):
        profile = validate_search_profile(PROFILE)
        items = normalize_records(
            [
                {
                    "source": "zenodo",
                    "identifier": "irrelevant",
                    "title": "Teleparallel collider companion code",
                    "abstract": "Companion code for resonant wave defects in a vacuum.",
                    "url": "https://zenodo.org/records/irrelevant",
                    "query": "surrogate-based hydrological model calibration",
                    "published_at": "2026-01-01",
                }
            ]
        )

        scored = score_items(items, profile)

        self.assertLess(scored[0]["score"], 60)

    def test_hydrology_only_record_does_not_match_hydroagent_profile(self):
        import tempfile

        profile_text = PROFILE.read_text(encoding="utf-8")
        profile_text = profile_text.replace(
            "profile_id: surrogate_hydro_calibration_v0",
            "profile_id: hydroagent_llm_hydrology_test",
        )
        profile_text = profile_text.replace(
            'title: "Surrogate-based hydrological model calibration or optimization"',
            'title: "HydroAgent and LLM-based hydrology"',
        )
        profile_text = profile_text.replace(
            '- "surrogate-based hydrological model calibration"\n'
            '    - "surrogate-assisted hydrological model optimization"\n'
            '    - "hydrological model calibration surrogate model"\n'
            '    - "hydrological model optimization emulator"',
            '- "HydroAgent hydrology"\n'
            '    - "LLM hydrology"\n'
            '    - "large language model hydrological modeling"\n'
            '    - "language agent hydrology"',
        )
        profile_text = profile_text.replace(
            '- "Bayesian optimization hydrological model calibration"',
            '- "foundation model hydrology"',
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            profile_path = Path(temp_dir) / "profile.yaml"
            profile_path.write_text(profile_text, encoding="utf-8")
            profile = validate_search_profile(profile_path)

            items = normalize_records(
                [
                    {
                        "source": "crossref",
                        "identifier": "generic",
                        "title": "Some remarks about modelling in hydrology",
                        "abstract": "This paper discusses forward and inverse modelling in hydrology.",
                        "url": "https://example.org/generic",
                        "published_at": "2024-01-01",
                    },
                    {
                        "source": "crossref",
                        "identifier": "llm",
                        "title": "Large language models for hydrological applications",
                        "abstract": "This study evaluates GPT and multimodal LLMs for hydrology.",
                        "url": "https://example.org/llm",
                        "published_at": "2024-01-01",
                    },
                ]
            )

            scored = score_items(items, profile)

        generic = next(item for item in scored if item["doi_or_identifier"] == "generic")
        llm = next(item for item in scored if item["doi_or_identifier"] == "llm")
        self.assertLess(generic["score"], 55)
        self.assertGreater(llm["score"], generic["score"])

    def test_filter_items_by_profile_removes_records_before_start_year(self):
        profile = validate_search_profile(PROFILE)
        items = normalize_records(
            [
                {
                    "source": "crossref",
                    "identifier": "old",
                    "title": "Old surrogate hydrological calibration paper",
                    "abstract": "Surrogate calibration for hydrological models.",
                    "url": "https://example.org/old",
                    "published_at": "2014-01-01",
                },
                {
                    "source": "crossref",
                    "identifier": "new",
                    "title": "New surrogate hydrological calibration paper",
                    "abstract": "Surrogate calibration for hydrological models.",
                    "url": "https://example.org/new",
                    "published_at": "2016-01-01",
                },
            ]
        )

        filtered = filter_items_by_profile(items, profile)

        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0]["doi_or_identifier"], "new")

    def test_enrich_items_adds_publication_status_and_source_grounded_digest(self):
        profile = validate_search_profile(PROFILE)
        items = normalize_records(
            [
                {
                    "source": "crossref",
                    "identifier": "10.1016/example",
                    "doi": "10.1016/example",
                    "title": "Surrogate global optimization for hydrological model calibration",
                    "abstract": "This study calibrates a rainfall-runoff model using surrogate global optimization. Results reduce simulation cost.",
                    "url": "https://doi.org/10.1016/example",
                    "published_at": "2024-01-01",
                    "publication_type": "journal-article",
                    "venue": "Journal of Hydrology",
                },
                {
                    "source": "arxiv",
                    "identifier": "2401.12345",
                    "title": "Hydrological emulator preprint",
                    "abstract": "A preprint about emulators for catchment modeling.",
                    "url": "https://arxiv.org/abs/2401.12345",
                    "published_at": "2024-01-01",
                },
            ]
        )

        enriched = enrich_items_for_review(score_items(items, profile), profile, "2026-06-02T00:00:00+00:00")

        journal = next(item for item in enriched if item["source"] == "crossref")
        preprint = next(item for item in enriched if item["source"] == "arxiv")
        self.assertEqual(journal["publication_status"], "peer_reviewed_journal_article")
        self.assertEqual(preprint["publication_status"], "preprint")
        self.assertIn("what_it_does", journal["article_digest"])
        self.assertIn("surrogate", journal["article_digest"]["method_signals"])
        self.assertEqual(journal["evidence_basis"], "title+abstract+metadata")
        self.assertIn("基于标题、摘要和元数据判断", journal["article_digest"]["what_it_does"])
        self.assertEqual(journal["source_quality"]["target_venue_group"], "Elsevier")
        self.assertEqual(journal["source_quality"]["evidence_level"], "peer_reviewed_published")

    def test_openalex_arxiv_location_is_classified_as_preprint(self):
        profile = validate_search_profile(PROFILE)
        items = normalize_records(
            [
                {
                    "source": "openalex",
                    "identifier": "https://openalex.org/W1",
                    "title": "HydroAgent preprint",
                    "abstract": "A large language model agent for hydrologic model calibration.",
                    "url": "https://arxiv.org/abs/2605.17792",
                    "published_at": "2026",
                    "publication_type": "article",
                    "venue": "ArXiv.org",
                }
            ]
        )

        enriched = enrich_items_for_review(score_items(items, profile), profile, "2026-06-02T00:00:00+00:00")

        self.assertEqual(enriched[0]["publication_status"], "preprint")

    def test_post_screen_excludes_llm_only_records_without_hydrology_context(self):
        profile = validate_search_profile(PROFILE)
        items = enrich_items_for_review(
            score_items(
                normalize_records(
                    [
                        {
                            "source": "crossref",
                            "identifier": "llm-only",
                            "title": "A Large Language Model Interface for Cycle Modeling",
                            "abstract": "This work studies LLM agents for mechanical design.",
                            "url": "https://example.org/llm-only",
                            "published_at": "2025-01-01",
                        },
                        {
                            "source": "crossref",
                            "identifier": "llm-hydro",
                            "title": "Large Language Models as Calibration Agents in Hydrological Modeling",
                            "abstract": "Large language models calibrate hydrological models for streamflow simulation.",
                            "url": "https://example.org/llm-hydro",
                            "published_at": "2025-01-01",
                        },
                    ]
                ),
                profile,
            ),
            profile,
            "2026-06-02T00:00:00+00:00",
        )

        kept, excluded = post_screen_items_for_profile(items, profile)

        self.assertEqual([item["doi_or_identifier"] for item in kept], ["llm-hydro"])
        self.assertEqual(excluded[0]["doi_or_identifier"], "llm-only")

    def test_review_decision_merge_preserves_human_review_fields(self):
        profile = validate_search_profile(PROFILE)
        items = enrich_items_for_review(
            score_items(
                normalize_records(
                    [
                        {
                            "source": "crossref",
                            "identifier": "10.1000/keep",
                            "doi": "10.1000/keep",
                            "title": "Surrogate hydrological calibration paper",
                            "abstract": "Surrogate optimization calibrates a catchment model.",
                            "url": "https://doi.org/10.1000/keep",
                            "published_at": "2024-01-01",
                        }
                    ]
                ),
                profile,
            ),
            profile,
            "2026-06-02T00:00:00+00:00",
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            run_dir = Path(temp_dir)
            review_dir = run_dir / "review"
            review_dir.mkdir()
            (review_dir / "selection_decisions.csv").write_text(
                "item_id,doi_or_identifier,decision,review_note,first_seen_at\n"
                "paper_0001,10.1000/keep,include,core evidence,2026-06-01T00:00:00+00:00\n",
                encoding="utf-8",
            )

            merged = merge_review_decisions(items, run_dir)

        self.assertEqual(merged[0]["decision"], "include")
        self.assertEqual(merged[0]["review_note"], "core evidence")
        self.assertEqual(merged[0]["first_seen_at"], "2026-06-01T00:00:00+00:00")

    def test_search_state_drives_incremental_window(self):
        profile = validate_search_profile(PROFILE)
        with tempfile.TemporaryDirectory() as temp_dir:
            run_dir = Path(temp_dir)
            window = resolve_search_window(run_dir, profile, "2026-06-02T10:00:00+00:00")
            self.assertEqual(window["start_date"], "2015-01-01")

            update_search_state(
                run_dir,
                profile,
                window,
                "2026-06-02T10:00:00+00:00",
                "2026-06-02T10:02:00+00:00",
                {"scored_records": 3},
            )
            next_window = resolve_search_window(run_dir, profile, "2026-06-03T10:00:00+00:00")

        self.assertEqual(next_window["start_date"], "2026-06-02")
        self.assertEqual(next_window["end_date"], "2026-06-03")
