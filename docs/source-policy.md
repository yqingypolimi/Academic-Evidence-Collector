# Source Policy

This document defines how Academic Radar Collector should treat each source in the MVP.

## Source Priority

Use structured sources before generic web search. Structured sources are easier to audit, deduplicate, and cite.

Priority order:

1. arXiv for preprints and fast-moving research.
2. CrossRef for DOI and publisher metadata.
3. OpenAlex or Semantic Scholar for concepts, citations, and related works.
4. Zenodo for datasets, software artifacts, and DOI-backed archives.
5. GitHub Search for code repositories.
6. Git metadata only for repositories approved by the human reviewer.
7. Manual links for X, LinkedIn, project pages, blogs, and other open web sources.

## arXiv

Use arXiv to find preprints, recent methods, and early signals. Preserve arXiv ID, title, authors, categories, abstract, submitted date, updated date, and URL.

arXiv results should not be treated as peer-reviewed unless the metadata or linked paper clearly shows a later venue.

## CrossRef

Use CrossRef to verify DOI, publisher, journal or conference metadata, publication date, and canonical links. CrossRef is best used as a verification and enrichment source rather than the only discovery source.

## OpenAlex or Semantic Scholar

Use one of these as the citation and concept graph source in the MVP. If both are available, keep their IDs separately.

Use this source to enrich:

- citation counts
- referenced works
- related works
- concepts or fields
- author and institution metadata

Citation counts are ranking signals, not quality proof.

## Zenodo

Use Zenodo for datasets, software records, archived code, and DOI-backed research artifacts. Zenodo records may connect papers to reproducible assets and should be linked to paper or repository records when possible.

## GitHub Search

Use GitHub Search to find repositories related to the approved keyword groups. Collect only public metadata during initial search:

- repository URL
- owner and name
- description
- topics
- stars and forks
- license
- default branch
- last pushed time
- README snippet when available

Do not clone repositories during initial search. Cloning or Git metadata extraction is only allowed after human review marks a repository as `keep` or explicitly requests inspection.

## Git Metadata

Use Git metadata for human-approved repositories only. Collect:

- latest commit date
- release tags
- default branch activity
- whether the repository appears maintained
- links to papers, DOIs, arXiv pages, datasets, or documentation

Do not use Git activity as a substitute for scientific relevance.

## Manual Web Sources

X, LinkedIn, project homepages, blog posts, and lab pages are manual-only in the MVP. The user may provide links, and those links can be recorded as evidence records.

Do not scrape X or LinkedIn automatically. Their access rules, API limits, and reproducibility constraints make them unsuitable for the MVP collector.

## Evidence Requirements

Every collected item must preserve:

- source name
- retrieval timestamp
- source URL
- source identifier when available
- raw metadata file reference
- short reason why the source was included

If a source has incomplete metadata, keep the record but mark the missing fields explicitly.
