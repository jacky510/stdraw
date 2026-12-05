"""Structural parity gate for the section 21.4 decision tables.

The Chinese master (docs/edge-placement-rules-v1.md) and the English
companion (docs/edge-placement-rules-v1.en.md) each carry a decision-row
table for section 21.4.  Their verdict-row id sequences
(0.1 / 1.1-1.6 / I1-I3 / 3.0-3.4 / F / T) must be IDENTICAL item by item,
including order -- otherwise a reader of one edition sees a rule table
that is silently missing (or extra) rows.  This drift has happened once
already: a card claimed "row 3.0 exists in both editions" while the
English table lacked the 1.6->I1 row.

Parsing notes (KEEP IN SYNC IF THE TABLES CHANGE SHAPE -- do not simply
delete this test):
- The two tables have different shapes: the Chinese table puts the id in
  the SECOND cell (first cell is the P0/P1/P2/P3/F/T level); the English
  table puts the id in the FIRST cell.  We never hardcode a column
  number: each table row contributes the first of its first two cells
  that matches the id shape.
- The section anchor differs by edition: the Chinese file has a literal
  "### 21.4" heading; the English companion nests its decision rows
  under "### Decision rows (first match wins)" inside the joint
  section-21 table.  If the headings move or the two tables are merged
  into one, update ``_SECTION_ANCHORS`` (and the id regex if the id
  scheme changes) here.
"""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

# edition -> (file, heading anchor that starts the section)
SECTION_ANCHORS = {
    "zh": (ROOT / "docs" / "edge-placement-rules-v1.md", "### 21.4"),
    "en": (ROOT / "docs" / "edge-placement-rules-v1.en.md",
           "### Decision rows (first match wins)"),
}

# verdict-row id shape: 0.1, 1.x, I1..I3, 3.x, F, T -- deliberately NOT
# the P0/P1/P2/P3 levels and NOT the H-gate ids (H1..H10) of the
# neighbouring hard-gate table.
_ID_RE = re.compile(r"^(?:[0-3]\.\d+|[IT]\d|F|T)$")

pytestmark = pytest.mark.repo("docs")


def _verdict_ids(text, anchor):
    """Ordered verdict-row ids of the table following ``anchor``.

    The section runs from the anchor heading to the next ``###``/``##``
    heading.  Table rows contribute the first of their first two cells
    matching the id shape; prose interleaves freely and is ignored.
    """
    lines = text.splitlines()
    start = None
    for i, line in enumerate(lines):
        if line.startswith(anchor):
            start = i + 1
            break
    if start is None:
        return None  # heading not found at all -- caller must fail loudly
    ids = []
    for line in lines[start:]:
        stripped = line.strip()
        if stripped.startswith("###") or stripped.startswith("## "):
            break  # next section
        if not stripped.startswith("|"):
            continue
        cells = [c.strip() for c in stripped.strip("|").split("|")]
        # skip separator rows (|---|...) and prose-free header cells
        for cell in cells[:2]:
            if _ID_RE.match(cell):
                ids.append(cell)
                break
    return ids


def _sequence(edition):
    path, anchor = SECTION_ANCHORS[edition]
    text = path.read_text(encoding="utf-8")
    ids = _verdict_ids(text, anchor)
    assert ids, (
        f"{edition} edition ({path.name}): no verdict rows parsed under "
        f"{anchor!r} -- the heading moved or the table changed shape; "
        "update SECTION_ANCHORS / _verdict_ids in this file, do NOT "
        "delete this test."
    )
    return ids


def test_rule_table_parity():
    zh, en = _sequence("zh"), _sequence("en")
    if zh != en:
        detail = []
        for i in range(max(len(zh), len(en))):
            a = zh[i] if i < len(zh) else "<missing>"
            b = en[i] if i < len(en) else "<missing>"
            if a != b:
                detail.append(
                    f"first mismatch at position {i} (0-based): "
                    f"zh={a!r} vs en={b!r}"
                )
                break
        raise AssertionError(
            "section 21.4 decision tables drifted between editions:\n"
            f"  zh ({len(zh)} rows): {zh}\n"
            f"  en ({len(en)} rows): {en}\n"
            "  " + detail[0] + "\n"
            "Fix the edition that lags behind the Chinese master (the "
            "Chinese text prevails); both sequences must match item by "
            "item, order included."
        )
