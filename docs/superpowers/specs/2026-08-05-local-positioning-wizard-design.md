# Local Positioning Wizard Design

## Goal

Provide an ultra-simple localhost browser wizard that runs Spyscraper's complete cross-domain workflow: collect domains and language themes, crawl or load sample data, generate positioning outputs, and present downloadable results.

## User flow

The interface is a single-page, five-stage wizard:

1. **Domains** — one domain per line, sample/live mode, page limit, and crawl delay.
2. **Themes** — editable theme rows containing a label and comma-separated phrases, plus an optional focus domain.
3. **Review** — concise confirmation of domains, settings, and themes.
4. **Run** — per-domain status and overall progress while crawling and analyzing.
5. **Results** — previews of the saturation and timeline charts plus workbook/image downloads.

Sample mode is the default and completes quickly with synthetic `.example` crawl records. Live mode runs the existing crawler sequentially and then invokes the same analysis path.

## Architecture

### Local server

`run_wizard.py` starts a Flask development server bound to `127.0.0.1` and opens the browser. It accepts an optional port and a no-browser flag for testing.

`ci/web_wizard.py` owns the Flask application factory, request validation, background job lifecycle, workflow orchestration, and safe result-file serving.

### Browser client

One template contains the wizard markup and small embedded JavaScript state machine. One stylesheet provides a clean, restrained interface with strong step hierarchy, responsive forms, accessible labels, visible keyboard focus, and reduced-motion behavior. No frontend build system or JavaScript framework is introduced.

The browser submits one normalized job specification, polls job state once per second, and renders progress/results. Network failures and invalid input remain visible in the current step rather than resetting the wizard.

### Jobs and output isolation

Only one job may run at a time. Job state is held in memory behind a lock. Each accepted run receives a server-generated identifier and writes beneath `runs/<job-id>/`:

```text
runs/<job-id>/
├── data/<domain>/crawl/pages.jsonl
└── positioning/
    ├── positioning_saturation.xlsx
    ├── positioning_saturation.png
    └── positioning_timeline.png
```

The client cannot supply filesystem paths or job identifiers. Download requests resolve only known output keys from the completed job manifest, preventing traversal.

## Validation

- Require between two and ten unique domains.
- Accept hostnames only; strip scheme, `www.`, paths, and surrounding whitespace.
- Require one to twelve themes, each with a unique non-empty name and one to twenty non-empty phrases.
- Require page limit between 1 and 300 and delay between 0.1 and 5 seconds.
- Focus domain must be empty or one of the normalized domains.
- Timeline themes default to the first two configured themes.

## Progress and failure behavior

The background job exposes `queued`, `running`, `completed`, or `failed`, a numeric progress percentage, a current-stage message, and per-domain states. Live crawl failures mark the specific domain, continue with remaining domains, and exclude domains without usable pages. Analysis requires at least two successful domains; otherwise the job fails with a clear message.

Sample mode writes deterministic synthetic records for the submitted domains so the UI and outputs reflect the user's selected domains and themes without making network requests.

## Testing

Tests will cover normalization and validation, single-job enforcement, deterministic sample completion, generated output manifests, safe downloads, missing/unknown job behavior, and failure when too few domains produce data. Existing analysis tests remain authoritative for workbook calculations and charts.

## Local demo acceptance

The completed wizard will be started locally in sample mode and inspected in a browser at desktop and narrow widths. The demo passes when every stage is usable, progress advances without a reload, both chart previews render, workbook/image downloads return the expected MIME types, and no browser console or server errors appear.

## Repository scope

This feature remains generic. It contains no real-company data, competitor names, strategic positioning language, or generated research artifacts. `runs/` is ignored by Git.
