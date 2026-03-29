"""
FILE: core/pattern_parser.py

PURPOSE: Hidden fallback pattern parser. Converts user-friendly invoice number
         notation using [NNN] (sequence marker) and * (wildcard) into a compiled
         regular expression that can match real invoice numbers and extract
         the sequence part.

         This is NOT the primary method — auto series detection (N4, in
         series_detector.py) handles most cases automatically. This parser
         is only used when auto-detection fails and the user manually enters
         a pattern.

CONTAINS:
- parse_pattern()     — Main entry: pattern string → compiled regex + metadata
- extract_sequence()  — Apply a parsed pattern to a doc number, extract sequence
- _build_parts()      — Split pattern into typed parts (fixed/wildcard/sequence)
- _build_regex()      — Convert parts list into anchored regex string

DEPENDS ON:
- config/constants.py → RULE_46_MAX_LENGTH (for validation context only)

USED BY:
- gui/input_panel.py  → manual pattern fallback (hidden, only if auto-detect fails)

CHANGE LOG:
| Date       | Change                                    | Why                              |
|------------|-------------------------------------------|----------------------------------|
| 28-03-2026 | Created — F1 rebuild, hidden fallback     | Phase 2D: Pattern parser         |
"""

import re

# ---------------------------------------------------------------------------
# Pattern notation constants
# ---------------------------------------------------------------------------

# Regex to find sequence markers: [NNN] where NNN is one or more digits.
# The digits inside the brackets define the minimum display width (padding).
# E.g., [001] means sequence numbers are zero-padded to 3 digits.
_SEQUENCE_MARKER_RE = re.compile(r"\[(\d+)\]")

# Regex to find wildcard markers: a literal asterisk *
# Wildcards match zero or more characters (non-greedy) in the doc number.
_WILDCARD_MARKER_RE = re.compile(r"\*")


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def parse_pattern(pattern: str) -> dict:
    """
    WHAT:
        Parses a user-entered pattern string into a compiled regex and
        metadata. The pattern uses [NNN] for the sequence part and * for
        wildcards. Fixed text is matched literally.

        Example: "GST/*/[001]" → regex that matches "GST/24-25/042"
        and extracts sequence_number=42, sequence_str="042".

    WHY ADDED:
        When auto-detection (N4) cannot identify a series pattern from
        the data, the user needs a manual fallback to specify the pattern
        themselves. This was the original tool's primary method (F1 from
        audit); in the rebuild it's demoted to hidden fallback.

    CALLED BY:
        → gui/input_panel.py → manual pattern entry (hidden by default)

    CALLS:
        → _build_parts() → splits pattern into typed part tuples
        → _build_regex() → converts parts into anchored regex

    EDGE CASES HANDLED:
        - None or empty pattern → error "Pattern is empty"
        - Whitespace-only pattern → stripped, then treated as empty
        - No [NNN] marker → error with example
        - Multiple [NNN] markers → error "exactly one sequence marker"
        - Non-numeric content in brackets → not matched by regex, so
          treated as "no sequence marker found"
        - Adjacent wildcards (**) → each becomes its own .*? group;
          technically works but one will capture empty string (low severity)
        - Pattern with only [NNN], no fixed text → valid, matches pure numbers

    ASSUMPTIONS:
        *** ASSUMPTION: Exactly one sequence marker per pattern. Multiple
            sequence markers would require tracking multiple varying parts,
            which is beyond the scope of manual fallback. If a user has
            multi-sequence numbers, they should use auto-detection instead.
            Decided in original design, carried forward per audit. ***

    PARAMETERS:
        pattern (str): User-entered pattern using [NNN] and * notation.
                       E.g., "GST/*/[001]", "INV/[0001]", "[1]"

    RETURNS:
        dict: {
            "success": bool,
            "error": str or None,
            "data": {
                "parts": list of tuples — (type, value) where type is
                         "fixed", "wildcard", or "sequence",
                "regex": compiled re.Pattern object,
                "regex_string": str — the raw regex string (for debugging),
                "wildcard_count": int — number of * markers found,
                "sequence_length": int — number of digits in [NNN] marker
                                         (defines padding width)
            } or None
        }
    """
    # --- Input validation ---
    if pattern is None or str(pattern).strip() == "":
        return {
            "success": False,
            "error": "Pattern is empty. Enter a pattern like GST/*/[001] where "
                     "[001] marks the sequence number and * matches any text.",
            "data": None,
        }

    pattern = str(pattern).strip()

    # --- Build parts ---
    parts_result = _build_parts(pattern)
    if not parts_result["success"]:
        return parts_result

    parts = parts_result["data"]["parts"]
    sequence_length = parts_result["data"]["sequence_length"]
    wildcard_count = parts_result["data"]["wildcard_count"]

    # --- Build regex ---
    regex_string = _build_regex(parts)

    try:
        compiled_regex = re.compile(regex_string)
    except re.error as regex_err:
        return {
            "success": False,
            "error": f"Pattern produced an invalid regex: {regex_err}",
            "data": None,
        }

    return {
        "success": True,
        "error": None,
        "data": {
            "parts": parts,
            "regex": compiled_regex,
            "regex_string": regex_string,
            "wildcard_count": wildcard_count,
            "sequence_length": sequence_length,
        },
    }


