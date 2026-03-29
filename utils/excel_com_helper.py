"""
FILE: utils/excel_com_helper.py

PURPOSE: Excel COM automation helper for connecting to a running Excel instance
         and reading cell values as raw text. Adapted from the generic
         .claude/skills/excel-com/ helper, trimmed to what Doc Issued needs:
         connect, list workbooks/sheets, read selected cells as raw strings.

         Writing (highlights, notes) and monitoring (reopen after crash) are
         NOT included — Doc Issued only reads from Excel.

         The key difference from the generic helper: read_active_selection_raw()
         returns cell values as strings, NOT parsed floats. Doc Type and
         Doc No are text data, and parsing them as numbers would lose
         leading zeros, slashes, and other important characters.

CONTAINS:
- PYWIN32_AVAILABLE       — Flag: True if pywin32 is installed
- CellRef                 — Lightweight dataclass: where a value was read from
- ExcelCOMHelper          — COM wrapper (connect/disconnect/read)

DEPENDS ON:
- config/constants.py → EXCEL_EMPTY_ROW_CUTOFF
- pywin32 (win32com.client, pythoncom) — for COM automation

USED BY:
- readers/excel_com_reader.py → wraps this with Doc Issued-specific logic

CHANGE LOG:
| Date       | Change                                    | Why                              |
|------------|-------------------------------------------|----------------------------------|
| 28-03-2026 | Created — adapted from excel-com skill    | Phase 3B: Excel COM reading      |
| 28-03-2026 | Reads active selection, not forced sheet   | Bug: was switching away from user |
| 28-03-2026 | Added empty-row cutoff (100 consecutive)  | Bug: iterated 1M rows on full-col|
"""

from dataclasses import dataclass

from config.constants import EXCEL_EMPTY_ROW_CUTOFF

# Module-level reference for use in module-level helper functions
_EMPTY_ROW_CUTOFF = EXCEL_EMPTY_ROW_CUTOFF

# Try to import pywin32. If not available, all methods return graceful errors
# and the app can still function without Excel features.
try:
    import pythoncom
    import win32com.client
    PYWIN32_AVAILABLE = True
except ImportError:
    PYWIN32_AVAILABLE = False


# ---------------------------------------------------------------------------
# Data Classes
# ---------------------------------------------------------------------------

@dataclass
class CellRef:
    """
    WHAT:
        Identifies where a value was read from in Excel.
        All fields are simple types for easy display and debugging.

    FIELDS:
        workbook_name (str): e.g. "OctaSales.xlsx"
        sheet_name (str):    e.g. "Sales"
        cell_address (str):  e.g. "D5" (no dollar signs)
        row (int):           1-based row number
        column (int):        1-based column number
    """
    workbook_name: str
    sheet_name: str
    cell_address: str
    row: int
    column: int


# ---------------------------------------------------------------------------
# Main Helper Class
# ---------------------------------------------------------------------------

