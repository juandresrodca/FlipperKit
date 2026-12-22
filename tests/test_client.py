"""Flipper port detection is tested with fake pyserial port objects."""

from types import SimpleNamespace

from flipperkit.client import (
    FLIPPER_PID,
    FLIPPER_VID,
    FlipperClient,
    is_flipper_port,
)


def _port(**kwargs):
    base = {"device": "COM3", "description": "", "vid": None, "pid": None,
            "manufacturer": None, "product": None}
    base.update(kwargs)
    return SimpleNamespace(**base)


def test_detects_by_vid_pid():
    assert is_flipper_port(_port(vid=FLIPPER_VID, pid=FLIPPER_PID)) is True


def test_detects_by_stm_description():
    port = _port(description="STMicroelectronics Virtual COM Port (COM7)")
    assert is_flipper_port(port) is True


def test_detects_by_flipper_manufacturer():
    assert is_flipper_port(_port(manufacturer="Flipper Devices Inc.")) is True


def test_ignores_unrelated_port():
    port = _port(description="Standard Serial over Bluetooth link (COM5)")
    assert is_flipper_port(port) is False


def test_wrong_vid_pid_without_hint_is_not_flipper():
    assert is_flipper_port(_port(vid=0x1234, pid=0x5678)) is False


class _FakeClient(FlipperClient):
    """Returns canned CLI text instead of talking to a serial port."""

    def __init__(self, text):
        self._text = text

    def command(self, cmd):
        return self._text


def test_list_dir_parses_storage_list_text():
    # Raw firmware output: file sizes carry a "b" suffix ("1024b").
    text = (
        "\t[D] nfc\r\n"
        "\t[F] demo.nfc 1024b\r\n"
        "\t[F] bare.rfid 1024\r\n"
        "\t[F] my capture.sub 512b\r\n"
        "\t[F] no-size.ir\r\n"
    )
    assert _FakeClient(text).list_dir("/ext") == [
        ("nfc", True, 0),
        ("demo.nfc", False, 1024),
        ("bare.rfid", False, 1024),
        ("my capture.sub", False, 512),
        ("no-size.ir", False, 0),
    ]
