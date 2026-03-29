"""
FILE: utils/format_helpers.py

PURPOSE: String cleaning, padding display, and number formatting helpers.
         These are small, reusable functions used across the processing
         pipeline to normalize input and format output.

CONTAINS:
- clean_string()              -- Strip whitespace, normalize to string
- pad_number()                -- Zero-fill a number to a given width
- format_missing_numbers()    -- Format missing number list (padded or plain)
- normalize_line_endings()    -- CRLF/CR -> LF normalization

DEPENDS ON:
- Nothing (leaf module — no imports from this project)

USED BY:
- core/series_detector.py     -> clean_string() on raw input
- core/series_analyzer.py     -> pad_number(), format_missing_numbers()
- core/invoice_processor.py   -> clean_string() on doc type/doc no values
- readers/paste_reader.py     -> normalize_line_endings()

CHANGE LOG:
| Date       | Change                                    | Why                              |
|------------|-------------------------------------------|----------------------------------|
| 28-03-2026 | Created -- cleaning, padding, formatting  | Phase 1E: Foundation             |
"""


def clean_string(text: object) -> str:
    """
    WHAT:
        Strips leading/trailing whitespace and converts to string.
        Returns empty string for None input.

    WHY ADDED:
        Input data from Excel COM or paste may have extra whitespace,
        None values, or non-string types (floats from Excel). This
        function normalizes all of that into a clean string.

    CALLED BY:
        -> core/invoice_processor.py -> cleaning doc type and doc no values
        -> core/series_detector.py -> cleaning raw invoice numbers
        -> readers/paste_reader.py -> cleaning pasted lines

    EDGE CASES HANDLED:
        - None -> ""
        - Non-string (int, float) -> converted to string first
        - Leading/trailing whitespace -> stripped
        - Float ending in .0 from Excel -> converted as-is (e.g., "42.0")
          Callers handle float-to-int conversion if needed.

    PARAMETERS:
        text (object): Any value to clean. Typically str, but handles
                       None, int, float gracefully.

    RETURNS:
        str: Cleaned string, or empty string if input is None.
    """
    if text is None:
        return ""
    return str(text).strip()


def pad_number(number: int, width: int) -> str:
    """
    WHAT:
        Zero-fills an integer to the specified width.
        E.g., pad_number(42, 4) -> "0042".

    WHY ADDED:
        Missing invoice numbers in padded series need to be displayed
        with leading zeros matching the series padding width. E.g.,
        if the series uses "0001" format, missing number 3 should
        display as "0003", not "3".

    CALLED BY:
        -> core/series_analyzer.py -> formatting missing numbers

    PARAMETERS:
        number (int): The number to pad.
        width (int): The desired string width (total characters).

    RETURNS:
        str: Zero-filled string. If the number has more digits than
             width, returns the full number (no truncation).
    """
    return str(number).zfill(width)


def format_missing_numbers(missing: list[int], is_padded: bool,
                           pad_width: int = 0) -> list[str]:
    """
    WHAT:
        Converts a list of missing sequence numbers into display strings.
        If the series is padded, zero-fills each number. Otherwise,
        returns plain integers as strings.

    WHY ADDED:
        The missing numbers list in SeriesAnalysis needs formatted strings
        for display. Padded series show "003", "004"; unpadded show "3", "4".

    CALLED BY:
        -> core/series_analyzer.py -> after computing missing numbers

    PARAMETERS:
        missing (list[int]): Missing sequence numbers (integers).
        is_padded (bool): Whether the series uses zero-padding.
        pad_width (int): Width for zero-filling (only used if is_padded).

    RETURNS:
        list[str]: Formatted missing number strings.
    """
    if is_padded and pad_width > 0:
        return [pad_number(n, pad_width) for n in missing]
    return [str(n) for n in missing]


def normalize_line_endings(text: str) -> str:
    """
    WHAT:
        Normalizes all line endings to Unix-style LF (\\n).
        Handles Windows CRLF (\\r\\n) and old Mac CR (\\r).

    WHY ADDED:
        Pasted text may come from different sources with different line
        endings. Normalizing to LF simplifies all downstream splitting.
        The original tool did this correctly (R2 in audit).

    CALLED BY:
        -> readers/paste_reader.py -> first step of paste processing

    PARAMETERS:
        text (str): Raw text that may contain mixed line endings.

    RETURNS:
        str: Text with all line endings normalized to \\n.
    """
    # Order matters: replace CRLF first, then lone CR
    return text.replace("\r\n", "\n").replace("\r", "\n")
