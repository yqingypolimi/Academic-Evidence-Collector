import json
import unittest

from scripts.sources.common import limited_queries
from scripts.sources.arxiv import parse_arxiv_feed
from scripts.sources.crossref import parse_crossref_response
from scripts.sources.github import parse_github_response
from scripts.sources.openalex import parse_openalex_response
from scripts.sources.semantic_scholar import parse_semantic_scholar_response
from scripts.sources.seeds import audit as audit_seed_records
from scripts.sources.seeds import collect as collect_seed_records
from scripts.sources.venue_targeted import target_venue_filter
from scripts.sources.zenodo import parse_zenodo_response


class CollectorParsingTests(unittest.TestCase):
    def test_limited_queries_keeps_llm_hydrology_terms_beyond_hydroagent_prefix(self):
        queries = limited_queries(
            {
                "core": [
                    "HydroAgent",
                    "HydroAgent hydrology",
                    "HydroAgent hydrological",
                    "HydroAgent LLM",
                    "Large Language Models as Calibration Agents in Hydrological Modeling",
                    "large language model hydrological modeling",
                ],
                "expanded": [],
            }
        )

        self.assertIn("Large Language Models as Calibration Agents in Hydrological Modeling", queries)

    def test_parse_arxiv_feed_returns_raw_records(self):
        xml = """<?xml version="1.0"?>
        <feed xmlns="http://www.w3.org/2005/Atom">
          <entry>
            <id>https://arxiv.org/abs/2401.12345</id>
            <updated>2024-01-02T00:00:00Z</updated>
            <published>2024-01-01T00:00:00Z</published>
            <title>Surrogate calibration for hydrological models</title>
            <summary>Bayesian optimization accelerates rainfall-runoff model calibration.</summary>
            <author><name>Alice</name></author>
            <link href="https://arxiv.org/abs/2401.12345" rel="alternate"/>
            <category term="physics.geo-ph"/>
          </entry>
        </feed>"""

        records = parse_arxiv_feed(xml)

        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["source"], "arxiv")
        self.assertEqual(records[0]["identifier"], "2401.12345")
        self.assertIn("Surrogate calibration", records[0]["title"])

    def test_parse_crossref_response_returns_raw_records(self):
        payload = {
            "message": {
                "items": [
                    {
                        "DOI": "10.1000/example",
                        "title": ["Hydrological surrogate optimization"],
                        "abstract": "Surrogate assisted optimization for SWAT calibration.",
                        "URL": "https://doi.org/10.1000/example",
                        "issued": {"date-parts": [[2022, 5, 1]]},
                        "author": [{"given": "Bo", "family": "Chen"}],
                        "container-title": ["Water Resources Research"],
                        "type": "journal-article",
                        "publisher": "Example Publisher",
                    }
                ]
            }
        }

        records = parse_crossref_response(json.dumps(payload))

        self.assertEqual(records[0]["source"], "crossref")
        self.assertEqual(records[0]["doi"], "10.1000/example")
        self.assertEqual(records[0]["year"], "2022")
        self.assertEqual(records[0]["publication_type"], "journal-article")

    def test_parse_openalex_response_returns_raw_records(self):
        payload = {
            "results": [
                {
                    "id": "https://openalex.org/W123",
                    "doi": "https://doi.org/10.1000/example",
                    "title": "Gaussian process emulator for watershed calibration",
                    "abstract_inverted_index": {"Gaussian": [0], "process": [1], "calibration": [2]},
                    "publication_year": 2021,
                    "cited_by_count": 12,
                    "type": "article",
                    "primary_location": {
                        "landing_page_url": "https://example.org/paper",
                        "source": {"display_name": "Water Resources Research"},
                    },
                    "authorships": [{"author": {"display_name": "Carol"}}],
                }
            ]
        }

        records = parse_openalex_response(json.dumps(payload))

        self.assertEqual(records[0]["source"], "openalex")
        self.assertEqual(records[0]["identifier"], "https://openalex.org/W123")
        self.assertIn("Gaussian process", records[0]["title"])
        self.assertEqual(records[0]["publication_type"], "article")
        self.assertEqual(records[0]["venue"], "Water Resources Research")

    def test_parse_zenodo_response_returns_raw_records(self):
        payload = {
            "hits": {
                "hits": [
                    {
                        "id": 123,
                        "doi": "10.5281/zenodo.123",
                        "title": "Code for surrogate hydrological calibration",
                        "metadata": {
                            "description": "Software archive for model calibration.",
                            "creators": [{"name": "Dana"}],
                            "publication_date": "2023-01-01",
                            "resource_type": {"type": "software"},
                        },
                        "links": {"html": "https://zenodo.org/records/123"},
                    }
                ]
            }
        }

        records = parse_zenodo_response(json.dumps(payload))

        self.assertEqual(records[0]["source"], "zenodo")
        self.assertEqual(records[0]["doi"], "10.5281/zenodo.123")
        self.assertEqual(records[0]["resource_type"], "software")

    def test_parse_github_response_returns_raw_records(self):
        payload = {
            "items": [
                {
                    "full_name": "owner/surrogate-hydro",
                    "html_url": "https://github.com/owner/surrogate-hydro",
                    "description": "Surrogate optimization for hydrological model calibration",
                    "stargazers_count": 42,
                    "forks_count": 3,
                    "created_at": "2023-01-01T00:00:00Z",
                    "updated_at": "2024-01-01T00:00:00Z",
                    "license": {"spdx_id": "MIT"},
                    "topics": ["hydrology", "surrogate-model"],
                }
            ]
        }

        records = parse_github_response(json.dumps(payload))

        self.assertEqual(records[0]["source"], "github")
        self.assertEqual(records[0]["identifier"], "owner/surrogate-hydro")
        self.assertEqual(records[0]["stars"], 42)
        self.assertEqual(records[0]["publication_type"], "software-repository")

    def test_parse_semantic_scholar_response_returns_raw_records(self):
        payload = {
            "data": [
                {
                    "paperId": "S2-1",
                    "title": "Large language models for hydrology",
                    "abstract": "This paper evaluates LLM reasoning for hydrological forecasting.",
                    "url": "https://semanticscholar.org/paper/S2-1",
                    "year": 2025,
                    "citationCount": 8,
                    "venue": "Water Resources Research",
                    "publicationTypes": ["JournalArticle"],
                    "externalIds": {"DOI": "10.1000/s2"},
                    "authors": [{"name": "Ada"}],
                }
            ]
        }

        records = parse_semantic_scholar_response(json.dumps(payload))

        self.assertEqual(records[0]["source"], "semantic_scholar")
        self.assertEqual(records[0]["doi"], "10.1000/s2")
        self.assertEqual(records[0]["venue"], "Water Resources Research")
        self.assertEqual(records[0]["publication_type"], "JournalArticle")

    def test_target_venue_filter_marks_targeted_venue_records(self):
        records = target_venue_filter(
            [
                {"venue": "Journal of Hydrology", "publisher": "Elsevier", "title": "A"},
                {"venue": "Unrelated Journal", "publisher": "Unknown", "title": "B"},
            ]
        )

        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["target_venue_group"], "Elsevier")

    def test_target_venue_filter_marks_geophysical_research_letters_as_agu(self):
        records = target_venue_filter(
            [{"venue": "Geophysical Research Letters", "publisher": "Wiley", "title": "A"}]
        )

        self.assertEqual(records[0]["target_venue_group"], "AGU")

    def test_seed_url_records_are_forced_into_raw_records(self):
        class Profile:
            raw = {
                "seed_records": [
                    {
                        "seed_id": "seed_repo",
                        "kind": "url",
                        "value": "https://gitcode.com/dlut-water/HydroAgent",
                    }
                ]
            }

        found, missing = collect_seed_records(Profile(), existing_records=[])

        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["source"], "gitcode_seed_url")
        self.assertEqual(found[0]["seed_status"], "manual_url_record")
        self.assertEqual(missing, [])
        audit_rows = audit_seed_records(Profile(), found, missing)
        self.assertEqual(audit_rows[0]["status"], "found")
        self.assertEqual(audit_rows[0]["found_count"], 1)
