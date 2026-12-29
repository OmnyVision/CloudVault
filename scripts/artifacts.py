"""Validate release versions and the complete distribution contract."""

import hashlib
import re
import sys
import tarfile
import tomllib
import zipfile
from pathlib import Path
from typing import cast

NUMBER = r"(?:0|[1-9][0-9]*)"
TAG = re.compile(rf"v({NUMBER}\.{NUMBER}\.{NUMBER})(?:-(alpha|beta|rc)\.({NUMBER}))?")
SUMS = "SHA256SUMS.txt"


def package_version(tag: str) -> str:
    match = TAG.fullmatch(tag)
    if not match:
        msg = "Invalid CloudVault tag"
        raise ValueError(msg)
    base, stage, number = match.groups()
    if not stage:
        return base
    return base + {"alpha": "a", "beta": "b", "rc": "rc"}[stage] + number


def project_tag() -> str:
    project = cast(
        "dict[str,str]", tomllib.loads(Path("pyproject.toml").read_text())["project"]
    )
    version = project["version"]
    lock = tomllib.loads(Path("uv.lock").read_text())
    packages = cast("list[dict[str,str]]", lock["package"])
    locked = [p["version"] for p in packages if p["name"] == project["name"]]
    if locked != [version] or project["name"] != "cloudvoult":
        msg = "Project and lock disagree"
        raise ValueError(msg)
    tag = "v" + version.replace("rc", "-rc.").replace("a", "-alpha.").replace(
        "b", "-beta."
    )
    if package_version(tag) != version:
        msg = "Use a canonical PEP 440 project version"
        raise ValueError(msg)
    return tag


def validate(tag: str) -> None:
    if tag != project_tag():
        msg = "Tag does not match project version"
        raise ValueError(msg)


def names(tag: str) -> list[str]:
    dist = "cloudvoult-" + package_version(tag)
    return [
        dist + "-py3-none-any.whl",
        dist + ".tar.gz",
        f"cloudvault-{tag}-linux-amd64.tar.gz",
        f"cloudvault-{tag}-compose.tar.gz",
    ]


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inspect_packages(folder: Path, tag: str) -> None:
    wheel, source, *_ = names(tag)
    with zipfile.ZipFile(folder / wheel) as archive:
        files = archive.namelist()
        meta = f"cloudvoult-{package_version(tag)}.dist-info/"
        if (
            "app/main.py" not in files
            or "app/cli/main.py" not in files
            or b"app.cli.main:main" not in archive.read(meta + "entry_points.txt")
            or any(not f.startswith((meta, "app/")) for f in files)
        ):
            msg = "Unexpected wheel contents"
            raise ValueError(msg)
    with tarfile.open(folder / source) as tar:
        paths = tar.getnames()
        prefix = source.removesuffix(".tar.gz") + "/"
        if prefix + "alembic.ini" not in paths or prefix + "uv.lock" not in paths:
            msg = "Missing sources"
            raise ValueError(msg)
    for path in files + paths:
        if any(
            part.startswith((".env", ".cloudvault", ".github"))
            or part == ".git"
            or part.endswith((".dump", ".pem", ".key", "config.json", ".pyc"))
            for part in Path(path).parts
        ):
            msg = "Unexpected private file in package"
            raise ValueError(msg)


def verify(folder: Path, tag: str) -> None:
    files = names(tag)
    if {p.name for p in folder.iterdir()} != {*files, SUMS}:
        msg = "Incomplete or unexpected asset set"
        raise ValueError(msg)
    if any(
        p.is_symlink() or not p.is_file() or not p.stat().st_size
        for p in folder.iterdir()
    ):
        msg = "Invalid artifact"
        raise ValueError(msg)
    expected = {f"{digest(folder / f)}  {f}" for f in files}
    lines = (folder / SUMS).read_text().splitlines()
    if len(lines) != len(expected) or set(lines) != expected:
        msg = "Checksum mismatch"
        raise ValueError(msg)
    inspect_packages(folder, tag)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        _ = sys.stdout.write(project_tag() + "\n")
    else:
        validate(sys.argv[1])
        if sys.argv[2:]:
            verify(Path(sys.argv[2]), sys.argv[1])
