"""Backup logic is tested against an in-memory fake — no hardware required."""

import json
from pathlib import Path
from typing import Dict, List, Tuple

from flipperkit.backup import BackupError, BackupResult, sync


class FakeFlipper:
    """A tiny in-memory stand-in for the Flipper serial client.

    ``tree`` maps a directory path to a list of (name, is_dir, size) entries;
    ``files`` maps a full file path to its byte content.
    """

    def __init__(self, tree: Dict[str, List[Tuple[str, bool, int]]], files: Dict[str, bytes]):
        self.tree = tree
        self.files = files
        self.reads: List[str] = []

    def list_dir(self, path: str) -> List[Tuple[str, bool, int]]:
        return self.tree.get(path, [])

    def read_file(self, path: str) -> bytes:
        self.reads.append(path)
        return self.files[path]


def _sample_device() -> FakeFlipper:
    tree = {
        "/ext": [("nfc", True, 0), ("readme.txt", False, 5)],
        "/ext/nfc": [("card.nfc", False, 12)],
    }
    files = {
        "/ext/readme.txt": b"hello",
        "/ext/nfc/card.nfc": b"Filetype: x\n",
    }
    return FakeFlipper(tree, files)


def test_sync_downloads_recursively(tmp_path):
    fs = _sample_device()
    result = sync(fs, tmp_path)

    assert (tmp_path / "readme.txt").read_bytes() == b"hello"
    assert (tmp_path / "nfc" / "card.nfc").exists()
    assert len(result.downloaded) == 2
    assert result.bytes_written == len(b"hello") + len(b"Filetype: x\n")
    assert (tmp_path / "flipperkit-manifest.json").exists()


def test_sync_skips_unchanged_by_size(tmp_path):
    fs = _sample_device()
    sync(fs, tmp_path)
    fs.reads.clear()

    # Second run: sizes match, so nothing should be re-read from the device.
    result = sync(fs, tmp_path)
    assert result.downloaded == []
    assert len(result.skipped) == 2
    assert fs.reads == []


def test_sync_force_redownloads(tmp_path):
    fs = _sample_device()
    sync(fs, tmp_path)
    fs.reads.clear()

    result = sync(fs, tmp_path, force=True)
    assert len(result.downloaded) == 2
    assert len(fs.reads) == 2


def test_sync_refuses_dotdot_escape(tmp_path):
    tree = {"/ext": [("../escape-flipperkit-test.txt", False, 4), ("readme.txt", False, 5)]}
    files = {"/ext/../escape-flipperkit-test.txt": b"evil", "/ext/readme.txt": b"hello"}
    fs = FakeFlipper(tree, files)
    dest = tmp_path / "backup"

    result = sync(fs, dest)

    assert not (tmp_path / "escape-flipperkit-test.txt").exists()
    assert result.errors == [
        BackupError(
            "/ext/../escape-flipperkit-test.txt",
            "refused: path escapes the destination",
            kind="refused",
        )
    ]
    assert "/ext/../escape-flipperkit-test.txt" not in fs.reads
    # The rest of the walk continues.
    assert (dest / "readme.txt").read_bytes() == b"hello"
    assert result.downloaded == ["/ext/readme.txt"]


def test_sync_refuses_absolute_name(tmp_path):
    tree = {"/ext": [("/abs-flipperkit-test.txt", False, 4), ("readme.txt", False, 5)]}
    files = {"/ext//abs-flipperkit-test.txt": b"evil", "/ext/readme.txt": b"hello"}
    fs = FakeFlipper(tree, files)
    dest = tmp_path / "backup"

    result = sync(fs, dest)

    assert not (tmp_path / "abs-flipperkit-test.txt").exists()
    assert not (dest / "abs-flipperkit-test.txt").exists()
    assert result.errors == [
        BackupError(
            "/ext//abs-flipperkit-test.txt",
            "refused: path escapes the destination",
            kind="refused",
        )
    ]
    assert "/ext//abs-flipperkit-test.txt" not in fs.reads
    assert (dest / "readme.txt").read_bytes() == b"hello"
    assert result.downloaded == ["/ext/readme.txt"]


def test_refusal_is_streamed_through_on_file(tmp_path):
    tree = {"/ext": [("../escape.txt", False, 4), ("readme.txt", False, 5)]}
    files = {"/ext/../escape.txt": b"evil", "/ext/readme.txt": b"hello"}
    fs = FakeFlipper(tree, files)
    events = []

    result = sync(fs, tmp_path, on_file=lambda path, action: events.append((path, action)))

    assert ("/ext/../escape.txt", "refused") in events
    assert [error.kind for error in result.errors] == ["refused"]
    assert result.refusals == result.errors


def test_read_failure_is_failed_kind_not_refusal(tmp_path):
    class FlakyFlipper(FakeFlipper):
        def read_file(self, path):
            raise OSError("card read failed")

    fs = FlakyFlipper({"/ext": [("bad.txt", False, 4)]}, {})
    result = sync(fs, tmp_path)

    assert result.errors == [
        BackupError("/ext/bad.txt", "card read failed", kind="failed")
    ]
    assert result.refusals == []


