"""
FILE: writers/clipboard_writer.py

PURPOSE: F9 + N3 -- Clipboard writer for Table 13 output. Formats processing
         results into TSV (tab-separated values) strings ready to paste
         directly into Excel. Three copy modes:
         1. Copy DocIssued format (Columns D-H) -- full Table 13 output
         2. Copy missing invoice list -- just the gaps
         3. Copy selected cells -- arbitrary cells from the output table

         All output is TSV because Excel interprets tab-separated text as
         columns on paste. This avoids any CSV quoting issues.

CONTAINS:
- format_table13_tsv()        -- Full Table 13 in TSV with header row
- format_doc_issued_tsv()     -- Columns D-H only (no header), ready for
                                 direct paste into the DocIssued sheet
- format_missing_list()       -- Missing invoice numbers, one per line,
                                 grouped by series
- format_selected_cells_tsv() -- Arbitrary list of Table13Rows to TSV
- copy_to_clipboard()         -- Puts a string on the system clipboard

DEPENDS ON:
- models/series.py            -> Table13Row, SeriesAnalysis
- models/results.py           -> DocTypeResult, FullResult

USED BY:
- gui/output_panel.py         -> Calls these on button clicks / Ctrl+C

CHANGE LOG:
| Date       | Change                                    | Why                              |
|------------|-------------------------------------------|----------------------------------|
| 28-03-2026 | Created -- 4 format functions + clipboard | Phase 4A: Clipboard Writer       |
"""

from models.series import Table13Row, SeriesAnalysis
from models.results import DocTypeResult, FullResult

# ---------------------------------------------------------------------------
# Constants for TSV column headers
# ---------------------------------------------------------------------------

# Column headers matching DocIssued sheet Columns D-H
TABLE_13_HEADER: str = (
    "Nature of Document\t"
    "Sr. No. From\t"
    "Sr. No. To\t"
    "Total Number\t"
    "Cancelled"
)


# ---------------------------------------------------------------------------
# Public: Format full Table 13 as TSV (with header)
# ---------------------------------------------------------------------------


def format_table13_tsv(full_result: FullResult) -> dict:
    """
    WHAT:
        Formats the entire Table 13 output as a TSV string with a header
        row. Each Table13Row becomes one line. Rows are grouped by doc
        type in Table 13 serial number order (same order as input).

        Output format (tab-separated):
        Nature of Document  Sr. No. From  Sr. No. To  Total Number  Cancelled
        Invoices for ...    GST/001       GST/050     50            2
        Credit Note         CN/001        CN/010      10            0

    WHY ADDED:
        F9 -- The "Copy Table" button in the output panel copies the
        full Table 13 in TSV format. The header row helps when pasting
        into a fresh sheet or for review. For pasting into the DocIssued
        sheet (which already has headers), use format_doc_issued_tsv().

    CALLED BY:
        -> gui/output_panel.py -> "Copy Table" button click

    CALLS:
        -> _row_to_tsv() -> formats one Table13Row as a TSV line

    PARAMETERS:
        full_result (FullResult): The complete processing result.

    RETURNS:
        dict: {
            "success": bool,
            "error": str | None,
            "data": str | None  -- The TSV string, or None on error
        }
    """
    if not full_result:
        return {"success": False, "error": "No results to format", "data": None}

    rows = _collect_all_table13_rows(full_result)

    if not rows:
        return {
            "success": False,
            "error": "No Table 13 rows to copy",
            "data": None,
        }

    lines = [TABLE_13_HEADER]
    for row in rows:
        lines.append(_row_to_tsv(row))

    return {"success": True, "error": None, "data": "\n".join(lines)}


# ---------------------------------------------------------------------------
# Public: Format DocIssued Columns D-H (no header)
# ---------------------------------------------------------------------------