class ExcelCOMHelper:
    """
    WHAT:
        Excel COM helper focused on reading cell values as raw text.
        Provides connection management, workbook/sheet listing, and
        raw string reading from selected cells.

        Adapted from the battle-tested .claude/skills/excel-com/ helper,
        with writing and monitoring removed (Doc Issued only reads).

    USAGE:
        helper = ExcelCOMHelper()
        result = helper.connect()
        if result["success"]:
            data = helper.read_selection_raw("Book1.xlsx", "Sheet1")
            if data["success"]:
                for value, cell_ref in data["data"]["values"]:
                    print(f"{cell_ref.cell_address}: {value}")
            helper.disconnect()

    THREADING:
        pythoncom.CoInitialize() is called inside connect(). All subsequent
        COM calls MUST happen on the same thread that called connect().
        In a PyQt5 app this is normally the GUI (main) thread.

    RETURN FORMAT:
        Every public method returns:
            {"success": bool, "error": str | None, "data": ... | None}
    """

    def __init__(self):
        self._excel_app = None
        self._connected = False

    # ===================================================================
    # 1. CONNECTION MANAGEMENT
    # ===================================================================

    def connect(self) -> dict:
        """
        WHAT:
            Connects to the currently RUNNING Excel instance via COM.
            Does NOT start a new Excel — requires Excel to already be open.

        EDGE CASES:
            - pywin32 not installed → error with install instructions
            - Excel not running → clear "open Excel first" message
            - Any other COM error → generic error with details

        RETURNS:
            {"success": bool, "error": str | None, "data": None}
        """
        if not PYWIN32_AVAILABLE:
            return {
                "success": False,
                "error": (
                    "pywin32 is not installed. "
                    "Install it with: pip install pywin32"
                ),
                "data": None,
            }

        try:
            # CoInitialize must be called on the thread that will make
            # all subsequent COM calls. Safe to call multiple times
            # (internally reference-counted by Windows).
            pythoncom.CoInitialize()
            self._excel_app = win32com.client.GetActiveObject(
                "Excel.Application"
            )
            self._connected = True
            return {"success": True, "error": None, "data": None}

        except pythoncom.com_error:
            self._excel_app = None
            self._connected = False
            return {
                "success": False,
                "error": "Excel is not running. Please open Excel first.",
                "data": None,
            }
        except Exception as e:
            self._excel_app = None
            self._connected = False
            return {
                "success": False,
                "error": f"Could not connect to Excel: {str(e)}",
                "data": None,
            }

    def disconnect(self):
        """
        WHAT:
            Releases the COM reference to Excel. Does NOT close Excel —
            just drops this app's hold so Excel can close cleanly later.
        """
        self._excel_app = None
        self._connected = False

    @property
    def is_connected(self) -> bool:
        """
        WHAT:
            Two-step liveness check. A stale COM proxy can sometimes
            pass Workbooks.Count briefly after Excel closes. Checking
            .Name as well is a tighter gate — it requires the application
            object to be fully responsive.

        RETURNS:
            True if connected AND Excel is responsive.
        """
        if not self._connected or self._excel_app is None:
            return False
        try:
            _ = self._excel_app.Name
            _ = self._excel_app.Workbooks.Count
            return True
        except Exception:
            self._connected = False
            self._excel_app = None
            return False

    # ===================================================================
    # 2. WORKBOOK / SHEET LISTING
    # ===================================================================

    def get_workbooks(self) -> dict:
        """
        WHAT: Returns names of all currently open workbooks.

        RETURNS:
            {"success": bool, "error": str | None,
             "data": {"workbooks": list[str]} | None}
        """
        if not self.is_connected:
            return {
                "success": False,
                "error": "Not connected to Excel.",
                "data": None,
            }
        try:
            names = []
            for i in range(1, self._excel_app.Workbooks.Count + 1):
                names.append(self._excel_app.Workbooks(i).Name)
            return {
                "success": True,
                "error": None,
                "data": {"workbooks": names},
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"Could not read workbooks: {str(e)}",
                "data": None,
            }

    def get_sheets(self, workbook_name: str) -> dict:
        """
        WHAT: Returns sheet names in the specified workbook.

        RETURNS:
            {"success": bool, "error": str | None,
             "data": {"sheets": list[str]} | None}
        """
        if not self.is_connected:
            return {
                "success": False,
                "error": "Not connected to Excel.",
                "data": None,
            }
        try:
            wb = self._excel_app.Workbooks(workbook_name)
            sheets = []
            for i in range(1, wb.Sheets.Count + 1):
                sheets.append(wb.Sheets(i).Name)
            return {
                "success": True,
                "error": None,
                "data": {"sheets": sheets},
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"Could not read sheets from '{workbook_name}': {str(e)}",
                "data": None,
            }

    # ===================================================================
    # 3. READING SELECTED CELLS — RAW TEXT
    # ===================================================================

    def read_active_selection_raw(self) -> dict:
        """
        WHAT:
            Reads the user's CURRENT active selection in Excel as RAW TEXT
            STRINGS. Does NOT switch sheets or workbooks — reads from
            whatever the user has selected right now. This respects the
            user's active sheet and selection.

            Values are returned as strings, NOT parsed as floats. This is
            critical for Doc Type ("Invoice") and Doc No ("GST/24-25/001")
            which must never be parsed as numbers.

        WHY:
            Doc Issued reads text columns (Doc Type, Doc No). The user
            selects their data range in Excel, then the app reads it.
            We must NOT activate a different sheet — that would lose the
            user's selection. The active workbook and sheet names are
            read from Excel's current state for CellRef metadata.

        CALLED BY:
            -> readers/excel_com_reader.py -> read_doc_issued_data()

        EDGE CASES HANDLED:
            1. No selection -> error message
            2. Single cell -> bypasses SpecialCells (would hang on 1 cell)
            3. Filtered data -> SpecialCells(12) reads visible cells only
            4. SpecialCells fails -> falls back to raw selection
            5. Bulk read (area.Value) fails -> falls back to cell-by-cell
            6. None/empty cells -> converted to empty string
            7. Numeric cells -> converted to string (str(value))
            8. Float values ending in .0 -> preserved as-is in string form

        ASSUMPTIONS:
            *** ASSUMPTION: The user has selected the data range BEFORE
                calling this method. The method reads whatever is currently
                selected — it does not search for data automatically. ***

        RETURNS:
            dict: {
                "success": bool,
                "error": str | None,
                "data": {
                    "values": list of (str, CellRef) tuples,
                    "warnings": list[str],
                    "row_count": int — number of rows read,
                    "col_count": int — number of columns in selection,
                    "workbook_name": str — active workbook name,
                    "sheet_name": str — active sheet name
                } or None
            }
        """
        if not self.is_connected:
            return {
                "success": False,
                "error": "Not connected to Excel.",
                "data": None,
            }

        try:
            # Read the active workbook and sheet names from Excel's
            # current state — do NOT activate or switch anything.
            workbook_name = self._excel_app.ActiveWorkbook.Name
            sheet_name = self._excel_app.ActiveSheet.Name

            selection = self._excel_app.Selection
            if selection is None:
                return {
                    "success": False,
                    "error": (
                        f"No cells selected on '{sheet_name}' "
                        f"in '{workbook_name}'."
                    ),
                    "data": None,
                }

            cell_count = selection.Count
            if cell_count == 0:
                return {
                    "success": False,
                    "error": "No cells selected in Excel.",
                    "data": None,
                }

            values = []
            warnings = []
            col_count = selection.Columns.Count

            # --- EDGE CASE: single cell ---
            # SpecialCells(12) hangs when called on exactly 1 cell.
            # Bypass it entirely — read the cell directly.
            if cell_count == 1:
                raw = selection.Value
                text = _cell_to_string(raw)
                address = selection.Address.replace("$", "")
                ref = CellRef(
                    workbook_name, sheet_name, address,
                    selection.Row, selection.Column,
                )
                values.append((text, ref))
                return {
                    "success": True,
                    "error": None,
                    "data": {
                        "values": values,
                        "warnings": warnings,
                        "row_count": 1,
                        "col_count": col_count,
                        "workbook_name": workbook_name,
                        "sheet_name": sheet_name,
                    },
                }

            # --- Multiple cells: use SpecialCells(12) for visible only ---
            # xlCellTypeVisible = 12. On filtered sheets this returns
            # only the visible (non-hidden) rows. On unfiltered sheets
            # it returns the full selection.
            try:
                visible_cells = selection.SpecialCells(12)
            except Exception:
                visible_cells = selection
                warnings.append(
                    "Could not filter for visible cells — "
                    "reading all selected cells."
                )

            # --- Read each area ---
            # Filtered ranges create multiple disjoint Areas.
            for area_idx in range(1, visible_cells.Areas.Count + 1):
                area = visible_cells.Areas(area_idx)
                area_vals = _read_area_raw(area, workbook_name, sheet_name)
                values.extend(area_vals)

            if not values:
                return {
                    "success": False,
                    "error": "No data found in the selected cells.",
                    "data": None,
                }

            # Count unique rows for metadata
            unique_rows = set()
            for _, ref in values:
                unique_rows.add(ref.row)

            return {
                "success": True,
                "error": None,
                "data": {
                    "values": values,
                    "warnings": warnings,
                    "row_count": len(unique_rows),
                    "col_count": col_count,
                    "workbook_name": workbook_name,
                    "sheet_name": sheet_name,
                },
            }

        except Exception as e:
            return {
                "success": False,
                "error": f"Error reading from Excel: {str(e)}",
                "data": None,
            }

    # ===================================================================
    # 4. SHEET ACTIVATION
    # ===================================================================

    def activate_sheet(self, workbook_name: str, sheet_name: str) -> dict:
        """
        WHAT:
            Activates a specific sheet in a specific workbook, making it the
            active sheet. After activation, the user can select a range on
            that sheet, then call read_active_selection_raw() to read it.

        WHY ADDED:
            Phase 5F: The Excel sheet selector lets the user pick a workbook
            and sheet from dropdowns. After selection, we activate that sheet
            so the app can read the used range from it.

        PARAMETERS:
            workbook_name (str): Name of the workbook (e.g., "OctaSales.xlsx").
            sheet_name (str): Name of the sheet (e.g., "Sales").

        RETURNS:
            {"success": bool, "error": str | None, "data": None}
        """
        if not self.is_connected:
            return {
                "success": False,
                "error": "Not connected to Excel.",
                "data": None,
            }
        try:
            wb = self._excel_app.Workbooks(workbook_name)
            ws = wb.Sheets(sheet_name)
            ws.Activate()
            return {"success": True, "error": None, "data": None}
        except Exception as e:
            return {
                "success": False,
                "error": f"Could not activate sheet '{sheet_name}' in "
                         f"'{workbook_name}': {str(e)}",
                "data": None,
            }

    def read_used_range_raw(self, workbook_name: str, sheet_name: str) -> dict:
        """
        WHAT:
            Reads the entire UsedRange of a specific sheet as raw text strings.
            Unlike read_active_selection_raw(), this does NOT require the user
            to manually select a range — it reads all data on the sheet.

        WHY ADDED:
            Phase 5F: When the user picks a sheet from the dropdown, we need
            to read all data from it without requiring a manual selection.

        PARAMETERS:
            workbook_name (str): Name of the workbook.
            sheet_name (str): Name of the sheet.

        RETURNS:
            Same format as read_active_selection_raw().
        """
        if not self.is_connected:
            return {
                "success": False,
                "error": "Not connected to Excel.",
                "data": None,
            }

        try:
            wb = self._excel_app.Workbooks(workbook_name)
            ws = wb.Sheets(sheet_name)
            used_range = ws.UsedRange

            if used_range is None or used_range.Count == 0:
                return {
                    "success": False,
                    "error": f"Sheet '{sheet_name}' in '{workbook_name}' is empty.",
                    "data": None,
                }

            values = []
            warnings = []
            col_count = used_range.Columns.Count
            cell_count = used_range.Count

            # Single cell edge case
            if cell_count == 1:
                raw = used_range.Value
                text = _cell_to_string(raw)
                address = used_range.Address.replace("$", "")
                ref = CellRef(
                    workbook_name, sheet_name, address,
                    used_range.Row, used_range.Column,
                )
                values.append((text, ref))
                return {
                    "success": True,
                    "error": None,
                    "data": {
                        "values": values,
                        "warnings": warnings,
                        "row_count": 1,
                        "col_count": col_count,
                        "workbook_name": workbook_name,
                        "sheet_name": sheet_name,
                    },
                }

            # Read all areas of the used range
            for area_idx in range(1, used_range.Areas.Count + 1):
                area = used_range.Areas(area_idx)
                area_vals = _read_area_raw(area, workbook_name, sheet_name)
                values.extend(area_vals)

            if not values:
                return {
                    "success": False,
                    "error": f"No data found on sheet '{sheet_name}'.",
                    "data": None,
                }

            unique_rows = set()
            for _, ref in values:
                unique_rows.add(ref.row)

            return {
                "success": True,
                "error": None,
                "data": {
                    "values": values,
                    "warnings": warnings,
                    "row_count": len(unique_rows),
                    "col_count": col_count,
                    "workbook_name": workbook_name,
                    "sheet_name": sheet_name,
                },
            }

        except Exception as e:
            return {
                "success": False,
                "error": f"Error reading sheet '{sheet_name}': {str(e)}",
                "data": None,
            }

    # ===================================================================
    # Static utilities
    # ===================================================================

    @staticmethod
    def column_letter(col_num: int) -> str:
        """
        WHAT:
            Converts a 1-based column number to Excel letter notation.

        EXAMPLES:
            1 -> "A", 2 -> "B", 26 -> "Z", 27 -> "AA", 28 -> "AB"
        """
        result = ""
        while col_num > 0:
            col_num, remainder = divmod(col_num - 1, 26)
            result = chr(65 + remainder) + result
        return result


