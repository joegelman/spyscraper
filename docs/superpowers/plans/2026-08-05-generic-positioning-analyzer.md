# Generic Positioning Analyzer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a generic, configuration-driven cross-domain language-saturation analyzer without publishing any company-specific intelligence or vocabulary.

**Architecture:** Crawl records gain optional page metadata at extraction time. A standalone analysis module consumes any collection of `pages.jsonl` files plus a required JSON theme configuration, computes prominence and timeline metrics, and exports auditable workbook and chart artifacts. The CLI connects these units while tests use only synthetic `.example` domains.

**Tech Stack:** Python 3.10+, BeautifulSoup, htmldate, tld, openpyxl, matplotlib, unittest/pytest-compatible tests.

## Global Constraints

- No company-specific strategy, competitor intelligence, market vocabulary, crawl corpus, or generated research artifacts.
- Theme definitions and timeline selections must come from user configuration.
- New crawl fields must be optional and backward-compatible.
- Do not commit generated workbooks, charts, crawl data, or real-domain examples.
- Repository scan must reject the supplied company/product names and competitor domains.

---

### Task 1: Capture page metadata

**Files:**
- Modify: `ci/fetch.py`
- Test: `tests/test_fetch_metadata.py`

**Interfaces:**
- Produces: `FetchResult.title: str`, `FetchResult.headings: list[str]`, and `FetchResult.published: str | None`.
- Consumed by: `ci.crawl.fetch_record()` through `dataclasses.asdict()`; no caller signature changes.

- [ ] **Step 1: Write failing metadata extraction tests**

Create tests with static HTML and assert extraction behavior:

```python
from ci.fetch import extract_page_metadata


def test_extract_page_metadata():
    html = """<html><head><title>Example Page</title></head>
    <body><main><h1>Primary promise</h1><h2>Supporting proof</h2></main></body></html>"""
    title, headings, published = extract_page_metadata(html, "https://alpha.example/post")
    assert title == "Example Page"
    assert headings == ["Primary promise", "Supporting proof"]
    assert published is None
```

Add a second test with `<meta property="article:published_time" content="2025-04-17">` and expect `published == "2025-04"`.

- [ ] **Step 2: Run tests and confirm failure**

Run: `python -m pytest tests/test_fetch_metadata.py -q`

Expected: import failure for `extract_page_metadata`.

- [ ] **Step 3: Implement metadata extraction**

Add a focused helper:

```python
def extract_page_metadata(html: str, url: str) -> tuple[str, list[str], str | None]:
    soup = BeautifulSoup(html or "", "lxml")
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    headings = [node.get_text(" ", strip=True) for node in soup.select("h1, h2")]
    headings = [value for value in headings if value]
    published_raw = htmldate.find_date(html or "", url=url, outputformat="%Y-%m")
    return title, headings, published_raw or None
```

Call it in both HTTP and rendered fetch paths and populate the new dataclass fields.

- [ ] **Step 4: Run tests and regression checks**

