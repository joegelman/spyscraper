# Local Positioning Wizard Design

## Goal

Provide an ultra-simple localhost browser wizard that runs Spyscraper's complete cross-domain workflow: collect domains and language themes, crawl or load sample data, generate positioning outputs, and present downloadable results.

## User flow

The interface is a single-page, five-stage wizard:

1. **Domains** — one domain per line, sample/live mode, page limit, and crawl delay.
2. **Themes** — editable theme rows containing a label and comma-separated phrases, plus an optional focus domain.
3. **Review** — concise confirmation of domains, settings, and themes.
4. **Run** — per-domain status and overall progress while crawling and analyzing.
5. **Results** — previews of the saturation and timeline charts plus the complete downloadable report set.

Sample mode is the default and completes quickly with synthetic `.example` crawl records. Live mode runs the existing crawler sequentially and then invokes the same analysis path.

## Architecture

### Local server

`run_wizard.py` starts a Flask development server bound to `127.0.0.1` and opens the browser. It accepts an optional port and a no-browser flag for testing.

`ci/web_wizard.py` owns the Flask application factory, request validation, background job lifecycle, workflow orchestration, and safe result-file serving.

### Browser client

One template contains the wizard markup and small embedded JavaScript state machine. One stylesheet provides a clean, restrained interface with strong step hierarchy, responsive forms, accessible labels, visible keyboard focus, and reduced-motion behavior. No frontend build system or JavaScript framework is introduced.

The browser submits one normalized job specification, polls job state once per second, and renders progress/results. Network failures and invalid input remain visible in the current step rather than resetting the wizard.

### Visual system

The interface takes its cues from the directness of `svgslid.es` and the best small web utilities from 37signals and Apple circa 2007–2010. It should feel like a finished desktop utility in a browser: calm, compact, obvious, and durable rather than like a contemporary SaaS dashboard.

- Overpass is used for the wordmark, page titles, stage titles, and button labels. The required WOFF2 files are vendored locally so the localhost app does not depend on a font CDN.
- Verdana is used for body copy, labels, inputs, tables, progress details, and generated HTML views, with Arial and sans-serif fallbacks.
- The page uses a narrow centered column on warm white, charcoal text, a restrained cobalt accent, pale yellow numbered step markers, and cool gray borders. Success and failure colors appear only when they convey state.
- Surfaces are mostly flat. A small amount of inset shading, one-pixel borders, and restrained corner rounding may be used to evoke the period without faux leather, gloss, gradients, oversized shadows, or ornamental chrome.
- Navigation is a compact numbered sequence rather than a permanent side rail. Forms use conventional labels and native-feeling controls. Primary actions are unmistakable but not oversized.
- At narrow widths, the same linear hierarchy remains intact; controls stack without introducing a separate mobile visual language.

The palette will be expressed as CSS custom properties so the UI, generated Markdown HTML preview, charts, and README imagery use one system. The initial tokens are warm white `#fbfaf6`, paper white `#ffffff`, ink `#252525`, muted ink `#66635f`, cobalt `#315fc3`, pale yellow `#fff1a8`, line gray `#d7d5cf`, success `#39734b`, and failure `#a33b32`. Contrast and focus indicators must meet WCAG AA.

### Mark and repository imagery

The remote Midjourney image currently at the top of the README is replaced with a local, durable identity asset. The existing spider/skyscraper idea is retained but simplified into a flat, legible mark that works at favicon size and in one color. It should use a geometric building silhouette and only enough arachnid structure to preserve the pun; no scene, texture, lighting, lettering, or photorealism.

The final repository assets are:

- a hand-cleaned SVG master using simple paths and the interface palette;
- a square PNG export for social/readme use;
- a small favicon-compatible PNG;
- one wizard screenshot showing the completed interface and its actual output list.

The raster exploration may use the existing README image as a conceptual reference, but the shipped mark is deterministic SVG and does not embed generated bitmap content. All assets live in `docs/assets/` and the application references local files only.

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

