from flipperkit.models import FlipperRecord
from flipperkit.report import render_markdown


def _record(**overrides):
    fields = {
        "path": "/ext/nfc/clean.nfc",
        "filename": "clean.nfc",
        "category": "nfc",
        "filetype": "Flipper NFC device",
        "subtype": "Mifare Classic",
        "identifier": "04 A2 26 B1 5C 3D 80",
    }
    fields.update(overrides)
    return FlipperRecord(**fields)


def _table_rows(markdown):
    return [line for line in markdown.splitlines() if line.startswith("|")]


def _column_count(row):
    # Escaped pipes and backslashes are cell content, not delimiters.
    return row.replace("\\\\", "").replace("\\|", "").count("|") - 1


def test_markdown_table_rows_match_header_column_count():
    crafted = _record(
        filename="crafted|name.nfc",
        subtype="Mifare | Classic",
        identifier="04 A2 | 26 B1 `5C` 3D 80",
    )
    rows = _table_rows(render_markdown([_record(), crafted]))
    assert [_column_count(row) for row in rows] == [5, 5, 5, 5]


def test_markdown_escapes_pipe_backtick_and_backslash():
    crafted = _record(
        filename="crafted|name.nfc",
        identifier="04 A2 | 26 B1 `5C` 3D 80",
    )
    rows = _table_rows(render_markdown([crafted]))
    assert rows[-1] == (
        "| nfc | Mifare Classic "
        "| 04 A2 \\| 26 B1 \\`5C\\` 3D 80 |  | crafted\\|name.nfc |"
    )


def test_markdown_clean_record_is_unchanged_apart_from_code_span():
    rows = _table_rows(render_markdown([_record()]))
    assert rows[-1] == (
        "| nfc | Mifare Classic | 04 A2 26 B1 5C 3D 80 |  | clean.nfc |"
    )
