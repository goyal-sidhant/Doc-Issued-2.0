"""
FILE: readers/paste_reader.py

PURPOSE: Parses pasted text input into structured rows for processing.
         Supports three input modes, auto-detected by counting tabs per line:
         - 3 columns (2 tabs): Doc Type, Sale Type, Doc No — lazy paste from D-F
         - 2 columns (1 tab):  Doc Type, Doc No
         - 1 column  (0 tabs): Doc No only (old-style single-column paste)

         The mode is detected automatically — no manual selection needed (R13).
         When pasting from Excel, columns are separated by tab characters.

CONTAINS:
- parse_pasted_text()   — Main entry: raw text → list of {"doc_type", "doc_no"} dicts
- _detect_column_mode() — Count tabs to determine 1/2/3 column mode
- _parse_line()         — Split a single line based on detected mode

DEPENDS ON:
- utils/format_helpers.py → normalize_line_endings(), clean_string()

USED BY:
- gui/input_panel.py     → processes text from the paste area
- core/invoice_processor.py → receives the output rows for processing

CHANGE LOG:
| Date       | Change                                    | Why                              |
|------------|-------------------------------------------|----------------------------------|
| 28-03-2026 | Created — N7+R13 multi-mode paste reader  | Phase 3A: Input Methods          |
"""

from utils.format_helpers import normalize_line_endings, clean_string


# ---------------------------------------------------------------------------
# Column mode constants
# ---------------------------------------------------------------------------

# Tab character — Excel pastes use tabs between columns
_TAB = "\t"

# Mode labels for result metadata
MODE_3_COL = "3-col"  # Doc Type | Sale Type | Doc No (2 tabs)
MODE_2_COL = "2-col"  # Doc Type | Doc No (1 tab)
MODE_1_COL = "1-col"  # Doc No only (0 tabs)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def parse_pasted_text(text: str) -> dict:
    """
    WHAT:
        Parses raw pasted text into a list of row dicts, each containing
        "doc_type" and "doc_no" keys. Auto-detects whether the paste has
        1, 2, or 3 columns by counting tab characters.

        3-col mode (paste from Excel columns D-F):
            Doc Type <tab> Sale Type <tab> Doc No
            → Sale Type is silently ignored, not relevant to Table 13.

        2-col mode (paste from Excel columns D+F, or D+E):
            Doc Type <tab> Doc No

        1-col mode (old-style paste, just invoice numbers):
            Doc No only
            → doc_type is set to "" (empty), meaning the caller must
              handle doc type assignment separately (e.g., manual selection
              or fallback to single-doc-type processing).

    WHY ADDED:
        N7: Users are lazy — they'll select D to F in Excel and Ctrl+C.
        The app needs to handle whatever columns they paste. Auto-detection
        via tab counting (R13) means zero manual mode selection.

    CALLED BY:
        → gui/input_panel.py → when user pastes and clicks "Process"

    CALLS:
        → utils/format_helpers.py → normalize_line_endings(), clean_string()
        → _detect_column_mode() → determines 1/2/3 column mode
        → _parse_line() → splits each line based on mode

    EDGE CASES HANDLED:
        - None or empty input → error "No text to process"
        - Whitespace-only input → error "No text to process"
        - Mixed line endings (CRLF, CR, LF) → normalized to LF
        - Empty lines → silently skipped
        - Lines with only whitespace → silently skipped
        - 3-col mode with Sale Type column → Sale Type ignored
        - 1-col mode → doc_type set to empty string
        - Inconsistent tab counts across lines → uses majority-rule
          on the first few non-empty lines to detect mode

    ASSUMPTIONS:
        *** ASSUMPTION: Tab character is the column separator. This is
            standard for Excel → clipboard copy on Windows. If a user
            pastes from a non-Excel source with spaces instead of tabs,
            the text will be treated as 1-col mode. This matches the
            original tool's behavior. ***

        *** ASSUMPTION: In 3-col mode, the column order is always
            Doc Type, Sale Type, Doc No (matching Excel columns D, E, F
            in OctaSales.xlsx). If a different template uses a different
            column order, this will misparse. ***

    PARAMETERS:
        text (str): Raw pasted text, possibly with mixed line endings
                    and tab-separated columns.

    RETURNS:
        dict: {
            "success": bool,
            "error": str or None,
            "data": {
                "rows": list of {"doc_type": str, "doc_no": str},
                "mode": str — "3-col", "2-col", or "1-col",
                "total_lines": int — total non-empty lines parsed,
                "skipped_lines": int — empty/whitespace lines skipped
            } or None
        }
    """
    # --- Input validation ---
    if text is None or not isinstance(text, str) or text.strip() == "":
        return {
            "success": False,
            "error": "No text to process. Paste invoice data from Excel or "
                     "type one invoice number per line.",
            "data": None,
        }

    # --- Normalize line endings (R2: CRLF/CR → LF) ---
    normalized = normalize_line_endings(text)

    # --- Split into lines and filter empties ---
    all_lines = normalized.split("\n")
    non_empty_lines = []
    skipped_count = 0

    for line in all_lines:
        stripped = line.strip()
        if stripped:
            non_empty_lines.append(stripped)
        else:
            skipped_count += 1

    if not non_empty_lines:
        return {
            "success": False,
            "error": "No text to process. All lines are empty.",
            "data": None,
        }

    # --- Detect column mode (R13: tab-count auto-detection) ---
    mode = _detect_column_mode(non_empty_lines)

    # --- Parse each line ---
    rows = []
    for line in non_empty_lines:
        row = _parse_line(line, mode)
        if row is not None:
            rows.append(row)

    if not rows:
        return {
            "success": False,
            "error": "No valid data found in pasted text.",
            "data": None,
        }

    return {
        "success": True,
        "error": None,
        "data": {
            "rows": rows,
            "mode": mode,
            "total_lines": len(rows),
            "skipped_lines": skipped_count,
        },
    }


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _detect_column_mode(lines: list[str]) -> str:
    """
    WHAT:
        Determines the column mode by counting tab characters in the
        first few non-empty lines and using majority-rule.

        - 2 or more tabs → 3-col mode (Doc Type | Sale Type | Doc No)
        - Exactly 1 tab  → 2-col mode (Doc Type | Doc No)
        - 0 tabs          → 1-col mode (Doc No only)

    WHY ADDED:
        R13: Tab detection for paste mode. Excel copies columns as
        tab-separated text. Counting tabs tells us how many columns
        the user pasted.

    CALLED BY:
        → parse_pasted_text() → after normalizing and filtering lines

    EDGE CASES HANDLED:
        - Inconsistent tab counts → majority-rule on up to 10 sample lines
        - All lines have 0 tabs → 1-col
        - Mix of 1-tab and 2-tab lines → whichever has more wins
        - Single line → uses that line's tab count directly

    ASSUMPTIONS:
        *** ASSUMPTION: We sample up to 10 lines for mode detection.
            This is enough for any realistic paste — header detection is
            not needed since we're reading data rows only. ***

    PARAMETERS:
        lines (list[str]): Non-empty, stripped lines from the paste.

    RETURNS:
        str: MODE_3_COL, MODE_2_COL, or MODE_1_COL
    """
    # Sample up to 10 lines for mode detection
    sample_size = min(len(lines), 10)
    sample = lines[:sample_size]

    # Count tab occurrences per line, then tally the mode
    mode_votes = {MODE_3_COL: 0, MODE_2_COL: 0, MODE_1_COL: 0}

    for line in sample:
        tab_count = line.count(_TAB)
        if tab_count >= 2:
            mode_votes[MODE_3_COL] += 1
        elif tab_count == 1:
            mode_votes[MODE_2_COL] += 1
        else:
            mode_votes[MODE_1_COL] += 1

    # Majority wins
    return max(mode_votes, key=mode_votes.get)


