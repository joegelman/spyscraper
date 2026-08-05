import json

import pytest

from ci.positioning import analyze, count_term, load_pages, validate_themes


THEMES = {
    "Velocity": ["fast", "instant"],
    "Clarity": ["clear"],
}


def test_count_term_uses_word_boundaries_for_single_words():
    assert count_term("fast results at breakfast", "fast") == 1


@pytest.mark.parametrize(
    "value",
    [None, {}, {"": ["fast"]}, {"Velocity": []}, {"Velocity": [""]}],
)
def test_validate_themes_rejects_empty_configuration(value):
    with pytest.raises(ValueError):
        validate_themes(value)


def test_load_pages_groups_subdomains_by_registered_domain(tmp_path):
    crawl = tmp_path / "crawl"
    crawl.mkdir()
    records = [
        {"final_url": "https://www.alpha.example/", "text": "Clear"},
        {"final_url": "https://blog.alpha.example/post", "text": "Fast"},
        {"final_url": "https://beta.example/", "text": "Instant"},
    ]
    with (crawl / "pages.jsonl").open("w", encoding="utf-8") as handle:
        handle.write("not-json\n")
        for record in records:
            handle.write(json.dumps(record) + "\n")

    grouped = load_pages(tmp_path)

    assert sorted(grouped) == ["alpha.example", "beta.example"]
    assert len(grouped["alpha.example"]) == 2


def test_analyze_reports_prominence_and_first_seen_month():
    by_domain = {
        "alpha.example": [
            {
                "final_url": "https://alpha.example/",
                "text": "A clear platform.",
                "title": "Fast work",
                "headings": ["Instant results"],
            },
            {
                "final_url": "https://alpha.example/posts/second",
                "text": "Fast analysis",
                "published": "2025-06",
            },
            {
                "final_url": "https://alpha.example/posts/first",
                "text": "Instant analysis",
                "published": "2025-04",
            },
        ],
        "beta.example": [
            {
                "final_url": "https://beta.example/",
                "text": "Clear choices at breakfast.",
                "title": "Clarity",
                "h1": ["Clear choices"],
            }
        ],
    }

    result = analyze(by_domain, THEMES)

    assert result["domains"] == ["alpha.example", "beta.example"]
    assert result["theme_present"]["Velocity"] == {
        "alpha.example": 1,
        "beta.example": 0,
    }
    assert result["theme_on_home"]["Clarity"] == {
        "alpha.example": 1,
        "beta.example": 1,
    }
    assert result["theme_heading_present"]["Velocity"]["alpha.example"] == 1
    assert result["theme_heading_present"]["Velocity"]["beta.example"] == 0
    assert result["timeline"]["Velocity"]["alpha.example"] == "2025-04"
    assert "beta.example" not in result["timeline"]["Velocity"]
