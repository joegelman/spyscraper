# Wizard Key Setup Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add one-time, securely persisted OpenAI key setup to the browser wizard and run AI reports in both main and demo modes.

**Architecture:** A focused `ci/local_config.py` module owns dotenv parsing and atomic owner-only writes. Flask setup routes expose only configured state, while the existing job runner reads the process environment at execution time. The browser renders a first-launch setup gate and a key-rotation overlay without storing or redisplaying secret material.

**Tech Stack:** Python 3.10+, Flask, python-dotenv, HTML, CSS, vanilla JavaScript, pytest

## Global Constraints

- Store only `OPENAI_API_KEY` in the repository-local `.env`.
- Create `.env` atomically with owner-only permissions (`0600`).
- Never return, log, archive, or render key material.
- Do not override an `OPENAI_API_KEY` already defined in the process environment.
- Main run is the default; demo run remains available and both attempt AI reports.
- AI failures remain non-fatal to deterministic outputs.
- Automated tests never call the real OpenAI API.

---

### Task 1: Secure local configuration

**Files:**
- Create: `ci/local_config.py`
- Create: `tests/test_local_config.py`
- Modify: `.gitignore`

**Interfaces:**
- Produces: `save_openai_key(env_path: Path, value: str) -> None`
- Produces: `load_saved_environment(env_path: Path) -> bool`
- Produces: `openai_is_configured() -> bool`

- [ ] Write failing tests proving empty/oversized values are rejected, special characters round-trip through dotenv parsing, writes use `0600`, replacement is atomic, and an existing process environment value wins.
- [ ] Run `.venv/bin/python -m pytest tests/test_local_config.py -q` and confirm failures are caused by the missing module.
- [ ] Implement validation, dotenv-safe quoting, same-directory temporary-file replacement, `chmod(0o600)`, non-overriding loading, and configured-state detection.
- [ ] Add `.env` to `.gitignore`.
- [ ] Re-run the focused tests and commit with `git commit -m "Add secure local key storage"`.

---

### Task 2: Setup API and secret-safe job execution

**Files:**
- Modify: `ci/web_wizard.py`
- Modify: `tests/test_web_wizard_routes.py`
- Modify: `tests/test_web_wizard_jobs.py`

**Interfaces:**
- `create_app(run_root="runs", jobs=None, env_path=None)` loads the configured environment.
- `GET /api/setup` returns only `{configured: bool}`.
- `POST /api/setup` accepts `{openai_api_key: str}` and returns only `{configured: true}`.
- `WizardJobs` attempts AI reports for both `sample` and `live` when configuration exists.

- [ ] Write failing route tests for first-launch status, empty-key rejection, successful setup, replacement, immediate process availability, and absence of secret text from every JSON response.
- [ ] Write failing job tests showing demo mode invokes mocked AI subprocesses when configured and that `.env` and key bytes never appear in job snapshots or `all_outputs.zip`.
- [ ] Run the focused route/job tests and confirm the new expectations fail.
- [ ] Add the environment-file application parameter and setup routes using `ci.local_config`.
- [ ] Remove the sample-mode AI exclusion; execute the existing optional AI stage whenever `OPENAI_API_KEY` is configured, preserving non-fatal failure behavior.
- [ ] Re-run focused tests and commit with `git commit -m "Add browser key setup API"`.

---

### Task 3: First-launch and rotation interface

**Files:**
- Modify: `ci/templates/wizard.html`
- Modify: `ci/static/wizard.css`
- Modify: `ci/static/wizard.js`
- Modify: `tests/test_wizard_ui_contract.py`

**Interfaces:**
- Initial client call to `/api/setup` selects setup or workflow view.
- Setup form submits `{openai_api_key}` to `/api/setup` and clears its input after every attempt.
- Header rotation control opens the setup form without exposing current state beyond `configured`.
- Run payload mode values remain `live` and `sample`; visible labels become `Main run` and `Demo run`.

- [ ] Write failing UI contract tests for the setup gate, password/autocomplete attributes, replacement control, live-mode default, updated labels, setup status region, and absence of secret persistence hooks such as `localStorage`.
- [ ] Run the UI contract tests and confirm expected failures.
- [ ] Add semantic setup markup, a compact rotation panel, and restrained responsive styles matching the existing visual system.
- [ ] Implement setup-state fetch, submission, input clearing, rotation/cancel behavior, main-run default, and review copy `AI reports enabled`.
- [ ] Run UI tests and `node --check ci/static/wizard.js`, then commit with `git commit -m "Add one-time key setup to wizard"`.

---

### Task 4: Documentation, demo, and release

**Files:**
- Modify: `README.md`
- Modify: `docs/assets/wizard.png` only if the visible main wizard changes materially.

**Interfaces:**
- Browser quick start begins with one-time key setup; terminal export remains an advanced override.

- [ ] Rewrite setup documentation to describe first-launch storage, file permissions, main/demo AI behavior, rotation, environment precedence, and recovery from invalid credentials.
- [ ] Run the full test suite, JavaScript syntax check, Python compilation, `git diff --check`, privacy scan, and a scan proving `.env` is untracked.
- [ ] Start the updated local server with an isolated temporary env path and complete first setup, demo run, main-run review, and rotation flows in the browser at desktop and narrow widths.
- [ ] Confirm result downloads, AI status messaging, and a clean browser console; update the screenshot only if it improves README accuracy.
- [ ] Commit documentation with `git commit -m "Document automatic AI setup"`.
- [ ] Push the branch, open a draft PR, mark it ready after checks, and merge only after user approval.