# ---------------------------------------------------------------------------
# Module-level helpers (not part of the class — no self needed)
# ---------------------------------------------------------------------------

def _cell_to_string(value) -> str:
    """
    WHAT:
        Converts any raw Excel cell value to a clean string.
        None becomes empty string. Numbers become their string
        representation. Leading zeros and special characters are
        preserved because we're NOT parsing as float.

    WHY:
        Doc Issued reads text data (Doc Type, Doc No). Every cell
        value must be preserved exactly as it appears in Excel.

    EDGE CASES:
        - None -> ""
        - float 42.0 -> "42.0" (caller handles float-to-int if needed)
        - int 42 -> "42"
        - string "INV/001" -> "INV/001"
        - bool True -> "True" (unlikely but safe)

    PARAMETERS:
        value: Raw cell value from COM (any type).

    RETURNS:
        str: The cell value as a string, stripped of whitespace.
    """
    if value is None:
        return ""
    return str(value).strip()


def _read_area_raw(
    area, workbook_name: str, sheet_name: str,
) -> list:
    """
    WHAT:
        Reads cells from one contiguous Range area as raw strings.
        Tries bulk read first (area.Value — fast), falls back to
        cell-by-cell iteration if that raises.

        Stops reading after EXCEL_EMPTY_ROW_CUTOFF consecutive empty
        rows. When the user selects full columns (D:F), Excel reports
        1,048,576 rows. Without this cutoff, we'd iterate through a
        million empty cells. 100 consecutive empty rows means we've
        hit the end of real data.

    CALLED BY:
        -> ExcelCOMHelper.read_active_selection_raw()

    RETURNS:
        list of (str, CellRef) tuples.
    """
    try:
        raw_values = area.Value
        if raw_values is None:
            return []

        base_row = area.Row
        base_col = area.Column
        results = []

        # --- Normalise the COM return format ---
        # area.Value returns different shapes depending on selection:
        #   Single cell  -> bare value (int, float, str, None)
        #   Single row   -> tuple of values, e.g. (1.0, 2.0, 3.0)
        #   Single col   -> tuple of 1-tuples, e.g. ((1.0,), (2.0,))
        #   2D block     -> tuple of row-tuples
        if not isinstance(raw_values, tuple):
            # Bare value — single cell in this area
            text = _cell_to_string(raw_values)
            address = ExcelCOMHelper.column_letter(base_col) + str(base_row)
            ref = CellRef(workbook_name, sheet_name, address, base_row, base_col)
            results.append((text, ref))

        elif len(raw_values) > 0 and isinstance(raw_values[0], tuple):
            # 2D block: tuple of row-tuples
            consecutive_empty = 0
            for row_idx, row_data in enumerate(raw_values):
                # Check if entire row is empty
                row_has_data = any(
                    cell_val is not None and str(cell_val).strip()
                    for cell_val in row_data
                )
                if row_has_data:
                    consecutive_empty = 0
                    for col_idx, cell_val in enumerate(row_data):
                        r = base_row + row_idx
                        c = base_col + col_idx
                        text = _cell_to_string(cell_val)
                        address = ExcelCOMHelper.column_letter(c) + str(r)
                        ref = CellRef(workbook_name, sheet_name, address, r, c)
                        results.append((text, ref))
                else:
                    consecutive_empty += 1
                    if consecutive_empty >= _EMPTY_ROW_CUTOFF:
                        # Hit the end of real data — stop reading
                        break
        else:
            # 1D: single row or single column
            if area.Rows.Count > 1:
                # Column vector — apply empty row cutoff
                consecutive_empty = 0
                for idx, cell_val in enumerate(raw_values):
                    text = _cell_to_string(cell_val)
                    if text:
                        consecutive_empty = 0
                        r = base_row + idx
                        c = base_col
                        address = ExcelCOMHelper.column_letter(c) + str(r)
                        ref = CellRef(workbook_name, sheet_name, address, r, c)
                        results.append((text, ref))
                    else:
                        consecutive_empty += 1
                        if consecutive_empty >= _EMPTY_ROW_CUTOFF:
                            break
            else:
                # Row vector — no cutoff needed (single row)
                for idx, cell_val in enumerate(raw_values):
                    r = base_row
                    c = base_col + idx
                    text = _cell_to_string(cell_val)
                    address = ExcelCOMHelper.column_letter(c) + str(r)
                    ref = CellRef(workbook_name, sheet_name, address, r, c)
                    results.append((text, ref))

        return results

    except Exception:
        # Bulk read failed — fall back to cell-by-cell
        return _read_area_cell_by_cell(area, workbook_name, sheet_name)


def _read_area_cell_by_cell(
    area, workbook_name: str, sheet_name: str,
) -> list:
    """
    WHAT:
        Fallback: iterates one cell at a time via individual COM calls.
        Slower but almost always works, even on protected sheets or
        unusual COM configurations.

        Applies the same consecutive-empty-row cutoff as the bulk reader.

    RETURNS:
        list of (str, CellRef) tuples.
    """
    results = []
    consecutive_empty = 0
    col_count = area.Columns.Count

    for row_idx in range(1, area.Rows.Count + 1):
        row_has_data = False
        row_cells = []

        for col_idx in range(1, col_count + 1):
            try:
                cell = area.Cells(row_idx, col_idx)
                text = _cell_to_string(cell.Value)
                address = cell.Address.replace("$", "")
                ref = CellRef(
                    workbook_name, sheet_name, address,
                    cell.Row, cell.Column,
                )
                row_cells.append((text, ref))
                if text:
                    row_has_data = True
            except Exception:
                continue

        if row_has_data:
            consecutive_empty = 0
            results.extend(row_cells)
        else:
            consecutive_empty += 1
            if consecutive_empty >= _EMPTY_ROW_CUTOFF:
                break

    return results
