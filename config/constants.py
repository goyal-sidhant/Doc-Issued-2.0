"""
FILE: config/constants.py

PURPOSE: All fixed values used across the project — Rule 46 CGST Rules 2017
         limits, padding thresholds, financial year boundaries, and allowed
         character sets. No value that might change or needs explanation should
         be hardcoded in logic files — it belongs here.

CONTAINS:
- RULE_46_MAX_LENGTH        — Maximum invoice number length per Rule 46(b)
- RULE_46_ALLOWED_CHARS     — Regex pattern for allowed characters
- RULE_46_ALLOWED_CHARS_SET — Set of individual allowed characters
- PADDING_MAJORITY_THRESHOLD — Fraction of sequences starting with '0' to
                               consider the series padded
- FY_START_MONTH            — April (month 4) — start of Indian Financial Year
- FY_YEAR_MIN / FY_YEAR_MAX — Valid year range for tax periods
- TAX_PERIOD_LENGTH         — Expected length of MMYYYY string
- ADVANCE_ADJUSTED_DOCTYPE  — Doc Type value that should be silently skipped

DEPENDS ON:
- Nothing (leaf module — no imports from this project)

USED BY:
- utils/validators.py       → RULE_46_MAX_LENGTH, RULE_46_ALLOWED_CHARS
- utils/fy_helpers.py        → FY_START_MONTH, FY_YEAR_MIN, FY_YEAR_MAX
- core/series_analyzer.py    → PADDING_MAJORITY_THRESHOLD
- core/invoice_processor.py  → ADVANCE_ADJUSTED_DOCTYPE

CHANGE LOG:
| Date       | Change                                    | Why                              |
|------------|-------------------------------------------|----------------------------------|
| 27-03-2026 | Created — all Rule 46, FY, padding consts | Phase 1A: Foundation             |
"""

# ---------------------------------------------------------------------------
# Rule 46(b) CGST Rules 2017 — Invoice Serial Number Compliance
# ---------------------------------------------------------------------------

# LEGAL(Rule 46(b) CGST Rules 2017): Invoice serial numbers must not
# exceed 16 characters. The app warns but does NOT block processing
# when this is exceeded — real-world client data sometimes violates it.
RULE_46_MAX_LENGTH: int = 16

# LEGAL(Rule 46(b) CGST Rules 2017): Allowed characters in invoice
# serial numbers are alphabets (A-Z, a-z), numerals (0-9), hyphen (-),
# and forward slash (/) only.
# This regex matches a SINGLE character that is NOT allowed.
RULE_46_ALLOWED_CHARS_PATTERN: str = r"[^A-Za-z0-9\-/]"

# Same rule as a set — for quick membership checks without regex
RULE_46_ALLOWED_CHARS_DESCRIPTION: str = (
    "Alphabets (A-Z, a-z), numerals (0-9), hyphen (-), and slash (/) only"
)

# ---------------------------------------------------------------------------
# Padding Detection
# ---------------------------------------------------------------------------

# If more than this fraction of sequences in a series start with '0',
# the series is treated as padded (zero-filled).
# Decided in Session 1, Q3: majority-rule, not strict ALL.
# 0.5 means >50% must start with '0' for the series to be padded.
PADDING_MAJORITY_THRESHOLD: float = 0.5

# ---------------------------------------------------------------------------
# Indian Financial Year (April–March)
# ---------------------------------------------------------------------------

# Indian Financial Year starts in April (month 4).
# R8: Core FY rules — April starts new FY, statutory, no interpretation.
FY_START_MONTH: int = 4

# Valid year range for tax periods. Outside this range = invalid input.
FY_YEAR_MIN: int = 2000
FY_YEAR_MAX: int = 2100

# Expected length of tax period string in MMYYYY format (e.g., "042024")
TAX_PERIOD_LENGTH: int = 6

# ---------------------------------------------------------------------------
# Document Type Skip Rules
# ---------------------------------------------------------------------------

# R12: "Advance Adjusted" → SKIP entirely. Does not go into Table 13.
# Decided in Session 1, Q1: silently skip, no error, no warning.
ADVANCE_ADJUSTED_DOCTYPE: str = "Advance Adjusted"

# ---------------------------------------------------------------------------
# FY Pattern Detection — Year-Like Number Ranges
# ---------------------------------------------------------------------------

# When the auto-detection engine (N4) encounters numeric parts in
# invoice numbers, numbers in these ranges are likely year codes
# (e.g., "24" for 2024, "2024" for full year) and should be treated
# as fixed parts of the pattern, not as sequences.

# 2-digit year codes: "00" through "50" (covers 2000–2050)
FY_TWO_DIGIT_YEAR_MIN: int = 0
FY_TWO_DIGIT_YEAR_MAX: int = 50

# 4-digit year values: 1900 through 2100
FY_FOUR_DIGIT_YEAR_MIN: int = 1900
FY_FOUR_DIGIT_YEAR_MAX: int = 2100

# ---------------------------------------------------------------------------
# Excel Reading — Empty Row Cutoff
# ---------------------------------------------------------------------------

# When the user selects full columns (e.g., D:F), Excel reports 1,048,576
# rows. We stop reading after this many consecutive empty rows to avoid
# iterating through a million empty cells. 100 gives enough safety margin
# for any real-world data gaps (e.g., a few blank rows between sections).
EXCEL_EMPTY_ROW_CUTOFF: int = 100
