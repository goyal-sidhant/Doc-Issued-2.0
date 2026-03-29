"""
FILE: core/series_detector.py

PURPOSE: N4 — Automatic series detection engine. The "valves of the heart."
         Given a list of document number strings, this module automatically
         identifies series patterns — splitting numbers into fixed and
         sequence parts, recognizing FY year codes as fixed parts, and
         grouping documents into series.

         This replaces the old pattern_detector.py which was a user-facing
         button limited to single doc type / single series. The new engine
         runs automatically on any list of doc numbers and finds ALL series.

CONTAINS:
- detect_series()             -- Main entry point: list of strings -> SeriesGroups
- _split_into_parts()         -- Split one string into alternating text/numeric parts
- _is_year_like()             -- Check if a numeric string looks like a FY year code
- _find_sequence_index()      -- Identify which numeric part is the sequence
- _build_series_key()         -- Build series key from parts, replacing sequence with {SEQ}

DEPENDS ON:
- config/constants.py         -> FY_TWO_DIGIT_YEAR_MIN, FY_TWO_DIGIT_YEAR_MAX,
                                 FY_FOUR_DIGIT_YEAR_MIN, FY_FOUR_DIGIT_YEAR_MAX
- models/document.py          -> ParsedDocument
- models/series.py            -> SeriesGroup
- utils/format_helpers.py     -> clean_string()

USED BY:
- core/invoice_processor.py   -> Feeds doc numbers per doc type into detect_series()

CHANGE LOG:
| Date       | Change                                    | Why                              |
|------------|-------------------------------------------|----------------------------------|
| 28-03-2026 | Created -- auto series detection engine   | Phase 2A: Core Engine            |
| 28-03-2026 | Added FY pair detection for XX-YY pattern  | Bug: "26" in "25-26" misread as sequence |
"""

import re

from config.constants import (
    FY_TWO_DIGIT_YEAR_MIN,
    FY_TWO_DIGIT_YEAR_MAX,
    FY_FOUR_DIGIT_YEAR_MIN,
    FY_FOUR_DIGIT_YEAR_MAX,
)
from models.document import ParsedDocument
from models.series import SeriesGroup
from utils.format_helpers import clean_string


# Regex to split a string into alternating text and numeric parts.
# Each match is either a run of digits or a run of non-digits.
_SPLIT_PATTERN = re.compile(r"(\d+)")


def detect_series(doc_numbers: list[str]) -> dict:
    """
    WHAT:
        Main entry point for automatic series detection. Takes a list of
        raw document number strings, identifies series patterns, and returns
        SeriesGroup objects containing ParsedDocument instances.

        The algorithm:
        1. Clean and filter input (skip empty strings)
        2. Split each doc number into alternating text/numeric parts
        3. Group documents by their structural pattern (same number of
           parts, same text parts, same positions)
        4. Within each structural group, find which numeric part varies
           (the sequence), treating FY year codes as fixed
        5. Build series keys and create ParsedDocument + SeriesGroup objects

    WHY ADDED:
        N4 — The #1 priority. Without auto-detection, the multi-doc-type
        engine (N1) cannot work. The old tool required manual pattern
        entry which was error-prone and limited to one series at a time.

    CALLED BY:
        -> core/invoice_processor.py -> per doc type group

    EDGE CASES HANDLED:
        - Empty input list -> error
        - All empty strings -> error
        - Single document -> single series with one document
        - FY year codes in numbers ("24-25", "2024") -> treated as fixed
        - Natural number growth (67->109) -> one series, no padding forced
        - Multiple series in same list -> detected and separated
        - No identifiable sequence -> clear failure message
        - Documents with different structures -> separate groups

    ASSUMPTIONS:
        *** ASSUMPTION: The rightmost varying non-year numeric part is the
            sequence. In Indian invoice formats, the sequence is almost
            always the last numeric segment (e.g., GST/24-25/001 -> "001"
            is the sequence, "24" and "25" are year codes). This heuristic
            covers 99%+ of real-world formats. ***

    PARAMETERS:
        doc_numbers (list[str]): Raw document number strings. May contain
                                 empty strings, whitespace, duplicates.

    RETURNS:
        dict: {
            "success": bool,
            "error": str | None,
            "data": {
                "series_groups": list[SeriesGroup],
                "unrecognized": list[str]  -- strings that couldn't be grouped
            } | None
        }
    """
    if not doc_numbers or not isinstance(doc_numbers, list):
        return {
            "success": False,
            "error": "No document numbers provided",
            "data": None,
        }

    # --- Step 1: Clean and filter ---
    cleaned_docs = []
    for raw in doc_numbers:
        cleaned = clean_string(raw)
        if cleaned:
            cleaned_docs.append(cleaned)

    if not cleaned_docs:
        return {
            "success": False,
            "error": "All document numbers are empty after cleaning",
            "data": None,
        }

    # --- Step 2: Split each doc number into parts ---
    # Each entry: (original_string, parts_list)
    # parts_list = [("text", "GST/"), ("num", "24"), ("text", "-"), ...]
    parsed_entries = []
    for doc_str in cleaned_docs:
        parts = _split_into_parts(doc_str)
        parsed_entries.append((doc_str, parts))

    # --- Step 3: Group by structural signature ---
    # Structural signature = pattern of part types and text values
    # (only text parts contribute to signature, numeric parts are wildcarded)
    structure_groups = _group_by_structure(parsed_entries)

    # --- Step 4 & 5: Detect sequence and build series ---
    all_series_groups = []
    unrecognized = []

    for struct_key, entries in structure_groups.items():
        result = _detect_sequence_in_group(entries)
        if result["success"]:
            for series_group in result["data"]:
                all_series_groups.append(series_group)
        else:
            # If detection fails for a structural group, try to handle
            # gracefully: if only 1 document, create a single-doc series.
            # If multiple, mark as unrecognized.
            for original_str, parts in entries:
                if len(entries) == 1:
                    # Single document -> create a series with just this one
                    single_result = _make_single_doc_series(original_str, parts)
                    if single_result:
                        all_series_groups.append(single_result)
                    else:
                        unrecognized.append(original_str)
                else:
                    unrecognized.append(original_str)

    if not all_series_groups and not unrecognized:
        return {
            "success": False,
            "error": "Couldn't identify a series pattern in this data",
            "data": None,
        }

    if not all_series_groups and unrecognized:
        return {
            "success": False,
            "error": (
                "Couldn't identify a series pattern in this data. "
                f"{len(unrecognized)} document(s) could not be grouped."
            ),
            "data": {"series_groups": [], "unrecognized": unrecognized},
        }

    return {
        "success": True,
        "error": None,
        "data": {
            "series_groups": all_series_groups,
            "unrecognized": unrecognized,
        },
    }


