import fnmatch
from pathlib import Path

ROOT = Path(__file__).parent.parent


def _patterns():
    lines = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    return [line.strip() for line in lines if line.strip() and not line.startswith("#")]


def test_report_names_from_the_docs_are_ignored():
    patterns = _patterns()
    for name in (
        "report.html",
        "report.md",
        "report.json",
        "demo.html",
        "card-report.html",
        "card-report.md",
        "card-report.json",
    ):
        assert any(fnmatch.fnmatchcase(name, pattern) for pattern in patterns), name