Run: `python -m pytest tests/test_fetch_metadata.py test_fetch.py -q`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add ci/fetch.py tests/test_fetch_metadata.py
git commit -m "Add page metadata to crawl records"
```

---

### Task 2: Implement the configuration-driven analyzer

**Files:**
- Create: `ci/positioning.py`
- Test: `tests/test_positioning_analysis.py`

**Interfaces:**
- Produces: `load_pages(root) -> dict[str, list[dict]]`.
- Produces: `validate_themes(value) -> dict[str, list[str]]`.
- Produces: `analyze(by_domain, themes) -> dict` containing domains, themes, page counts, mention counts, presence matrices, heading counts, and timeline values.
- Consumed by: workbook/chart exporters and CLI.

- [ ] **Step 1: Write failing analysis tests**

Build records for `www.alpha.example`, `blog.alpha.example`, and `beta.example`, then assert:

```python
result = analyze(records, {"Velocity": ["fast", "instant"], "Clarity": ["clear"]})
assert result["domains"] == ["alpha.example", "beta.example"]
assert result["theme_present"]["Velocity"] == {"alpha.example": 1, "beta.example": 0}
assert result["theme_on_home"]["Clarity"]["beta.example"] == 1
assert result["theme_heading_present"]["Velocity"]["alpha.example"] == 1
assert result["timeline"]["Velocity"]["alpha.example"] == "2025-04"
```

Add word-boundary checks proving `fast` does not match `breakfast`, validation checks for empty theme names/terms, malformed JSONL skipping, and registered-domain consolidation.

- [ ] **Step 2: Run tests and confirm failure**

Run: `python -m pytest tests/test_positioning_analysis.py -q`

Expected: module import failure.

- [ ] **Step 3: Implement loading, validation, matching, and analysis**

Use `tld.get_tld(..., as_object=True, fail_silently=True)` for registered-domain grouping with a `www` stripping fallback. Treat title plus `headings` as prominence text, and support legacy `h1` records for backward compatibility. Record the earliest valid `YYYY-MM` value on non-homepage pages.

Do not define a default theme dictionary. `validate_themes()` must reject absent, empty, or non-string values with `ValueError`.

- [ ] **Step 4: Run tests**

Run: `python -m pytest tests/test_positioning_analysis.py -q`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add ci/positioning.py tests/test_positioning_analysis.py
git commit -m "Add generic cross-domain positioning analysis"
```

---

### Task 3: Export workbook and charts

**Files:**
- Modify: `ci/positioning.py`
- Test: `tests/test_positioning_outputs.py`

**Interfaces:**
- Produces: `export_xlsx(result, out_path, focus_domain=None) -> Path`.
- Produces: `make_saturation_chart(result, out_path) -> Path`.
- Produces: `make_timeline_chart(result, out_path, timeline_themes) -> Path`.

- [ ] **Step 1: Write failing output tests**

Use `tmp_path` and a small synthetic result. Assert workbook sheet names exactly equal:

```python
["Summary", "Presence", "Mentions", "Terms", "Headings", "Timeline"]
```

Assert `Presence` count/share cells contain formulas, `Headings` distinguishes count from binary share, and both PNG files are non-empty. Test a no-dates timeline result and require a valid explanatory chart rather than an exception.

- [ ] **Step 2: Run tests and confirm failure**

Run: `python -m pytest tests/test_positioning_outputs.py -q`

Expected: missing exporter functions.

- [ ] **Step 3: Implement workbook export**

Create six sheets with frozen headers, filters where applicable, explicit percentage formats, formulas for row totals/shares, safe Excel column-letter handling via `openpyxl.utils.get_column_letter`, and focus-domain highlighting after normalizing to a registered domain.

The summary sheet must show anywhere/homepage/heading shares derived from analysis values. It must not contain a market-specific title.

- [ ] **Step 4: Implement generic charts**

Render grouped horizontal bars for anywhere/homepage/heading shares. For timelines, accept the configured theme names; if omitted use the first two configured themes. Never hardcode vocabulary. Handle zero-domain and zero-date inputs with actionable exceptions or a nonblank explanatory chart.

- [ ] **Step 5: Run output tests**

Run: `python -m pytest tests/test_positioning_outputs.py -q`

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add ci/positioning.py tests/test_positioning_outputs.py
git commit -m "Export positioning workbooks and charts"
```

---

### Task 4: Add CLI and neutral configuration example

**Files:**
- Create: `run_positioning.py`
- Create: `examples/positioning_themes.example.json`
- Test: `tests/test_run_positioning.py`

**Interfaces:**
- CLI requires `--themes PATH` and accepts `--root`, `--out`, `--focus`, and repeatable `--timeline-theme`.
- CLI writes `positioning_saturation.xlsx`, `positioning_saturation.png`, and `positioning_timeline.png`.

- [ ] **Step 1: Write failing CLI tests**

Test `python run_positioning.py --help`, missing themes, malformed theme JSON, an empty crawl root, and a successful synthetic end-to-end run.

- [ ] **Step 2: Run tests and confirm failure**

Run: `python -m pytest tests/test_run_positioning.py -q`

Expected: CLI file missing.

- [ ] **Step 3: Implement CLI**

Load and validate JSON before reading pages. Normalize focus domains. Validate requested timeline theme names against configuration. Print analyzed domains/page counts and every output path.

- [ ] **Step 4: Add neutral example configuration**

Use only generic synthetic concepts:

```json
{
  "Speed framing": ["fast", "instant", "real-time"],
  "Simplicity framing": ["simple", "easy", "no-code"],
  "Trust framing": ["trusted", "verified", "transparent"]
}
```

- [ ] **Step 5: Run CLI tests**

Run: `python -m pytest tests/test_run_positioning.py -q`

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add run_positioning.py examples/positioning_themes.example.json tests/test_run_positioning.py
git commit -m "Add positioning analysis CLI"
```

