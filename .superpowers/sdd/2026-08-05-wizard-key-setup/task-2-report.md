# Task 2 Report: Setup API and Secret-Safe Job Execution

## Files changed

- `ci/web_wizard.py`
- `tests/test_web_wizard_routes.py`
- `tests/test_web_wizard_jobs.py`
- `.superpowers/sdd/2026-08-05-wizard-key-setup/task-2-report.md`

## Implementation decisions

- `create_app(run_root="runs", jobs=None, env_path=None)` now loads the selected environment file on creation. Its default is the repository-root `.env`.
- `GET /api/setup` returns only `{"configured": bool}`. `POST /api/setup` validates and stores only `openai_api_key` through `ci.local_config`, returns only `{"configured": true}`, and uses no secret-bearing response or error text.
- App-managed saved keys are reloaded immediately after setup and replacement. A process environment variable that existed before app creation, including an intentionally blank value, is never overridden.
- The optional AI reporting stage now runs for both `sample` and `live` jobs when `openai_is_configured()` is true. Existing non-fatal failure handling remains unchanged.
- Optional AI failure status identifies affected domains but excludes exception text, keeping a secret-bearing subprocess failure out of job snapshots and archives.
- Tests replace `subprocess.run` for every configured AI job; no test invokes the OpenAI API.

## TDD and verification

1. Baseline: `./.venv/bin/python -m pytest tests/test_web_wizard_routes.py tests/test_web_wizard_jobs.py -q`
   - Result: `11 passed, 1 warning`.
2. Initial red run after adding API/sample-mode tests: `./.venv/bin/python -m pytest tests/test_web_wizard_routes.py tests/test_web_wizard_jobs.py -q`
   - Result: `7 failed, 11 passed, 1 warning`; failures were the missing `env_path`/setup routes and existing sample-mode exclusion.
3. Green run after implementation: `./.venv/bin/python -m pytest tests/test_web_wizard_routes.py tests/test_web_wizard_jobs.py -q`
   - Result: `18 passed, 1 warning`.
4. Self-review regression red run: `./.venv/bin/python -m pytest tests/test_web_wizard_routes.py::test_setup_does_not_override_an_existing_blank_process_value -q`
   - Result: `1 failed`; setup incorrectly replaced a pre-existing blank process value.
5. Secret-error red run: `./.venv/bin/python -m pytest tests/test_web_wizard_jobs.py::test_job_snapshots_and_archives_exclude_env_files_and_key_bytes -q`
   - Result: `1 failed, 1 warning`; the prior AI failure status included the simulated key-bearing exception text.
6. Final focused verification: `./.venv/bin/python -m pytest tests/test_web_wizard_routes.py tests/test_web_wizard_jobs.py tests/test_local_config.py -q && ./.venv/bin/python -m py_compile ci/web_wizard.py && git diff --check`
   - Result: `26 passed, 1 warning`; Python compilation and diff check succeeded. The sole warning is the existing `tld.utils` `codecs.open()` deprecation warning.

## Commit

- `Add browser key setup API`

## Concerns

- No functional concerns found in self-review. The focused suite retains the pre-existing third-party deprecation warning noted above.

## Fix round 1: test credential isolation

### Root cause and fix

- Ordinary `WizardJobs` tests inherited `OPENAI_API_KEY` from the developer process. Since sample jobs now intentionally attempt optional AI reports when configured, that could invoke real subprocesses.
- The route job test used `create_app(tmp_path)` and therefore loaded the repository-default `.env` instead of an isolated temporary file.
- Both route and job modules now use an autouse fixture that clears `OPENAI_API_KEY` before each test. Every route app construction now receives `env_path=tmp_path / ".env"`; the route job test also replaces `subprocess.run` with a forbidden-call fake and asserts its observable AI status is unconfigured.
- Tests that intentionally configure a key continue to set test-only values and replace `subprocess.run` themselves.

### Verification

1. `env OPENAI_API_KEY=reviewer-sentinel ./.venv/bin/python -m pytest tests/test_web_wizard_routes.py tests/test_web_wizard_jobs.py tests/test_local_config.py -q && ./.venv/bin/python -m py_compile ci/web_wizard.py && git diff --check`
   - Result: `26 passed, 1 warning`; compilation and diff check succeeded while the test process began with a nonempty sentinel credential. The sole warning is the existing `tld.utils` `codecs.open()` deprecation warning.

### Commit

- `Fix test credential isolation`
