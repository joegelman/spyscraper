"""Configuration-driven cross-domain positioning analysis."""
from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlparse


def _normalize(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "")).strip().lower()


def registered_domain(netloc: str) -> str:
    """Consolidate subdomains while retaining a safe fallback for test domains."""
    host = (netloc or "").lower().split(":", 1)[0]
    try:
        from tld import get_tld

        result = get_tld(f"https://{host}", as_object=True, fail_silently=True)
        if result and result.fld:
            return result.fld
    except Exception:
        pass
    if host.startswith("www."):
        host = host[4:]
    labels = host.split(".")
    return ".".join(labels[-2:]) if len(labels) > 2 else host


def _domain_of(record: dict) -> str:
    url = record.get("final_url") or record.get("url") or ""
    return registered_domain(urlparse(url).netloc)


def _is_homepage(record: dict) -> bool:
    url = record.get("final_url") or record.get("url") or ""
    return urlparse(url).path.strip("/") == ""


def _page_text(record: dict) -> str:
    return (
        record.get("text")
        or record.get("text_md")
        or record.get("text_plain")
        or ""
    )


def _heading_text(record: dict) -> str:
    headings = record.get("headings", record.get("h1", [])) or []
    if not isinstance(headings, list):
        headings = [str(headings)]
    return " ".join([record.get("title") or "", *map(str, headings)]).strip()


def count_term(text_normalized: str, term: str) -> int:
    """Count a normalized phrase without matching single words inside words."""
    normalized_term = _normalize(term)
    if not normalized_term:
        return 0
    if " " in normalized_term or any(char in normalized_term for char in "&-"):
        return text_normalized.count(normalized_term)
    return len(
        re.findall(
            rf"(?<![a-z]){re.escape(normalized_term)}(?![a-z])",
            text_normalized,
        )
    )


def validate_themes(value: object) -> dict[str, list[str]]:
    """Validate and normalize a user-supplied theme dictionary."""
    if not isinstance(value, dict) or not value:
        raise ValueError("Theme configuration must be a non-empty JSON object.")
    validated: dict[str, list[str]] = {}
    for name, terms in value.items():
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Every theme must have a non-empty string name.")
        if not isinstance(terms, list) or not terms:
            raise ValueError(f"Theme {name!r} must contain at least one term.")
        cleaned = [term.strip() for term in terms if isinstance(term, str) and term.strip()]
        if len(cleaned) != len(terms):
            raise ValueError(f"Theme {name!r} contains an empty or non-string term.")
        validated[name.strip()] = cleaned
    return validated


def load_pages(root: str | Path) -> dict[str, list[dict]]:
    """Load every pages.jsonl below root and group records by registered domain."""
    grouped: dict[str, list[dict]] = defaultdict(list)
    for path in Path(root).rglob("pages.jsonl"):
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                try:
                    record = json.loads(line)
                except json.JSONDecodeError:
                    continue
                domain = _domain_of(record)
                if domain:
                    grouped[domain].append(record)
    return dict(grouped)


def analyze(
    by_domain: dict[str, list[dict]], themes: dict[str, list[str]]
) -> dict:
    """Calculate cross-domain language presence, prominence, and timelines."""
    themes = validate_themes(themes)
    domains = sorted(by_domain)
    theme_counts = {theme: defaultdict(int) for theme in themes}
    theme_homepage = {theme: defaultdict(int) for theme in themes}
    theme_heading_counts = {theme: defaultdict(int) for theme in themes}
    term_counts = {
        theme: {term: defaultdict(int) for term in terms}
        for theme, terms in themes.items()
    }
    timeline: dict[str, dict[str, str]] = {theme: {} for theme in themes}

    for domain in domains:
        for record in by_domain[domain]:
            page_text = _normalize(_page_text(record))
            heading_text = _normalize(_heading_text(record))
            homepage = _is_homepage(record)
            published = record.get("published")
            for theme, terms in themes.items():
                page_theme_count = 0
                heading_theme_count = 0
                for term in terms:
                    page_count = count_term(page_text, term)
                    heading_count = count_term(heading_text, term)
                    page_theme_count += page_count
                    heading_theme_count += heading_count
                    if page_count:
                        term_counts[theme][term][domain] += page_count
                theme_counts[theme][domain] += page_theme_count
                theme_heading_counts[theme][domain] += heading_theme_count
                if homepage:
                    theme_homepage[theme][domain] += page_theme_count
                if (
                    page_theme_count
                    and not homepage
                    and isinstance(published, str)
                    and re.fullmatch(r"\d{4}-\d{2}", published)
                ):
                    existing = timeline[theme].get(domain)
                    if existing is None or published < existing:
                        timeline[theme][domain] = published

    def binary(counts: dict[str, defaultdict[str, int]]) -> dict[str, dict[str, int]]:
        return {
            theme: {domain: int(counts[theme][domain] > 0) for domain in domains}
            for theme in themes
        }

    return {
        "domains": domains,
        "themes": list(themes),
        "pages_per_domain": {domain: len(by_domain[domain]) for domain in domains},
        "theme_counts": {theme: dict(theme_counts[theme]) for theme in themes},
        "theme_homepage": {
            theme: dict(theme_homepage[theme]) for theme in themes
        },
        "theme_heading_counts": {
            theme: dict(theme_heading_counts[theme]) for theme in themes
        },
        "theme_present": binary(theme_counts),
        "theme_on_home": binary(theme_homepage),
        "theme_heading_present": binary(theme_heading_counts),
        "term_counts": {
            theme: {
                term: dict(term_counts[theme][term]) for term in themes[theme]
            }
            for theme in themes
        },
        "timeline": timeline,
    }


