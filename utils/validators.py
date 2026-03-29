"""
FILE: utils/validators.py

PURPOSE: Input validation functions. Rule 46 CGST Rules 2017 compliance
         checks for invoice serial numbers, and header validation for
         Excel COM data reading.

CONTAINS:
- validate_rule46()           -- Check invoice number against Rule 46 rules
- validate_headers()          -- R11: Check Excel selection has required headers

DEPENDS ON:
- config/constants.py         -> RULE_46_MAX_LENGTH, RULE_46_ALLOWED_CHARS_PATTERN,
                                 RULE_46_ALLOWED_CHARS_DESCRIPTION

USED BY:
- core/invoice_processor.py   -> validate_rule46() on each invoice number
- readers/excel_com_reader.py -> validate_headers() on selected range

CHANGE LOG:
| Date       | Change                                    | Why                              |
|------------|-------------------------------------------|----------------------------------|
| 28-03-2026 | Created -- Rule 46 + header validation    | Phase 1E: Foundation             |
"""

import re

from config.constants import (
    RULE_46_MAX_LENGTH,
    RULE_46_ALLOWED_CHARS_PATTERN,
    RULE_46_ALLOWED_CHARS_DESCRIPTION,
)

# Compile regex once at module level (audit noted validators.py:27
# recompiled on every call — fixed here).
_DISALLOWED_CHARS_RE = re.compile(RULE_46_ALLOWED_CHARS_PATTERN)


def validate_rule46(invoice_number: str) -> dict:
    """
    WHAT:
        Validates an invoice serial number against Rule 46(b) CGST Rules 2017.
        Checks two things:
        1. Length must not exceed 16 characters (warns, doesn't block)
        2. Only allowed characters: A-Z, a-z, 0-9, hyphen, slash
           (errors on disallowed characters)

        Returns a result with separate warnings and errors lists.
        Warnings don't block processing; errors do.

    WHY ADDED:
        LEGAL(Rule 46(b) CGST Rules 2017): Invoice serial numbers have
        legal format requirements. The app warns about violations so
        the user is aware, but doesn't block processing because real-world
        client data sometimes violates these rules.
        Decided in Session 1, Q2: warn on >16 chars, don't block.

    CALLED BY:
        -> core/invoice_processor.py -> validates each invoice number
        -> gui/output_panel.py -> Rule 46 shown in attention panel

    EDGE CASES HANDLED:
        - None or empty input -> error (no invoice to validate)
        - Very long strings (100+ chars) -> length warning
        - Mixed valid/invalid chars -> reports all invalid chars found
        - Hyphen and slash are ALLOWED (common in invoice formats like
          "GST/24-25/001")

    PARAMETERS:
        invoice_number (str): The invoice serial number to validate.

    RETURNS:
        dict: {
            "success": bool,      -- True if no blocking errors
            "warnings": list[str], -- Non-blocking warnings (length)
            "errors": list[str],   -- Blocking errors (bad characters)
            "data": {
                "length": int,
                "exceeds_max_length": bool,
                "has_invalid_chars": bool,
                "invalid_chars": list[str]
            } | None
        }
    """
    if not invoice_number or not isinstance(invoice_number, str):
        return {
            "success": False,
            "warnings": [],
            "errors": ["Invoice number is empty or not a string"],
            "data": None,
        }

    cleaned = invoice_number.strip()
    if not cleaned:
        return {
            "success": False,
            "warnings": [],
            "errors": ["Invoice number is empty after trimming whitespace"],
            "data": None,
        }

    warnings = []
    errors = []
    length = len(cleaned)
    exceeds_max = length > RULE_46_MAX_LENGTH

    # LEGAL(Rule 46(b)): Max 16 characters. Warn, don't block.
    if exceeds_max:
        warnings.append(
            f"Invoice \"{cleaned}\" exceeds Rule 46 limit: "
            f"{length} chars (max {RULE_46_MAX_LENGTH})"
        )

    # LEGAL(Rule 46(b)): Only alphanumeric, hyphen, slash allowed.
    invalid_chars_found = _DISALLOWED_CHARS_RE.findall(cleaned)
    has_invalid = len(invalid_chars_found) > 0

    if has_invalid:
        # Deduplicate while preserving order
        seen = set()
        unique_invalid = []
        for char in invalid_chars_found:
            if char not in seen:
                seen.add(char)
                unique_invalid.append(char)

        char_display = ", ".join(
            f"'{c}'" if c != " " else "'<space>'" for c in unique_invalid
        )
        errors.append(
            f"Invoice \"{cleaned}\" contains invalid characters: "
            f"{char_display}. Allowed: {RULE_46_ALLOWED_CHARS_DESCRIPTION}"
        )

    return {
        "success": not has_invalid,
        "warnings": warnings,
        "errors": errors,
        "data": {
            "length": length,
            "exceeds_max_length": exceeds_max,
            "has_invalid_chars": has_invalid,
            "invalid_chars": list(set(invalid_chars_found)),
        },
    }


def validate_headers(headers: list[str],
                     required_headers: list[str] | None = None) -> dict:
    """
    WHAT:
        Validates that a list of header strings contains all required
        headers. Case-insensitive comparison. Used for Excel COM reading
        to verify the selected range has the expected columns.

    WHY ADDED:
        R11: When reading from Excel via COM, the first row of the
        selection must contain "Doc Type" and "Doc No" headers. If
        headers are missing or named differently, throw an error so
        the user selects the correct range.

    CALLED BY:
        -> readers/excel_com_reader.py -> after reading first row

    EDGE CASES HANDLED:
        - None or empty headers list -> error
        - Headers with extra whitespace -> stripped before comparison
        - Case mismatch ("doc type" vs "Doc Type") -> handled
        - All required headers present -> success with column indices
        - Some missing -> error listing which headers are missing

    PARAMETERS:
        headers (list[str]): Header values from the first row of the
                             selected Excel range.
        required_headers (list[str] | None): Headers that must be present.
                         Defaults to ["Doc Type", "Doc No"] if None.

    RETURNS:
        dict: {
            "success": bool,
            "error": str | None,
            "data": {
                "header_positions": dict[str, int]
                    -- Maps each required header to its column index
            } | None
        }
    """
    if required_headers is None:
        required_headers = ["Doc Type", "Doc No"]

    if not headers or not isinstance(headers, list):
        return {
            "success": False,
            "error": "No headers found. The first row of the selected "
                     "range should contain column headers.",
            "data": None,
        }

    # Build lowercase lookup: lowercase header -> original index
    header_lower_map: dict[str, int] = {}
    for idx, header in enumerate(headers):
        if header is not None:
            cleaned = str(header).strip().lower()
            if cleaned:
                header_lower_map[cleaned] = idx

    # Check each required header
    missing = []
    found_positions: dict[str, int] = {}

    for req in required_headers:
        req_lower = req.strip().lower()
        if req_lower in header_lower_map:
            found_positions[req] = header_lower_map[req_lower]
        else:
            missing.append(req)

    if missing:
        missing_display = ", ".join(f"\"{h}\"" for h in missing)
        found_display = ", ".join(
            f"\"{str(h).strip()}\"" for h in headers
            if h is not None and str(h).strip()
        )
        return {
            "success": False,
            "error": (
                f"Missing required headers: {missing_display}. "
                f"Found headers: [{found_display}]. "
                f"Make sure the first row of your selection contains "
                f"the column headers."
            ),
            "data": None,
        }

    return {
        "success": True,
        "error": None,
        "data": {"header_positions": found_positions},
    }
