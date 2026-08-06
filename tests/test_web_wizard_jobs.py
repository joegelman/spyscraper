import threading
import time
import zipfile
import json
from pathlib import Path

import pytest

from ci.web_wizard import WizardJobs, validate_job_spec


@pytest.fixture(autouse=True)
def clear_openai_api_key(monkeypatch):
    """Keep ordinary jobs independent of developer credentials."""
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)


def sample_spec():
    return validate_job_spec(
        {
            "domains": ["alpha.example", "beta.example", "gamma.example"],
            "mode": "sample",
            "max_pages": 10,
            "delay": 0.1,
            "themes": [
                {"name": "Speed", "phrases": ["fast", "instant"]},
                {"name": "Trust", "phrases": ["trusted", "clear"]},
            ],
            "focus_domain": "alpha.example",
        }
    )


def wait_for_terminal(jobs, job_id, timeout=15):
    deadline = time.time() + timeout
    while time.time() < deadline:
        snapshot = jobs.get(job_id)
        if snapshot["status"] in {"completed", "failed"}:
            return snapshot
        time.sleep(0.05)
    raise AssertionError("job did not finish")


def test_sample_job_completes_with_expected_outputs(tmp_path):
    jobs = WizardJobs(tmp_path)

    created = jobs.start(sample_spec())
    completed = wait_for_terminal(jobs, created["id"])

    assert completed["status"] == "completed", completed.get("error")
    assert completed["progress"] == 100
    assert {
        "workbook",
        "saturation",
        "timeline",
        "raw_corpus",
        "all_outputs",
        "alpha_example_scrape",
        "alpha_example_evidence",
        "alpha_example_synthesis_input",
        "alpha_example_synthesis_prompt",
    } <= set(completed["outputs"])
    assert all(item["status"] == "complete" for item in completed["domains"])
    for key in completed["outputs"]:
        assert jobs.resolve_output(created["id"], key).is_file()


def test_raw_corpus_is_paginated_and_links_every_domain(tmp_path):
    jobs = WizardJobs(tmp_path)
    created = jobs.start(sample_spec())
    completed = wait_for_terminal(jobs, created["id"])

    corpus = jobs.resolve_output(created["id"], "raw_corpus").read_text()

    assert "# Raw crawl corpus" in corpus
    assert "## Contents" in corpus
    assert "[alpha.example](#domain-alpha-example)" in corpus
    assert "<!-- PAGE 1 -->" in corpus
    assert "Page 1 of 6" in corpus
    assert "Source: https://alpha.example/" in corpus
    assert "## Crawl failures" in corpus