def export_xlsx(
    result: dict, out_path: str | Path, focus_domain: str | None = None
) -> Path:
    """Export analysis as a compact, auditable Excel workbook."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    domains = result["domains"]
    themes = result["themes"]
    if not domains:
        raise ValueError("Cannot export an analysis with no domains.")
    focus_domain = registered_domain(focus_domain or "")
    workbook = Workbook()
    workbook.remove(workbook.active)

    header_fill = PatternFill("solid", fgColor="252525")
    header_font = Font(name="Overpass", bold=True, color="FFFFFF")
    focus_fill = PatternFill("solid", fgColor="FFF1A8")
    presence_fill = PatternFill("solid", fgColor="DCE5F7")

    def configure(sheet, header_row: int = 1) -> None:
        sheet.freeze_panes = f"B{header_row + 1}"
        sheet.auto_filter.ref = sheet.dimensions
        sheet.sheet_view.showGridLines = False
        sheet.page_setup.orientation = "landscape"
        sheet.page_setup.fitToWidth = 1
        sheet.page_setup.fitToHeight = 0
        sheet.sheet_properties.pageSetUpPr.fitToPage = True
        for cell in sheet[header_row]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center")
        sheet.column_dimensions["A"].width = 30

    def highlight_focus(sheet, offset: int = 2) -> None:
        if focus_domain in domains:
            cell = sheet.cell(row=1, column=domains.index(focus_domain) + offset)
            cell.fill = focus_fill
            cell.font = Font(name="Overpass", bold=True, color="252525")

    summary = workbook.create_sheet("Summary")
    summary.append(["Language saturation summary", "Anywhere", "Homepage", "Headings"])
    for theme in themes:
        summary.append(
            [
                theme,
                sum(result["theme_present"][theme].values()) / len(domains),
                sum(result["theme_on_home"][theme].values()) / len(domains),
                sum(result["theme_heading_present"][theme].values()) / len(domains),
            ]
        )
    configure(summary)
    summary.column_dimensions["B"].width = 14
    summary.column_dimensions["C"].width = 14
    summary.column_dimensions["D"].width = 14
    for row in summary.iter_rows(min_row=2, min_col=2, max_col=4):
        for cell in row:
            cell.number_format = "0%"

    presence = workbook.create_sheet("Presence")
    presence.append(["Theme", *domains, "# claiming", "% of set"])
    for theme in themes:
        presence.append([theme, *[result["theme_present"][theme][d] for d in domains]])
        row = presence.max_row
        first = get_column_letter(2)
        last = get_column_letter(len(domains) + 1)
        total_col = len(domains) + 2
        presence.cell(row, total_col, f"=SUM({first}{row}:{last}{row})")
        presence.cell(row, total_col + 1, f"={get_column_letter(total_col)}{row}/{len(domains)}")
        presence.cell(row, total_col + 1).number_format = "0%"
        for column in range(2, len(domains) + 2):
            if presence.cell(row, column).value:
                presence.cell(row, column).fill = presence_fill
    configure(presence)
    highlight_focus(presence)

    mentions = workbook.create_sheet("Mentions")
    mentions.append(["Theme", *domains, "Total"])
    for theme in themes:
        mentions.append([theme, *[result["theme_counts"][theme].get(d, 0) for d in domains]])
        row = mentions.max_row
        mentions.cell(
            row,
            len(domains) + 2,
            f"=SUM(B{row}:{get_column_letter(len(domains) + 1)}{row})",
        )
    configure(mentions)
    highlight_focus(mentions)

    terms = workbook.create_sheet("Terms")
    terms.append(["Theme", "Term", *domains, "Total"])
    for theme in themes:
        for term, counts in result["term_counts"][theme].items():
            values = [counts.get(domain, 0) for domain in domains]
            terms.append([theme, term, *values])
            row = terms.max_row
            terms.cell(
                row,
                len(domains) + 3,
                f"=SUM(C{row}:{get_column_letter(len(domains) + 2)}{row})",
            )
    configure(terms)
    terms.column_dimensions["B"].width = 24
    highlight_focus(terms, offset=3)

    headings = workbook.create_sheet("Headings")
    headings.append(["Theme", *domains, "Total mentions", "% of set"])
    for theme in themes:
        headings.append(
            [theme, *[result["theme_heading_counts"][theme].get(d, 0) for d in domains]]
        )
        row = headings.max_row
        last = get_column_letter(len(domains) + 1)
        total_col = len(domains) + 2
        headings.cell(row, total_col, f"=SUM(B{row}:{last}{row})")
        headings.cell(row, total_col + 1, f'=COUNTIF(B{row}:{last}{row},">0")/{len(domains)}')
        headings.cell(row, total_col + 1).number_format = "0%"
    configure(headings)
    highlight_focus(headings)

    timeline = workbook.create_sheet("Timeline")
    timeline.append(["Theme", *domains])
    for theme in themes:
        timeline.append([theme, *[result["timeline"][theme].get(d, "") for d in domains]])
    configure(timeline)
    highlight_focus(timeline)

    for sheet in workbook.worksheets:
        for index, domain in enumerate(domains, start=2):
            sheet.column_dimensions[get_column_letter(index)].width = max(14, len(domain) + 2)

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(out_path)
    return out_path


def make_saturation_chart(result: dict, out_path: str | Path) -> Path:
    """Plot site, homepage, and heading share for every configured theme."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    domains = result["domains"]
    if not domains:
        raise ValueError("Cannot chart an analysis with no domains.")
    themes = result["themes"]
    series = {
        "anywhere": [sum(result["theme_present"][t].values()) / len(domains) for t in themes],
        "homepage": [sum(result["theme_on_home"][t].values()) / len(domains) for t in themes],
        "headings": [sum(result["theme_heading_present"][t].values()) / len(domains) for t in themes],
    }
    order = sorted(range(len(themes)), key=lambda index: series["anywhere"][index])
    themes = [themes[index] for index in order]
    for name in series:
        series[name] = [series[name][index] for index in order]

    y = list(range(len(themes)))
    fig, axis = plt.subplots(figsize=(9, max(4.6, len(themes) * 0.65)))
    styles = [("anywhere", 0.25, "#9A9790"), ("homepage", 0, "#315FC3"), ("headings", -0.25, "#E0BD20")]
    for label, offset, color in styles:
        axis.barh([value + offset for value in y], series[label], height=0.24, color=color, label=label)
    axis.set_yticks(y)
    axis.set_yticklabels(themes)
    axis.set_xlim(0, 1)
    axis.xaxis.set_major_formatter(lambda value, _: f"{int(value * 100)}%")
    axis.set_xlabel(f"Share of analyzed domains (n={len(domains)})")
    axis.set_title("Category-language saturation")
    axis.legend(loc="lower right", frameon=False)
    fig.tight_layout()
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path


