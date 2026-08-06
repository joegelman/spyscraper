import os
import time

import pytest

from ci import local_config
from ci.web_wizard import create_app


def payload():
    return {
        "domains": ["alpha.example", "beta.example"],
        "mode": "sample",
        "max_pages": 10,
        "delay": 0.1,
        "themes": [
            {"name": "Speed", "phrases": ["fast"]},
            {"name": "Trust", "phrases": ["trusted"]},
        ],
    }


def wait_for_completion(client, status_url, timeout=15):
    deadline = time.time() + timeout
    while time.time() < deadline:
        response = client.get(status_url)
        body = response.get_json()
        if body["status"] in {"completed", "failed"}:
            return body
        time.sleep(0.05)
    raise AssertionError("job did not finish")


@pytest.fixture(autouse=True)
def clear_openai_api_key(monkeypatch):
    """Keep route tests independent of developer credentials."""
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)


def test_setup_status_is_unconfigured_on_first_launch(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    app = create_app(tmp_path / "runs", env_path=tmp_path / ".env")

    response = app.test_client().get("/api/setup")

    assert response.status_code == 200
    assert response.get_json() == {"configured": False}


def test_setup_rejects_an_empty_key_without_echoing_it(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    client = create_app(tmp_path / "runs", env_path=tmp_path / ".env").test_client()
    empty_key = "   "

    response = client.post("/api/setup", json={"openai_api_key": empty_key})

    assert response.status_code == 400
    assert "error" in response.get_json()
    assert empty_key not in response.get_data(as_text=True)


def test_setup_saves_a_key_and_makes_it_available_without_restart(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    env_path = tmp_path / ".env"
    client = create_app(tmp_path / "runs", env_path=env_path).test_client()
    key = "sk-route-immediate-availability"

    response = client.post("/api/setup", json={"openai_api_key": key})

    assert response.status_code == 200
    assert response.get_json() == {"configured": True}
    assert os.environ["OPENAI_API_KEY"] == key
    assert env_path.is_file()
    assert key not in response.get_data(as_text=True)
    assert client.get("/api/setup").get_json() == {"configured": True}


def test_setup_replaces_the_saved_key_and_process_value(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    env_path = tmp_path / ".env"
    client = create_app(tmp_path / "runs", env_path=env_path).test_client()

    first = client.post("/api/setup", json={"openai_api_key": "sk-first-key"})
    second_key = "sk-replacement-key"
    second = client.post("/api/setup", json={"openai_api_key": second_key})

    assert first.get_json() == {"configured": True}
    assert second.get_json() == {"configured": True}
    assert os.environ["OPENAI_API_KEY"] == second_key
    assert second_key in env_path.read_text(encoding="utf-8")
    assert "sk-first-key" not in env_path.read_text(encoding="utf-8")
    assert second_key not in second.get_data(as_text=True)


def test_setup_loads_saved_environment_without_exposing_its_key(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    env_path = tmp_path / ".env"
    key = "sk-saved-key"
    local_config.save_openai_key(env_path, key)

    client = create_app(tmp_path / "runs", env_path=env_path).test_client()
    response = client.get("/api/setup")

    assert response.get_json() == {"configured": True}
    assert os.environ["OPENAI_API_KEY"] == key
    assert key not in response.get_data(as_text=True)


def test_setup_does_not_override_an_existing_blank_process_value(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", " ")
    env_path = tmp_path / ".env"
    client = create_app(tmp_path / "runs", env_path=env_path).test_client()

    response = client.post("/api/setup", json={"openai_api_key": "sk-saved-key"})

    assert response.get_json() == {"configured": True}
    assert os.environ["OPENAI_API_KEY"] == " "
    assert "sk-saved-key" in env_path.read_text(encoding="utf-8")


def test_index_and_static_assets_are_available(tmp_path):
    app = create_app(tmp_path, env_path=tmp_path / ".env")
    client = app.test_client()

    response = client.get("/")

    assert response.status_code == 200
    assert b"Positioning" in response.data


def test_job_routes_run_and_serve_manifest_outputs(tmp_path, monkeypatch):
    def forbid_ai_subprocess(*args, **kwargs):
        raise AssertionError("unconfigured route tests must not run AI subprocesses")

    monkeypatch.setattr("ci.web_wizard.subprocess.run", forbid_ai_subprocess)
    app = create_app(tmp_path, env_path=tmp_path / ".env")
    client = app.test_client()

    created = client.post("/api/jobs", json=payload())

    assert created.status_code == 202
    body = created.get_json()
    assert body["status_url"].startswith("/api/jobs/")
    completed = wait_for_completion(client, body["status_url"])
    assert completed["status"] == "completed", completed.get("error")
    assert completed["ai_status"] == "skipped; OPENAI_API_KEY is not configured"

    workbook = client.get(completed["outputs"]["workbook"]["url"])
    chart = client.get(completed["outputs"]["saturation"]["url"])
    corpus = client.get(completed["outputs"]["raw_corpus"]["url"])
    bundle = client.get(completed["outputs"]["all_outputs"]["url"])
    assert workbook.status_code == 200
    assert workbook.mimetype == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    assert chart.status_code == 200
    assert chart.mimetype == "image/png"
    assert corpus.status_code == 200
    assert corpus.mimetype in {"text/markdown", "text/plain"}
    assert bundle.status_code == 200
    assert bundle.mimetype in {"application/zip", "application/x-zip-compressed"}


def test_routes_return_json_errors_for_bad_requests_and_unknown_jobs(tmp_path):
    app = create_app(tmp_path, env_path=tmp_path / ".env")
    client = app.test_client()

    invalid = client.post("/api/jobs", json={"domains": []})
    missing = client.get("/api/jobs/not-a-job")
    unsafe = client.get("/api/jobs/not-a-job/outputs/..%2Fsecret")

    assert invalid.status_code == 400
    assert "error" in invalid.get_json()
    assert missing.status_code == 404
    assert unsafe.status_code == 404