# ---------------------------------------------------------------------------
# Internal: Split into parts
# ---------------------------------------------------------------------------


def _split_into_parts(doc_number: str) -> list[tuple[str, str]]:
    """
    WHAT:
        Splits a document number into alternating text and numeric parts.
        E.g., "GST/24-25/0042" -> [("text","GST/"), ("num","24"),
        ("text","-"), ("num","25"), ("text","/"), ("num","0042")]

    CALLED BY:
        -> detect_series() -> for each document number

    PARAMETERS:
        doc_number (str): A single document number string.

    RETURNS:
        list[tuple[str, str]]: List of (type, value) tuples where type
        is "text" or "num".
    """
    parts = []
    # re.split with capturing group keeps the delimiters
    tokens = _SPLIT_PATTERN.split(doc_number)

    for i, token in enumerate(tokens):
        if not token:
            continue
        if i % 2 == 1:
            # Odd indices are the captured numeric groups
            parts.append(("num", token))
        else:
            # Even indices are the text between numbers
            parts.append(("text", token))

    return parts


# ---------------------------------------------------------------------------
# Internal: Year-like detection
# ---------------------------------------------------------------------------


def _detect_fy_pair_indices(
    entries: list[tuple[str, list[tuple[str, str]]]]
) -> set[int]:
    """
    WHAT:
        Scans all entries in a structural group and identifies indices that
        form Financial Year pairs: num(XX) text("-") num(YY) where both are
        2-digit year-like values and YY = XX + 1. E.g., "25-26", "24-25".

        Both indices of such pairs are returned — neither should ever be
        treated as a sequence candidate.

    WHY ADDED:
        Bug fix: Without this, "25" and "26" in "25-26" are treated as
        independent year-like numbers. When data crosses FY boundaries
        (e.g., some invoices "24-25", others "25-26"), both positions vary
        and Strategy 2 in _find_sequence_index() could pick the second
        half ("26") as the sequence.

        With FY pair detection, both halves are locked as fixed FY parts,
        regardless of whether they vary across entries.

    CALLED BY:
        -> _detect_sequence_in_group()
        -> _make_single_doc_series()

    EDGE CASES HANDLED:
        - Only triggers for 2-digit year codes, not 4-digit
        - Must have exactly "-" as separator (not "/" or other text)
        - YY must equal XX + 1 for EVERY entry, not just some
        - If any entry breaks the XX+1 rule, that position pair is NOT
          treated as a FY pair (conservative — avoids false positives)

    PARAMETERS:
        entries: List of (original_string, parts_list) tuples, all sharing
                 the same structural signature.

    RETURNS:
        set[int]: Indices that are part of FY pairs. May be empty if no
                  FY pairs are found.
    """
    if not entries:
        return set()

    # Use the first entry to find candidate positions:
    # Look for patterns: num at index i, text "-" at index i+1, num at index i+2
    sample_parts = entries[0][1]
    candidate_pairs = []

    for i in range(len(sample_parts) - 2):
        part_a_type, _ = sample_parts[i]
        part_sep_type, part_sep_value = sample_parts[i + 1]
        part_b_type, _ = sample_parts[i + 2]

        if (part_a_type == "num"
                and part_sep_type == "text"
                and part_sep_value == "-"
                and part_b_type == "num"):
            candidate_pairs.append((i, i + 2))

    if not candidate_pairs:
        return set()

    # Validate each candidate pair across ALL entries:
    # Both values must be 2-digit year-like AND second = first + 1
    fy_pair_indices = set()

    for idx_a, idx_b in candidate_pairs:
        is_valid_pair = True

        for _, parts in entries:
            if idx_a >= len(parts) or idx_b >= len(parts):
                is_valid_pair = False
                break

            val_a = parts[idx_a][1]
            val_b = parts[idx_b][1]

            # Both must be exactly 2 digits
            if len(val_a) != 2 or len(val_b) != 2:
                is_valid_pair = False
                break

            if not val_a.isdigit() or not val_b.isdigit():
                is_valid_pair = False
                break

            num_a = int(val_a)
            num_b = int(val_b)

            # Both must be in the 2-digit year range
            if not (FY_TWO_DIGIT_YEAR_MIN <= num_a <= FY_TWO_DIGIT_YEAR_MAX):
                is_valid_pair = False
                break

            if not (FY_TWO_DIGIT_YEAR_MIN <= num_b <= FY_TWO_DIGIT_YEAR_MAX):
                is_valid_pair = False
                break

            # Second must equal first + 1 (FY pair: 24-25, 25-26, etc.)
            if num_b != num_a + 1:
                is_valid_pair = False
                break

        if is_valid_pair:
            fy_pair_indices.add(idx_a)
            fy_pair_indices.add(idx_b)

    return fy_pair_indices


