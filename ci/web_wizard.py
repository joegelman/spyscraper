"""Local browser wizard for cross-domain positioning analysis."""
from __future__ import annotations

import re
from urllib.parse import urlparse


HOST_LABEL = re.compile(r"^(?!-)[a-z0-9-]{1,63}(?<!-)$")


def normalize_domain(value: str) -> str:
    """Return a lowercase hostname suitable for crawl folder names."""
    raw = str(value or "").strip()
    if not raw:
        raise ValueError("Domain cannot be empty.")
    parsed = urlparse(raw if "://" in raw else f"https://{raw}")
    host = (parsed.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    labels = host.split(".")
    if len(labels) < 2 or any(not HOST_LABEL.fullmatch(label) for label in labels):
        raise ValueError(f"Invalid domain: {value!r}.")
    return host


def _integer(value: object, label: str, minimum: int, maximum: int) -> int:
    if isinstance(value, bool):
        raise ValueError(f"{label} must be between {minimum} and {maximum}.")
    try:
        parsed = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{label} must be between {minimum} and {maximum}.") from exc
    if parsed < minimum or parsed > maximum:
        raise ValueError(f"{label} must be between {minimum} and {maximum}.")
    return parsed


def _number(value: object, label: str, minimum: float, maximum: float) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{label} must be between {minimum} and {maximum}.")
    try:
        parsed = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{label} must be between {minimum} and {maximum}.") from exc
    if parsed < minimum or parsed > maximum:
        raise ValueError(f"{label} must be between {minimum} and {maximum}.")
    return parsed


def validate_job_spec(payload: object) -> dict:
    """Validate a browser payload and return a normalized workflow spec."""
    if not isinstance(payload, dict):
        raise ValueError("Request must be a JSON object.")

    raw_domains = payload.get("domains")
    if not isinstance(raw_domains, list):
        raise ValueError("Domains must be a list.")
    domains = []
    for value in raw_domains:
        domain = normalize_domain(value)
        if domain not in domains:
            domains.append(domain)
    if not 2 <= len(domains) <= 10:
        raise ValueError("Provide between 2 and 10 unique domains.")

    mode = payload.get("mode", "sample")
    if mode not in {"sample", "live"}:
        raise ValueError("Mode must be sample or live.")

    raw_themes = payload.get("themes")
    if not isinstance(raw_themes, list) or not 1 <= len(raw_themes) <= 12:
        raise ValueError("Provide between 1 and 12 themes.")
    themes: dict[str, list[str]] = {}
    seen_names: set[str] = set()
    for item in raw_themes:
        if not isinstance(item, dict):
            raise ValueError("Each theme must include a name and phrases.")
        name = str(item.get("name") or "").strip()
        key = name.casefold()
        if not name:
            raise ValueError("Theme names cannot be empty.")
        if key in seen_names:
            raise ValueError("Theme names must be unique.")
        phrases = item.get("phrases")
        if not isinstance(phrases, list):
            raise ValueError(f"Theme {name!r} phrases must be a list.")
        cleaned = []
        for phrase in phrases:
            value = str(phrase or "").strip()
            if value and value not in cleaned:
                cleaned.append(value)
        if not 1 <= len(cleaned) <= 20:
            raise ValueError(f"Theme {name!r} must contain 1 to 20 phrases.")
        seen_names.add(key)
        themes[name] = cleaned

    focus = payload.get("focus_domain")
    focus_domain = normalize_domain(focus) if focus else None
    if focus_domain and focus_domain not in domains:
        raise ValueError("Focus domain must be one of the submitted domains.")

    requested_timeline = payload.get("timeline_themes")
    timeline_themes = requested_timeline or list(themes)[:2]
    if not isinstance(timeline_themes, list) or any(
        theme not in themes for theme in timeline_themes
    ):
        raise ValueError("Timeline themes must match submitted theme names.")

    return {
        "domains": domains,
        "mode": mode,
        "max_pages": _integer(payload.get("max_pages", 30), "Page limit", 1, 300),
        "delay": _number(payload.get("delay", 0.6), "Crawl delay", 0.1, 5.0),
        "themes": themes,
        "focus_domain": focus_domain,
        "timeline_themes": timeline_themes[:4],
    }