---

### Task 5: Document the generic workflow

**Files:**
- Modify: `README.md`
- Create: `tests/test_repository_privacy.py`

**Interfaces:**
- Documentation references only generic domains/configuration.
- Privacy test scans tracked text files for the supplied company/product names and competitor domains.

- [ ] **Step 1: Write failing privacy test**

Use `git ls-files` and scan UTF-8-readable tracked files against a denylist. Exclude `.git` metadata and dependency lock content only if binary/non-text. The test failure must print offending paths and terms.

- [ ] **Step 2: Update README**

Document:

```bash
python run_crawl.py --domain alpha.example --out data/alpha.example/crawl --max-pages 60
python run_positioning.py \
  --root data \
  --out positioning \
  --themes examples/positioning_themes.example.json \
  --focus alpha.example
```

Explain output sheets, optional crawl metadata, custom lexicons, and that no OpenAI key is needed for crawl/positioning analysis.

- [ ] **Step 3: Run privacy and full tests**

Run: `python -m pytest -q`

Expected: PASS with no prohibited terms.

- [ ] **Step 4: Commit**

```bash
git add README.md tests/test_repository_privacy.py
git commit -m "Document generic positioning workflow"
```

---

### Task 6: Verify spreadsheet and visual outputs

**Files:**
- No tracked output files.
- Temporary verification artifacts under `/tmp` or the conversation output directory only.

**Interfaces:**
- Consumes the completed CLI and synthetic test corpus.
- Produces verification evidence only; nothing generated is committed.

- [ ] **Step 1: Load spreadsheet workspace dependencies**

Use the workspace dependency loader and `@oai/artifact-tool` only for workbook import, inspection, recalculation, rendering, and visual verification.

- [ ] **Step 2: Generate a synthetic workbook and charts**

Run the CLI against a temporary corpus with three `.example` domains and at least three themes, including dated and undated pages.

- [ ] **Step 3: Inspect values and formulas**

Inspect representative ranges on all six sheets. Confirm domain counts, shares, total formulas, heading metrics, and timeline dates reconcile with the synthetic inputs.

- [ ] **Step 4: Scan for formula errors**

Search the workbook for `#REF!`, `#DIV/0!`, `#VALUE!`, `#NAME?`, and `#N/A`. Expected: zero matches.

- [ ] **Step 5: Render and visually inspect all sheets and charts**

Render every sheet with artifact-tool. Open rendered images and both PNG charts; fix clipped headers, unreadable cells, blank charts, or awkward layout.

- [ ] **Step 6: Run final automated and privacy checks**

```bash
python -m pytest -q
git status --short
git diff origin/main...HEAD --check
```

Expected: all tests pass, no prohibited language, no generated artifacts tracked, and no whitespace errors.

---

### Task 7: Final review, commit, and publish

**Files:**
- Review all changed files from `git diff origin/main...HEAD`.

**Interfaces:**
- Produces a clean `main` branch pushed to `origin`.

- [ ] **Step 1: Review repository diff**

Confirm the diff contains only the spec/plan, generic mechanics, tests, neutral example, and README documentation.

- [ ] **Step 2: Run verification-before-completion workflow**

Re-run the exact final test and privacy commands and record their outputs.

- [ ] **Step 3: Commit any final fixes**

```bash
git add <reviewed-files>
git commit -m "Add generic positioning analysis pipeline"
```

Skip this commit if the working tree is already clean after task-level commits.

- [ ] **Step 4: Push**

```bash
git push origin main
```

Expected: remote `main` advances from the original revision to the verified local HEAD.