def _run_backup_command(monkeypatch, tmp_path, errors):
    import flipperkit.cli as cli

    class FakeClient:
        def close(self):
            pass

    monkeypatch.setattr(cli, "_load_client", lambda port, baudrate: FakeClient())
    monkeypatch.setattr(cli, "sync", lambda *args, **kwargs: BackupResult(errors=errors))
    cli.backup(dest=tmp_path, port="COM3", baudrate=115200, root="/ext", force=False)


def test_backup_command_exits_nonzero_on_refusal(monkeypatch, tmp_path):
    import pytest
    import typer

    errors = [
        BackupError(
            "/ext/../escape.txt",
            "refused: path escapes the destination",
            kind="refused",
        )
    ]
    with pytest.raises(typer.Exit) as excinfo:
        _run_backup_command(monkeypatch, tmp_path, errors)
    assert excinfo.value.exit_code == 1


def test_backup_command_exits_zero_on_read_failure(monkeypatch, tmp_path):
    errors = [BackupError("/ext/bad.txt", "card read failed", kind="failed")]
    # Returns normally: an ordinary read failure does not fail the run.
    _run_backup_command(monkeypatch, tmp_path, errors)


class LossyFlipper(FakeFlipper):
    """A fake whose read_file loses bytes the way the real client does.

    FlipperClient.read_file strips trailing newlines, so a file the
    device reports as 12 bytes can be written as 11. The pass-through
    FakeFlipper satisfies the old skip invariant by construction and
    cannot catch that; this one can.
    """

    def read_file(self, path: str) -> bytes:
        return super().read_file(path).rstrip(b"\n")


def _lossy_device() -> LossyFlipper:
    sample = _sample_device()
    return LossyFlipper(sample.tree, sample.files)


def test_sync_skips_file_read_file_wrote_shorter_than_remote(tmp_path):
    fs = _lossy_device()
    result = sync(fs, tmp_path)

    # The card is declared as 12 bytes and written as 11.
    assert (tmp_path / "nfc" / "card.nfc").read_bytes() == b"Filetype: x"
    assert len(result.downloaded) == 2
    manifest = json.loads((tmp_path / "flipperkit-manifest.json").read_text())
    assert manifest["downloaded"] == 2
    assert manifest["files"]["/ext/nfc/card.nfc"] == {
        "remote_size": 12,
        "local_size": 11,
    }

    # Second run over an unchanged card: nothing is re-read, even
    # though the local card can never be 12 bytes.
    fs.reads.clear()
    result = sync(fs, tmp_path)
    assert result.downloaded == []
    assert len(result.skipped) == 2
    assert fs.reads == []


def test_sync_redownloads_when_local_copy_changed_size(tmp_path):
    fs = _lossy_device()
    sync(fs, tmp_path)
    with open(tmp_path / "readme.txt", "ab") as handle:
        handle.write(b"!")
    fs.reads.clear()

    result = sync(fs, tmp_path)
    assert result.downloaded == ["/ext/readme.txt"]
    assert result.skipped == ["/ext/nfc/card.nfc"]
    assert (tmp_path / "readme.txt").read_bytes() == b"hello"


def test_sync_redownloads_when_remote_size_changes_to_local_size(tmp_path):
    # The device first reports 6 bytes for a file written as 5 (the
    # trailing newline read_file stripped), then the file is replaced
    # by a different 5 byte file. The local size now equals the new
    # remote size, but the recorded entry proves the copy came from
    # a 6 byte original, so it must not be skipped.
    tree = {"/ext": [("readme.txt", False, 6)]}
    fs = LossyFlipper(tree, {"/ext/readme.txt": b"hello\n"})
    sync(fs, tmp_path)
    assert (tmp_path / "readme.txt").read_bytes() == b"hello"

    fs.tree = {"/ext": [("readme.txt", False, 5)]}
    fs.files = {"/ext/readme.txt": b"world"}
    fs.reads.clear()
    result = sync(fs, tmp_path)
    assert result.downloaded == ["/ext/readme.txt"]
    assert (tmp_path / "readme.txt").read_bytes() == b"world"


def test_sync_legacy_manifest_without_files_still_skips_by_size(tmp_path):
    # A backup from before per-file sizes were recorded: local copies
    # plus a manifest holding only the four summary counts.
    (tmp_path / "nfc").mkdir()
    (tmp_path / "readme.txt").write_bytes(b"hello")
    (tmp_path / "nfc" / "card.nfc").write_bytes(b"Filetype: x\n")
    (tmp_path / "flipperkit-manifest.json").write_text(
        json.dumps(
            {"downloaded": 2, "skipped": 0, "errors": 0, "bytes_written": 17}
        )
    )
    fs = _sample_device()

    result = sync(fs, tmp_path)
    assert result.downloaded == []
    assert len(result.skipped) == 2
    assert fs.reads == []

    # And the manifest is upgraded with per-file sizes for next time.
    manifest = json.loads((tmp_path / "flipperkit-manifest.json").read_text())
    assert manifest["files"]["/ext/nfc/card.nfc"] == {
        "remote_size": 12,
        "local_size": 12,
    }
