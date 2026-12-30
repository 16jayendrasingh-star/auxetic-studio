"""Versioned study results bound to the exact bytes used for computation."""

import json
from dataclasses import dataclass
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
from tempfile import NamedTemporaryFile


@dataclass(frozen=True)
class StudyCache:
    path: Path
    source: dict

    @classmethod
    def width(cls, folder, microns, report):
        return cls(
            folder / f"width-v4-{microns}.json",
            {
                "report": sha256(report).hexdigest(),
                "microns": microns,
                "versions": versions("gmsh", "shapely"),
            },
        )

    @classmethod
    def curve(cls, folder, percent, field, report):
        return cls(
            folder / f"neo2d-v2-{percent}.json",
            {
                "field": sha256(field).hexdigest(),
                "report": sha256(report).hexdigest(),
                "percent": percent,
                "versions": versions(),
            },
        )

    def read(self):
        try:
            data = json.loads(self.path.read_bytes())
            if data["source"] == self.source:
                result = data["result"]
                if data["checksum"] == digest(result):
                    return result
        except (OSError, ValueError, KeyError, TypeError):
            pass
        return None

    def write(self, result):
        payload = json.dumps(
            {"source": self.source, "result": result, "checksum": digest(result)},
            allow_nan=False,
        )
        with NamedTemporaryFile(dir=self.path.parent, delete=False, mode="w") as tmp:
            tmp.write(payload)
        Path(tmp.name).replace(self.path)


def versions(*extra):
    return {p: version(p) for p in ("numpy", "scipy", "scikit-fem", *extra)}


def digest(result):
    return sha256(
        json.dumps(result, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()
