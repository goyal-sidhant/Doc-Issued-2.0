"""
FILE: core/invoice_processor.py

PURPOSE: F2 + N5 — Doc-Type-first grouping and invoice processing pipeline.
         Takes raw input data (list of doc_type + doc_no pairs), validates
         doc types, groups by doc type, feeds each group through series
         detection, and collects Rule 46 warnings. The orchestrator between
         input readers and series analysis.

CONTAINS:
- process_documents()         -- Main entry: list of (doc_type, doc_no) -> grouped results
- _group_by_doc_type()        -- N5: Group raw rows by doc type
- _validate_and_map_rows()    -- Map simplified names, skip/error as needed

DEPENDS ON:
- config/mappings.py          -> get_full_doc_type(), is_skip_doc_type()
- core/series_detector.py     -> detect_series()
- models/document.py          -> DocumentType
- models/series.py            -> SeriesGroup
- utils/format_helpers.py     -> clean_string()
- utils/validators.py         -> validate_rule46()

USED BY:
- gui/main_window.py          -> Calls process_documents() on "Process" click
- readers/excel_com_reader.py -> Feeds parsed rows to process_documents()
- readers/paste_reader.py     -> Feeds parsed rows to process_documents()

CHANGE LOG:
| Date       | Change                                    | Why                              |
|------------|-------------------------------------------|----------------------------------|
| 28-03-2026 | Created -- doc-type grouping, Rule 46     | Phase 2B: Core Engine            |
"""

from config.mappings import get_full_doc_type, is_skip_doc_type
from core.series_detector import detect_series
from models.document import DocumentType
from models.series import SeriesGroup
from utils.format_helpers import clean_string
from utils.validators import validate_rule46


def process_documents(rows: list[dict]) -> dict:
    """
    WHAT:
        Main processing pipeline. Takes a list of row dicts, each with
        "doc_type" and "doc_no" keys. Validates, maps, groups by doc type,
        detects series within each group, and collects Rule 46 warnings.

        Pipeline:
        1. Validate and map rows (doc type mapping, skip, error checks)
        2. Group valid rows by mapped doc type (N5)
        3. For each doc type group, run series detection (N4)
        4. Assign DocumentType enum to each SeriesGroup
        5. Collect Rule 46 warnings per doc number
        6. Return structured result

    WHY ADDED:
        The orchestrator that ties everything together. Input readers
        produce raw rows; this function processes them into structured
        series groups ready for analysis.

    CALLED BY:
        -> gui/main_window.py -> after reading input
        -> Directly by tests

    EDGE CASES HANDLED:
        - Empty input -> error
        - All rows skipped (Advance Adjusted) -> success with empty groups
        - Doc Type present but Doc No missing -> error listing offenders
        - Unrecognized Doc Type -> error listing offenders (N8)
        - All doc numbers fail series detection -> partial success with errors
        - Duplicate doc numbers -> passed through to series detector (dedup
          happens in analyzer, not here)

    ASSUMPTIONS:
        *** ASSUMPTION: Each row dict has "doc_type" and "doc_no" keys.
            Input readers are responsible for parsing raw data into this
            format. If keys are missing, the row is treated as invalid. ***

    PARAMETERS:
        rows (list[dict]): Each dict must have:
            - "doc_type" (str): Simplified or full doc type name
            - "doc_no" (str): The document number string

    RETURNS:
        dict: {
            "success": bool,
            "error": str | None,       -- Fatal error (empty input, etc.)
            "data": {
                "doc_type_groups": dict[str, list[SeriesGroup]],
                    -- Maps full T13 name -> list of SeriesGroup
                "doc_type_enums": dict[str, DocumentType],
                    -- Maps full T13 name -> DocumentType enum member
                "rule46_warnings": list[str],
                    -- All Rule 46 warnings collected across all docs
                "errors": list[str],
                    -- Non-fatal errors (missing doc no, detection failures)
                "skipped_count": int,
                    -- Rows skipped (Advance Adjusted)
                "processed_count": int,
                    -- Rows actually processed
                "total_count": int,
                    -- Total rows received
            } | None
        }
    """
    if not rows or not isinstance(rows, list):
        return {
            "success": False,
            "error": "No data to process",
            "data": None,
        }

    total_count = len(rows)

    # --- Step 1: Validate and map rows ---
    validated = _validate_and_map_rows(rows)

    # Fatal: if there are errors and NO valid rows at all
    if not validated["valid_rows"] and validated["errors"]:
        return {
            "success": False,
            "error": "No valid rows to process",
            "data": {
                "doc_type_groups": {},
                "doc_type_enums": {},
                "rule46_warnings": [],
                "errors": validated["errors"],
                "skipped_count": validated["skipped_count"],
                "processed_count": 0,
                "total_count": total_count,
            },
        }

    # All rows were skipped (e.g., all Advance Adjusted)
    if not validated["valid_rows"] and not validated["errors"]:
        return {
            "success": True,
            "error": None,
            "data": {
                "doc_type_groups": {},
                "doc_type_enums": {},
                "rule46_warnings": [],
                "errors": [],
                "skipped_count": validated["skipped_count"],
                "processed_count": 0,
                "total_count": total_count,
            },
        }

    # --- Step 2: Group valid rows by doc type (N5) ---
    grouped = _group_by_doc_type(validated["valid_rows"])

    # --- Step 3: Run series detection per group ---
    doc_type_groups: dict[str, list[SeriesGroup]] = {}
    doc_type_enums: dict[str, DocumentType] = {}
    detection_errors: list[str] = []

    for full_name, doc_numbers in grouped.items():
        # Get the DocumentType enum
        doc_type_enum = DocumentType.from_full_name(full_name)
        if doc_type_enum:
            doc_type_enums[full_name] = doc_type_enum

        # Run series detection
        detection_result = detect_series(doc_numbers)

        if detection_result["success"]:
            series_groups = detection_result["data"]["series_groups"]

            # Assign doc_type to each SeriesGroup and its documents
            for group in series_groups:
                group.doc_type = doc_type_enum
                for doc in group.documents:
                    doc.doc_type = doc_type_enum

            doc_type_groups[full_name] = series_groups

            # Report unrecognized documents
            unrecognized = detection_result["data"].get("unrecognized", [])
            if unrecognized:
                detection_errors.append(
                    f"{full_name}: {len(unrecognized)} document(s) could "
                    f"not be matched to any series"
                )
        else:
            detection_errors.append(
                f"{full_name}: {detection_result['error']}"
            )

    # --- Step 4: Collect Rule 46 warnings ---
    rule46_warnings: list[str] = []
    for full_name, series_list in doc_type_groups.items():
        for series_group in series_list:
            for doc in series_group.documents:
                r46 = validate_rule46(doc.original_string)
                rule46_warnings.extend(r46["warnings"])
                # Rule 46 character errors are also collected as warnings
                # (not blocking — the document is still processed)
                rule46_warnings.extend(r46["errors"])

    # --- Assemble result ---
    all_errors = validated["errors"] + detection_errors
    processed_count = sum(
        len(doc_numbers) for doc_numbers in grouped.values()
    )

    return {
        "success": True,
        "error": None,
        "data": {
            "doc_type_groups": doc_type_groups,
            "doc_type_enums": doc_type_enums,
            "rule46_warnings": rule46_warnings,
            "errors": all_errors,
            "skipped_count": validated["skipped_count"],
            "processed_count": processed_count,
            "total_count": total_count,
        },
    }


