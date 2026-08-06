"""Deterministic report artifacts shared by the browser wizard."""
from __future__ import annotations

import json
import re
import zipfile
from pathlib import Path

from ci.evidence import build_evidence_packs
from ci.make_scrape_xlsx import write_scrape_xlsx
from ci.synthesize import build_synthesis_input
from ci.trim import build_snippets


def output_key(domain: str, suffix: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", domain.lower()).strip("_")
    return f"{slug}_{suffix}"


def build_domain_artifacts(domain_root: Path, domain: str) -> dict[str, tuple[str, str]]:
    """Build the deterministic single-domain report set and return manifest entries."""
    crawl = domain_root / "crawl" / "pages.jsonl"
    scored = domain_root / "scored"
    evidence = domain_root / "evidence"
    export = domain_root / "export"
    scored.mkdir(parents=True, exist_ok=True)
    evidence.mkdir(parents=True, exist_ok=True)
    export.mkdir(parents=True, exist_ok=True)

    build_snippets(str(crawl), str(scored), top_k=20)
    evidence_path = evidence / "evidence_packs.jsonl"
    build_evidence_packs(
        pages_scored_jsonl=str(scored / "pages_scored.jsonl"),
        snippets_jsonl=str(scored / "snippets.jsonl"),
        keep_urls_txt=str(scored / "keep_urls.txt"),
        out_path=str(evidence_path),
        max_snippets_per_url=25,
        max_full_text_chars=40000,
    )
    scrape_path = export / "core_web_content_scrape.xlsx"
    write_scrape_xlsx(
        pages_jsonl=str(crawl),
        out_xlsx=str(scrape_path),
        title=f"{domain} Core Web Content Scrape",
        include_all=True,
    )
    synthesis_input = export / "synthesis_input.json"
    synthesis_prompt = export / "synthesis_prompt.txt"
    build_synthesis_input(
        vendor=domain,
        domain=domain,
        evidence_packs_jsonl=str(evidence_path),
        out_input_json=str(synthesis_input),
        out_prompt_txt=str(synthesis_prompt),
    )

    prefix = f"data/{domain}"
    return {
        output_key(domain, "scored_pages"): (
            f"{prefix}/scored/pages_scored.jsonl", f"{domain} — scored pages"
        ),
        output_key(domain, "snippets"): (
            f"{prefix}/scored/snippets.jsonl", f"{domain} — scored snippets"
        ),
        output_key(domain, "keep_urls"): (
            f"{prefix}/scored/keep_urls.txt", f"{domain} — retained URLs"
        ),
        output_key(domain, "evidence"): (
            f"{prefix}/evidence/evidence_packs.jsonl", f"{domain} — evidence packs"
        ),
        output_key(domain, "scrape"): (
            f"{prefix}/export/core_web_content_scrape.xlsx", f"{domain} — page workbook"
        ),
        output_key(domain, "synthesis_input"): (
            f"{prefix}/export/synthesis_input.json", f"{domain} — synthesis input"
        ),
        output_key(domain, "synthesis_prompt"): (
            f"{prefix}/export/synthesis_prompt.txt", f"{domain} — synthesis prompt"
        ),
    }


def _anchor(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


def write_raw_corpus(data_root: Path, out_path: Path, failures: list[dict] | None = None) -> None:
    """Write one linked, numbered Markdown corpus from every captured page."""
    entries: list[tuple[str, dict]] = []
    for pages_path in sorted(data_root.glob("*/crawl/pages.jsonl")):
        domain = pages_path.parents[1].name
        for line in pages_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                entries.append((domain, json.loads(line)))

    domains = list(dict.fromkeys(domain for domain, _ in entries))
    lines = ["# Raw crawl corpus", "", f"Pages: {len(entries)}", "", "## Contents", ""]
    for domain in domains:
        count = sum(1 for item_domain, _ in entries if item_domain == domain)
        lines.append(f"- [{domain}](#domain-{_anchor(domain)}) — {count} pages")
    lines.extend(["", "---", ""])

    current_domain = None
    total = len(entries)
    for number, (domain, page) in enumerate(entries, start=1):
        if domain != current_domain:
            lines.extend([f'<a id="domain-{_anchor(domain)}"></a>', "", f"# {domain}", ""])
            current_domain = domain
        url = page.get("final_url") or page.get("url") or ""
        title = page.get("title") or "Untitled page"
        published = page.get("published") or page.get("published_at") or "Unknown"
        status = page.get("status") or page.get("status_code") or "Captured"
        body = page.get("text_md") or page.get("text") or ""
        lines.extend([
            f"<!-- PAGE {number} -->",
            "",
            f"## Page {number} of {total}: {title}",
            "",
            f"- Domain: {domain}",
            f"- Source: {url}",
            f"- Published: {published}",
            f"- Status: {status}",
            "",
            body.strip() or "_No captured page text._",
            "",
            "---",
            "",
        ])

    lines.extend(["## Crawl failures", ""])
    if failures:
        for failure in failures:
            lines.append(f"- {failure['name']}: {failure.get('error', 'Crawl failed')}")
    else:
        lines.append("- None.")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def write_run_zip(job_root: Path, out_path: Path) -> None:
    """Archive the complete run, excluding the archive itself."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
        for path in sorted(job_root.rglob("*")):
            if path.is_file() and path.resolve() != out_path.resolve():
                bundle.write(path, path.relative_to(job_root).as_posix())
