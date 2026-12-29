from typing import TYPE_CHECKING

import pytest

from scripts.artifacts import (
    SUMS,
    names,
    package_version,
    project_tag,
    validate,
    verify,
)

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize(
    ("tag", "version"),
    [
        ("v1.2.3", "1.2.3"),
        ("v0.2.0-rc.1", "0.2.0rc1"),
        ("v0.3.2-alpha.1", "0.3.2a1"),
        ("v0.3.2-beta.3", "0.3.2b3"),
    ],
)
def test_versions(tag: str, version: str) -> None:
    if package_version(tag) != version:
        pytest.fail("Incorrect PEP 440 version")


@pytest.mark.parametrize(
    "tag",
    [
        "v1.2",
        "1.2.3",
        "v01.2.3",
        "v1.2.3-dev.1",
        "v1.2.3-rc.01",
        "v1.2.3+build",
        "v1.2.3\n",
    ],
)
def test_invalid_tag(tag: str) -> None:
    with pytest.raises(ValueError, match="Invalid"):
        _ = package_version(tag)


def test_version_mismatch() -> None:
    tag = project_tag()
    validate(tag)
    with pytest.raises(ValueError, match="match"):
        validate("v9" + tag[1:])


def test_reject_incomplete_or_corrupt(tmp_path: Path) -> None:
    tag = project_tag()
    with pytest.raises(ValueError, match="Incomplete"):
        verify(tmp_path, tag)
    for name in [*names(tag), SUMS]:
        _ = (tmp_path / name).write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="Checksum"):
        verify(tmp_path, tag)
