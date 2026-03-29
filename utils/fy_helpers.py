"""
FILE: utils/fy_helpers.py

PURPOSE: Indian Financial Year calculations. The Indian FY runs April to March
         (e.g., FY 2024-25 = April 2024 through March 2025). GST returns use
         MMYYYY format for tax periods (e.g., "042024" for April 2024). This
         module handles parsing, FY determination, and display formatting.

CONTAINS:
- parse_tax_period()       -- Parse "MMYYYY" string into (month, year) tuple
- get_financial_year()     -- Get FY start year from a month and year
- format_fy_display()      -- Format FY as "2024-25" display string
- get_fy_from_tax_period() -- Convenience: tax period string -> FY display string
- are_same_fy()            -- Check if two tax periods are in the same FY

DEPENDS ON:
- config/constants.py      -> FY_START_MONTH, FY_YEAR_MIN, FY_YEAR_MAX,
                              TAX_PERIOD_LENGTH

USED BY:
- core/series_detector.py  -> FY pattern recognition in invoice numbers
- gui/input_panel.py       -> Tax period display (if needed in future)

CHANGE LOG:
| Date       | Change                                    | Why                              |
|------------|-------------------------------------------|----------------------------------|
| 28-03-2026 | Created -- FY parsing, display, comparison | Phase 1D: Foundation             |
"""

from config.constants import (
    FY_START_MONTH,
    FY_YEAR_MIN,
    FY_YEAR_MAX,
    TAX_PERIOD_LENGTH,
)


def parse_tax_period(tax_period: str) -> dict:
    """
    WHAT:
        Parses a tax period string in MMYYYY format (e.g., "042024") into
        its month and year components. Validates format, month range (1-12),
        and year range.

    WHY ADDED:
        GST returns use MMYYYY format for tax periods. This function is the
        entry point for all FY calculations -- every other function in this
        module depends on correctly parsing the tax period first.

    CALLED BY:
        -> utils/fy_helpers.py -> get_fy_from_tax_period(), are_same_fy()

    EDGE CASES HANDLED:
        - None or empty input -> error
        - Non-string input -> error
        - Wrong length (not 6 chars) -> error
        - Non-numeric content -> error
        - Month outside 1-12 -> error
        - Year outside valid range -> error
        - Leading zeros in month ("04") -> parsed correctly as 4

    PARAMETERS:
        tax_period (str): Tax period in MMYYYY format, e.g., "042024".

    RETURNS:
        dict: {
            "success": bool,
            "error": str | None,
            "data": {"month": int, "year": int} | None
        }
    """
    if not tax_period or not isinstance(tax_period, str):
        return {
            "success": False,
            "error": "Tax period is empty or not a string",
            "data": None,
        }

    cleaned = tax_period.strip()

    if len(cleaned) != TAX_PERIOD_LENGTH:
        return {
            "success": False,
            "error": (
                f"Tax period must be {TAX_PERIOD_LENGTH} characters "
                f"(MMYYYY format), got {len(cleaned)}: \"{cleaned}\""
            ),
            "data": None,
        }

    if not cleaned.isdigit():
        return {
            "success": False,
            "error": f"Tax period must be all digits (MMYYYY format): \"{cleaned}\"",
            "data": None,
        }

    month = int(cleaned[:2])
    year = int(cleaned[2:])

    if not (1 <= month <= 12):
        return {
            "success": False,
            "error": f"Month must be 01-12, got {month:02d}",
            "data": None,
        }

    if not (FY_YEAR_MIN <= year <= FY_YEAR_MAX):
        return {
            "success": False,
            "error": (
                f"Year must be {FY_YEAR_MIN}-{FY_YEAR_MAX}, "
                f"got {year}"
            ),
            "data": None,
        }

    return {
        "success": True,
        "error": None,
        "data": {"month": month, "year": year},
    }


