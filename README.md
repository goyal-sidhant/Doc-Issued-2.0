# Doc Issued — GSTR-1 Table 13 Document Tracker

**What it does:** Reads invoice numbers (pasted or from Excel), auto-detects
series patterns, finds gaps in numbering, and produces a ready-to-copy
Table 13 (Documents Issued) for GSTR-1 filing.

**Built by:** Adv. Sidhant Goyal, Goyal Tax Services Pvt. Ltd.
**Last updated:** 30-03-2026
**Version:** 1.0
**Status:** Working

---

## How to Use

### Step 1: Open the Tool
Open a terminal in this folder and run:
```
python main.py
```

### Step 2: Load Invoice Data

**Option A — Paste from Excel:**
1. Copy invoice data from your Excel sheet (Doc Type + Doc No columns,
   or just Doc No).
2. Click in the paste area (or press Ctrl+V anywhere) and paste.
3. The status line below the paste box shows "Detected: 2 columns" (or 1 or 3).
4. If pasting only Doc No (1 column), select the Doc Type from the dropdown.

**Option B — Read from Excel directly:**
1. Open your workbook in Excel (keep it open).
2. Click "Read from Excel" in the tool.
3. Select the workbook from the dropdown, then select the sheet.
4. Click "Read Sheet". The tool reads Doc Type and Doc No columns automatically.

### Step 3: Process
Click the "Process" button. The tool will:
- Group invoices by document type (Invoice, Credit Note, etc.)
- Auto-detect series patterns within each type
- Find gaps (missing/cancelled document numbers)
- Check Rule 46 compliance (16-character limit)

### Step 4: Review Results
The right panel shows:
- **Stat cards** — total processed, cancelled count, series found, doc types
- **Table 13** — one table per document type with From, To, Total, Cancelled
- **Missing invoices** — collapsible list per series (click to expand)
- **Attention panel** — warnings for duplicates or Rule 46 violations

Click any red cancelled number in the table to jump directly to that
series' missing invoice list.

### Step 5: Copy Output
Use the sticky buttons at the bottom:
- **Copy for Excel (N rows)** — copies columns D-H in Table 13 format,
  tab-separated, ready to paste into your GSTR-1 workbook
- **Copy Table (N rows)** — copies the full table with headers
- **Copy Missing (N)** — copies the list of missing invoice numbers

---

## Input Requirements

| What | Details |
|------|---------|
| **Paste format** | Tab-separated text. 1 column (Doc No only), 2 columns (Doc Type + Doc No), or 3 columns (Doc No + Doc Type + Invoice No). Auto-detected. |
| **Excel format** | Workbook must be open in Excel. Sheet must have "Doc Type" and "Doc No" column headers in the first row. |
| **Doc Type names** | Must match standard names: "Invoice", "Credit Note", "Debit Note", etc. See the Doc Type dropdown for the full list. |
| **Doc No format** | Any format with a numeric sequence — the tool auto-detects the pattern. Examples: `GST/24-25/001`, `INV-0001`, `CN/001`. |

---

## Output Description

| What | Details |
|------|---------|
| **Format** | Tab-separated text copied to clipboard — paste directly into Excel. |
| **Columns (Copy for Excel)** | Nature of Document, Sr. No. From, Sr. No. To, Total Number, Cancelled |
| **Columns (Copy Table)** | Sr. No., Nature of Document, Sr. No. From, Sr. No. To, Total Number, Cancelled |
| **Missing list** | Plain text list of missing document numbers, one per line. |

---

## Common Problems and Solutions

### "No invoices to process" after pasting
**Why:** The paste area is empty, or the pasted text has no recognizable data.
**Fix:** Make sure you're pasting tab-separated data from Excel. If copying
from a PDF or website, the tab characters may be missing — paste into Excel
first, then copy from Excel.

### Unrecognized Doc Type error (red box below results)
**Why:** The Doc Type column contains a name the tool doesn't recognize
(e.g., "Tax Invoice" instead of "Invoice").
**Fix:** Check the exact spelling in your Excel sheet. The tool expects
standard names like "Invoice", "Credit Note", "Debit Note". The error
message will tell you which name was unrecognized.

### "Advance Adjusted" rows seem to disappear
**Why:** This is by design. "Advance Adjusted" is not a document type in
Table 13 — these rows are silently skipped during processing.
**Fix:** No fix needed. This is correct behaviour.

### Wrong series detected (too many or too few series)
**Why:** The auto-detection found a different pattern than expected, usually
because invoice numbers have an unusual format.
**Fix:** Check that your invoice numbers follow a consistent pattern within
each series. If the numeric part changes position or format mid-series,
the tool may split it into multiple series.

### Excel "Read from Excel" button doesn't find workbooks
**Why:** Excel is not running, or the workbook is not open.
**Fix:** Open the workbook in Excel first, then click "Read from Excel"
in the tool. The tool connects to running Excel instances via COM.

---

## What This Tool Does NOT Do

- Does not file the return — only prepares the Table 13 data for copy-paste.
- Does not connect to the internet — works fully offline.
- Does not read .csv or .xls files — only connects to open Excel workbooks
  or accepts pasted text.
- Does not auto-update — if GST Table 13 format changes, the tool needs
  to be updated.
- Does not check continuity across months — each run processes one period's
  data independently.

---

## Setup (for a new computer)

### Requirements
- Windows 10 or 11
- Python 3.8 or higher (tested on 3.12 and 3.13)
- Microsoft Excel (for the "Read from Excel" feature)

### Installation Steps
1. Copy the entire project folder to your computer.
2. Open Command Prompt in the folder.
3. Run: `pip install -r requirements.txt`
4. Run: `python main.py`

---

## Version History

| Version | Date | What Changed |
|---------|------|--------------|
| 1.0 | 30-03-2026 | Full rebuild. Auto series detection, multi-doc-type engine, Excel COM integration, Rule 46 compliance, 3-layer output (dashboard, attention panel, Table 13). |

---

## Project Files (what's in this folder)

| File/Folder | Purpose | Do I need to touch it? |
|-------------|---------|----------------------|
| `main.py` | Starts the application | No — just run it |
| `config/` | Settings, constants, doc type mappings | Only if GST rules change |
| `core/` | Series detection, gap analysis engine | No |
| `models/` | Data structure definitions | No |
| `readers/` | Excel and paste input handling | No |
| `writers/` | Clipboard copy formatting | No |
| `gui/` | All interface screens | No |
| `utils/` | Helpers (Excel COM, formatting, validation) | No |
| `.build-docs/` | Audit, rebuild brief, decisions log | Read-only reference |
| `requirements.txt` | Software dependencies | Only during setup |
| `CLAUDE.md` | Instructions for AI assistant | Only when rebuilding |
| `README.md` | This file | You're reading it |

---

## Contact

For issues or changes: Ask Sidhant
