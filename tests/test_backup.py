"""Backup logic is tested against an in-memory fake — no hardware required."""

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
