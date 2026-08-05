import threading
import time

import pytest

from ci.web_wizard import WizardJobs, validate_job_spec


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
    assert set(completed["outputs"]) == {"workbook", "saturation", "timeline"}
    assert all(item["status"] == "complete" for item in completed["domains"])
    for key in completed["outputs"]:
        assert jobs.resolve_output(created["id"], key).is_file()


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
