"""Run Arelle with isolated configuration and structured diagnostic messages."""

from __future__ import annotations

import os
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock
from urllib.request import urlopen

from .taxonomy_config import TAXONOMIES

# Arelle shares global package/plugin registries. Keep the whole session exclusive.
_session = Lock()
_IFRS = TAXONOMIES["ifrs"]["schema_ref"]
# Only files missing from the Arelle distribution are fetched for IFRS.
_DIMENSIONS = _IFRS.rsplit("/", 1)[0] + "/dimensions/"
_SCHEMAS = {
    _DIMENSIONS
    + "dim_full_ifrs_2024-03-27_role-995000.xml": "25501d8bb40e85c7f06d6eb6b3aec30164c88dd861209e88f97783572b2b4db8",
    _DIMENSIONS
    + "rol_full_ifrs-dim_2024-03-27.xsd": "a45c5679c0673ab5b492f76fc8f68e4c078935b0a5aaf4340be79180edd62a10",
    _IFRS: "50f853021fd4268e4944ef01bc21aad84cb5f8e69d85fcb2b0ceec3951fe384c",
    "https://xbrl.org/2020/extensible-enumerations-2.0.xsd": "17a021e3e3fd5ca2ff0cde05988c78f12a6cadd71077347e0ae4376a78b586e8",
}


def engine_version() -> str:
    from arelle.api.Session import Session  # noqa: F401

    return version("arelle-release")


def _cache_dir() -> Path:
    home = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".cache")
    return home / "BLEACHiXBRL" / "schemas"


def _prepare_ifrs(cache: Path) -> None:
    for url, expected in _SCHEMAS.items():
        target = cache / url.replace("://", "/")
        if target.is_file() and sha256(target.read_bytes()).hexdigest() == expected:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            with urlopen(url, timeout=15) as response:
                data = response.read(2_000_000)
        except OSError as exc:
            raise ValueError(
                f"Prva IFRS provera zahteva internet. Nije moguće preuzeti {url}"
            ) from exc
        if sha256(data).hexdigest() != expected:
            raise ValueError(f"Sadržaj šeme je izmenjen. Proverite verziju aplikacije i {url}")
        with NamedTemporaryFile(dir=target.parent, delete=False) as temp:
            temp.write(data)
        Path(temp.name).replace(target)


def run_arelle(path: Path, schema: str, *, offline_test: bool = False):
    from arelle.api.Session import Session
    from arelle.logging.handlers.StructuredMessageLogHandler import (
        StructuredMessageLogHandler,
    )
    from arelle.RuntimeOptions import RuntimeOptions

    with _session:
        cache = _cache_dir()
        if schema == _IFRS:
            _prepare_ifrs(cache)
        offline = offline_test or schema == _IFRS
        options = RuntimeOptions(
            entrypointFile=str(path.resolve()),
            validate=True,
            requireInlineXbrl=True,
            disablePersistentConfig=True,
            internetConnectivity="offline" if offline else "online",
            internetTimeout=10,
            cacheDirectory=str(cache),
            logPropagate=False,
            keepOpen=True,
            formulaAction="none",
        )
        with Session() as session:
            completed = session.run(options, logHandler=StructuredMessageLogHandler())
            models = session.get_models()
            errors, warnings = [], []
            for entry in session.get_log_messages():
                level = entry["levelname"]
                if level not in (
                    "ERROR",
                    "CRITICAL",
                    "FATAL",
                    "WARNING",
                    "INCONSISTENCY",
                ):
                    continue
                refs = entry.get("refs") or [{}]
                line = refs[0].get("sourceLine")
                location = f" (red {line})" if line else ""
                message = f"[{entry['messageCode']}] {entry['msg']}{location}"
                (warnings if level == "WARNING" else errors).append(message)
            if (
                not completed
                or not models
                or any(m.modelDocument is None or not m.facts for m in models)
            ):
                errors.append("Arelle nije učitao iXBRL dokument sa faktima.")
            if not errors:
                errors.extend(str(e) for model in models for e in model.errors)
            return errors, warnings
