<p align="center">
  <img src="docs/assets/spyscraper-mark.png" width="112" alt="Spyscraper">
</p>

# Spyscraper

Spyscraper turns a market’s public websites into source evidence, per-company reports, and a cross-market map of the language everyone is claiming.

It runs locally. Start with a deterministic sample, then switch to a live crawl when the workflow looks right.

![Spyscraper local wizard](docs/assets/wizard.png)

## Quick start

```bash
git clone https://github.com/joegelman/spyscraper.git
cd spyscraper
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python run_wizard.py
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765), keep **Sample** selected, and run the pre-filled example. No network access or API key is used in sample mode.

For a different port or no automatic browser launch:

```bash
python run_wizard.py --no-browser --port 8770
```

## What one run produces

The browser wizard is additive: it runs the individual-company evidence pipeline for every domain and then builds the cross-domain positioning analysis.

| Scope | Artifact | What it contains |
|---|---|---|
| Every page | `pages.jsonl` | Raw captured metadata and readable page text |
| Every domain | `pages_scored.jsonl` | Page-level relevance scores and keep decisions |
| Every domain | `snippets.jsonl` | Ranked, evidence-bearing paragraphs |
| Every domain | `keep_urls.txt` | URLs retained for deeper analysis |
| Every domain | `evidence_packs.jsonl` | Compact source bundles grouped by URL |
| Every domain | `core_web_content_scrape.xlsx` | Full structured page workbook |
| Every domain | `synthesis_input.json` | Compact evidence prepared for an LLM |
| Every domain | `synthesis_prompt.txt` | A ready-to-use, evidence-constrained prompt |
| Every domain, optional | `core_web_content_scrape_summarized.xlsx` | AI summaries added to the page workbook |
| Every domain, optional | `competitive_offering_map.docx` | AI-generated offering map with source evidence |
| Whole market | `positioning_saturation.xlsx` | Summary, presence, mentions, phrase, heading, and timeline sheets |
| Whole market | `positioning_saturation.png` | Share-of-market language saturation chart |
| Whole market | `positioning_timeline.png` | First-seen language timeline |
| Whole market | `raw_corpus.md` | Linked, numbered Markdown pages for the complete crawl |
| Whole run | `all_outputs.zip` | Every generated file in one download |

AI artifacts are optional. A live run adds them when `OPENAI_API_KEY` is set; missing credentials or an AI failure do not discard the deterministic crawl, evidence, spreadsheets, charts, or corpus.

## Sample and live modes

**Sample mode** creates small synthetic crawl records for the domains and themes entered in the wizard. It is deterministic, makes no network requests, and never calls OpenAI. Use it to test installation, outputs, and downstream automation.

**Live mode** crawls the submitted public sites sequentially, respecting the page limit and request delay. A failed domain is reported without erasing successful domains. Cross-domain analysis requires usable data from at least two domains.

To enable the optional AI workbooks and offering maps for live runs, set the key in your shell—not in the browser:

```bash
export OPENAI_API_KEY="your-key"
python run_wizard.py
```

## Run directory

Every browser run receives a server-generated ID and stays beneath `runs/`. The browser cannot choose a filesystem path or download anything outside its own manifest.

```text
runs/<run-id>/
├── data/
│   └── <domain>/
│       ├── crawl/pages.jsonl
│       ├── scored/
│       │   ├── pages_scored.jsonl
│       │   ├── snippets.jsonl
│       │   └── keep_urls.txt
│       ├── evidence/evidence_packs.jsonl
│       └── export/
│           ├── core_web_content_scrape.xlsx
│           ├── synthesis_input.json
│           ├── synthesis_prompt.txt
│           ├── core_web_content_scrape_summarized.xlsx  # optional
│           └── competitive_offering_map.docx            # optional
└── positioning/
    ├── positioning_saturation.xlsx
    ├── positioning_saturation.png
    ├── positioning_timeline.png
    ├── raw_corpus.md
    └── all_outputs.zip
```

`runs/` is ignored by Git. The ZIP excludes itself.

## Configure language themes

In the wizard, each theme has a display name and one or more equivalent phrases. Matching is case-insensitive. For example:

```text
Theme: Speed framing
Phrases: fast, instant, real-time
```

The optional focus domain is highlighted in the workbook. The first two themes appear on the timeline unless a lower-level run supplies explicit timeline themes.

For the command-line analyzer, copy the neutral example and edit it:

```json
{
  "Speed framing": ["fast", "instant", "real-time"],
  "Trust framing": ["trusted", "verified", "transparent"]
}
```

Then analyze any existing `data/<domain>/crawl/pages.jsonl` folders:

```bash
python run_positioning.py \
  --root data \
  --out positioning \
  --themes examples/positioning_themes.example.json \
  --focus alpha.example
```

Use repeated `--timeline-theme "Theme name"` arguments to select timeline series.

## Lower-level commands

The browser is the easiest complete path. Individual stages remain available for scripts and debugging:

```bash
python run_crawl.py --help
python run_trim.py --help
python run_synthesize.py --help
python run_report.py --help
python run_offering_map.py --help
python run_positioning.py --help
```

The pipeline is deliberately file-based:

```text
domains
  → crawl
  → score and trim
  → evidence packs
  → scrape workbooks and synthesis inputs
  → optional AI reports
  → cross-domain workbook, charts, corpus, and ZIP
```

That makes intermediate evidence inspectable and lets another tool consume any stage without rerunning the whole workflow.

## Privacy and crawl etiquette

- The local server binds to `127.0.0.1` by default.
- Generated runs stay on disk locally and are ignored by Git.
- Sample mode is fully offline after installation.
- Live mode requests public pages only; choose a conservative delay and page limit.
- Review a site’s terms and robots policy before crawling it.
- API keys are read from the server process environment and are never submitted by the wizard form.

## Troubleshooting

**The wizard does not open automatically.** Visit `http://127.0.0.1:8765`, or start it with `--no-browser` and the port you want.

**A live domain fails.** Try the hostname without a path, increase the delay, or reduce the page limit. The run will continue when enough other domains succeed.

**AI reports are marked skipped.** This is expected in sample mode. For live mode, export `OPENAI_API_KEY` in the same shell before starting the server.

**Browser-rendered pages are incomplete.** Install Playwright’s browser once:

```bash
playwright install chromium
```

## Development

Requires Python 3.10 or newer.

```bash
source .venv/bin/activate
pytest -q
node --check ci/static/wizard.js
```

The test suite covers validation, job isolation, safe downloads, deterministic outputs, Markdown pagination, ZIP membership, workbook calculations, UI contracts, and repository privacy.

## License

MIT
