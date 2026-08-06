# Local Positioning Wizard Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build and locally demonstrate a five-stage browser wizard for crawling domains and producing positioning-analysis outputs.

**Architecture:** A Flask application factory owns validation, one in-memory background job, workflow orchestration, and safe output downloads. A framework-free browser client renders the five wizard stages, submits normalized job specifications, polls progress, and previews completed charts. Existing crawler and positioning functions remain the execution engine.

**Tech Stack:** Python 3.10+, Flask, existing Spyscraper crawler/analysis modules, HTML, CSS, vanilla JavaScript, pytest, Playwright browser verification.

## Global Constraints

- Bind locally to `127.0.0.1` by default.
- Permit one active job only.
- Never accept client-selected filesystem paths.
- Require two to ten domains and one to twelve configured themes.
- Keep all generated run data beneath `runs/<server-generated-job-id>/` and ignore `runs/` in Git.
- Include no real-company data, competitor names, or strategic positioning language.
- Sample mode must be deterministic and make no network requests.

---

### Task 1: Validate wizard specifications

**Files:**
- Create: `ci/web_wizard.py`
- Create: `tests/test_web_wizard_validation.py`

**Interfaces:**
- Produces `normalize_domain(value: str) -> str`.
- Produces `validate_job_spec(payload: object) -> dict` with normalized `domains`, `mode`, `max_pages`, `delay`, `themes`, `focus_domain`, and `timeline_themes`.

- [ ] Write failing tests for scheme/path stripping, duplicate removal, invalid hostname rejection, domain/theme bounds, duplicate theme names, invalid limits, invalid focus domain, and first-two timeline defaults.
- [ ] Run `python -m pytest tests/test_web_wizard_validation.py -q`; confirm failures are caused by missing interfaces.
- [ ] Implement minimal validation with actionable `ValueError` messages.
- [ ] Re-run the validation tests and confirm they pass.
- [ ] Commit with `git commit -m "Add positioning wizard validation"`.

---

### Task 2: Implement sample workflow and job lifecycle

**Files:**
- Modify: `ci/web_wizard.py`
- Create: `tests/test_web_wizard_jobs.py`

**Interfaces:**
- Produces `WizardJobs(run_root: Path, crawl_fn=crawl_site)`.
- Produces `WizardJobs.start(spec: dict) -> dict`, `WizardJobs.get(job_id: str) -> dict`, and `WizardJobs.resolve_output(job_id: str, key: str) -> Path`.
- Job snapshots contain `id`, `status`, `progress`, `message`, `domains`, `outputs`, and optional `error`.

- [ ] Write failing tests for deterministic sample completion, one-active-job enforcement, output manifest keys, unknown job/output rejection, and resolved paths remaining under the job directory.
- [ ] Run the job tests and confirm expected failures.
- [ ] Implement locked in-memory job state and background threads.
- [ ] In sample mode, write synthetic `pages.jsonl` records derived from submitted domains/themes, then call `load_pages`, `analyze`, `export_xlsx`, `make_saturation_chart`, and `make_timeline_chart`.
- [ ] In live mode, call the injected crawler sequentially and continue after per-domain failures; require at least two successful crawls.
- [ ] Re-run job tests and commit with `git commit -m "Add positioning wizard job runner"`.

---

### Task 3: Add Flask routes and local launcher

**Files:**
- Modify: `ci/web_wizard.py`
- Create: `run_wizard.py`
- Modify: `requirements.txt`
- Create: `tests/test_web_wizard_routes.py`

**Interfaces:**
- Produces `create_app(run_root: str | Path = "runs", jobs: WizardJobs | None = None) -> Flask`.
- Routes: `GET /`, `POST /api/jobs`, `GET /api/jobs/<id>`, and `GET /api/jobs/<id>/outputs/<key>`.

- [ ] Write failing Flask-client tests for index rendering, accepted/rejected job submissions, status polling, output MIME types, unknown jobs, and traversal-like output keys.
- [ ] Run route tests and confirm expected failures.
- [ ] Add Flask dependency and implement JSON/error routes plus safe manifest-only downloads.
- [ ] Add `run_wizard.py` with `--host`, `--port`, and `--no-browser`; reject non-loopback host unless explicitly supplied by the operator.
- [ ] Re-run route tests and commit with `git commit -m "Add local positioning wizard server"`.

---

### Task 4: Build the five-stage browser interface

**Files:**
- Create: `ci/templates/wizard.html`
- Create: `ci/static/wizard.css`
- Create: `ci/static/wizard.js`
- Create: `tests/test_wizard_ui_contract.py`

**Interfaces:**
- Browser submits the validated API payload and polls the returned status URL once per second.
- Results render manifest download links and chart preview URLs.

- [ ] Use the frontend-design skill to establish a restrained visual direction and accessibility baseline.
- [ ] Write a failing UI contract test that requests `/` and verifies the five named stages, required form controls, live region, chart result containers, and referenced static assets.
- [ ] Run the UI contract test and confirm failure.
- [ ] Implement semantic wizard markup with progressive enhancement, clear labels, keyboard-visible controls, and a compact step rail.
- [ ] Implement responsive CSS without gradients, excessive cards, or decorative animation; add reduced-motion and narrow-width rules.
- [ ] Implement client state, theme-row editing, review rendering, submission, polling, progress, errors, and results.
- [ ] Re-run UI and route tests and commit with `git commit -m "Build positioning wizard interface"`.

---

### Task 5: Document, verify, and demo locally

**Files:**
- Modify: `README.md`
- Modify: `.gitignore`
- Modify tests only if browser verification exposes a reproduced defect.

**Interfaces:**
- Local launch command: `python run_wizard.py`.

- [ ] Add `runs/` to `.gitignore` and document installation, launch, sample mode, live mode, and output location.
- [ ] Run the complete test suite and privacy scan.
- [ ] Start the server on an available localhost port with `--no-browser`.
- [ ] Use browser control to complete sample mode at desktop width; verify all stages, progress, chart previews, downloads, and browser console.
- [ ] Repeat the interface check at narrow width and fix any reproduced defects test-first.
- [ ] Run final tests, `git diff --check`, and repository privacy scan.
- [ ] Commit final documentation or fixes with `git commit -m "Document and verify local wizard"`.
- [ ] Keep the feature branch local until the user approves the demo; do not push or merge.
