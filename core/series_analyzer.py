"""
FILE: core/series_analyzer.py

PURPOSE: F3 — Gap detection, statistics, and Table 13 row generation.
         Takes SeriesGroups from the series detector and produces
         SeriesAnalysis (gaps, duplicates, stats) and Table13Row objects
         ready for display and clipboard copying.

CONTAINS:
- analyze_series()            -- Analyze one SeriesGroup -> SeriesAnalysis
- analyze_doc_type()          -- Analyze all series for one doc type -> DocTypeResult
- generate_table13_rows()     -- Convert SeriesAnalysis list -> Table13Row list

DEPENDS ON:
- config/constants.py         -> PADDING_MAJORITY_THRESHOLD
- models/document.py          -> DocumentType, ParsedDocument
- models/series.py            -> SeriesGroup, SeriesAnalysis, Table13Row
- models/results.py           -> DocTypeResult
- utils/format_helpers.py     -> format_missing_numbers()

USED BY:
- core/invoice_processor.py   -> (future) full pipeline integration
- gui/output_panel.py         -> Renders SeriesAnalysis and Table13Row
- writers/clipboard_writer.py -> Formats Table13Row for clipboard

CHANGE LOG:
| Date       | Change                                    | Why                              |
|------------|-------------------------------------------|----------------------------------|
| 28-03-2026 | Created -- gap detection, T13 rows        | Phase 2C: Core Engine            |
"""

from config.constants import PADDING_MAJORITY_THRESHOLD
from models.document import DocumentType
from models.series import SeriesGroup, SeriesAnalysis, Table13Row
from models.results import DocTypeResult
from utils.format_helpers import format_missing_numbers


def analyze_series(series_group: SeriesGroup) -> dict:
    """
    WHAT:
        Analyzes a single SeriesGroup: finds min/max sequence, calculates
        total, finds missing numbers (gaps), detects duplicates, determines
        padding. Produces a SeriesAnalysis.

        The core Table 13 arithmetic:
        - Total = max - min + 1  (R3)
        - Missing = integers in [min, max] not present in data  (R3)
        - Cancelled = count of missing  (R3)
        - Net Issued = count of unique sequences  (R3)
        - From/To = original strings for min/max sequence  (D3: Bug #2 fix)
        - Padding = majority-rule (>50% start with '0')  (Session 1 Q3)

    WHY ADDED:
        R3: Gap detection is the core function of Table 13. GST law
        mandates Total = max - min + 1 and Cancelled = gaps in range.

    CALLED BY:
        -> analyze_doc_type() -> for each SeriesGroup in a doc type

    EDGE CASES HANDLED:
        - Empty series (no documents) -> error
        - Single document -> From=To, Total=1, Cancelled=0
        - All duplicates -> counted once for gap analysis, listed separately
        - Natural number growth (67->109) -> one series, padding by majority
        - Sequence numbers all identical -> Total=1

    PARAMETERS:
        series_group (SeriesGroup): A group of ParsedDocuments in one series.

    RETURNS:
        dict: {
            "success": bool,
            "error": str | None,
            "data": SeriesAnalysis | None
        }
    """
    if not series_group or not series_group.documents:
        return {
            "success": False,
            "error": "Series has no documents",
            "data": None,
        }

    documents = series_group.documents

    # --- Build sequence -> original string mapping ---
    # For duplicates, keep the FIRST occurrence's original string.
    # This matches the original tool's behavior (D3: Bug #2 fix).
    seq_to_original: dict[int, str] = {}
    all_sequences: list[int] = []
    sequence_strs: list[str] = []

    for doc in documents:
        all_sequences.append(doc.sequence_number)
        sequence_strs.append(doc.sequence_str)
        if doc.sequence_number not in seq_to_original:
            seq_to_original[doc.sequence_number] = doc.original_string

    # --- Unique sequences and duplicates ---
    unique_sequences = set(all_sequences)
    total_docs = len(all_sequences)
    unique_count = len(unique_sequences)
    duplicate_count = total_docs - unique_count

    # Find which specific numbers are duplicated
    seen = set()
    duplicate_originals = []
    for doc in documents:
        if doc.sequence_number in seen:
            duplicate_originals.append(doc.original_string)
        else:
            seen.add(doc.sequence_number)

    # --- Min/Max and range ---
    start_number = min(unique_sequences)
    end_number = max(unique_sequences)
    total_in_range = end_number - start_number + 1

    # Original strings for From/To (D3: use actual strings, not reconstructed)
    start_string = seq_to_original[start_number]
    end_string = seq_to_original[end_number]

    # --- Missing numbers (gaps) ---
    full_range = set(range(start_number, end_number + 1))
    missing_set = full_range - unique_sequences
    missing_sorted = sorted(missing_set)
    cancelled_count = len(missing_sorted)

    # --- Padding detection (majority-rule, Session 1 Q3) ---
    # Count sequences that start with '0' and have length > 1
    padded_count = 0
    max_seq_len = 0
    for seq_str in sequence_strs:
        if seq_str and len(seq_str) > 1 and seq_str.startswith("0"):
            padded_count += 1
        if seq_str:
            max_seq_len = max(max_seq_len, len(seq_str))

    # Majority-rule: >50% starting with '0' = padded series
    is_padded = (
        total_docs > 0
        and padded_count / total_docs > PADDING_MAJORITY_THRESHOLD
    )

    # Format missing numbers with padding if applicable
    missing_formatted = format_missing_numbers(
        missing_sorted,
        is_padded=is_padded,
        pad_width=max_seq_len if is_padded else 0,
    )

    # --- Build SeriesAnalysis ---
    analysis = SeriesAnalysis(
        series_key=series_group.series_key,
        doc_type=series_group.doc_type,
        start_number=start_number,
        end_number=end_number,
        start_string=start_string,
        end_string=end_string,
        total_in_range=total_in_range,
        net_issued=unique_count,
        cancelled_count=cancelled_count,
        missing_numbers=missing_formatted,
        duplicate_numbers=duplicate_originals,
        duplicate_count=duplicate_count,
        is_padded=is_padded,
        warnings=[],
    )

    return {"success": True, "error": None, "data": analysis}


