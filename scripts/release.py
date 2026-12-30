"""Build a source snapshot from an explicit, reviewed file list."""

from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
NAME = "auxetic-lattice-generator-0.1.0-rc3"


def build(root, destination):
    names = (root / "scripts/release-files.txt").read_text().splitlines()
    if not names or names != sorted(set(names)):
        raise ValueError("Expected a sorted, unique source inventory")
    sums = []
    with ZipFile(destination, "w") as archive:
        for name in names:
            path = root / name
            if (
                not name
                or Path(name).is_absolute()
                or Path(name).as_posix() != name
                or name == "."
                or "\\" in name
                or path.resolve() != path
                or not path.is_relative_to(root)
                or Path(name).parts[0] in {"runs", ".venv", ".git"}
                or name == "SHA256SUMS"
            ):
                raise ValueError(f"Invalid source path {name!r}")
            data = path.read_bytes()
            sums.append(f"{sha256(data).hexdigest()}  {name}\n")
            # ZipInfo defaults to a fixed date and omits host file metadata.
            archive.writestr(ZipInfo(f"{NAME}/{name}"), data, ZIP_DEFLATED)
        archive.writestr(ZipInfo(f"{NAME}/SHA256SUMS"), "".join(sums))


if __name__ == "__main__":
    from io import BytesIO

    buffer = BytesIO()
    build(ROOT, buffer)
    output = ROOT / "dist" / f"{NAME}.zip"
    output.parent.mkdir(exist_ok=True)
    output.write_bytes(buffer.getvalue())
    checksum = f"{sha256(buffer.getvalue()).hexdigest()}  {output.name}\n"
    output.with_suffix(".zip.sha256").write_text(checksum)
    print(checksum, end="")
