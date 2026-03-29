"""
FILE: readers/excel_com_reader.py

PURPOSE: Doc Issued-specific wrapper around the generic Excel COM helper.
         Handles the full pipeline: connect to Excel, read selected cells
         as raw text, validate headers ("Doc Type", "Doc No"), and extract
         structured rows for processing.

         The generic helper (utils/excel_com_helper.py) handles COM plumbing.
         This file adds the Doc Issued business logic on top: header
         validation (R11), raw string extraction, and row structuring.

CONTAINS:
- ExcelDocIssuedReader — High-level reader class with connect/read/disconnect

DEPENDS ON:
- utils/excel_com_helper.py → ExcelCOMHelper, CellRef
- utils/validators.py       → validate_headers()
- utils/format_helpers.py   → clean_string()

USED BY:
- gui/input_panel.py        → "Connect to Excel" button and data pull

CHANGE LOG:
| Date       | Change                                    | Why                              |
|------------|-------------------------------------------|----------------------------------|
| 28-03-2026 | Created — N1 Excel COM reader wrapper     | Phase 3B: Excel COM reading      |
"""

from utils.excel_com_helper import ExcelCOMHelper, CellRef, PYWIN32_AVAILABLE
from utils.validators import validate_headers
from utils.format_helpers import clean_string


