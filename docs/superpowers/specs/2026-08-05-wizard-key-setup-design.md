# Wizard Key Setup Design

## Goal

Make OpenAI setup a one-time part of the local browser experience. After setup, every main or demo run attempts the complete deterministic and AI report workflow without requiring the operator to export an environment variable manually.

## First-launch flow

When the local server starts without a usable saved `OPENAI_API_KEY`, the root page displays a focused setup screen before the five-stage workflow. It explains that the key is stored only on the local machine, then accepts the key in a password field. Successful submission writes a repository-local `.env` file and transitions directly into the wizard without a restart.

The setup API validates that the submitted value is non-empty and reasonably bounded. It never returns the key. Write failures remain on the setup screen with an actionable message.

## Persistent storage and secret handling

The server stores exactly one setting in `.env`:

```text
OPENAI_API_KEY=<encoded value>
```

The file is created with owner read/write permissions (`0600`) using an atomic same-directory replacement. `.env` remains ignored by Git and sits outside `runs/`, so it cannot enter generated archives. Values are encoded with dotenv-compatible quoting rather than interpolated into shell commands.

At startup, the server loads `.env` without overriding an already-defined process environment variable. The API exposes only a boolean configuration status. The key is never included in job specifications, job snapshots, logs, exception text, result manifests, browser storage, generated reports, or ZIP bundles.

## Ongoing workflow

The former live mode becomes **Main run**, is selected by default, and is described as the complete public-site workflow. The deterministic synthetic mode remains available as **Demo run** and is visually secondary. Both modes invoke the optional AI workbook summarization and offering-map DOCX stages when setup is complete.

The review screen says `AI reports enabled` without exposing key material. AI failures remain non-fatal: deterministic crawl data, evidence, spreadsheets, charts, Markdown, and ZIP output are preserved, while the results screen identifies the AI report failure.

## Key rotation

The wizard header includes a small `Replace saved key` control. It opens the same password form with an explicit replacement action and never displays the current value. Cancel returns to the current wizard state. Successful replacement takes effect for subsequent jobs.

## Server interfaces

- `GET /api/setup` returns `{configured: boolean}`.
- `POST /api/setup` accepts `{openai_api_key: string}` and returns `{configured: true}`.
- `save_openai_key(path, value)` performs validation, atomic writing, and permission enforcement.
- `load_saved_environment(path)` loads the saved key without overriding an existing environment value.

The Flask application receives an optional environment-file path for test isolation and otherwise uses the repository-root `.env`.

## Testing

Tests cover first-launch rendering, setup status, rejected empty keys, successful storage, dotenv-safe values, `0600` permissions, environment precedence, replacement, API response secrecy, default main-run selection, demo AI execution, and exclusion of `.env` and key material from job snapshots and ZIP files.

Browser acceptance covers initial setup, transition into the wizard, main-run emphasis, key replacement, a demo run with mocked AI behavior where appropriate, narrow layout, and a clean console. Automated tests must never call the real OpenAI API.

## Repository scope

The repository contains no real key or committed `.env`. Documentation describes browser setup first and retains terminal environment configuration as an advanced override.