def format_doc_issued_tsv(full_result: FullResult) -> dict:
    """
    WHAT:
        Formats Table 13 rows as TSV WITHOUT a header row, matching
        Columns D-H of the DocIssued sheet in OctaSales.xlsx. This is
        the "one-click copy" output -- paste directly into the sheet
        starting at the first empty row below the headers.

    WHY ADDED:
        N3 -- One-click copy for DocIssued format. The DocIssued sheet
        already has column headers in row 1, so including a header in
        the clipboard would create a duplicate. This function outputs
        data rows only.

    CALLED BY:
        -> gui/output_panel.py -> "Copy for Excel" button click

    PARAMETERS:
        full_result (FullResult): The complete processing result.

    RETURNS:
        dict: {
            "success": bool,
            "error": str | None,
            "data": str | None  -- TSV data rows (no header), or None
        }
    """
    if not full_result:
        return {"success": False, "error": "No results to format", "data": None}

    rows = _collect_all_table13_rows(full_result)

    if not rows:
        return {
            "success": False,
            "error": "No Table 13 rows to copy",
            "data": None,
        }

    lines = []
    for row in rows:
        lines.append(_row_to_tsv(row))

    return {"success": True, "error": None, "data": "\n".join(lines)}


# ---------------------------------------------------------------------------
# Public: Format missing invoice list
# ---------------------------------------------------------------------------


def format_missing_list(full_result: FullResult) -> dict:
    """
    WHAT:
        Formats the missing (cancelled) invoice numbers as a readable
        list, grouped by doc type and series. Each missing number is
        on its own line. Series sections are separated by blank lines.

        Output format:
        --- Invoice for outward supply ---
        [GST/24-25/{SEQ}]
        GST/24-25/0003
        GST/24-25/0007

        --- Credit Note ---
        [CN/{SEQ}]
        CN/005

    WHY ADDED:
        F9 -- The "Copy Missing" button copies just the list of gaps.
        Users need this to investigate cancelled invoices or to report
        them to the accountant.

    CALLED BY:
        -> gui/output_panel.py -> "Copy Missing" button click

    PARAMETERS:
        full_result (FullResult): The complete processing result.

    RETURNS:
        dict: {
            "success": bool,
            "error": str | None,
            "data": str | None  -- The missing list string, or None
        }
    """
    if not full_result:
        return {"success": False, "error": "No results to format", "data": None}

    sections = []
    total_missing = 0

    for doc_type_result in full_result.doc_type_results:
        doc_type_name = doc_type_result.doc_type.value if doc_type_result.doc_type else "Unknown"

        # Collect all missing numbers across series in this doc type
        series_sections = []
        for analysis in doc_type_result.series_analyses:
            if analysis.missing_numbers:
                total_missing += len(analysis.missing_numbers)
                series_header = f"[{analysis.series_key}]"
                missing_lines = "\n".join(analysis.missing_numbers)
                series_sections.append(f"{series_header}\n{missing_lines}")

        if series_sections:
            doc_header = f"--- {doc_type_name} ---"
            sections.append(doc_header + "\n" + "\n\n".join(series_sections))

    if not sections:
        return {
            "success": True,
            "error": None,
            "data": "No missing invoices found.",
        }

    return {
        "success": True,
        "error": None,
        "data": "\n\n".join(sections),
    }


# ---------------------------------------------------------------------------
# Public: Format selected cells as TSV
# ---------------------------------------------------------------------------


def format_selected_cells_tsv(rows: list[Table13Row]) -> dict:
    """
    WHAT:
        Formats an arbitrary list of Table13Rows as TSV with a header.
        Used when the user selects specific rows in the output table
        and presses Ctrl+C.

    WHY ADDED:
        F9 -- Ctrl+C on selected cells copies only those rows, not the
        entire table. The GUI passes the selected Table13Row objects to
        this function.

    CALLED BY:
        -> gui/output_panel.py -> Ctrl+C handler on table widget

    PARAMETERS:
        rows (list[Table13Row]): The selected rows to format.

    RETURNS:
        dict: {
            "success": bool,
            "error": str | None,
            "data": str | None  -- TSV string with header, or None
        }
    """
    if not rows:
        return {"success": False, "error": "No rows selected", "data": None}

    lines = [TABLE_13_HEADER]
    for row in rows:
        lines.append(_row_to_tsv(row))

    return {"success": True, "error": None, "data": "\n".join(lines)}


