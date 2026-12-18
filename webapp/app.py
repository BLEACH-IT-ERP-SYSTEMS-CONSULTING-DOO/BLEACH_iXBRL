"""Loopback-only BLEACH iXBRL interface shared by desktop and browser."""

from __future__ import annotations

import os
import re
import shutil
import sys
import time
from dataclasses import asdict
from datetime import date
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from flask import Flask, abort, jsonify, render_template, request, send_file
from werkzeug.exceptions import HTTPException

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bleach_ixbrl import Validator, about, convert, get_taxonomy, list_taxonomies
from bleach_ixbrl.arelle_engine import engine_version
from bleach_ixbrl.excel_reader import supported_formats
from bleach_ixbrl.workbook import create_template

ROOT = Path(__file__).resolve().parent
HOME = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".cache")
app = Flask(__name__, root_path=str(ROOT))
app.config.update(
    MAX_CONTENT_LENGTH=25 * 1024 * 1024,
    TRUSTED_HOSTS=["127.0.0.1", "localhost"],
    OUTPUT_DIR=HOME / "BLEACHiXBRL" / "jobs",
)
FILES = {"xhtml": "report.xhtml", "zip": "report_package.zip"}
EXAMPLES = ROOT.parent / "examples"
SAMPLES = sorted(
    p.name for p in EXAMPLES.iterdir() if p.suffix in supported_formats() and p.is_file()
)
JOB = re.compile("[0-9a-f]{32}")


@app.before_request
def check_origin():
    if request.method == "POST":
        if request.headers.get("Origin", request.host_url.rstrip("/")) != request.host_url.rstrip(
            "/"
        ):
            abort(403)
        if request.headers.get("Sec-Fetch-Site") == "cross-site":
            abort(403)


@app.after_request
def protect_response(response):
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'self'; form-action 'self'"
    )
    if request.endpoint == "preview":
        response.headers["Content-Security-Policy"] = (
            "sandbox; default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'self'"
        )
    return response


@app.errorhandler(ValueError)
def invalid_input(exc):
    return jsonify(error=str(exc), success=False), 400


@app.errorhandler(HTTPException)
def request_error(exc):
    message = "Dokument prelazi ograničenje od 25 MB." if exc.code == 413 else exc.name
    return jsonify(error=message, success=False), exc.code


def cleanup_jobs():
    root = app.config["OUTPUT_DIR"]
    cleaned = 0
    if root.is_dir():
        for job in root.iterdir():
            if not JOB.fullmatch(job.name) or job.is_symlink() or not job.is_dir():
                continue
            try:
                if time.time() - job.stat().st_mtime > 3600:
                    shutil.rmtree(job)
                    cleaned += 1
            except OSError:
                continue
    return cleaned


def options():
    key = request.form.get("taxonomy", "esef").strip().lower()
    get_taxonomy(key)
    mode = request.form.get("validate_mode", "arelle")
    if mode not in {"arelle", "structural"}:
        raise ValueError("Nepoznata metoda validacije.")
    return key, mode


def store_input(field, formats, directory):
    upload = request.files.get(field)
    if not upload or not upload.filename:
        raise ValueError("Izaberite fajl.")
    suffix = Path(upload.filename).suffix.lower()
    if suffix not in formats:
        raise ValueError("Podržani formati — " + ", ".join(formats))
    destination = Path(directory) / ("input" + suffix)
    upload.save(destination)
    if not destination.stat().st_size:
        raise ValueError("Fajl je prazan.")
    return str(destination)


def enabled(name):
    return request.form.get(name, "true").lower() in {"true", "on", "yes", "1"}


@app.get("/")
@app.get("/docs")
def index():
    return render_template(
        "index.html",
        taxonomies=list_taxonomies(),
        about=about,
        year=date.today().year - 1,
        examples=SAMPLES,
    )


@app.get("/health")
def health():
    try:
        return jsonify(arelle=engine_version(), version=about.VERSION)
    except Exception:
        app.logger.exception("Arelle initialization failed")
        return jsonify(arelle=None, version=about.VERSION), 503


@app.post("/convert")
def do_convert():
    taxonomy, mode = options()
    year = request.form.get("fiscal_year", str(date.today().year - 1))
    entity = request.form.get("entity", "").strip() or "LEI_PLACEHOLDER"
    if not re.fullmatch("[1-9][0-9]{3}", year) or not re.fullmatch("[a-zA-Z0-9_-]{1,64}", entity):
        raise ValueError("Proverite identifikator i fiskalnu godinu.")
    cleanup_jobs()
    job = uuid4().hex
    folder = app.config["OUTPUT_DIR"] / job
    with TemporaryDirectory() as temp:
        source = store_input("excel_file", supported_formats(), temp)
        result = convert(
            source,
            str(folder / FILES["xhtml"]),
            taxonomy=taxonomy,
            validate=enabled("validate"),
            validate_mode=mode,
            package=enabled("package"),
            zip_path=str(folder / FILES["zip"]),
            entity_identifier=entity,
            fiscal_year=year,
            mapping_sheet=request.form.get("mapping_sheet", "").strip() or "mapping",
        )
    result.pop("excel")
    result["job_id"] = job
    for key, name in FILES.items():
        if result.get(key):
            result[key] = name
            result[key + "_url"] = f"/download/{job}/{name}"
    return jsonify(result)


@app.post("/validate")
def do_validate():
    taxonomy, mode = options()
    with TemporaryDirectory() as temp:
        path = store_input("xhtml_file", [".xhtml", ".html", ".htm"], temp)
        return jsonify(asdict(Validator(taxonomy).validate(path, mode)))


def report_file(job_id, filename):
    if not JOB.fullmatch(job_id) or filename not in FILES.values():
        abort(404)
    path = app.config["OUTPUT_DIR"] / job_id / filename
    if not path.is_file() or path.is_symlink() or path.parent.is_symlink():
        abort(404)
    if time.time() - path.stat().st_mtime > 3600:
        abort(410)
    return path


@app.get("/download/<job_id>/<filename>")
def download(job_id, filename):
    return send_file(report_file(job_id, filename), as_attachment=True)


@app.get("/preview/<job_id>")
def preview(job_id):
    return send_file(report_file(job_id, FILES["xhtml"]), mimetype="application/xhtml+xml")


@app.route("/template", methods=["GET", "POST"])
def generate_template():
    buffer = BytesIO()
    create_template(buffer)
    buffer.seek(0)
    return send_file(buffer, as_attachment=True, download_name="bleach_ixbrl_template.xlsx")


@app.get("/example")
@app.get("/examples/<filename>")
def example(filename="bilans_2025.xlsx"):
    if filename not in SAMPLES:
        abort(404)
    return send_file(EXAMPLES / filename, as_attachment=True)


@app.get("/taxonomies")
def api_taxonomies():
    return jsonify(list_taxonomies())


@app.post("/cleanup")
def cleanup():
    return jsonify(cleaned=cleanup_jobs())


if __name__ == "__main__":
    from waitress import serve

    serve(app, host="127.0.0.1", port=5577)