## Complete output set

The wizard is additive to Spyscraper's existing pipeline. For every successfully crawled domain it will produce:

- scored pages, snippets, and keep URLs;
- evidence packs;
- `core_web_content_scrape.xlsx` containing all captured pages;
- synthesis input and prompt files;
- an AI-summarized scrape workbook and competitive offering-map DOCX when `OPENAI_API_KEY` is available.

AI processing is optional and explicitly shown in the review screen. If no key is available, the run completes with all deterministic artifacts and labels the AI workbook enrichment and offering-map DOCX as skipped. Sample mode never calls OpenAI.

The cross-domain output directory additionally contains:

- the positioning workbook and two charts;
- `raw_corpus.md`, a single human-readable corpus grouped by domain and page;
- `all_outputs.zip`, containing the complete run directory except the ZIP itself.

`raw_corpus.md` begins with a linked table of contents and a run summary. Every page starts on a numbered Markdown page boundary and includes domain, title, source URL, publication date when known, status, and captured Markdown text. Pages and domains use unambiguous separators. Crawl failures are summarized at the end without invented page content.

## Validation

- Require between two and ten unique domains.
- Accept hostnames only; strip scheme, `www.`, paths, and surrounding whitespace.
- Require one to twelve themes, each with a unique non-empty name and one to twenty non-empty phrases.
- Require page limit between 1 and 300 and delay between 0.1 and 5 seconds.
- Focus domain must be empty or one of the normalized domains.
- Timeline themes default to the first two configured themes.

## Progress and failure behavior

The background job exposes `queued`, `running`, `completed`, or `failed`, a numeric progress percentage, a current-stage message, and per-domain states. Live crawl failures mark the specific domain, continue with remaining domains, and exclude domains without usable pages. Analysis requires at least two successful domains; otherwise the job fails with a clear message.

After crawling, each successful domain advances through scoring, evidence, export, and optional AI report stages. Failure of a deterministic per-domain report marks that domain's report stage as failed but does not delete its crawl or prevent cross-domain analysis when enough crawl data exists. AI failure is reported as a skipped/failed optional artifact and does not fail the overall run.

Sample mode writes deterministic synthetic records for the submitted domains so the UI and outputs reflect the user's selected domains and themes without making network requests.

## Testing

Tests will cover normalization and validation, single-job enforcement, deterministic sample completion, generated output manifests, raw corpus structure and page numbering, ZIP membership, safe downloads, missing/unknown job behavior, optional AI behavior, and failure when too few domains produce data. Existing analysis tests remain authoritative for workbook calculations and charts.

## Local demo acceptance

The completed wizard will be started locally in sample mode and inspected in a browser at desktop and narrow widths. The demo passes when every stage is usable, progress advances without a reload, both chart previews render, the complete artifact list is visible, raw Markdown and ZIP downloads work, workbook/image downloads return the expected MIME types, and no browser console or server errors appear.

## Repository scope

This feature remains generic. It contains no real-company data, competitor names, strategic positioning language, or generated research artifacts. `runs/` is ignored by Git.

## README overhaul

The README is rewritten as the product front door rather than appended with another feature section. It opens with the local mark, a one-sentence explanation, and a short screenshot-led quick start for the wizard. The remaining sections are ordered by user need:

1. what Spyscraper does and when to use it;
2. a three-command local wizard quick start;
3. the complete output matrix, clearly separating deterministic and optional AI artifacts;
4. sample mode versus live mode and `OPENAI_API_KEY` behavior;
5. the run-directory structure and download bundle;
6. CLI and lower-level pipeline usage for automation;
7. configuration examples for domains and language themes;
8. privacy, crawl etiquette, troubleshooting, and development/testing.

The README removes stale commands, remote image dependencies, repetition, and implementation-first exposition. It remains concise enough to scan, uses the same visual vocabulary as the wizard, and explicitly states that generated run data is local and ignored by Git.