# ---------------------------------------------------------------------------
# Public: Copy to system clipboard
# ---------------------------------------------------------------------------


def copy_to_clipboard(text: str) -> dict:
    """
    WHAT:
        Puts a text string on the system clipboard using PyQt5's
        QApplication clipboard. Falls back to pyperclip if Qt is not
        running (e.g., during testing).

    WHY ADDED:
        All copy operations end by putting the formatted TSV on the
        clipboard. Centralised here so clipboard access is in one place.

    CALLED BY:
        -> gui/output_panel.py -> after formatting, calls this to set clipboard

    EDGE CASES HANDLED:
        - Empty string -> still copies (user might want to clear clipboard)
        - None -> returns error
        - Qt not available -> falls back to pyperclip, then OS command

    PARAMETERS:
        text (str): The text to place on the clipboard.

    RETURNS:
        dict: {
            "success": bool,
            "error": str | None,
            "data": None
        }
    """
    if text is None:
        return {"success": False, "error": "Nothing to copy", "data": None}

    # Strategy 1: PyQt5 clipboard (available when GUI is running)
    try:
        from PyQt5.QtWidgets import QApplication
        app = QApplication.instance()
        if app is not None:
            clipboard = app.clipboard()
            clipboard.setText(text)
            return {"success": True, "error": None, "data": None}
    except ImportError:
        pass

    # Strategy 2: pyperclip (cross-platform, works without GUI)
    try:
        import pyperclip
        pyperclip.copy(text)
        return {"success": True, "error": None, "data": None}
    except ImportError:
        pass

    # Strategy 3: Windows-specific fallback using subprocess
    # (ctypes direct clipboard access can crash in headless/test environments)
    try:
        import subprocess
        process = subprocess.Popen(
            ["clip.exe"],
            stdin=subprocess.PIPE,
            shell=False,
        )
        process.communicate(input=text.encode("utf-16-le"))
        if process.returncode == 0:
            return {"success": True, "error": None, "data": None}
    except Exception:
        pass

    return {
        "success": False,
        "error": "Could not copy to clipboard: no clipboard backend available",
        "data": None,
    }


# ---------------------------------------------------------------------------
# Internal: Collect all Table13Row objects from FullResult
# ---------------------------------------------------------------------------


def _collect_all_table13_rows(full_result: FullResult) -> list[Table13Row]:
    """
    WHAT: Gathers all Table13Row objects from all doc type results,
          preserving the doc type grouping order.
    CALLED BY: format_table13_tsv(), format_doc_issued_tsv()
    RETURNS: Flat list of Table13Row in display order.
    """
    rows = []
    for doc_type_result in full_result.doc_type_results:
        for row in doc_type_result.table13_rows:
            rows.append(row)
    return rows


# ---------------------------------------------------------------------------
# Internal: Format one Table13Row as a TSV line
# ---------------------------------------------------------------------------


def _row_to_tsv(row: Table13Row) -> str:
    """
    WHAT: Converts one Table13Row to a tab-separated line matching
          Columns D-H of the DocIssued sheet.
    CALLED BY: format_table13_tsv(), format_doc_issued_tsv(),
               format_selected_cells_tsv()
    RETURNS: Tab-separated string (no trailing newline).
    """
    return (
        f"{row.nature_of_document}\t"
        f"{row.sr_no_from}\t"
        f"{row.sr_no_to}\t"
        f"{row.total_number}\t"
        f"{row.cancelled}"
    )
