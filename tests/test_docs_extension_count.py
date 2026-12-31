import re
from pathlib import Path

from flipperkit import parsers

ROOT = Path(__file__).parent.parent

NUMBER_WORDS = {
    1: "one",
    2: "two",
    3: "three",
    4: "four",
    5: "five",
    6: "six",
    7: "seven",
    8: "eight",
}


def test_docs_state_the_recognised_extension_count():
    # Issue #18: both sentences said "five" after .u2f became the sixth
    # extension in EXT_CATEGORY, while the tables already listed six.
    expected = NUMBER_WORDS[len(parsers.EXT_CATEGORY)]
    for name in ("README.md", "docs/compatibility.md"):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert re.findall(r"(\w+) file extensions", text) == [expected], name


def test_sd_layout_section_explains_u2f():
    text = (ROOT / "docs/compatibility.md").read_text(encoding="utf-8")
    sd_section = text.split("## SD card layout")[1].split("## File formats")[0]
    assert ".u2f" in sd_section
