"""Local browser wizard for cross-domain positioning analysis."""
from __future__ import annotations

import re
import json
import os
import subprocess
import sys
import threading
from copy import deepcopy
from pathlib import Path
from urllib.parse import urlparse
from uuid import uuid4

from ci.local_config import (
    load_saved_environment,
    openai_is_configured,
    save_openai_key,
)
from ci.positioning import (
    analyze,
    export_xlsx,
    load_pages,
    make_saturation_chart,
    make_timeline_chart,
)
from ci.run_artifacts import (
    build_domain_artifacts,
    output_key,
    write_raw_corpus,
    write_run_zip,
)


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
        if "<" in name or ">" in name:
            raise ValueError("Theme content cannot contain HTML markup.")
        if key in seen_names:
            raise ValueError("Theme names must be unique.")
        phrases = item.get("phrases")
        if not isinstance(phrases, list):
            raise ValueError(f"Theme {name!r} phrases must be a list.")
        cleaned = []
        for phrase in phrases:
            value = str(phrase or "").strip()
            if "<" in value or ">" in value:
                raise ValueError("Theme content cannot contain HTML markup.")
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


class WizardJobs:
    """Run one crawl-and-analysis job at a time in a background thread."""

    OUTPUTS = {
        "workbook": ("positioning/positioning_saturation.xlsx", "Analysis workbook"),
        "saturation": ("positioning/positioning_saturation.png", "Saturation chart"),
        "timeline": ("positioning/positioning_timeline.png", "Timeline chart"),
        "raw_corpus": ("positioning/raw_corpus.md", "Raw paginated corpus"),
        "all_outputs": ("positioning/all_outputs.zip", "Complete output bundle"),
    }

    def __init__(self, run_root: str | Path, crawl_fn=None):
        if crawl_fn is None:
            from ci.crawl import crawl_site

            crawl_fn = crawl_site
        self.run_root = Path(run_root)
        self.crawl_fn = crawl_fn
        self._lock = threading.Lock()
        self._jobs: dict[str, dict] = {}
        self._active_job: str | None = None

    def start(self, spec: dict) -> dict:
        with self._lock:
            if self._active_job:
                active = self._jobs.get(self._active_job, {})
                if active.get("status") in {"queued", "running"}:
                    raise RuntimeError("A positioning job is already running.")
            job_id = uuid4().hex[:12]
            job = {
                "id": job_id,
                "status": "queued",
                "progress": 0,
                "message": "Preparing run",
                "domains": [
                    {"name": domain, "status": "waiting"}
                    for domain in spec["domains"]
                ],
                "outputs": {},
                "spec": deepcopy(spec),
            }
            self._jobs[job_id] = job
            self._active_job = job_id
        thread = threading.Thread(target=self._run, args=(job_id,), daemon=True)
        thread.start()
        return self.get(job_id)

    def get(self, job_id: str) -> dict:
        with self._lock:
            if job_id not in self._jobs:
                raise KeyError(job_id)
            snapshot = deepcopy(self._jobs[job_id])
        snapshot.pop("spec", None)
        return snapshot

    def resolve_output(self, job_id: str, key: str) -> Path:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job or key not in job.get("outputs", {}):
                raise KeyError(key)
            relative = job["outputs"][key]["path"]
        job_root = (self.run_root / job_id).resolve()
        target = (job_root / relative).resolve()
        if not target.is_relative_to(job_root) or not target.is_file():
            raise KeyError(key)
        return target

    def _update(self, job_id: str, **changes) -> None:
        with self._lock:
            self._jobs[job_id].update(changes)

    def _set_domain(self, job_id: str, domain: str, status: str, error=None) -> None:
        with self._lock:
            for item in self._jobs[job_id]["domains"]:
                if item["name"] == domain:
                    item["status"] = status
                    if error:
                        item["error"] = str(error)
                    break

    def _write_sample(self, job_root: Path, spec: dict, job_id: str) -> None:
        domain_count = len(spec["domains"])
        for index, domain in enumerate(spec["domains"]):
            self._set_domain(job_id, domain, "running")
            phrases = []
            for theme_index, terms in enumerate(spec["themes"].values()):
                if (index + theme_index) % 2 == 0 or index == 0:
                    phrases.append(terms[0])
            homepage = {
                "final_url": f"https://{domain}/",
                "text": f"A sample page about {' '.join(phrases)}.",
                "title": f"{phrases[0].title()} work" if phrases else "Sample work",
                "headings": ["A clear sample result"],
                "published": None,
            }
            first_theme = next(iter(spec["themes"].values()))[0]
            article = {
                "final_url": f"https://{domain}/news/example",
                "text": f"An update about {first_theme}.",
                "title": "Sample update",
                "headings": ["What changed"],
                "published": f"2025-{min(index + 1, 12):02d}",
            }
            crawl_dir = job_root / "data" / domain / "crawl"
            crawl_dir.mkdir(parents=True, exist_ok=True)
            records = "\n".join(json.dumps(record) for record in (homepage, article))
            (crawl_dir / "pages.jsonl").write_text(records + "\n", encoding="utf-8")
            self._set_domain(job_id, domain, "complete")
            self._update(
                job_id,
                progress=10 + round(((index + 1) / domain_count) * 60),
                message=f"Prepared sample for {domain}",
            )

    def _crawl_live(self, job_root: Path, spec: dict, job_id: str) -> None:
        domain_count = len(spec["domains"])
        for index, domain in enumerate(spec["domains"]):
            self._set_domain(job_id, domain, "running")
            try:
                self.crawl_fn(
                    start_url=f"https://www.{domain}/",
                    max_pages=spec["max_pages"],
                    out_dir=str(job_root / "data" / domain / "crawl"),
                    delay=spec["delay"],
                    include_subdomains=True,
                )
                self._set_domain(job_id, domain, "complete")
            except Exception as exc:
                self._set_domain(job_id, domain, "failed", exc)
            self._update(
                job_id,
                progress=5 + round(((index + 1) / domain_count) * 70),
                message=f"Finished crawl step for {domain}",
            )

    def _run(self, job_id: str) -> None:
        with self._lock:
            spec = deepcopy(self._jobs[job_id]["spec"])
        job_root = self.run_root / job_id
        try:
            self._update(job_id, status="running", progress=3, message="Starting")
            if spec["mode"] == "sample":
                self._write_sample(job_root, spec, job_id)
            else:
                self._crawl_live(job_root, spec, job_id)

            pages = load_pages(job_root / "data")
            if len(pages) < 2:
                raise RuntimeError("At least two domains must produce crawl data.")
            self._update(job_id, progress=82, message="Analyzing language themes")
            domain_outputs = {}
            successful_domains = []
            for domain_state in self.get(job_id)["domains"]:
                if domain_state["status"] != "complete":
                    continue
                domain = domain_state["name"]
                try:
                    domain_outputs.update(
                        build_domain_artifacts(job_root / "data" / domain, domain)
                    )
                    successful_domains.append(domain)
                except Exception as exc:
                    self._set_domain(job_id, domain, "report failed", exc)
            if len(successful_domains) < 2:
                raise RuntimeError("At least two domains must produce deterministic reports.")

            result = analyze(pages, spec["themes"])
            output_dir = job_root / "positioning"
            export_xlsx(
                result,
                output_dir / "positioning_saturation.xlsx",
                focus_domain=spec["focus_domain"],
            )
            self._update(job_id, progress=90, message="Drawing saturation chart")
            make_saturation_chart(result, output_dir / "positioning_saturation.png")
            self._update(job_id, progress=96, message="Drawing timeline chart")
            make_timeline_chart(
                result,
                output_dir / "positioning_timeline.png",
                spec["timeline_themes"],
            )
            failures = [
                item for item in self.get(job_id)["domains"]
                if item["status"] in {"failed", "report failed"}
            ]
            write_raw_corpus(
                job_root / "data", output_dir / "raw_corpus.md", failures=failures
            )
            manifest = {
                key: {"path": path, "label": label}
                for key, (path, label) in self.OUTPUTS.items()
            }
            manifest.update({
                key: {"path": path, "label": label}
                for key, (path, label) in domain_outputs.items()
            })
            ai_status = "skipped; OPENAI_API_KEY is not configured"
            if openai_is_configured():
                ai_failures = []
                for domain in successful_domains:
                    export_dir = job_root / "data" / domain / "export"
                    scrape_path = export_dir / "core_web_content_scrape.xlsx"
                    summary_path = export_dir / "core_web_content_scrape_summarized.xlsx"
                    offering_path = export_dir / "competitive_offering_map.docx"
                    try:
                        subprocess.run(
                            [
                                sys.executable,
                                "ci/summarize_xlsx_openai.py",
                                "--xlsx", str(scrape_path),
                                "--out", str(summary_path),
                                "--model", "gpt-5-mini",
                            ],
                            check=True,
                            cwd=Path(__file__).resolve().parents[1],
                            env=os.environ.copy(),
                        )
                        subprocess.run(
                            [
                                sys.executable,
                                "ci/make_offering_docx_openai.py",
                                "--vendor", domain,
                                "--domain", domain,
                                "--xlsx", str(summary_path),
                                "--out", str(offering_path),
                                "--model", "gpt-5-mini",
                                "--max-rows", "20",
                            ],
                            check=True,
                            cwd=Path(__file__).resolve().parents[1],
                            env=os.environ.copy(),
                        )
                        prefix = f"data/{domain}/export"
                        for key, path, label in (
                            ("ai_scrape", f"{prefix}/{summary_path.name}", f"{domain} — AI-summarized workbook"),
                            ("offering_map", f"{prefix}/{offering_path.name}", f"{domain} — offering map"),
                        ):
                            manifest[output_key(domain, key)] = {
                                "path": path, "label": label
                            }
                    except Exception:
                        ai_failures.append(domain)
                ai_status = (
                    "complete" if not ai_failures
                    else "optional reports failed — " + "; ".join(ai_failures)
                )
            write_run_zip(job_root, output_dir / "all_outputs.zip")
            self._update(
                job_id,
                status="completed",
                progress=100,
                message="Analysis complete",
                outputs=manifest,
                ai_status=ai_status,
            )
        except Exception as exc:
            self._update(
                job_id,
                status="failed",
                message="Run failed",
                error=str(exc),
            )
        finally:
            with self._lock:
                if self._active_job == job_id:
                    self._active_job = None