def get_financial_year(month: int, year: int) -> int:
    """
    WHAT:
        Determines the Financial Year start year for a given month and year.
        Indian FY starts in April: April 2024 -> FY start = 2024.
        March 2025 -> FY start = 2024 (still in FY 2024-25).

    WHY ADDED:
        R8: Core FY rule. April starts a new FY. This is statutory and
        non-negotiable. Every FY-related calculation builds on this.

    CALLED BY:
        -> utils/fy_helpers.py -> format_fy_display(), get_fy_from_tax_period()

    EDGE CASES HANDLED:
        - April (month 4) -> same year (start of new FY)
        - March (month 3) -> previous year (end of current FY)
        - January-March -> previous year

    PARAMETERS:
        month (int): Month number 1-12.
        year (int): Calendar year (e.g., 2024).

    RETURNS:
        int: The FY start year. E.g., for April 2024 returns 2024,
             for March 2025 returns 2024.
    """
    # R8: Indian FY starts in April (month 4).
    # Months April-March map to the FY that started in April.
    if month >= FY_START_MONTH:
        return year
    else:
        return year - 1


def format_fy_display(fy_start_year: int) -> str:
    """
    WHAT:
        Formats a FY start year into the standard display format "2024-25".
        The end year is always start + 1, shown as last 2 digits.

    WHY ADDED:
        GST documents and the UI display FY in "YYYY-YY" format
        (e.g., "2024-25"). This is the standard Indian FY notation.

    CALLED BY:
        -> utils/fy_helpers.py -> get_fy_from_tax_period()
        -> gui/ -> displaying FY information

    PARAMETERS:
        fy_start_year (int): The start year of the FY (e.g., 2024).

    RETURNS:
        str: Formatted FY string like "2024-25".
    """
    fy_end_year = fy_start_year + 1
    return f"{fy_start_year}-{str(fy_end_year)[-2:]}"


def get_fy_from_tax_period(tax_period: str) -> dict:
    """
    WHAT:
        Convenience function: takes a tax period string (MMYYYY) and
        returns the Financial Year display string (e.g., "2024-25").
        Combines parse_tax_period + get_financial_year + format_fy_display.

    WHY ADDED:
        Most callers just want "give me the FY for this tax period" in
        one call. This wraps the three-step process.

    CALLED BY:
        -> core/ -> FY determination during processing
        -> gui/ -> displaying which FY the data belongs to

    PARAMETERS:
        tax_period (str): Tax period in MMYYYY format.

    RETURNS:
        dict: {
            "success": bool,
            "error": str | None,
            "data": str | None  -- FY display string like "2024-25"
        }
    """
    parsed = parse_tax_period(tax_period)
    if not parsed["success"]:
        return parsed

    month = parsed["data"]["month"]
    year = parsed["data"]["year"]
    fy_start = get_financial_year(month, year)
    fy_display = format_fy_display(fy_start)

    return {"success": True, "error": None, "data": fy_display}


def are_same_fy(tax_period_1: str, tax_period_2: str) -> dict:
    """
    WHAT:
        Checks whether two tax periods belong to the same Financial Year.
        Returns True/False with error handling for invalid periods.

    WHY ADDED:
        Used to filter comparisons to same-FY series only. Invoice series
        from different FYs should not be compared for continuity.

    CALLED BY:
        -> core/ -> filtering series comparisons to same FY

    PARAMETERS:
        tax_period_1 (str): First tax period in MMYYYY format.
        tax_period_2 (str): Second tax period in MMYYYY format.

    RETURNS:
        dict: {
            "success": bool,
            "error": str | None,
            "data": bool | None  -- True if same FY, False if different
        }
    """
    fy1 = get_fy_from_tax_period(tax_period_1)
    if not fy1["success"]:
        return {
            "success": False,
            "error": f"First tax period invalid: {fy1['error']}",
            "data": None,
        }

    fy2 = get_fy_from_tax_period(tax_period_2)
    if not fy2["success"]:
        return {
            "success": False,
            "error": f"Second tax period invalid: {fy2['error']}",
            "data": None,
        }

    return {
        "success": True,
        "error": None,
        "data": fy1["data"] == fy2["data"],
    }