# ---------------------------------------------------------------------------
# Internal: Validate and map rows
# ---------------------------------------------------------------------------


def _validate_and_map_rows(rows: list[dict]) -> dict:
    """
    WHAT:
        Validates each row: maps doc type (R12), skips Advance Adjusted,
        errors on unrecognized types and missing doc numbers.

    CALLED BY:
        -> process_documents()

    RETURNS:
        dict: {
            "valid_rows": list[dict] -- Each has "full_doc_type" and "doc_no"
            "errors": list[str],
            "skipped_count": int,
        }
    """
    valid_rows = []
    errors = []
    skipped_count = 0

    for i, row in enumerate(rows):
        row_num = i + 1

        # Extract fields
        raw_doc_type = clean_string(row.get("doc_type", ""))
        raw_doc_no = clean_string(row.get("doc_no", ""))

        # Skip empty rows (both fields empty)
        if not raw_doc_type and not raw_doc_no:
            skipped_count += 1
            continue

        # Check for Advance Adjusted — silently skip
        if is_skip_doc_type(raw_doc_type):
            skipped_count += 1
            continue

        # Doc Type present but Doc No missing -> error
        if raw_doc_type and not raw_doc_no:
            errors.append(
                f"Row {row_num}: Doc Type \"{raw_doc_type}\" has no Doc No"
            )
            continue

        # Doc No present but Doc Type missing -> error
        if not raw_doc_type and raw_doc_no:
            errors.append(
                f"Row {row_num}: Doc No \"{raw_doc_no}\" has no Doc Type"
            )
            continue

        # Map simplified doc type to full T13 name
        mapping_result = get_full_doc_type(raw_doc_type)
        if not mapping_result["success"]:
            # N8: Unrecognized Doc Type
            errors.append(
                f"Row {row_num}: {mapping_result['error']}"
            )
            continue

        valid_rows.append({
            "full_doc_type": mapping_result["data"],
            "doc_no": raw_doc_no,
        })

    return {
        "valid_rows": valid_rows,
        "errors": errors,
        "skipped_count": skipped_count,
    }


# ---------------------------------------------------------------------------
# Internal: Group by doc type
# ---------------------------------------------------------------------------


def _group_by_doc_type(
    valid_rows: list[dict],
) -> dict[str, list[str]]:
    """
    WHAT:
        Groups validated rows by their full T13 doc type name.
        Returns a dict mapping full name -> list of doc number strings.

    WHY ADDED:
        N5: Group by Doc Type FIRST, then series detection within each
        type. This ensures overlapping number series across different
        doc types stay separate.

    CALLED BY:
        -> process_documents()

    PARAMETERS:
        valid_rows: Each dict has "full_doc_type" and "doc_no".

    RETURNS:
        dict[str, list[str]]: Full T13 name -> list of doc number strings.
    """
    groups: dict[str, list[str]] = {}

    for row in valid_rows:
        full_name = row["full_doc_type"]
        doc_no = row["doc_no"]

        if full_name not in groups:
            groups[full_name] = []
        groups[full_name].append(doc_no)

    return groups
