"""Collect licenses for installed runtime packages in the build environment."""

import sys
from importlib.metadata import distributions
from pathlib import Path

out = Path("build/windows/THIRD_PARTY.txt")
out.parent.mkdir(parents=True, exist_ok=True)
with out.open("w", encoding="utf-8") as stream:
    stream.write("Python " + sys.version + "\n")
    license_file = Path(sys.base_prefix) / "LICENSE.txt"
    if license_file.exists():
        stream.write(license_file.read_text(encoding="utf-8", errors="replace"))
    for dist in sorted(distributions(), key=lambda d: d.name.lower()):
        if dist.name.lower() in {
            "pip",
            "playwright",
            "ruff",
            "pytest",
            "xlwt",
            "pyinstaller",
        }:
            continue
        stream.write(f"\n\n{dist.name} {dist.version}\n")
        for filename in dist.files or []:
            if ".dist-info/" in str(filename) and filename.name.lower().startswith(
                ("license", "copying", "notice")
            ):
                stream.write(filename.locate().read_text(encoding="utf-8", errors="replace"))
