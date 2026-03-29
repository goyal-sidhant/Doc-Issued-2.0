"""
FILE: config/mappings.py

PURPOSE: Document Type mapping tables for GST Table 13. Maps the simplified
         names used in Excel dropdowns (OctaSales.xlsx Sales sheet) to the
         full official names used in Table 13 of GSTR-1. Also contains the
         canonical list of all 12 Table 13 document types and the skip rule
         for "Advance Adjusted".

CONTAINS:
- TABLE_13_DOC_TYPES          -- Tuple of all 12 official T13 document type names
                                 (in GST-mandated order, 1-indexed in Table 13)
- DOCTYPE_SIMPLIFIED_TO_FULL  -- Dict mapping simplified Excel names to full T13 names
- DOCTYPE_SKIP_SET            -- Set of doc type names to silently skip during processing
- get_full_doc_type()         -- Lookup function: simplified name -> full T13 name
- is_skip_doc_type()          -- Check if a doc type should be skipped entirely

DEPENDS ON:
- config/constants.py         -> ADVANCE_ADJUSTED_DOCTYPE

USED BY:
- core/invoice_processor.py   -> Maps Excel doc types to T13 names, checks skip
- gui/output_panel.py         -> Display full T13 names in results
- writers/clipboard_writer.py -> Full T13 names in DocIssued output

CHANGE LOG:
| Date       | Change                                    | Why                              |
|------------|-------------------------------------------|----------------------------------|
| 28-03-2026 | Created -- 12 T13 types, mapping, skip    | Phase 1B: Foundation             |
| 28-03-2026 | Fixed: "Invoices" -> "Invoice" (singular)  | Per OctaSales.xlsx References sheet |
"""

from config.constants import ADVANCE_ADJUSTED_DOCTYPE

# ---------------------------------------------------------------------------
# Official Table 13 Document Types (GST GSTR-1)
# ---------------------------------------------------------------------------

# R9: All 12 document nature values per GST Table 13 of GSTR-1.
# Order matches Table 13 serial numbers (S.No. 1-12).
# Source: References sheet Column G of OctaSales.xlsx template.
#
# Note on #12: The full official text is the long form shown below.
# The audit's shorthand "Delivery Challan in other cases" is NOT the
# official name -- the GST portal uses the full text.
TABLE_13_DOC_TYPES: tuple[str, ...] = (
    "Invoice for outward supply",
    "Invoice for inward supply from unregistered person",
    "Revised Invoice",
    "Debit Note",
    "Credit Note",
    "Receipt Voucher",
    "Payment Voucher",
    "Refund Voucher",
    "Delivery Challan for job work",
    "Delivery Challan for supply on approval",
    "Delivery Challan in case of liquid gas",
    "Delivery Challan in case other than by way of supply "
    "(excluding at S no. 9 to 11)",
)

# ---------------------------------------------------------------------------
# Simplified -> Full Name Mapping (R12 + N2)
# ---------------------------------------------------------------------------

# R12: Excel dropdowns use simplified names. Table 13 needs official names.
# This dict maps every known simplified name to its full T13 equivalent.
#
# The keys are the simplified names from the OctaSales.xlsx Sales sheet
# Doc Type dropdown. The values are the exact strings from TABLE_13_DOC_TYPES.
#
# Some T13 names ARE the simplified name (Credit Note, Debit Note, etc.)
# -- they still appear here for completeness and uniform lookup.
#
# ASSUMPTION(28-03-2026): The simplified names listed here match the
# OctaSales.xlsx Sales sheet dropdown values. If a client uses a different
# template with different dropdown text, those names will trigger the
# "unrecognized doc type" error (N8) and need to be added here.
DOCTYPE_SIMPLIFIED_TO_FULL: dict[str, str] = {
    # --- Invoices ---
    "Invoice": "Invoice for outward supply",
    "Invoice for outward supply": "Invoice for outward supply",
    "Invoices for outward supply": "Invoice for outward supply",
    # --- Inward supply (RCM) ---
    "Invoice for inward supply from unregistered person":
        "Invoice for inward supply from unregistered person",
    "Invoices for inward supply from unregistered person":
        "Invoice for inward supply from unregistered person",
    # --- Revised Invoice ---
    "Revised Invoice": "Revised Invoice",
    # --- Debit Note ---
    "Debit Note": "Debit Note",
    # --- Credit Note ---
    "Credit Note": "Credit Note",
    # --- Receipt Voucher (mapped from "Advance Received" in Excel) ---
    # R12: "Advance Received" -> "Receipt Voucher"
    "Advance Received": "Receipt Voucher",
    "Receipt Voucher": "Receipt Voucher",
    # --- Payment Voucher ---
    "Payment Voucher": "Payment Voucher",
    # --- Refund Voucher ---
    "Refund Voucher": "Refund Voucher",
    # --- Delivery Challans ---
    "Delivery Challan for job work": "Delivery Challan for job work",
    "Delivery Challan for supply on approval":
        "Delivery Challan for supply on approval",
    "Delivery Challan in case of liquid gas":
        "Delivery Challan in case of liquid gas",
    "Delivery Challan in case other than by way of supply "
    "(excluding at S no. 9 to 11)":
        "Delivery Challan in case other than by way of supply "
        "(excluding at S no. 9 to 11)",
    # Short form that might appear in some templates
    "Delivery Challan in other cases":
        "Delivery Challan in case other than by way of supply "
        "(excluding at S no. 9 to 11)",
}

