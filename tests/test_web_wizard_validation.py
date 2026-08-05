import pytest

from ci.web_wizard import normalize_domain, validate_job_spec


def valid_payload():
    return {
        "domains": ["https://www.alpha.example/path", "beta.example"],
        "mode": "sample",
        "max_pages": 30,
        "delay": 0.6,
        "themes": [
            {"name": "Speed", "phrases": ["fast", "instant"]},
            {"name": "Trust", "phrases": ["trusted"]},
        ],
        "focus_domain": "www.alpha.example",
    }


def test_normalize_domain_strips_scheme_www_path_and_port():
    assert normalize_domain(" https://www.Alpha.Example:443/path?q=1 ") == "alpha.example"


@pytest.mark.parametrize("value", ["", "not a host", "localhost", "-bad.example"])
def test_normalize_domain_rejects_invalid_hosts(value):
    with pytest.raises(ValueError):
        normalize_domain(value)


def test_validate_job_spec_normalizes_defaults_and_duplicates():
    payload = valid_payload()
    payload["domains"].append("ALPHA.EXAMPLE")

    spec = validate_job_spec(payload)

    assert spec["domains"] == ["alpha.example", "beta.example"]
    assert spec["themes"] == {
        "Speed": ["fast", "instant"],
        "Trust": ["trusted"],
    }
    assert spec["focus_domain"] == "alpha.example"
    assert spec["timeline_themes"] == ["Speed", "Trust"]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("domains", ["alpha.example"]),
        ("domains", [f"d{i}.example" for i in range(11)]),
        ("mode", "unknown"),
        ("max_pages", 0),
        ("max_pages", 301),
        ("delay", 0),
        ("delay", 5.1),
        ("themes", []),
    ],
)
def test_validate_job_spec_rejects_bounds(field, value):
    payload = valid_payload()
    payload[field] = value
    with pytest.raises(ValueError):
        validate_job_spec(payload)


def test_validate_job_spec_rejects_duplicate_theme_names():
    payload = valid_payload()
    payload["themes"].append({"name": " speed ", "phrases": ["quick"]})
    with pytest.raises(ValueError, match="unique"):
        validate_job_spec(payload)


def test_validate_job_spec_rejects_focus_outside_domain_set():
    payload = valid_payload()
    payload["focus_domain"] = "gamma.example"
    with pytest.raises(ValueError, match="Focus"):
        validate_job_spec(payload)


def test_validate_job_spec_rejects_markup_in_theme_content():
    payload = valid_payload()
    payload["themes"][0] = {
        "name": "<script>alert(1)</script>",
        "phrases": ["fast"],
    }
    with pytest.raises(ValueError, match="markup"):
        validate_job_spec(payload)
