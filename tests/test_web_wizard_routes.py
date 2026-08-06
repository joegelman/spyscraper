import time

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


def test_index_and_static_assets_are_available(tmp_path):
    app = create_app(tmp_path)
    client = app.test_client()

    response = client.get("/")

    assert response.status_code == 200
    assert b"Positioning" in response.data


def test_job_routes_run_and_serve_manifest_outputs(tmp_path):
    app = create_app(tmp_path)
    client = app.test_client()

    created = client.post("/api/jobs", json=payload())

    assert created.status_code == 202
    body = created.get_json()
    assert body["status_url"].startswith("/api/jobs/")
    completed = wait_for_completion(client, body["status_url"])
    assert completed["status"] == "completed", completed.get("error")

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
    app = create_app(tmp_path)
    client = app.test_client()

    invalid = client.post("/api/jobs", json={"domains": []})
    missing = client.get("/api/jobs/not-a-job")
    unsafe = client.get("/api/jobs/not-a-job/outputs/..%2Fsecret")

    assert invalid.status_code == 400
    assert "error" in invalid.get_json()
    assert missing.status_code == 404
    assert unsafe.status_code == 404