def make_timeline_chart(
    result: dict, out_path: str | Path, timeline_themes: list[str] | None = None
) -> Path:
    """Plot first-seen months for selected configured themes."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.dates as mdates
    import matplotlib.pyplot as plt
    from datetime import datetime

    themes = timeline_themes or result["themes"][:2]
    unknown = sorted(set(themes) - set(result["themes"]))
    if unknown:
        raise ValueError(f"Unknown timeline themes: {', '.join(unknown)}")
    points = []
    for theme in themes:
        for domain, month in result["timeline"].get(theme, {}).items():
            points.append((domain, theme, datetime.strptime(month, "%Y-%m")))

    fig, axis = plt.subplots(figsize=(10, max(3.2, len(result["domains"]) * 0.6 + 1.5)))
    if not points:
        axis.text(0.5, 0.5, "No dated matching pages found", ha="center", va="center", transform=axis.transAxes, color="#66635F")
        axis.axis("off")
    else:
        domains = sorted({domain for domain, _, _ in points})
        positions = {domain: index for index, domain in enumerate(domains)}
        palette = ["#315FC3", "#E0BD20", "#39734B", "#A33B32", "#66635F"]
        for theme_index, theme in enumerate(themes):
            theme_points = [(domain, date) for domain, point_theme, date in points if point_theme == theme]
            axis.scatter(
                [date for _, date in theme_points],
                [positions[domain] for domain, _ in theme_points],
                label=theme,
                color=palette[theme_index % len(palette)],
                s=80,
            )
        axis.set_yticks(list(positions.values()))
        axis.set_yticklabels(domains)
        axis.xaxis.set_major_locator(mdates.MonthLocator())
        axis.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
        axis.set_title("First-seen language timeline")
        axis.legend(frameon=False)
        axis.grid(axis="x", linestyle="--", alpha=0.35)
        fig.autofmt_xdate()
    fig.tight_layout()
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path
