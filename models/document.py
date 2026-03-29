"""
FILE: models/document.py

PURPOSE: Core data structures for representing documents (invoices, credit
         notes, etc.) as they flow through the processing pipeline. Contains
         the DocumentType enum (all 12 Table 13 types) and the ParsedDocument
         dataclass (one per invoice number after parsing).

CONTAINS:
- DocumentType         -- Enum of 12 GST Table 13 document types
- ParsedDocument       -- Dataclass: one parsed invoice/document number

DEPENDS ON:
- config/mappings.py   -> TABLE_13_DOC_TYPES (for enum values)

USED BY:
- core/series_detector.py   -> Creates ParsedDocument instances
- core/invoice_processor.py -> Groups ParsedDocuments by DocumentType
- core/series_analyzer.py   -> Reads ParsedDocument fields for analysis
- models/series.py          -> SeriesGroup contains list of ParsedDocument

CHANGE LOG:
| Date       | Change                                    | Why                              |
|------------|-------------------------------------------|----------------------------------|
| 28-03-2026 | Created -- DocumentType enum, ParsedDoc   | Phase 1C: Foundation             |
"""

from dataclasses import dataclass
from enum import Enum

from config.mappings import TABLE_13_DOC_TYPES


# ---------------------------------------------------------------------------
# DocumentType Enum
# ---------------------------------------------------------------------------

class DocumentType(Enum):
    """
    WHAT:
        Enum of all 12 official GST Table 13 document types.
        Each member's value is the full official name string as used
        in GSTR-1 Table 13.

    WHY ADDED:
        Provides type safety and auto-complete for doc type references
        throughout the codebase. Prevents typos in string comparisons.
        The values are the exact strings from TABLE_13_DOC_TYPES.

    CALLED BY:
        -> core/invoice_processor.py -> assigns type to each document group
        -> gui/output_panel.py -> displays type name in results

    EDGE CASES HANDLED:
        - from_full_name() handles unrecognized names gracefully
    """

    INVOICES_OUTWARD = TABLE_13_DOC_TYPES[0]
    INVOICES_INWARD_UNREG = TABLE_13_DOC_TYPES[1]
    REVISED_INVOICE = TABLE_13_DOC_TYPES[2]
    DEBIT_NOTE = TABLE_13_DOC_TYPES[3]
    CREDIT_NOTE = TABLE_13_DOC_TYPES[4]
    RECEIPT_VOUCHER = TABLE_13_DOC_TYPES[5]
    PAYMENT_VOUCHER = TABLE_13_DOC_TYPES[6]
    REFUND_VOUCHER = TABLE_13_DOC_TYPES[7]
    DELIVERY_CHALLAN_JOB_WORK = TABLE_13_DOC_TYPES[8]
    DELIVERY_CHALLAN_APPROVAL = TABLE_13_DOC_TYPES[9]
    DELIVERY_CHALLAN_LIQUID_GAS = TABLE_13_DOC_TYPES[10]
    DELIVERY_CHALLAN_OTHER = TABLE_13_DOC_TYPES[11]

    @classmethod
    def from_full_name(cls, full_name: str) -> "DocumentType | None":
        """
        WHAT:
            Looks up a DocumentType member by its full T13 name string.
            Returns None if not found.

        CALLED BY:
            -> core/invoice_processor.py -> after mapping simplified name

        PARAMETERS:
            full_name (str): The full official T13 name.

        RETURNS:
            DocumentType | None: The matching enum member, or None.
        """
        for member in cls:
            if member.value == full_name:
                return member
        return None


# ---------------------------------------------------------------------------
# ParsedDocument Dataclass
# ---------------------------------------------------------------------------

@dataclass
class ParsedDocument:
    """
    WHAT:
        Represents a single document (invoice, credit note, etc.) after
        it has been parsed. Holds the original string exactly as entered,
        the extracted sequence number (as int and as original string),
        the doc type, and any fixed-part key used for series grouping.

    WHY ADDED:
        The processing pipeline needs a structured representation of each
        document number with its extracted parts. The original string is
        preserved because From/To in Table 13 must show what the user
        actually entered, not a reconstructed version (Bug #2 from audit).

    CALLED BY:
        -> core/series_detector.py -> creates instances during detection
        -> core/invoice_processor.py -> groups instances into series
        -> core/series_analyzer.py -> reads fields for gap analysis

    FIELDS:
        original_string (str):
            The exact document number as entered/read. Never modified.
            Used for From/To display in Table 13.

        sequence_number (int):
            The numeric sequence extracted from the document number.
            E.g., "GST/24-25/0042" -> 42. Used for gap analysis
            (min, max, missing range).

        sequence_str (str):
            The sequence part as a string, preserving leading zeros.
            E.g., "GST/24-25/0042" -> "0042". Used for padding detection.

        series_key (str):
            Identifies which series this document belongs to.
            Built from the fixed (non-sequence) parts of the number.
            E.g., "GST/24-25/0042" -> "GST/24-25/{SEQ}".
            Documents with the same series_key are in the same series.

        doc_type (DocumentType | None):
            The Table 13 document type this belongs to. None if the
            document came from paste input without a Doc Type column.
            Set by invoice_processor after mapping.

    ASSUMPTIONS:
        *** ASSUMPTION: sequence_number is always a non-negative integer.
            Negative sequence numbers don't make sense for invoice numbering.
            No validation here -- the detector validates before creating. ***
    """

    original_string: str
    sequence_number: int
    sequence_str: str
    series_key: str
    doc_type: DocumentType | None = None