def analyze_doc_type(
    full_doc_type_name: str,
    series_groups: list[SeriesGroup],
    doc_type_enum: DocumentType | None = None,
) -> dict:
    """
    WHAT:
        Analyzes all series for one document type. Calls analyze_series()
        for each SeriesGroup, then generates Table 13 rows.

    WHY ADDED:
        The pipeline processes one doc type at a time. This function
        wraps the per-series analysis and Table 13 row generation
        into a single DocTypeResult.

    CALLED BY:
        -> gui/main_window.py -> after process_documents() returns
        -> Full pipeline integration

    PARAMETERS:
        full_doc_type_name (str): Full T13 name (e.g., "Invoice for outward supply").
        series_groups (list[SeriesGroup]): All series for this doc type.
        doc_type_enum (DocumentType | None): The enum member, if available.

    RETURNS:
        dict: {
            "success": bool,
            "error": str | None,
            "data": DocTypeResult | None
        }
    """
    if not series_groups:
        return {
            "success": False,
            "error": f"No series found for {full_doc_type_name}",
            "data": None,
        }

    analyses: list[SeriesAnalysis] = []
    errors: list[str] = []
    total_documents = 0

    for group in series_groups:
        result = analyze_series(group)
        if result["success"]:
            analyses.append(result["data"])
            total_documents += result["data"].net_issued
        else:
            errors.append(
                f"Series \"{group.series_key}\": {result['error']}"
            )

    # Generate Table 13 rows from analyses
    table13_rows = generate_table13_rows(full_doc_type_name, analyses)

    doc_type_result = DocTypeResult(
        doc_type=doc_type_enum or DocumentType.from_full_name(full_doc_type_name),
        series_analyses=analyses,
        table13_rows=table13_rows,
        warnings=[],
        errors=errors,
        total_documents=total_documents,
    )

    return {"success": True, "error": None, "data": doc_type_result}


def generate_table13_rows(
    full_doc_type_name: str,
    analyses: list[SeriesAnalysis],
) -> list[Table13Row]:
    """
    WHAT:
        Converts a list of SeriesAnalysis objects into Table13Row objects.
        Each SeriesAnalysis becomes one row in Table 13, with the full
        doc type name, From, To, Total, and Cancelled columns.

    WHY ADDED:
        Table 13 has a specific format. This function bridges the gap
        between internal analysis structures and the output format
        needed for display and clipboard copying.

    CALLED BY:
        -> analyze_doc_type()
        -> writers/clipboard_writer.py -> for direct row generation

    PARAMETERS:
        full_doc_type_name (str): Full T13 name for column D.
        analyses (list[SeriesAnalysis]): One per series.

    RETURNS:
        list[Table13Row]: One row per series, ready for display/copy.
    """
    rows = []

    for analysis in analyses:
        row = Table13Row(
            nature_of_document=full_doc_type_name,
            sr_no_from=analysis.start_string,
            sr_no_to=analysis.end_string,
            total_number=analysis.total_in_range,
            cancelled=analysis.cancelled_count,
        )
        rows.append(row)

    return rows