def extract_sequence(compiled_regex: "re.Pattern", doc_number: str) -> dict:
    """
    WHAT:
        Applies a compiled pattern regex to a document number and extracts
        the sequence part. Returns the sequence as both int and string
        (preserving leading zeros).

    WHY ADDED:
        After parsing a pattern, we need to apply it to actual document
        numbers to extract the sequence for gap analysis.

    CALLED BY:
        → core/series_detector.py → fallback path when auto-detect fails
        → gui/input_panel.py → preview/validation of manual pattern

    EDGE CASES HANDLED:
        - Doc number doesn't match pattern → error with clear message
        - None or empty doc number → error
        - Sequence part is "000" → valid, sequence_number=0

    PARAMETERS:
        compiled_regex (re.Pattern): The regex from parse_pattern().
        doc_number (str): The actual document number to match.

    RETURNS:
        dict: {
            "success": bool,
            "error": str or None,
            "data": {
                "sequence_number": int,
                "sequence_str": str — original captured string with zeros
            } or None
        }
    """
    if doc_number is None or str(doc_number).strip() == "":
        return {
            "success": False,
            "error": "Document number is empty.",
            "data": None,
        }

    doc_number = str(doc_number).strip()
    match = compiled_regex.match(doc_number)

    if not match:
        return {
            "success": False,
            "error": f"Document number '{doc_number}' does not match the pattern.",
            "data": None,
        }

    sequence_str = match.group("seq")

    return {
        "success": True,
        "error": None,
        "data": {
            "sequence_number": int(sequence_str),
            "sequence_str": sequence_str,
        },
    }


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _build_parts(pattern: str) -> dict:
    """
    WHAT:
        Splits a pattern string into a list of typed parts:
        - ("fixed", "GST/") — literal text, matched exactly
        - ("wildcard", "*") — matches any text (non-greedy)
        - ("sequence", "001") — the sequence marker, digits define padding

    CALLED BY:
        → parse_pattern() → first step of parsing

    PARAMETERS:
        pattern (str): The cleaned pattern string (already stripped).

    RETURNS:
        dict: Standard result dict. data.parts is the list of tuples,
              data.sequence_length is the digit count from [NNN],
              data.wildcard_count is the number of * found.
    """
    # Find all sequence markers [NNN]
    sequence_matches = list(_SEQUENCE_MARKER_RE.finditer(pattern))

    if len(sequence_matches) == 0:
        return {
            "success": False,
            "error": "No sequence marker found. Use [NNN] to mark the sequence "
                     "number part. Example: GST/24-25/[001] where [001] is the "
                     "changing number.",
            "data": None,
        }

    if len(sequence_matches) > 1:
        return {
            "success": False,
            "error": f"Found {len(sequence_matches)} sequence markers — exactly "
                     "one [NNN] is allowed per pattern. Mark only the part that "
                     "changes (the invoice number sequence).",
            "data": None,
        }

    # Extract sequence info
    seq_match = sequence_matches[0]
    sequence_content = seq_match.group(1)  # The digits inside [NNN]
    sequence_length = len(sequence_content)

    # Now split the pattern into parts by walking through it
    # We need to handle both [NNN] and * markers in order of appearance
    parts = []
    position = 0

    # Collect all markers (sequence and wildcards) with their positions
    markers = []

    # Add the single sequence marker
    markers.append({
        "type": "sequence",
        "value": sequence_content,
        "start": seq_match.start(),
        "end": seq_match.end(),
    })

    # Add all wildcard markers
    wildcard_matches = list(_WILDCARD_MARKER_RE.finditer(pattern))

    # EDGE CASE: Wildcard * inside a [NNN] bracket — this shouldn't happen
    # because _SEQUENCE_MARKER_RE only matches digits, but guard anyway.
    for wm in wildcard_matches:
        # Skip wildcards that fall inside the sequence marker brackets
        if seq_match.start() <= wm.start() < seq_match.end():
            continue
        markers.append({
            "type": "wildcard",
            "value": "*",
            "start": wm.start(),
            "end": wm.end(),
        })

    # Sort markers by position
    markers.sort(key=lambda m: m["start"])

    wildcard_count = sum(1 for m in markers if m["type"] == "wildcard")

    # Walk through pattern, collecting fixed text between markers
    for marker in markers:
        # Fixed text before this marker
        if position < marker["start"]:
            fixed_text = pattern[position:marker["start"]]
            parts.append(("fixed", fixed_text))

        # The marker itself
        parts.append((marker["type"], marker["value"]))
        position = marker["end"]

    # Fixed text after the last marker
    if position < len(pattern):
        fixed_text = pattern[position:]
        parts.append(("fixed", fixed_text))

    return {
        "success": True,
        "error": None,
        "data": {
            "parts": parts,
            "sequence_length": sequence_length,
            "wildcard_count": wildcard_count,
        },
    }


