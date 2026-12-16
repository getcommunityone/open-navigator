"""Where crawl results and meeting audio are stored: Azure Blob Storage by default, Google Drive or a local folder (#3633).

Owner decision (2026-12-14, #3570, #3613): audio and crawl results go to the storage account ``stopennavprodeus001``,
containers ``meeting-audio`` and ``crawl-results``, signed in with Entra ID (``DefaultAzureCredential``: ``az login``
on the owner's machine, a managed identity in Azure). No shared keys and no connection strings.

One setting picks the target for every writer:

  STORAGE_TARGET          azure (default) | gdrive | local
  AZURE_STORAGE_ACCOUNT   default stopennavprodeus001
  STORAGE_LOCAL_ROOT      the folder for ``local`` (default data/storage)
  STORAGE_GDRIVE_REMOTE   the rclone remote for ``gdrive`` (default gdrive), under CommunityOne/

A storage path is ``<container>/<blob path>``, the same on every target:

  meeting-audio/<state>/<jurisdiction>/<meeting>.opus
  crawl-results/<job>/<YYYY-MM-DD>/<file>

``store(target)`` returns an object with ``put(path, local_file) -> bytes stored``, ``exists(path)``, ``size(path)``
and ``list(prefix) -> {path: bytes}``. Tests pass a fake container client (``AzureBlobStore(client_factory=...)``).

CLI (crawl outputs)::

    python -m hosting.azure.blob_store put --job nightly-crawl logs/crawl_catalog_a_20261215.log
    python -m hosting.azure.blob_store put --job nightly-crawl --storage local logs/x.log
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, Protocol

from loguru import logger

TARGETS = ("azure", "gdrive", "local")
DEFAULT_TARGET = "azure"
DEFAULT_ACCOUNT = "stopennavprodeus001"
MEETING_AUDIO = "meeting-audio"
CRAWL_RESULTS = "crawl-results"
CONTAINERS = (MEETING_AUDIO, CRAWL_RESULTS)
DEFAULT_GDRIVE_REMOTE = "gdrive"
DEFAULT_GDRIVE_ROOT = "CommunityOne"
DEFAULT_LOCAL_ROOT = Path("data/storage")

#: #3898: upload in 1 MB blocks. One 46 MB request timed out on the owner's line ("The write operation timed out");
#: the same file went up in 72 s in 1 MB blocks. Anything over one block is sent as blocks.
UPLOAD_BLOCK_BYTES = 1024 * 1024


def service_client_kwargs() -> dict[str, int]:
    """Transfer settings for ``BlobServiceClient``: block size and the largest single-request upload (#3898)."""
    return {"max_block_size": UPLOAD_BLOCK_BYTES, "max_single_put_size": UPLOAD_BLOCK_BYTES}


_SAFE_SEGMENT = re.compile(r"[^A-Za-z0-9._\- \[\]()]+")


def storage_target(explicit: str | None = None) -> str:
    """The target: ``explicit`` (a ``--storage`` flag), else ``STORAGE_TARGET``, else ``azure``."""
    value = (explicit or os.environ.get("STORAGE_TARGET") or DEFAULT_TARGET).strip().lower()
    if value not in TARGETS:
        raise ValueError(f"STORAGE_TARGET must be one of {', '.join(TARGETS)}, not {value!r}")
    return value


def _segment(text: str) -> str:
    cleaned = _SAFE_SEGMENT.sub("_", (text or "").strip()).strip(" .")
    if not cleaned or cleaned in {".", ".."}:
        raise ValueError(f"unsafe path segment {text!r}")
    return cleaned


def split_path(path: str) -> tuple[str, str]:
    """``meeting-audio/al/x.opus`` -> (``meeting-audio``, ``al/x.opus``). Only the two known containers."""
    container, _, blob = (path or "").strip("/").partition("/")
    if container not in CONTAINERS:
        raise ValueError(f"storage path must start with one of {', '.join(CONTAINERS)}: {path!r}")
    parts = [p for p in blob.split("/") if p]
    if not parts or any(p in {".", ".."} for p in parts):
        raise ValueError(f"bad blob path in {path!r}")
    return container, "/".join(parts)


def meeting_audio_path(state_code: str | None, jurisdiction: str | None, meeting: str) -> str:
    """``meeting-audio/<state>/<jurisdiction>/<meeting>.opus`` (``meeting`` without extension)."""
    state = _segment((state_code or "unknown").lower()[:2] or "unknown")
    return f"{MEETING_AUDIO}/{state}/{_segment(jurisdiction or 'unknown')}/{_segment(meeting)}.opus"


def crawl_results_path(job: str, file_name: str, day: date | None = None) -> str:
    """``crawl-results/<job>/<YYYY-MM-DD>/<file>``."""
    d = (day or datetime.now(UTC).date()).isoformat()
    return f"{CRAWL_RESULTS}/{_segment(job)}/{d}/{_segment(file_name)}"


class Store(Protocol):
    kind: str

    def put(self, path: str, local_file: Path) -> int: ...
    def exists(self, path: str) -> bool: ...
    def size(self, path: str) -> int | None: ...
    def list(self, prefix: str) -> dict[str, int]: ...
    def remove(self, path: str) -> None: ...
    def display(self, path: str) -> str: ...


def _default_container_client(account: str, container: str):
    try:
        from azure.identity import DefaultAzureCredential
        from azure.storage.blob import BlobServiceClient
    except ImportError as exc:
        raise RuntimeError(
            "azure-storage-blob and azure-identity are required: pip install 'communityone-hosting[azure]'"
        ) from exc
    service = BlobServiceClient(
        f"https://{account}.blob.core.windows.net", credential=DefaultAzureCredential(), **service_client_kwargs()
    )
    return service.get_container_client(container)


@dataclass
class AzureBlobStore:
    """The storage account's containers, signed in with Entra ID (no keys)."""

    account: str = field(default_factory=lambda: os.environ.get("AZURE_STORAGE_ACCOUNT") or DEFAULT_ACCOUNT)
    client_factory: Callable[[str, str], Any] = _default_container_client
    kind: str = "azure"
    _clients: dict[str, Any] = field(default_factory=dict, repr=False)

    def _client(self, container: str):
        if container not in self._clients:
            self._clients[container] = self.client_factory(self.account, container)
        return self._clients[container]

    def put(self, path: str, local_file: Path) -> int:
        container, blob = split_path(path)
        with open(local_file, "rb") as fh:
            self._client(container).upload_blob(blob, fh, overwrite=True)
        stored = self.size(path)
        if stored is None:
            raise RuntimeError(f"upload of {path} left no blob")
        return stored

    def exists(self, path: str) -> bool:
        return self.size(path) is not None

    def size(self, path: str) -> int | None:
        container, blob = split_path(path)
        client = self._client(container).get_blob_client(blob)
        if not client.exists():
            return None
        return int(client.get_blob_properties().size)

    def list(self, prefix: str) -> dict[str, int]:
        container, _, rest = prefix.strip("/").partition("/")
        if container not in CONTAINERS:
            raise ValueError(f"prefix must start with a container: {prefix!r}")
        out: dict[str, int] = {}
        for b in self._client(container).list_blobs(name_starts_with=rest or None):
            out[f"{container}/{b.name}"] = int(b.size)
        return out

    def remove(self, path: str) -> None:
        container, blob = split_path(path)
        self._client(container).delete_blob(blob)

    def display(self, path: str) -> str:
        container, _, blob = path.strip("/").partition("/")
        return f"https://{self.account}.blob.core.windows.net/{container}/{blob}".rstrip("/")


@dataclass
class LocalStore:
    """A folder on disk: ``<root>/<container>/<blob path>``."""

    root: Path = field(default_factory=lambda: Path(os.environ.get("STORAGE_LOCAL_ROOT") or DEFAULT_LOCAL_ROOT))
    kind: str = "local"

    def _file(self, path: str) -> Path:
        container, blob = split_path(path)
        return self.root / container / blob

    def put(self, path: str, local_file: Path) -> int:
        dest = self._file(path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(local_file, dest)
        return dest.stat().st_size

    def exists(self, path: str) -> bool:
        return self._file(path).is_file()

    def size(self, path: str) -> int | None:
        f = self._file(path)
        return f.stat().st_size if f.is_file() else None

    def list(self, prefix: str) -> dict[str, int]:
        container, _, rest = prefix.strip("/").partition("/")
        base = self.root / container
        out: dict[str, int] = {}
        if base.is_dir():
            for f in base.rglob("*"):
                rel = f.relative_to(base).as_posix()
                if f.is_file() and rel.startswith(rest):
                    out[f"{container}/{rel}"] = f.stat().st_size
        return out

    def remove(self, path: str) -> None:
        self._file(path).unlink(missing_ok=True)

    def display(self, path: str) -> str:
        return str(self.root / path.strip("/"))


@dataclass
class GDriveStore:
    """The owner's Google Drive through rclone: ``<remote>:CommunityOne/<container>/<blob path>`` (the old path)."""

    remote: str = field(default_factory=lambda: os.environ.get("STORAGE_GDRIVE_REMOTE") or DEFAULT_GDRIVE_REMOTE)
    root: str = DEFAULT_GDRIVE_ROOT
    rclone: str = field(default_factory=lambda: shutil.which("rclone") or "rclone")
    run: Callable[..., Any] = subprocess.run
    kind: str = "gdrive"

    def _remote(self, path: str) -> str:
        container, blob = split_path(path)
        return f"{self.remote}:{self.root}/{container}/{blob}"

    def _rclone(self, *argv: str) -> str:
        proc = self.run([self.rclone, *argv], capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            raise RuntimeError(f"rclone {argv[0]} failed: {proc.stderr.strip()[:500]}")
        return proc.stdout

    def put(self, path: str, local_file: Path) -> int:
        self._rclone("copyto", str(local_file), self._remote(path))
        stored = self.size(path)
        if stored is None:
            raise RuntimeError(f"upload of {path} left no file")
        return stored

    def exists(self, path: str) -> bool:
        return self.size(path) is not None

    def size(self, path: str) -> int | None:
        try:
            out = self._rclone("lsf", "--format", "s", self._remote(path)).strip()
        except RuntimeError:
            return None
        return int(out) if out else None

    def list(self, prefix: str) -> dict[str, int]:
        container, _, rest = prefix.strip("/").partition("/")
        base = f"{self.remote}:{self.root}/{container}"
        out: dict[str, int] = {}
        try:
            text = self._rclone("lsf", "-R", "--files-only", "--format", "sp", "--separator", "\t", base)
        except RuntimeError:
            return out
        for line in text.splitlines():
            size, _, rel = line.partition("\t")
            if rel and rel.startswith(rest):
                out[f"{container}/{rel}"] = int(size)
        return out

    def remove(self, path: str) -> None:
        self._rclone("deletefile", self._remote(path))

    def display(self, path: str) -> str:
        return self._remote(path)


def store(target: str | None = None, **kwargs: Any) -> Store:
    """The store for ``target`` (default: ``STORAGE_TARGET``, else azure)."""
    kind = storage_target(target)
    if kind == "azure":
        return AzureBlobStore(**kwargs)
    if kind == "gdrive":
        return GDriveStore(**kwargs)
    return LocalStore(**kwargs)


def put_crawl_result(job: str, local_file: Path, *, target: str | None = None, day: date | None = None,
                     backend: Store | None = None) -> tuple[str, int]:
    """Upload one crawl output to ``crawl-results/<job>/<date>/<file>``; returns (where, bytes), size checked."""
    local_file = Path(local_file)
    s = backend or store(target)
    path = crawl_results_path(job, local_file.name, day)
    stored = s.put(path, local_file)
    expected = local_file.stat().st_size
    if stored != expected:
        raise RuntimeError(f"{path}: stored {stored} bytes, the file has {expected}")
    logger.success("Stored {} ({:,} bytes) at {}", local_file.name, stored, s.display(path))
    return s.display(path), stored


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Store crawl outputs in crawl-results/<job>/<date>/ (#3633).")
    sub = p.add_subparsers(dest="cmd", required=True)
    put = sub.add_parser("put", help="Upload files to crawl-results/<job>/<date>/")
    put.add_argument("--job", required=True, help="The crawl job's name, e.g. nightly-crawl")
    put.add_argument("--storage", choices=TARGETS, default=None, help="Default: STORAGE_TARGET, else azure")
    put.add_argument("--date", type=date.fromisoformat, default=None, help="YYYY-MM-DD (default: today)")
    put.add_argument("files", nargs="+", type=Path)
    args = p.parse_args(argv)
    s = store(args.storage)
    for f in args.files:
        put_crawl_result(args.job, f, day=args.date, backend=s)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
