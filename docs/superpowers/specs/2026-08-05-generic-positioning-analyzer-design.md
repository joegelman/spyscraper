# Generic Positioning Analyzer Design

## Goal

Add a reusable cross-domain positioning-analysis stage to Spyscraper without publishing any company-specific strategy, competitor intelligence, market vocabulary, crawl corpus, or generated research artifacts.

## Scope

The feature will read the existing `pages.jsonl` crawl format across multiple domains and quantify how often user-defined language themes appear:

- anywhere in each crawled site;
- on each site's homepage;
- in title and heading metadata;
- over time on dated pages.

It will generate an Excel workbook and static charts suitable for subsequent analysis. Theme definitions and timeline selections will come from user-provided configuration rather than an embedded industry lexicon.

## Components

### Crawl metadata

Extend crawl records with optional, backward-compatible fields:

- `title`: page title text;
- `headings`: prominent heading text captured as a list;
- `published`: best-effort publication month in `YYYY-MM` form.

Existing records lacking these fields remain valid.

### Analysis module

Add `ci/positioning.py` with isolated functions for:

- loading all `pages.jsonl` files below a root directory;
- consolidating `www` and subdomain records by registered domain;
- matching configurable phrase clusters safely;
- calculating per-domain presence and mention counts;
- calculating homepage and heading prominence;
- calculating first-seen dates on dated non-homepage pages;
- exporting a workbook;
- rendering saturation and timeline charts.

The module will contain no real company names or market-specific default themes.

### CLI

Add `run_positioning.py` with required `--themes` configuration and optional controls for input root, output directory, focus domain, and timeline themes. Invalid or empty configurations will fail with actionable messages.

### Documentation and examples

Update the README with the crawl-to-positioning workflow. Add a neutral example configuration containing synthetic themes only. Do not commit generated workbooks, charts, crawl data, or real-domain examples.

### Tests

Use a temporary synthetic crawl corpus with `.example` domains. Tests will cover:

- phrase matching and word boundaries;
- domain consolidation;
- anywhere/homepage/heading presence;
- first-seen timeline calculation;
- workbook sheet structure and formulas;
- chart creation;
- CLI validation.

## Output contract

The workbook will contain summary, presence, mentions, terms, heading prominence, and timeline sheets. Calculated shares and totals will remain auditable through worksheet formulas where practical. Charts will use the same computed analysis result and never rely on hardcoded category names.

## Privacy and repository hygiene

The implementation must pass a repository scan confirming the absence of the subject company name, its product names, supplied competitor domains, and strategic positioning language. Local research files under `/Users/joe/spyscraper-main` and `/Users/joe/Desktop/files` will not be copied into the repository.

## Verification

Completion requires:

1. automated tests passing;
2. generated workbook inspected for expected values and formula errors;
3. every generated sheet rendered and visually checked;
4. charts opened and checked for clipping or blank output;
5. privacy scan passing;
6. clean git diff containing only the generic mechanics, documentation, configuration example, and tests.
