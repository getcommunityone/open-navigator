"""#3633: one STORAGE_TARGET picks Azure (default), Google Drive or a local folder. Fake clients only."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest
from hosting.azure import blob_store as bs


class FakeBlob:
    def __init__(self, store, name):
        self.store, self.name = store, name

    def exists(self):
        return self.name in self.store

    def get_blob_properties(self):
        return SimpleNamespace(size=len(self.store[self.name]))


class FakeContainer:
    def __init__(self):
        self.blobs: dict[str, bytes] = {}

    def upload_blob(self, name, data, overwrite=False):
        assert overwrite
        self.blobs[name] = data.read()

    def get_blob_client(self, name):
        return FakeBlob(self.blobs, name)

    def list_blobs(self, name_starts_with=None):
        return [SimpleNamespace(name=n, size=len(b)) for n, b in self.blobs.items()
                if not name_starts_with or n.startswith(name_starts_with)]

    def delete_blob(self, name):
        del self.blobs[name]


def test_target_setting_defaults_to_azure(monkeypatch):
    monkeypatch.delenv("STORAGE_TARGET", raising=False)
    assert bs.storage_target() == "azure"
    monkeypatch.setenv("STORAGE_TARGET", "GDrive")
    assert bs.storage_target() == "gdrive"
    assert bs.storage_target("local") == "local"
    with pytest.raises(ValueError):
        bs.storage_target("onedrive")


def test_paths():
    assert bs.meeting_audio_path("AL", "tuscaloosa_0177256", "2026-04-28_Council [abc]") == (
        "meeting-audio/al/tuscaloosa_0177256/2026-04-28_Council [abc].opus"
    )
    assert bs.crawl_results_path("nightly-crawl", "catalog.log", date(2026, 12, 15)) == (
        "crawl-results/nightly-crawl/2026-12-15/catalog.log"
    )
    with pytest.raises(ValueError):
        bs.split_path("other-container/x")
    with pytest.raises(ValueError):
        bs.split_path("crawl-results/../secrets")


def test_azure_store_signs_in_per_container_and_checks_size(tmp_path: Path):
    containers: dict[str, FakeContainer] = {}
    opened: list[tuple[str, str]] = []

    def factory(account, container):
        opened.append((account, container))
        return containers.setdefault(container, FakeContainer())

    s = bs.AzureBlobStore(client_factory=factory)
    f = tmp_path / "a.opus"
    f.write_bytes(b"12345")
    path = "meeting-audio/al/x/a.opus"
    assert s.put(path, f) == 5 and s.exists(path) and s.size(path) == 5
    assert s.size("meeting-audio/al/x/none.opus") is None
    assert s.list("meeting-audio/al/") == {path: 5}
    s.remove(path)
    assert not s.exists(path)
    assert opened == [("stopennavprodeus001", "meeting-audio")]


def test_local_store(tmp_path: Path):
    s = bs.LocalStore(root=tmp_path / "store")
    f = tmp_path / "x.log"
    f.write_text("hello")
    where, size = bs.put_crawl_result("nightly-crawl", f, day=date(2026, 12, 15), backend=s)
    assert size == 5 and where.endswith("crawl-results/nightly-crawl/2026-12-15/x.log")
    assert s.list("crawl-results/nightly-crawl/") == {"crawl-results/nightly-crawl/2026-12-15/x.log": 5}


def test_gdrive_store_uses_the_old_rclone_path(tmp_path: Path):
    calls: list[list[str]] = []

    def run(argv, **_):
        calls.append(argv)
        out = "7" if argv[1] == "lsf" else ""
        return SimpleNamespace(returncode=0, stdout=out, stderr="")

    s = bs.GDriveStore(remote="gdrive", rclone="rclone", run=run)
    f = tmp_path / "x.log"
    f.write_text("1234567")
    assert s.put("crawl-results/job/2026-12-15/x.log", f) == 7
    assert calls[0] == ["rclone", "copyto", str(f), "gdrive:CommunityOne/crawl-results/job/2026-12-15/x.log"]


def test_crawl_result_size_mismatch_fails(tmp_path: Path):
    class Short(bs.LocalStore):
        def put(self, path, local_file):
            super().put(path, local_file)
            return 1

    f = tmp_path / "x.log"
    f.write_text("hello")
    with pytest.raises(RuntimeError, match="stored 1 bytes"):
        bs.put_crawl_result("job", f, backend=Short(root=tmp_path / "s"))


def test_store_factory(monkeypatch, tmp_path: Path):
    monkeypatch.delenv("STORAGE_TARGET", raising=False)
    assert bs.store().kind == "azure"
    assert bs.store("local", root=tmp_path).kind == "local"
    assert bs.store("gdrive").kind == "gdrive"


def test_cli_put_local(monkeypatch, tmp_path: Path):
    monkeypatch.setenv("STORAGE_LOCAL_ROOT", str(tmp_path / "root"))
    f = tmp_path / "out.json"
    f.write_text("{}")
    assert bs.main(["put", "--job", "nightly-crawl", "--storage", "local", "--date", "2026-12-15", str(f)]) == 0
    assert (tmp_path / "root/crawl-results/nightly-crawl/2026-12-15/out.json").read_text() == "{}"


def test_azure_client_uploads_in_1_mb_blocks(monkeypatch):
    """#3898: a 46 MB single-request upload timed out; the service client must send 1 MB blocks."""
    import sys
    import types

    seen: dict = {}

    class FakeService:
        def __init__(self, url, credential=None, **kwargs):
            seen["url"], seen["kwargs"] = url, kwargs

        def get_container_client(self, container):
            seen["container"] = container
            return FakeContainer()

    identity = types.ModuleType("azure.identity")
    identity.DefaultAzureCredential = lambda: "credential"
    blob = types.ModuleType("azure.storage.blob")
    blob.BlobServiceClient = FakeService
    monkeypatch.setitem(sys.modules, "azure.identity", identity)
    monkeypatch.setitem(sys.modules, "azure.storage.blob", blob)

    bs._default_container_client("acct", "meeting-audio")
    assert seen["url"] == "https://acct.blob.core.windows.net" and seen["container"] == "meeting-audio"
    assert seen["kwargs"]["max_block_size"] == 1024 * 1024 == bs.UPLOAD_BLOCK_BYTES
    assert seen["kwargs"]["max_single_put_size"] == 1024 * 1024
