"""Stage approved build outputs without publishing or modifying the input archives."""

import argparse
import gzip
import hashlib
import shutil
import tarfile
import zipfile
from pathlib import Path


def normalize(source, destination, epoch):
    """Remove host and build-time metadata from a setuptools sdist."""
    with (
        tarfile.open(source, "r:gz") as archive,
        destination.open("xb") as raw,
        gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=epoch) as gz,
        tarfile.open(fileobj=gz, mode="w|", format=tarfile.PAX_FORMAT) as output,
    ):
        for entry in sorted(archive.getmembers(), key=lambda e: e.name):
            path = Path(entry.name)
            if path.is_absolute() or ".." in path.parts or not (entry.isfile() or entry.isdir()):
                raise ValueError("Unexpected archive member")
            entry.mtime = epoch
            entry.pax_headers = {}
            entry.uid = entry.gid = 0
            entry.uname = entry.gname = ""
            entry.mode = 0o755 if entry.isdir() or entry.mode & 0o111 else 0o644
            output.addfile(entry, archive.extractfile(entry) if entry.isfile() else None)


def stage(destination, epoch):
    destination.mkdir(mode=0o700)
    lines = []
    for root in (Path("dist"), Path("packages/fip-contracts/dist")):
        (wheel,) = root.glob("*.whl")
        (source,) = root.glob("*.tar.gz")
        with zipfile.ZipFile(wheel) as z:
            if z.testzip() is not None:
                raise ValueError("Wheel verification failed")
        shutil.copyfile(wheel, destination / wheel.name)
        normalize(source, destination / source.name, epoch)
        for path in (wheel, source):
            with (destination / path.name).open("rb") as stream:
                lines.append(hashlib.file_digest(stream, "sha256").hexdigest() + "  " + path.name)
    (destination / "SHA256SUMS").write_bytes(("\n".join(lines) + "\n").encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("destination", type=Path)
    parser.add_argument("--epoch", type=int, required=True)
    args = parser.parse_args()
    stage(args.destination, args.epoch)
