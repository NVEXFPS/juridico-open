"""Download a prebuilt index published as a GitHub release asset, checking its SHA-256."""

import gzip
import hashlib
import json
import os
import re
import shutil
import tempfile
import urllib.request
from pathlib import Path

REPOSITORY = "criptogus/juridico-open"
ASSET = "juridico-open-index.sqlite.gz"
CHECKSUM = ASSET + ".sha256"
TAG_PREFIX = "indice-"


def _open(url: str):
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "juridico-open",
            "Accept": "application/vnd.github+json"
            if url.startswith("https://api.github.com/")
            else "application/octet-stream",
        },
    )
    return urllib.request.urlopen(request, timeout=120)  # noqa: S310 - https or file URLs only


def release_assets(repository: str = REPOSITORY, tag: str | None = None) -> dict:
    """Return {asset name: download url} for the newest index release, or the given tag."""
    with _open(f"https://api.github.com/repos/{repository}/releases?per_page=30") as response:
        releases = json.load(response)
    for release in releases:
        if release.get("draft") or not release["tag_name"].startswith(TAG_PREFIX):
            continue
        if tag is None or release["tag_name"] == tag:
            assets = {a["name"]: a["browser_download_url"] for a in release.get("assets", [])}
            assets["tag"] = release["tag_name"]
            return assets
    raise ValueError(f"No index release found{' for ' + tag if tag else ''} in {repository}")


def download_index(asset_url: str, checksum_url: str, output: Path) -> dict:
    """Download, verify and decompress atomically. A failed check leaves `output` untouched."""
    if not asset_url.startswith(("https://", "file://")) or not checksum_url.startswith(
        ("https://", "file://")
    ):
        raise ValueError("Only https:// (or file:// for tests) URLs are accepted")
    with _open(checksum_url) as response:
        match = re.match(r"([0-9a-f]{64})\b", response.read().decode("ascii", "replace").strip())
    if not match:
        raise ValueError("Checksum file is malformed")
    expected = match.group(1)
    output.parent.mkdir(parents=True, exist_ok=True)
    fd_gz, compressed = tempfile.mkstemp(dir=output.parent, suffix=".gz")
    fd_db, plain = tempfile.mkstemp(dir=output.parent, suffix=".sqlite")
    os.close(fd_db)
    digest = hashlib.sha256()
    try:
        with os.fdopen(fd_gz, "wb") as target, _open(asset_url) as response:
            while chunk := response.read(1 << 20):
                digest.update(chunk)
                target.write(chunk)
        if digest.hexdigest() != expected:
            raise ValueError("Downloaded index does not match its SHA-256; nothing was replaced")
        with gzip.open(compressed, "rb") as source, open(plain, "wb") as target:
            shutil.copyfileobj(source, target, 1 << 20)
        from .core import index_info

        index_info(
            Path(plain)
        )  # Reject incompatible/corrupt databases before replacing the old index.
        os.replace(plain, output)
    finally:
        Path(compressed).unlink(missing_ok=True)
        Path(plain).unlink(missing_ok=True)
    return dict(output=str(output), sha256_gz=expected)
