"""Create a working ZIP archive, without claiming filing compliance."""

import json
import re
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from .taxonomy_config import get_taxonomy


class Packager:
    def __init__(self, taxonomy_key: str = "esef"):
        self.taxonomy = get_taxonomy(taxonomy_key)
        self.structure = self.taxonomy["package_structure"]

    def package(self, xhtml_path, output_zip, lei="LEI_PLACEHOLDER", extra_files=None):
        if self.structure == "esef":
            return self.create_esef_package(xhtml_path, output_zip, lei, extra_files)
        return self.create_generic_package(xhtml_path, output_zip, extra_files)

    def create_esef_package(self, xhtml_path, output_zip, lei="LEI_PLACEHOLDER", extra_files=None):
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", lei):
            raise ValueError("Neispravan identifikator za ZIP.")
        return self._write(xhtml_path, output_zip, extra_files, lei)

    def create_generic_package(self, xhtml_path, output_zip, extra_files=None):
        return self._write(xhtml_path, output_zip, extra_files, None)

    def _write(self, xhtml_path, output_zip, extras, lei):
        dest = Path(output_zip)
        files = [Path(xhtml_path), *(Path(f) for f in extras or [])]
        names = {}
        for path in files:
            if not path.is_file() or path.resolve() == dest.resolve():
                raise ValueError(f"Nedostaje fajl ili je isti kao odredište — {path.name}")
            folder = "taxonomy" if path.suffix.lower() in {".xsd", ".xml", ".json"} else "reports"
            name = f"{lei}/{folder}/{path.name}" if lei else path.name
            if name in names or name == "manifest.json" or "\\" in name:
                raise ValueError(f"Neispravno ili ponovljeno ime {name}")
            names[name] = path
        dest.parent.mkdir(exist_ok=True, parents=True)
        with ZipFile(dest, "w", ZIP_DEFLATED) as archive:
            for name, path in names.items():
                archive.write(path, name)
            if not lei:
                archive.writestr(
                    "manifest.json",
                    json.dumps({"taxonomy": self.taxonomy["name"], "files": list(names)}),
                )
        return str(dest)