def _is_year_like(numeric_str: str) -> bool:
    """
    WHAT:
        Checks if a numeric string looks like a Financial Year code.
        Used to prevent year codes from being identified as sequences.

        Year-like patterns:
        - 2-digit: "00" through "50" (covers FY 2000-2050)
        - 4-digit: "1900" through "2100" (full year values)

    WHY ADDED:
        R8: Invoice numbers like "GST/24-25/001" contain "24" and "25"
        which are year codes, not sequences. Without this check, the
        detector might identify "24" as the sequence part.

    CALLED BY:
        -> _find_sequence_index() -> to exclude year-like parts

    PARAMETERS:
        numeric_str (str): A numeric string extracted from a doc number.

    RETURNS:
        bool: True if this looks like a year code.
    """
    if not numeric_str or not numeric_str.isdigit():
        return False

    num_val = int(numeric_str)
    str_len = len(numeric_str)

    # 2-digit year codes: "00" through "50"
    # Must be exactly 2 characters (to avoid matching single digits
    # or longer numbers that happen to be in range)
    if str_len == 2 and FY_TWO_DIGIT_YEAR_MIN <= num_val <= FY_TWO_DIGIT_YEAR_MAX:
        return True

    # 4-digit year values: 1900 through 2100
    if str_len == 4 and FY_FOUR_DIGIT_YEAR_MIN <= num_val <= FY_FOUR_DIGIT_YEAR_MAX:
        return True

    return False


# ---------------------------------------------------------------------------
# Internal: Group by structure
# ---------------------------------------------------------------------------


def _group_by_structure(
    parsed_entries: list[tuple[str, list[tuple[str, str]]]]
) -> dict[str, list[tuple[str, list[tuple[str, str]]]]]:
    """
    WHAT:
        Groups parsed entries by their structural signature. Documents
        with the same pattern of text/numeric parts (same number of parts,
        same text values, same positions) are grouped together.

        E.g., "GST/24-25/001" and "GST/24-25/002" have the same structure:
        text-num-text-num-text-num. "CN/001" has a different structure.

    CALLED BY:
        -> detect_series()

    PARAMETERS:
        parsed_entries: List of (original_string, parts_list) tuples.

    RETURNS:
        dict: structure_key -> list of (original_string, parts_list) entries.
    """
    groups: dict[str, list[tuple[str, list[tuple[str, str]]]]] = {}

    for original_str, parts in parsed_entries:
        # Build a structural key from the types and text values.
        # Numeric values are replaced with a placeholder.
        key_components = []
        for part_type, part_value in parts:
            if part_type == "text":
                key_components.append(f"T:{part_value}")
            else:
                key_components.append("N")
        struct_key = "|".join(key_components)

        if struct_key not in groups:
            groups[struct_key] = []
        groups[struct_key].append((original_str, parts))

    return groups