class ExcelDocIssuedReader:
    """
    WHAT:
        High-level reader that wraps ExcelCOMHelper with Doc Issued-specific
        logic: header validation, Doc Type + Doc No extraction as raw strings,
        and structured row output compatible with process_documents().

    WHY ADDED:
        N1: The app needs to read document data directly from a running
        Excel instance. The generic COM helper handles connection and raw
        reading. This wrapper adds:
        - R11: Header validation ("Doc Type" and "Doc No" must be present)
        - Raw string extraction (not float parsing)
        - Structured output as [{"doc_type": str, "doc_no": str}, ...]

    USAGE:
        reader = ExcelDocIssuedReader()
        result = reader.connect()
        if result["success"]:
            workbooks = reader.get_workbooks()
            data = reader.read_doc_issued_data("OctaSales.xlsx", "Sales")
            reader.disconnect()

    ASSUMPTIONS:
        *** ASSUMPTION: The user selects a range that includes a header row
            as the first row, with at least "Doc Type" and "Doc No" columns.
            The remaining rows are data. If the header row is not the first
            row of the selection, validation will fail. ***

        *** ASSUMPTION: The selection may include other columns (like
            "Sale Type"). Extra columns are silently ignored — only
            "Doc Type" and "Doc No" are extracted. ***
    """

    def __init__(self):
        self._helper = ExcelCOMHelper()

    # ===================================================================
    # Connection passthrough
    # ===================================================================

    def connect(self) -> dict:
        """
        WHAT:
            Connects to the running Excel instance.
            Delegates to ExcelCOMHelper.connect().

        RETURNS:
            {"success": bool, "error": str | None, "data": None}
        """
        return self._helper.connect()

    def disconnect(self):
        """
        WHAT: Releases the COM connection. Does not close Excel.
        """
        self._helper.disconnect()

    @property
    def is_connected(self) -> bool:
        """True if connected and Excel is responsive."""
        return self._helper.is_connected

    def get_workbooks(self) -> dict:
        """
        WHAT: Returns names of all open workbooks.

        RETURNS:
            {"success": bool, "error": str | None,
             "data": {"workbooks": list[str]} | None}
        """
        return self._helper.get_workbooks()

    def get_sheets(self, workbook_name: str) -> dict:
        """
        WHAT: Returns sheet names for a workbook.

        RETURNS:
            {"success": bool, "error": str | None,
             "data": {"sheets": list[str]} | None}
        """
        return self._helper.get_sheets(workbook_name)

    def activate_sheet(self, workbook_name: str, sheet_name: str) -> dict:
        """
        WHAT: Activates a specific sheet in a workbook.
        RETURNS: {"success": bool, "error": str | None, "data": None}
        """
        return self._helper.activate_sheet(workbook_name, sheet_name)

    # ===================================================================
    # Doc Issued-specific reading
    # ===================================================================

    def read_sheet_data(self, workbook_name: str, sheet_name: str) -> dict:
        """
        WHAT:
            Reads Doc Type + Doc No data from a specific sheet's UsedRange.
            Unlike read_doc_issued_data() which reads the active selection,
            this reads all data from the named sheet. Used by the sheet
            selector dropdown (Phase 5F).

        CALLED BY:
            -> gui/main_window.py -> when user picks a sheet from dropdown

        RETURNS:
            Same format as read_doc_issued_data().
        """
        if not self.is_connected:
            return {
                "success": False,
                "error": "Not connected to Excel. Click 'Read from Excel' first.",
                "data": None,
            }

        raw_result = self._helper.read_used_range_raw(workbook_name, sheet_name)
        if not raw_result["success"]:
            return raw_result

        return self._process_raw_result(raw_result)

    def read_doc_issued_data(self) -> dict:
        """
        WHAT:
            Reads the user's CURRENT active selection in Excel and extracts
            Doc Type + Doc No rows. Does NOT switch sheets or workbooks —
            reads from whatever the user has selected right now. The first
            row of the selection is treated as headers, validated for
            required columns (R11). Remaining rows become structured data.

        WHY ADDED:
            N1: Core reading pipeline for the Excel input method. The user
            selects their data range in Excel (including headers), then
            clicks a button in the app. This method reads that exact
            selection without switching away from it.

        CALLED BY:
            -> gui/input_panel.py -> when user clicks "Pull Data" or similar

        CALLS:
            -> ExcelCOMHelper.read_active_selection_raw() -> raw cell reading
            -> validate_headers() -> R11 header check
            -> clean_string() -> value cleaning

        EDGE CASES HANDLED:
            - Not connected -> error
            - No selection in Excel -> error (from COM helper)
            - Missing "Doc Type" or "Doc No" header -> error with details
            - Empty data rows (no Doc No) -> skipped
            - Rows with Doc Type but empty Doc No -> included (processor
              handles this as an error in Phase 2B)
            - Extra columns in selection -> silently ignored
            - Float values from Excel (42.0) -> converted to string

        RETURNS:
            dict: {
                "success": bool,
                "error": str | None,
                "data": {
                    "rows": list of {"doc_type": str, "doc_no": str},
                    "total_rows": int — data rows extracted (excluding header),
                    "skipped_rows": int — empty rows skipped,
                    "warnings": list[str],
                    "header_positions": dict — which columns mapped to which header,
                    "workbook_name": str — which workbook was read from,
                    "sheet_name": str — which sheet was read from
                } or None
            }
        """
        if not self.is_connected:
            return {
                "success": False,
                "error": "Not connected to Excel. Click 'Connect to Excel' first.",
                "data": None,
            }

        # --- Step 1: Read raw cell values from active selection ---
        # Does NOT switch sheets — reads the user's current selection.
        raw_result = self._helper.read_active_selection_raw()
        if not raw_result["success"]:
            return raw_result

        return self._process_raw_result(raw_result)

    def _process_raw_result(self, raw_result: dict) -> dict:
        """
        WHAT:
            Common processing logic shared by read_doc_issued_data() and
            read_sheet_data(). Takes raw cell values and extracts structured
            Doc Type + Doc No rows with header validation.

        CALLED BY:
            -> read_doc_issued_data() -> active selection path
            -> read_sheet_data() -> named sheet path

        RETURNS:
            Same dict format as read_doc_issued_data().
        """
        raw_values = raw_result["data"]["values"]
        warnings = list(raw_result["data"].get("warnings", []))
        workbook_name = raw_result["data"]["workbook_name"]
        sheet_name = raw_result["data"]["sheet_name"]

        if not raw_values:
            return {
                "success": False,
                "error": "No data found in the selected cells.",
                "data": None,
            }

        # --- Step 2: Organise raw values into rows by row number ---
        rows_by_number = _group_values_by_row(raw_values)

        if not rows_by_number:
            return {
                "success": False,
                "error": "Could not organise the selected data into rows.",
                "data": None,
            }

        # Sort by row number to get header first
        sorted_row_nums = sorted(rows_by_number.keys())

        # --- Step 3: Extract and validate headers (first row = headers) ---
        header_row_num = sorted_row_nums[0]
        header_cells = rows_by_number[header_row_num]

        # Build header list ordered by column
        header_cols = sorted(header_cells.keys())
        header_values = [header_cells[col] for col in header_cols]

        # Map column positions back to header indices
        # validate_headers expects a simple list of strings
        header_strings = [clean_string(val) for val, _ in header_values]

        validation = validate_headers(header_strings)
        if not validation["success"]:
            return {
                "success": False,
                "error": validation["error"],
                "data": None,
            }

        header_positions = validation["data"]["header_positions"]

        # Convert header_positions from list index → actual column number
        # header_positions maps e.g. "Doc Type" → 0, "Doc No" → 1
        # We need to map to actual column numbers from header_cols
        doc_type_col = header_cols[header_positions["Doc Type"]]
        doc_no_col = header_cols[header_positions["Doc No"]]

        # --- Step 4: Extract data rows ---
        data_row_nums = sorted_row_nums[1:]  # Everything after header
        rows = []
        skipped_count = 0

        for row_num in data_row_nums:
            row_cells = rows_by_number[row_num]

            # Extract Doc Type and Doc No from the correct columns
            doc_type_raw = row_cells.get(doc_type_col)
            doc_no_raw = row_cells.get(doc_no_col)

            doc_type = clean_string(doc_type_raw[0]) if doc_type_raw else ""
            doc_no = clean_string(doc_no_raw[0]) if doc_no_raw else ""

            # Skip completely empty rows (no doc_type AND no doc_no)
            if not doc_type and not doc_no:
                skipped_count += 1
                continue

            rows.append({"doc_type": doc_type, "doc_no": doc_no})

        if not rows:
            return {
                "success": False,
                "error": "No data rows found after the header row. "
                         "Make sure the sheet has data rows below the header.",
                "data": None,
            }

        return {
            "success": True,
            "error": None,
            "data": {
                "rows": rows,
                "total_rows": len(rows),
                "skipped_rows": skipped_count,
                "warnings": warnings,
                "header_positions": {
                    "Doc Type": doc_type_col,
                    "Doc No": doc_no_col,
                },
                "workbook_name": workbook_name,
                "sheet_name": sheet_name,
            },
        }


# ---------------------------------------------------------------------------
# Module-level helpers
# ---------------------------------------------------------------------------

def _group_values_by_row(
    values: list,
) -> dict[int, dict[int, tuple]]:
    """
    WHAT:
        Groups a flat list of (value, CellRef) tuples into a nested dict
        keyed by row number, then by column number. Each entry is the
        (value, CellRef) tuple.

    WHY:
        The COM helper returns a flat list of cells. We need to reconstruct
        the row/column structure to find headers (first row) and extract
        Doc Type / Doc No from the correct columns.

    PARAMETERS:
        values: list of (str, CellRef) tuples from read_selection_raw().

    RETURNS:
        dict: {row_number: {col_number: (value, CellRef), ...}, ...}
    """
    rows = {}
    for value, cell_ref in values:
        row = cell_ref.row
        col = cell_ref.column
        if row not in rows:
            rows[row] = {}
        rows[row][col] = (value, cell_ref)
    return rows
