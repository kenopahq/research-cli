"""Produce a portable, reproducible two-file skill archive from this checkout."""

import argparse
import gzip
import hashlib
import io
import tarfile
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "skills" / "research-api"


def build() -> bytes:
    out = io.BytesIO()
    with gzip.GzipFile(fileobj=out, mode="wb", mtime=0) as stream, tarfile.open(fileobj=stream, mode="w|") as tar:
        for name, mode in (("SKILL.md", 0o644), ("research_cli.py", 0o755)):
            path = SOURCE / name
            if not path.is_file() or path.is_symlink():
                raise SystemExit(f"Expected a regular {name} in the skill directory")
            data = path.read_bytes()
            info = tarfile.TarInfo("research-cli/" + name)
            info.mode, info.size = mode, len(data)
            tar.addfile(info, io.BytesIO(data))
    return out.getvalue()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="new .tar.gz file")
    archive = parser.parse_args().archive
    payload = build()
    archive.parent.mkdir(parents=True, exist_ok=True)
    with archive.open("xb") as output:
        output.write(payload)
    print(hashlib.sha256(payload).hexdigest(), archive)
