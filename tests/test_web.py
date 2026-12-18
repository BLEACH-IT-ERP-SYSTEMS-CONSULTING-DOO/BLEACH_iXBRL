import os
import time
from io import BytesIO

import pytest

from webapp.app import EXAMPLES, SAMPLES, app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setitem(app.config, "OUTPUT_DIR", tmp_path)
    with app.test_client() as client:
        yield client


def test_views_and_template(client):
    for url in (
        "/",
        "/docs",
        "/static/style.css",
        "/static/app.js",
        "/static/theme.js",
        "/taxonomies",
    ):
        assert client.get(url).status_code == 200
    assert client.get("/health").json["arelle"]
    assert client.get("/template").data.startswith(b"PK")
    for name in SAMPLES:
        assert client.get("/examples/" + name).data == (EXAMPLES / name).read_bytes()
    assert client.get("/examples/secret.txt").status_code == 404


@pytest.mark.parametrize("name", SAMPLES)
def test_http_roundtrip(client, name):
    data = {
        "excel_file": (BytesIO((EXAMPLES / name).read_bytes()), name),
        "validate_mode": "structural",
    }
    result = client.post("/convert", data=data).json
    assert result["success"], result
    assert result["validation"]["method"] == "structural"
    assert client.get(result["zip_url"]).data.startswith(b"PK")
    report = client.get(result["xhtml_url"]).data
    assert report.startswith(b"<?xml")
    preview = client.get("/preview/" + result["job_id"])
    assert "sandbox" in preview.headers["Content-Security-Policy"]
    assert preview.data == report
    validation = client.post(
        "/validate",
        data={"xhtml_file": (BytesIO(report), "check.xhtml"), "validate_mode": "structural"},
    ).json
    assert validation["valid"]
    assert client.get("/download/" + result["job_id"] + "/input.xlsx").status_code == 404


def test_untrusted_requests(client, monkeypatch):
    assert client.post("/validate", headers={"Origin": "https://example.com"}).status_code == 403
    assert client.get("/", headers={"Host": "example.com"}).status_code == 400
    assert client.post("/convert", data={"taxonomy": "bad"}).status_code == 400
    assert (
        client.post("/convert", data={"excel_file": (BytesIO(b"bad"), "evil.exe")}).status_code
        == 400
    )
    assert client.get("/download/../README.md").status_code == 404
    monkeypatch.setitem(app.config, "MAX_CONTENT_LENGTH", 100)
    assert (
        client.post("/convert", data={"excel_file": (BytesIO(b"x" * 101), "a.xls")}).status_code
        == 413
    )


def test_cleanup_only_expired_jobs(client, tmp_path):
    for name in ("not-a-job", "a" * 32):
        path = tmp_path / name
        path.mkdir()
        os.utime(path, (time.time() - 7200, time.time() - 7200))
    assert client.post("/cleanup").json == {"cleaned": 1}
    assert (tmp_path / "not-a-job").exists()


def test_reject_malformed_and_external_schemas(client):
    result = client.post(
        "/convert",
        data={
            "excel_file": (BytesIO(client.get("/template").data), "template.xlsx"),
            "validate": "false",
            "package": "false",
        },
    ).json
    assert result["validation"] is None and not result["zip"]
    xml = client.get(result["xhtml_url"]).data
    for data in [
        b"<html>",
        b"<!DOCTYPE x><x/>",
        xml.replace(b"https://xbrl.ifrs.org", b"file:///private"),
    ]:
        check = client.post("/validate", data={"xhtml_file": (BytesIO(data), "x.xhtml")}).json
        assert not check["valid"] and check["errors"]