# ---------------------------------------------------------------------------
# Internal: Detect sequence within a structural group
# ---------------------------------------------------------------------------


def _detect_sequence_in_group(
    entries: list[tuple[str, list[tuple[str, str]]]]
) -> dict:
    """
    WHAT:
        Given a group of entries with the same structure, finds which
        numeric part is the sequence (the part that varies). Handles
        FY year codes as fixed parts. Supports multiple series within
        the same structural group (when non-sequence numeric parts differ).

    CALLED BY:
        -> detect_series()

    RETURNS:
        dict: {"success": bool, "data": list[SeriesGroup] | None}
    """
    if not entries:
        return {"success": False, "data": None}

    # Single entry = single document series
    if len(entries) == 1:
        original_str, parts = entries[0]
        series = _make_single_doc_series(original_str, parts)
        if series:
            return {"success": True, "data": [series]}
        return {"success": False, "data": None}

    # Get the indices of numeric parts
    sample_parts = entries[0][1]
    num_indices = [i for i, (ptype, _) in enumerate(sample_parts) if ptype == "num"]

    if not num_indices:
        # No numeric parts at all -> can't identify a sequence
        return {"success": False, "data": None}

    # --- Collect values at each numeric position across all entries ---
    # For each numeric index, collect the set of values
    num_values: dict[int, list[str]] = {idx: [] for idx in num_indices}
    for _, parts in entries:
        for idx in num_indices:
            if idx < len(parts):
                num_values[idx].append(parts[idx][1])

    # --- Detect FY pairs (e.g., "25-26") ---
    # FY pair indices are NEVER sequence candidates, even in fallback.
    # This prevents "26" in "25-26" from being mistaken for a sequence.
    fy_pair_indices = _detect_fy_pair_indices(entries)

    # --- Classify each numeric position ---
    # A position is "varying" if it has more than one unique value
    # A position is "year-like" if ALL its values are year-like
    varying_indices = []
    year_like_indices = set()
    fixed_indices = []

    for idx in num_indices:
        values = num_values[idx]
        unique_values = set(values)

        # Check if ALL values at this position are year-like
        all_year_like = all(_is_year_like(v) for v in values)
        if all_year_like:
            year_like_indices.add(idx)

        if len(unique_values) > 1:
            varying_indices.append(idx)
        else:
            fixed_indices.append(idx)

    # --- Identify the sequence index ---
    # The sequence is the rightmost varying non-year numeric part.
    # If no such part exists, try the rightmost varying part (even if
    # year-like — maybe it's actually a sequence that happens to be
    # in year range). FY pair indices are excluded from ALL strategies.
    sequence_idx = _find_sequence_index(varying_indices, year_like_indices,
                                        num_values, fy_pair_indices)

    if sequence_idx is None:
        # All numeric parts are the same across all entries.
        # This means all documents are identical (or differ only in
        # text parts, which shouldn't happen within a structural group).
        return {"success": False, "data": None}

    # --- Build series key and group ---
    # The series key uses actual values for all fixed/year numeric parts,
    # and {SEQ} for the sequence part. Non-sequence varying parts that
    # aren't the sequence become part of the key (creating sub-series).
    series_map: dict[str, SeriesGroup] = {}

    for original_str, parts in entries:
        seq_value = parts[sequence_idx][1] if sequence_idx < len(parts) else ""
        seq_number = int(seq_value) if seq_value.isdigit() else 0

        # Build series key
        key_parts = []
        for i, (ptype, pvalue) in enumerate(parts):
            if i == sequence_idx:
                key_parts.append("{SEQ}")
            else:
                key_parts.append(pvalue)
        series_key = "".join(key_parts)

        # Create ParsedDocument
        doc = ParsedDocument(
            original_string=original_str,
            sequence_number=seq_number,
            sequence_str=seq_value,
            series_key=series_key,
        )

        if series_key not in series_map:
            series_map[series_key] = SeriesGroup(
                series_key=series_key,
                documents=[],
            )
        series_map[series_key].documents.append(doc)

    return {"success": True, "data": list(series_map.values())}


