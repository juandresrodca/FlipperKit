from pathlib import Path

from flipperkit import db, parsers, report

FIXTURES = Path(__file__).parent / "fixtures"


def test_index_and_dedup(tmp_path):
    records = parsers.parse_path(FIXTURES)
    conn = db.connect(tmp_path / "index.db")

    first = db.index_records(conn, records)
    assert first["inserted"] == len(records)
    assert first["updated"] == 0

    # Re-indexing identical content must update, not duplicate.
    second = db.index_records(conn, records)
    assert second["inserted"] == 0
    assert second["updated"] == len(records)

    totals = db.stats(conn)
    assert totals["total"] == len(records)
    conn.close()


def test_reindex_refreshes_parsed_fields(tmp_path):
    from dataclasses import replace

    records = parsers.parse_path(FIXTURES)
    conn = db.connect(tmp_path / "index.db")
    db.index_records(conn, records)

    # Pin first_seen so the refresh can be shown to leave it alone.
    conn.execute("UPDATE records SET first_seen = '2020-01-01T00:00:00+00:00'")
    conn.commit()

    # Same content hash, new parser output: every parsed field must move.
    changed = replace(
        records[0],
        path="elsewhere/" + records[0].filename,
        category="other",
        filetype="Flipper Other",
        subtype="Refreshed",
        frequency=123456789,
        identifier="04 A2 26 B1",
        size=999,
        metadata={"Refreshed": "yes"},
    )
    result = db.index_records(conn, [changed])
    assert result == {"inserted": 0, "updated": 1}

    row = conn.execute(
        "SELECT * FROM records WHERE sha256 = ?", (changed.sha256,)
    ).fetchone()
    assert row["path"] == changed.path
    assert row["category"] == "other"
    assert row["filetype"] == "Flipper Other"
    assert row["subtype"] == "Refreshed"
    assert row["frequency"] == 123456789
    assert row["identifier"] == "04 A2 26 B1"
    assert row["size"] == 999
    import json

    assert json.loads(row["metadata"]) == {"Refreshed": "yes"}
    assert row["first_seen"] == "2020-01-01T00:00:00+00:00"
    conn.close()


def test_index_records_stamps_one_last_seen(tmp_path):
    conn = db.connect(tmp_path / "index.db")
    db.index_records(conn, parsers.parse_path(FIXTURES))
    stamps = conn.execute(
        "SELECT COUNT(DISTINCT last_seen) AS n FROM records"
    ).fetchone()["n"]
    assert stamps == 1
    conn.close()


def test_load_records_filters(tmp_path):
    conn = db.connect(tmp_path / "index.db")
    db.index_records(conn, parsers.parse_path(FIXTURES))

    nfc = db.load_records(conn, category="nfc")
    assert nfc and all(r.category == "nfc" for r in nfc)

    hits = db.load_records(conn, search="Princeton")
    assert any(r.subtype == "Princeton" for r in hits)
    conn.close()


def test_report_roundtrip_from_db(tmp_path):
    conn = db.connect(tmp_path / "index.db")
    db.index_records(conn, parsers.parse_path(FIXTURES))
    records = db.load_records(conn)
    conn.close()

    html = report.render(records, "html")
    assert "FlipperKit Report" in html
    assert "433.92000 MHz" in html

    md = report.render(records, "md")
    assert "| Category |" in md

    import json

    payload = json.loads(report.render(records, "json"))
    assert payload["summary"]["total"] == len(records)