# ---------------------------------------------------------------------------
# Dropdown Display Names (for 1-col mode Doc Type selector)
# ---------------------------------------------------------------------------

# N7: When the user pastes single-column data (doc numbers only, no tabs),
# they need to select the Doc Type manually. This tuple provides the
# user-friendly names for the dropdown, in the same order as TABLE_13_DOC_TYPES.
# Each entry maps to a full T13 name via DOCTYPE_SIMPLIFIED_TO_FULL.
DOC_TYPE_DISPLAY_NAMES: tuple[str, ...] = (
    "Invoice",
    "Credit Note",
    "Debit Note",
    "Revised Invoice",
    "Advance Received",
    "Payment Voucher",
    "Refund Voucher",
    "Delivery Challan for job work",
    "Delivery Challan for supply on approval",
    "Delivery Challan in case of liquid gas",
    "Delivery Challan in other cases",
    "Invoice for inward supply from unregistered person",
)

# ---------------------------------------------------------------------------
# Case-insensitive lookup index (built once at import time)
# ---------------------------------------------------------------------------

# Internal index: lowercase key -> full T13 name.
# Used by get_full_doc_type() for case-insensitive matching.
_DOCTYPE_LOOKUP_LOWER: dict[str, str] = {
    key.lower(): value for key, value in DOCTYPE_SIMPLIFIED_TO_FULL.items()
}

# ---------------------------------------------------------------------------
# Skip Rules
# ---------------------------------------------------------------------------

# R12: "Advance Adjusted" -> SKIP entirely. Does not go into Table 13.
# Decided in Session 1, Q1: silently skip, no error, no warning.
# Using a set for O(1) lookup and easy extension if more skip types appear.
DOCTYPE_SKIP_SET: set[str] = {
    ADVANCE_ADJUSTED_DOCTYPE,
}

# Case-insensitive skip lookup
_DOCTYPE_SKIP_LOWER: set[str] = {dt.lower() for dt in DOCTYPE_SKIP_SET}


# ---------------------------------------------------------------------------
# Lookup Functions
# ---------------------------------------------------------------------------


def get_full_doc_type(simplified_name: str) -> dict:
    """
    WHAT:
        Looks up a simplified Doc Type name and returns the full official
        Table 13 name. Case-insensitive. Returns a result dict indicating
        success/failure.

    WHY ADDED:
        Excel data uses simplified names ("Invoice", "Credit Note"). Table 13
        needs official names ("Invoices for outward supply"). This function
        bridges the two. Case-insensitive because Excel data may have
        inconsistent casing.

    CALLED BY:
        -> core/invoice_processor.py -> when grouping by Doc Type

    CALLS:
        -> _DOCTYPE_LOOKUP_LOWER (module-level dict)

    EDGE CASES HANDLED:
        - None or empty input -> returns error
        - Leading/trailing whitespace -> stripped before lookup
        - Case mismatch ("invoice" vs "Invoice") -> handled via lowercase index
        - Unrecognized name -> returns error with the unrecognized name

    PARAMETERS:
        simplified_name (str): The Doc Type name from Excel, possibly
                               simplified, possibly with inconsistent casing.

    RETURNS:
        dict: {
            "success": bool,     -- True if mapping found
            "error": str | None, -- Error message if not found
            "data": str | None   -- Full T13 name if found
        }
    """
    if not simplified_name or not isinstance(simplified_name, str):
        return {
            "success": False,
            "error": "Doc Type is empty or not a string",
            "data": None,
        }

    cleaned = simplified_name.strip()
    if not cleaned:
        return {
            "success": False,
            "error": "Doc Type is empty after trimming whitespace",
            "data": None,
        }

    lookup_key = cleaned.lower()
    full_name = _DOCTYPE_LOOKUP_LOWER.get(lookup_key)

    if full_name is not None:
        return {"success": True, "error": None, "data": full_name}

    return {
        "success": False,
        "error": f"Unrecognized Doc Type: \"{cleaned}\"",
        "data": None,
    }


def is_skip_doc_type(doc_type_name: str) -> bool:
    """
    WHAT:
        Checks whether a Doc Type should be silently skipped during
        processing. Case-insensitive.

    WHY ADDED:
        "Advance Adjusted" appears in the Sales sheet dropdown but is NOT
        a Table 13 document type. It should be silently ignored -- no error,
        no warning, just skip. Decided in Session 1, Q1.

    CALLED BY:
        -> core/invoice_processor.py -> before processing each row

    EDGE CASES HANDLED:
        - None or empty -> returns False (not a skip type, will be caught
          elsewhere as invalid input)
        - Case mismatch -> handled via lowercase set

    PARAMETERS:
        doc_type_name (str): The Doc Type name to check.

    RETURNS:
        bool: True if this doc type should be skipped, False otherwise.
    """
    if not doc_type_name or not isinstance(doc_type_name, str):
        return False

    return doc_type_name.strip().lower() in _DOCTYPE_SKIP_LOWER