def create_app(
    run_root: str | Path = "runs",
    jobs: WizardJobs | None = None,
    env_path: str | Path | None = None,
):
    """Create the localhost wizard application."""
    from flask import Flask, jsonify, render_template, request, send_file, url_for

    process_key_exists = "OPENAI_API_KEY" in os.environ
    env_path = (
        Path(env_path)
        if env_path is not None
        else Path(__file__).resolve().parents[1] / ".env"
    )
    load_saved_environment(env_path)

    app = Flask(__name__)
    manager = jobs or WizardJobs(run_root)
    app.config["WIZARD_JOBS"] = manager
    app.config["WIZARD_ENV_PATH"] = env_path
    app.config["WIZARD_PROCESS_KEY_EXISTS"] = process_key_exists

    def public_snapshot(snapshot: dict) -> dict:
        enriched = deepcopy(snapshot)
        job_id = enriched["id"]
        for key, output in enriched.get("outputs", {}).items():
            output.pop("path", None)
            output["url"] = url_for("download_output", job_id=job_id, key=key)
        return enriched

    @app.get("/")
    def index():
        return render_template("wizard.html")

    @app.get("/api/setup")
    def setup_status():
        return jsonify(configured=openai_is_configured())

    @app.post("/api/setup")
    def save_setup():
        payload = request.get_json(silent=True)
        try:
            if not isinstance(payload, dict):
                raise ValueError("Request must be a JSON object.")
            key = payload.get("openai_api_key")
            save_openai_key(env_path, key)
            if not app.config["WIZARD_PROCESS_KEY_EXISTS"]:
                os.environ.pop("OPENAI_API_KEY", None)
                load_saved_environment(env_path)
        except (TypeError, ValueError) as exc:
            return jsonify(error=str(exc)), 400
        except OSError:
            return jsonify(error="Unable to save the OpenAI key."), 500
        return jsonify(configured=True)

    @app.post("/api/jobs")
    def create_job():
        try:
            spec = validate_job_spec(request.get_json(silent=True))
            snapshot = manager.start(spec)
        except ValueError as exc:
            return jsonify(error=str(exc)), 400
        except RuntimeError as exc:
            return jsonify(error=str(exc)), 409
        body = public_snapshot(snapshot)
        body["status_url"] = url_for("job_status", job_id=snapshot["id"])
        return jsonify(body), 202

    @app.get("/api/jobs/<job_id>")
    def job_status(job_id: str):
        try:
            return jsonify(public_snapshot(manager.get(job_id)))
        except KeyError:
            return jsonify(error="Job not found."), 404

    @app.get("/api/jobs/<job_id>/outputs/<key>")
    def download_output(job_id: str, key: str):
        try:
            path = manager.resolve_output(job_id, key)
        except KeyError:
            return jsonify(error="Output not found."), 404
        return send_file(path, as_attachment=key == "workbook", download_name=path.name)

    return app