def test_sample_job_skips_ai_reports_when_no_key_is_configured(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    jobs = WizardJobs(tmp_path)
    created = jobs.start(sample_spec())
    completed = wait_for_terminal(jobs, created["id"])
    domain_root = tmp_path / created["id"] / "data" / "alpha.example"

    assert completed["ai_status"] == "skipped; OPENAI_API_KEY is not configured"
    assert (domain_root / "scored" / "pages_scored.jsonl").is_file()
    assert (domain_root / "scored" / "snippets.jsonl").is_file()
    assert (domain_root / "scored" / "keep_urls.txt").is_file()
    assert (domain_root / "evidence" / "evidence_packs.jsonl").is_file()
    assert (domain_root / "export" / "core_web_content_scrape.xlsx").is_file()
    assert (domain_root / "export" / "synthesis_input.json").is_file()
    assert (domain_root / "export" / "synthesis_prompt.txt").is_file()


def test_sample_job_runs_optional_ai_reports_when_key_is_available(tmp_path, monkeypatch):
    commands = []

    def fake_subprocess(command, **kwargs):
        commands.append(command)
        out_path = Path(command[command.index("--out") + 1])
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(b"generated")

    monkeypatch.setenv("OPENAI_API_KEY", "configured-for-demo-test")
    monkeypatch.setattr("ci.web_wizard.subprocess.run", fake_subprocess)
    jobs = WizardJobs(tmp_path)

    created = jobs.start(sample_spec())
    completed = wait_for_terminal(jobs, created["id"])

    assert completed["status"] == "completed", completed.get("error")
    assert completed["ai_status"] == "complete"
    assert len(commands) == 6
    assert all(command[1] in {
        "ci/summarize_xlsx_openai.py",
        "ci/make_offering_docx_openai.py",
    } for command in commands)


def test_job_snapshots_and_archives_exclude_env_files_and_key_bytes(tmp_path, monkeypatch):
    key = "sk-secret-that-must-not-be-exported"

    def fake_subprocess(command, **kwargs):
        raise RuntimeError(f"AI request failed for {key}")

    monkeypatch.setenv("OPENAI_API_KEY", key)
    monkeypatch.setattr("ci.web_wizard.subprocess.run", fake_subprocess)
    jobs = WizardJobs(tmp_path)
    created = jobs.start(sample_spec())
    completed = wait_for_terminal(jobs, created["id"])

    assert completed["status"] == "completed", completed.get("error")
    assert key not in json.dumps(completed)
    assert ".env" not in json.dumps(completed)
    archive = jobs.resolve_output(created["id"], "all_outputs")
    with zipfile.ZipFile(archive) as bundle:
        assert all(Path(name).name != ".env" for name in bundle.namelist())
        assert all(key.encode() not in bundle.read(name) for name in bundle.namelist())


def test_zip_contains_complete_run_but_not_itself(tmp_path):
    jobs = WizardJobs(tmp_path)
    created = jobs.start(sample_spec())
    wait_for_terminal(jobs, created["id"])

    archive = jobs.resolve_output(created["id"], "all_outputs")
    with zipfile.ZipFile(archive) as bundle:
        names = set(bundle.namelist())

    assert "positioning/raw_corpus.md" in names
    assert "positioning/positioning_saturation.xlsx" in names
    assert "data/alpha.example/export/core_web_content_scrape.xlsx" in names
    assert "positioning/all_outputs.zip" not in names


def test_live_job_adds_optional_ai_reports_when_key_is_available(tmp_path, monkeypatch):
    def fake_crawl(**kwargs):
        crawl_dir = Path(kwargs["out_dir"])
        domain = kwargs["start_url"].split("www.")[-1].strip("/")
        crawl_dir.mkdir(parents=True, exist_ok=True)
        page = {
            "final_url": f"https://{domain}/",
            "title": "Fast and trusted",
            "headings": ["Fast work"],
            "text": "Fast and trusted evidence. " * 12,
        }
        (crawl_dir / "pages.jsonl").write_text(json.dumps(page) + "\n")

    def fake_subprocess(command, **kwargs):
        out_path = Path(command[command.index("--out") + 1])
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(b"generated")

    monkeypatch.setenv("OPENAI_API_KEY", "configured-for-test")
    monkeypatch.setattr("ci.web_wizard.subprocess.run", fake_subprocess)
    jobs = WizardJobs(tmp_path, crawl_fn=fake_crawl)
    spec = sample_spec()
    spec["mode"] = "live"

    created = jobs.start(spec)
    completed = wait_for_terminal(jobs, created["id"])

    assert completed["status"] == "completed", completed.get("error")
    assert completed["ai_status"] == "complete"
    assert "alpha_example_ai_scrape" in completed["outputs"]
    assert "alpha_example_offering_map" in completed["outputs"]


def test_only_one_job_can_run_at_a_time(tmp_path):
    release = threading.Event()

    def blocked_crawl(**kwargs):
        release.wait(timeout=3)
        raise RuntimeError("stopped")

    jobs = WizardJobs(tmp_path, crawl_fn=blocked_crawl)
    spec = sample_spec()
    spec["mode"] = "live"
    first = jobs.start(spec)

    with pytest.raises(RuntimeError, match="already running"):
        jobs.start(spec)

    release.set()
    wait_for_terminal(jobs, first["id"])


def test_unknown_jobs_outputs_and_keys_are_rejected(tmp_path):
    jobs = WizardJobs(tmp_path)

    with pytest.raises(KeyError):
        jobs.get("missing")
    with pytest.raises(KeyError):
        jobs.resolve_output("missing", "workbook")

    created = jobs.start(sample_spec())
    wait_for_terminal(jobs, created["id"])
    with pytest.raises(KeyError):
        jobs.resolve_output(created["id"], "../themes")


def test_resolved_output_stays_inside_generated_job_directory(tmp_path):
    jobs = WizardJobs(tmp_path)
    created = jobs.start(sample_spec())
    wait_for_terminal(jobs, created["id"])

    workbook = jobs.resolve_output(created["id"], "workbook").resolve()

    assert workbook.is_relative_to((tmp_path / created["id"]).resolve())
