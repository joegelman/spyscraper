import re
import subprocess
from pathlib import Path


def test_tracked_files_do_not_contain_private_research_terms():
    root = Path(__file__).resolve().parents[1]
    tracked = subprocess.run(
        ["git", "ls-files"], cwd=root, text=True, capture_output=True, check=True
    ).stdout.splitlines()
    prohibited = [
        "fi" + "garo",
        "fi" + "g.security",
        "spectrum" + ".security",
        "gambit" + ".security",
        "vega" + ".io",
        "mate" + ".security",
        "cardinalops" + ".com",
        "anvilogic" + ".com",
        "snapattack" + ".com",
    ]
    violations = []
    for relative in tracked:
        path = root / relative
        try:
            content = path.read_text(encoding="utf-8").lower()
        except (UnicodeDecodeError, IsADirectoryError):
            continue
        for term in prohibited:
            if re.search(rf"(?<![a-z]){re.escape(term)}(?![a-z])", content):
                violations.append(f"{relative}: {term}")

    assert violations == []
