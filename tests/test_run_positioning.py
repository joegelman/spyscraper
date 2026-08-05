import json
import subprocess
import sys


def run_cli(*args):
    return subprocess.run(
        [sys.executable, "run_positioning.py", *map(str, args)],
        text=True,
        capture_output=True,
        check=False,
    )


def test_cli_requires_theme_configuration():
    result = run_cli("--root", "missing")
    assert result.returncode != 0
    assert "--themes" in result.stderr


def test_cli_rejects_empty_crawl_root(tmp_path):
    themes = tmp_path / "themes.json"
    themes.write_text(json.dumps({"Velocity": ["fast"]}), encoding="utf-8")

    result = run_cli("--root", tmp_path, "--themes", themes)

    assert result.returncode != 0
    assert "No pages.jsonl" in result.stderr


def test_cli_runs_end_to_end_with_synthetic_data(tmp_path):
    root = tmp_path / "data" / "alpha.example" / "crawl"
    root.mkdir(parents=True)
    (root / "pages.jsonl").write_text(
        json.dumps(
            {
                "final_url": "https://alpha.example/",
                "text": "Fast and clear",
                "title": "Fast",
                "headings": ["Clear"],
            }
        )
        + "\n",
        encoding="utf-8",
    )
    themes = tmp_path / "themes.json"
    themes.write_text(
        json.dumps({"Velocity": ["fast"], "Clarity": ["clear"]}),
        encoding="utf-8",
    )
    output = tmp_path / "output"

    result = run_cli(
        "--root",
        tmp_path / "data",
        "--out",
        output,
        "--themes",
        themes,
        "--focus",
        "alpha.example",
        "--timeline-theme",
        "Velocity",
    )

    assert result.returncode == 0, result.stderr
    assert (output / "positioning_saturation.xlsx").is_file()
    assert (output / "positioning_saturation.png").is_file()
    assert (output / "positioning_timeline.png").is_file()
    assert "alpha.example" in result.stdout
