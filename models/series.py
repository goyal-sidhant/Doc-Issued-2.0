"""
FILE: models/series.py

PURPOSE: Data structures for series-level analysis. A "series" is a group of
         documents sharing the same fixed pattern (e.g., all "GST/24-25/XXXX"
         invoices). This file holds the series group, analysis results, and
         the Table 13 row format.

CONTAINS:
- SeriesGroup          -- A group of ParsedDocuments in the same series
- SeriesAnalysis       -- Analysis results for one series (gaps, stats)
- Table13Row           -- One row of Table 13 output (ready for display/copy)

DEPENDS ON:
- models/document.py   -> ParsedDocument, DocumentType

USED BY:
- core/series_detector.py   -> Creates SeriesGroup instances
- core/series_analyzer.py   -> Creates SeriesAnalysis and Table13Row instances
- core/invoice_processor.py -> Works with SeriesGroup collections
- models/results.py         -> DocTypeResult contains lists of these
- gui/output_panel.py       -> Renders Table13Row in tables
- writers/clipboard_writer.py -> Formats Table13Row for clipboard

CHANGE LOG:
| Date       | Change                                    | Why                              |
|------------|-------------------------------------------|----------------------------------|
| 28-03-2026 | Created -- SeriesGroup, Analysis, T13Row  | Phase 1C: Foundation             |
"""

from dataclasses import dataclass, field

from models.document import ParsedDocument, DocumentType


# ---------------------------------------------------------------------------
# SeriesGroup
# ---------------------------------------------------------------------------

@dataclass
class SeriesGroup:
    """
    WHAT:
        A collection of ParsedDocuments that belong to the same series.
        "Same series" means they share the same series_key (fixed parts
        of the invoice pattern).

    WHY ADDED:
        The processing pipeline groups documents by series before analyzing
        gaps. This dataclass holds the group with its key and metadata.

    CALLED BY:
        -> core/series_detector.py -> populates documents list
        -> core/invoice_processor.py -> groups by doc type then by series

    FIELDS:
        series_key (str):
            The shared key for this series. E.g., "GST/24-25/{SEQ}".

        documents (list[ParsedDocument]):
            All documents in this series, in insertion order.

        doc_type (DocumentType | None):
            The Table 13 document type for this series. None if from
            paste input without Doc Type information.
    """

    series_key: str
    documents: list[ParsedDocument] = field(default_factory=list)
    doc_type: DocumentType | None = None


# ---------------------------------------------------------------------------
# SeriesAnalysis
# ---------------------------------------------------------------------------

@dataclass
class SeriesAnalysis:
    """
    WHAT:
        The result of analyzing one series — statistics, gaps, duplicates.
        Produced by series_analyzer from a SeriesGroup.

    WHY ADDED:
        Gap detection is the core function of this tool. This dataclass
        holds everything the output panel and clipboard writer need to
        display and copy results for one series.

    CALLED BY:
        -> core/series_analyzer.py -> creates after analyzing a SeriesGroup
        -> gui/output_panel.py -> reads for display
        -> writers/clipboard_writer.py -> reads for DocIssued format

    FIELDS:
        series_key (str):
            Same key as the SeriesGroup this was analyzed from.

        doc_type (DocumentType | None):
            The Table 13 document type.

        start_number (int):
            Minimum sequence number in the series.

        end_number (int):
            Maximum sequence number in the series.

        start_string (str):
            Original invoice string for the start_number document.
            Displayed as "From" in Table 13. Uses the actual pasted/read
            string, NOT a reconstructed one (Bug #2 fix from audit).

        end_string (str):
            Original invoice string for the end_number document.
            Displayed as "To" in Table 13.

        total_in_range (int):
            Total documents in the range = end - start + 1.
            This is what Table 13 column "Total Number" shows.

        net_issued (int):
            Count of unique documents actually present (no duplicates).

        cancelled_count (int):
            Count of missing numbers in the range (gaps).
            Table 13 column "Cancelled".

        missing_numbers (list[str]):
            The actual missing document numbers, formatted as strings.
            Padded with leading zeros if the series uses padding
            (majority-rule). Displayed to the user for review.

        duplicate_numbers (list[str]):
            Document numbers that appeared more than once.
            Listed separately for user review.

        duplicate_count (int):
            How many documents were duplicated.

        is_padded (bool):
            Whether this series uses zero-padded sequence numbers.
            Determined by majority-rule (>50% start with '0').

        warnings (list[str]):
            Any warnings generated during analysis (high cancellation
            ratio, large gaps, duplicates found, etc.).
    """

    series_key: str
    doc_type: DocumentType | None = None
    start_number: int = 0
    end_number: int = 0
    start_string: str = ""
    end_string: str = ""
    total_in_range: int = 0
    net_issued: int = 0
    cancelled_count: int = 0
    missing_numbers: list[str] = field(default_factory=list)
    duplicate_numbers: list[str] = field(default_factory=list)
    duplicate_count: int = 0
    is_padded: bool = False
    warnings: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Table13Row
# ---------------------------------------------------------------------------

@dataclass
class Table13Row:
    """
    WHAT:
        One row of the Table 13 output, matching the GST GSTR-1 Table 13
        format. Ready for display in the output panel and for copying
        to clipboard in DocIssued sheet format (Columns D-H).

    WHY ADDED:
        Table 13 has a specific format: Nature of Document, Sr. No. From,
        Sr. No. To, Total Number, Cancelled. This dataclass maps directly
        to those columns. The clipboard writer copies D-H in this exact
        order for pasting into the DocIssued sheet of OctaSales.xlsx.

    CALLED BY:
        -> core/series_analyzer.py -> creates from SeriesAnalysis
        -> gui/output_panel.py -> renders in table widget
        -> writers/clipboard_writer.py -> formats for clipboard

    FIELDS:
        nature_of_document (str):
            Full official T13 name. E.g., "Invoice for outward supply".
            Maps to Column D in DocIssued sheet.

        sr_no_from (str):
            Starting document number (original string).
            Maps to Column E in DocIssued sheet.

        sr_no_to (str):
            Ending document number (original string).
            Maps to Column F in DocIssued sheet.

        total_number (int):
            Total = max - min + 1. Maps to Column G.

        cancelled (int):
            Count of missing/cancelled. Maps to Column H.
    """

    nature_of_document: str
    sr_no_from: str
    sr_no_to: str
    total_number: int
    cancelled: int
