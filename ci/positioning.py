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