def _find_sequence_index(
    varying_indices: list[int],
    year_like_indices: set[int],
    num_values: dict[int, list[str]],
    fy_pair_indices: set[int] | None = None,
) -> int | None:
    """
    WHAT:
        From the varying numeric indices, picks the one most likely to be
        the sequence. Strategy:
        1. Prefer the rightmost varying index that is NOT year-like and
           NOT part of a FY pair.
        2. If all varying indices are year-like, pick the one with the
           widest numeric range (most likely to be a sequence despite
           being in year range) — but NEVER pick a FY pair index.
        3. If nothing varies (or all varying are FY pairs), return None.

    WHY ADDED:
        The core heuristic that powers series detection. In Indian invoice
        formats, the sequence is almost always the last (rightmost) numeric
        part. Year codes (24, 25, 2024) tend to be earlier in the number.

    CALLED BY:
        -> _detect_sequence_in_group()

    PARAMETERS:
        varying_indices: Indices of numeric parts that vary across entries.
        year_like_indices: Indices flagged as year-like.
        num_values: All values at each numeric index.
        fy_pair_indices: Indices that are part of FY pairs (e.g., both
                         positions in "25-26"). These are NEVER eligible
                         as sequence, even in Strategy 2 fallback.

    RETURNS:
        int | None: The index of the sequence part, or None.
    """
    if not varying_indices:
        return None

    if fy_pair_indices is None:
        fy_pair_indices = set()

    # Strategy 1: Rightmost non-year, non-FY-pair varying index
    non_year_varying = [
        idx for idx in varying_indices
        if idx not in year_like_indices and idx not in fy_pair_indices
    ]
    if non_year_varying:
        return non_year_varying[-1]

    # Strategy 2: All varying are year-like. Pick the one with
    # the widest numeric range (most likely a real sequence).
    # FY pair indices are excluded — they are NEVER sequences.
    best_idx = None
    best_range = -1
    for idx in varying_indices:
        # FY pair members are locked as fixed — skip them entirely
        if idx in fy_pair_indices:
            continue
        values = num_values[idx]
        int_values = [int(v) for v in values if v.isdigit()]
        if int_values:
            value_range = max(int_values) - min(int_values)
            if value_range > best_range:
                best_range = value_range
                best_idx = idx

    return best_idx


# ---------------------------------------------------------------------------
# Internal: Single document series
# ---------------------------------------------------------------------------


def _make_single_doc_series(
    original_str: str, parts: list[tuple[str, str]]
) -> SeriesGroup | None:
    """
    WHAT:
        Creates a SeriesGroup for a single document. Finds the rightmost
        non-year, non-FY-pair numeric part as the sequence. If no numeric
        part exists, returns None.

    CALLED BY:
        -> detect_series() -> for single-document groups
        -> _detect_sequence_in_group() -> for single entries

    PARAMETERS:
        original_str: The original document number string.
        parts: The split parts of the document number.

    RETURNS:
        SeriesGroup | None: A single-document series, or None if no
        numeric part can serve as a sequence.
    """
    num_indices = [i for i, (ptype, _) in enumerate(parts) if ptype == "num"]
    if not num_indices:
        return None

    # Detect FY pairs within this single document's parts
    # Wrap in a list to reuse _detect_fy_pair_indices()
    fy_pair_indices = _detect_fy_pair_indices([(original_str, parts)])

    # Pick rightmost non-year, non-FY-pair numeric part as sequence
    seq_idx = None
    for idx in reversed(num_indices):
        if idx in fy_pair_indices:
            continue
        if not _is_year_like(parts[idx][1]):
            seq_idx = idx
            break

    # If all non-FY-pair parts are year-like, use rightmost non-FY-pair
    if seq_idx is None:
        for idx in reversed(num_indices):
            if idx not in fy_pair_indices:
                seq_idx = idx
                break

    # If ALL numeric parts are FY pairs, use the rightmost one as last resort
    if seq_idx is None:
        seq_idx = num_indices[-1]

    seq_value = parts[seq_idx][1]
    seq_number = int(seq_value) if seq_value.isdigit() else 0

    # Build series key
    key_parts = []
    for i, (ptype, pvalue) in enumerate(parts):
        if i == seq_idx:
            key_parts.append("{SEQ}")
        else:
            key_parts.append(pvalue)
    series_key = "".join(key_parts)

    doc = ParsedDocument(
        original_string=original_str,
        sequence_number=seq_number,
        sequence_str=seq_value,
        series_key=series_key,
    )

    return SeriesGroup(
        series_key=series_key,
        documents=[doc],
    )
