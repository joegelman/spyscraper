"""Run cross-domain language-saturation analysis on existing crawl outputs."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from ci.positioning import (
    analyze,
    export_xlsx,
    load_pages,
    make_saturation_chart,
    make_timeline_chart,
    validate_themes,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Analyze configurable language themes across crawled domains."
    )
    parser.add_argument("--root", default="data", help="root containing pages.jsonl files")
    parser.add_argument("--out", default="positioning", help="output directory")
    parser.add_argument("--themes", required=True, help="JSON theme configuration")
    parser.add_argument("--focus", help="optional domain to highlight")
    parser.add_argument(
        "--timeline-theme",
        action="append",
        dest="timeline_themes",
        help="theme to include in timeline chart; may be repeated",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    try:
        with Path(args.themes).open(encoding="utf-8") as handle:
            themes = validate_themes(json.load(handle))
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        raise SystemExit(f"Invalid theme configuration: {exc}") from exc

    if args.timeline_themes:
        unknown = sorted(set(args.timeline_themes) - set(themes))
        if unknown:
            raise SystemExit(f"Unknown timeline themes: {', '.join(unknown)}")

    pages = load_pages(args.root)
    if not pages:
        raise SystemExit(f"No pages.jsonl records found under {args.root!r}.")

    result = analyze(pages, themes)
    output = Path(args.out)
    workbook = export_xlsx(
        result, output / "positioning_saturation.xlsx", focus_domain=args.focus
    )
    saturation = make_saturation_chart(
        result, output / "positioning_saturation.png"
    )
    timeline = make_timeline_chart(
        result, output / "positioning_timeline.png", args.timeline_themes
    )

    print(f"Domains analyzed: {len(result['domains'])}")
    for domain in result["domains"]:
        print(f"  - {domain} ({result['pages_per_domain'][domain]} pages)")
    print(f"Wrote: {workbook}")
    print(f"Wrote: {saturation}")
    print(f"Wrote: {timeline}")


if __name__ == "__main__":
    main()