def _build_regex(parts: list) -> str:
    """
    WHAT:
        Converts a list of typed parts into an anchored regex string.
        - Fixed parts → re.escape(value) (literal match)
        - Wildcard parts → (?P<wcN>.*?) (non-greedy match, named group)
        - Sequence part → (?P<seq>\\d+) (one or more digits, named group)

        The regex is anchored with ^ and $ so it matches the full string.

    WHY ADDED:
        Regex construction is separated from part-splitting so each step
        can be tested independently and the regex logic is in one place.

    CALLED BY:
        → parse_pattern() → second step of parsing

    ASSUMPTIONS:
        *** ASSUMPTION: Wildcards use non-greedy .*? (not greedy .*).
            This is deliberate — greedy matching would cause wildcards
            to consume digit characters that belong to the sequence.
            Verified correct in audit: greedy .+? stripped leading digits.
            Do NOT change to greedy. ***

    PARAMETERS:
        parts (list): List of (type, value) tuples from _build_parts().

    RETURNS:
        str: Anchored regex string like "^GST/(?P<wc0>.*?)/(?P<seq>\\d+)$"
    """
    regex_fragments = []
    wildcard_index = 0

    for part_type, part_value in parts:
        if part_type == "fixed":
            # Literal text — escape regex special characters
            regex_fragments.append(re.escape(part_value))

        elif part_type == "wildcard":
            # Non-greedy wildcard — matches zero or more of any character
            regex_fragments.append(f"(?P<wc{wildcard_index}>.*?)")
            wildcard_index += 1

        elif part_type == "sequence":
            # Sequence marker — matches one or more digits
            regex_fragments.append(r"(?P<seq>\d+)")

    # Anchor to full string
    return "^" + "".join(regex_fragments) + "$"
