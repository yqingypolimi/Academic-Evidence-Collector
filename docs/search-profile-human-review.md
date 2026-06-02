# Search Profile Human Review

This document defines the pre-search review gate for Academic Radar Collector.

## Why This Gate Exists

The collector must not decide the research scope by itself. For review-oriented work, the user must confirm what counts as relevant before any automated search begins. This avoids collecting a large but misaligned evidence base.

## Review Target

For the first test run, review:

`examples/surrogate-hydro-calibration/search_profile.yaml`

## Human Review Checklist

Before setting `approved: true`, confirm these items:

- The topic title describes the intended review scope.
- The time window is acceptable.
- The source list is acceptable.
- Both the core and expanded keyword groups should be included.
- Related terms are useful and not too broad.
- Exclusion candidates are correct.
- Screening rules match what should be kept or excluded.
- Scoring dimensions and thresholds are acceptable.
- X and LinkedIn are manual-only sources for the MVP.

## Approval Rule

Search is allowed only when:

```yaml
approved: true
approval:
  required_before_search: true
  reviewer_name: "<reviewer>"
  reviewed_at: "<ISO timestamp>"
```

If `approved` is `false`, collectors must exit before contacting any source.

## Suggested Reviewer Decisions

Use these edits during review:

- Remove a keyword if it is too broad.
- Add a keyword if an important phrase is missing.
- Add an exclusion if early searches are likely to retrieve irrelevant domains.
- Lower the start date only if older foundational papers are needed.
- Choose either OpenAlex or Semantic Scholar first if API constraints require a single metadata graph.

## First-Pass Recommendation

Keep all confirmed keyword groups for the first test. The topic is specialized enough that broadening with Bayesian optimization, Gaussian process, emulator, and named hydrological models is likely helpful. The most important risk is false positives from biomedical "surrogate marker/endpoint" literature, so those exclusions should remain active.