def _parse_line(line: str, mode: str) -> dict | None:
    """
    WHAT:
        Splits a single line into doc_type and doc_no based on the
        detected column mode.

    WHY ADDED:
        Each line needs to be parsed according to the column mode.
        Extracted values are cleaned (whitespace stripped).

    CALLED BY:
        → parse_pasted_text() → for each non-empty line

    EDGE CASES HANDLED:
        - Line has fewer tabs than expected for the mode → extracts
          what's available, remaining fields become empty string
        - All fields empty after cleaning → returns None (skip line)

    PARAMETERS:
        line (str): A single non-empty, stripped line.
        mode (str): The detected column mode (MODE_3_COL/2_COL/1_COL).

    RETURNS:
        dict | None: {"doc_type": str, "doc_no": str} or None if
                     the line has no usable data.
    """
    parts = line.split(_TAB)

    if mode == MODE_3_COL:
        # 3-col: Doc Type | Sale Type | Doc No
        # Sale Type (index 1) is ignored — not relevant to Table 13
        doc_type = clean_string(parts[0]) if len(parts) > 0 else ""
        # Skip index 1 (Sale Type)
        doc_no = clean_string(parts[2]) if len(parts) > 2 else ""

    elif mode == MODE_2_COL:
        # 2-col: Doc Type | Doc No
        doc_type = clean_string(parts[0]) if len(parts) > 0 else ""
        doc_no = clean_string(parts[1]) if len(parts) > 1 else ""

    else:
        # 1-col: Doc No only
        doc_type = ""
        doc_no = clean_string(parts[0]) if len(parts) > 0 else ""

    # Skip lines where doc_no is empty (no document number = nothing to process)
    if not doc_no:
        return None

    return {"doc_type": doc_type, "doc_no": doc_no}
