"""
FILE: models/results.py

PURPOSE: Top-level result containers for multi-document-type processing.
         The rebuild processes ALL doc types in one shot. DocTypeResult holds
         the analysis for one doc type. FullResult wraps all doc types together.

CONTAINS:
- DocTypeResult        -- All series analyses for one document type
- FullResult           -- All DocTypeResults combined (the final output)

DEPENDS ON:
- models/document.py   -> DocumentType
- models/series.py     -> SeriesAnalysis, Table13Row

USED BY:
- core/invoice_processor.py -> Builds FullResult from all doc type groups
- core/series_analyzer.py   -> Builds DocTypeResult per type
- gui/output_panel.py       -> Iterates FullResult to render grouped output
- writers/clipboard_writer.py -> Iterates FullResult for copy operations

CHANGE LOG:
| Date       | Change                                    | Why                              |
|------------|-------------------------------------------|----------------------------------|
| 28-03-2026 | Created -- DocTypeResult, FullResult       | Phase 1C: Foundation             |
"""

from dataclasses import dataclass, field

from models.document import DocumentType
from models.series import SeriesAnalysis, Table13Row


# ---------------------------------------------------------------------------
# DocTypeResult
# ---------------------------------------------------------------------------

@dataclass
class DocTypeResult:
    """
    WHAT:
        The complete analysis result for one document type. Contains all
        series analyses, all Table 13 rows, and any warnings/errors
        specific to this doc type.

    WHY ADDED:
        The rebuild processes multiple doc types in one shot (N1/N5).
        Each doc type's results need to be grouped separately for display
        (N6) and for copying. This dataclass wraps one doc type's output.

    CALLED BY:
        -> core/series_analyzer.py -> creates after analyzing all series
           for one doc type
        -> gui/output_panel.py -> renders one section per DocTypeResult

    FIELDS:
        doc_type (DocumentType):
            Which Table 13 document type this result is for.

        series_analyses (list[SeriesAnalysis]):
            Analysis results for each series within this doc type.
            One series = one contiguous range of document numbers.

        table13_rows (list[Table13Row]):
            The Table 13 rows generated from the series analyses.
            One row per series. Ready for display and clipboard.

        warnings (list[str]):
            Warnings specific to this doc type (Rule 46 violations,
            high cancellation ratios, etc.).

        errors (list[str]):
            Errors specific to this doc type (detection failures, etc.).

        total_documents (int):
            Total number of unique documents processed for this type.

        skipped_count (int):
            Number of rows skipped (e.g., empty Doc No rows that were
            counted but not processed).
    """

    doc_type: DocumentType
    series_analyses: list[SeriesAnalysis] = field(default_factory=list)
    table13_rows: list[Table13Row] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    total_documents: int = 0
    skipped_count: int = 0


# ---------------------------------------------------------------------------
# FullResult
# ---------------------------------------------------------------------------

@dataclass
class FullResult:
    """
    WHAT:
        The final output of the entire processing pipeline. Contains
        results for all document types, plus global warnings/errors
        that apply across all types.

    WHY ADDED:
        The rebuild processes ALL doc types from one Excel read or one
        paste operation. The GUI needs a single object to render
        everything, and the clipboard writer needs it to format output.

    CALLED BY:
        -> core/invoice_processor.py -> assembles after processing all types
        -> gui/output_panel.py -> iterates doc_type_results to render
        -> writers/clipboard_writer.py -> iterates for copy operations

    FIELDS:
        doc_type_results (list[DocTypeResult]):
            One entry per document type found in the input data.
            Ordered by Table 13 serial number (same order as
            TABLE_13_DOC_TYPES tuple).

        global_warnings (list[str]):
            Warnings that apply to the entire run (e.g., Rule 46
            violations, mixed doc types found).

        global_errors (list[str]):
            Errors that apply to the entire run (e.g., unrecognized
            doc types, header validation failures).

        total_rows_read (int):
            Total rows read from input (before any filtering/skipping).

        total_rows_skipped (int):
            Rows skipped ("Advance Adjusted", empty rows, etc.).

        total_rows_processed (int):
            Rows actually processed (total_read - skipped).

        is_success (bool):
            True if processing completed without fatal errors.
            Warnings don't set this to False — only errors do.
    """

    doc_type_results: list[DocTypeResult] = field(default_factory=list)
    global_warnings: list[str] = field(default_factory=list)
    global_errors: list[str] = field(default_factory=list)
    total_rows_read: int = 0
    total_rows_skipped: int = 0
    total_rows_processed: int = 0
    is_success: bool = True
