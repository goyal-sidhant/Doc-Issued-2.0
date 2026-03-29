# Rebuild Brief: DOC_ISSUED
# Date: 2026-03-27
# Author: Adv. Sidhant Goyal

---

### Top 3 Priorities
1. **Automatic Series Detection (N4)** — The app must figure out series patterns from the data itself. No manual pattern entry. The valves of the heart.
2. **Excel COM Multi-Document-Type Engine (N1)** — Connect to live Excel, read Doc Type + Doc No, process all document types in one shot. The heart of the app.
3. **Rule 46 CGST Rules 2017 Compliance (R14)** — Consecutive numbering, 16-char limit, allowed characters, FY-unique series. The legal backbone.

### Zero-Defect Requirement
**All three above.** Auto-detection must correctly identify series every time. Excel reading must pull the right data every time. Rule 46 compliance must be airtight. A bug in any of these is unacceptable.

---

## 1. WHAT THIS TOOL DOES (in my own words)

Doc Issued (T13 App) helps make Table 13 of GSTR-1 and find gaps in invoice series for reporting purposes — T13 is mandatory in GSTR-1. The original pain point was finding gaps manually across 30,000+ invoices spread across different series of invoices, debit notes, and credit notes. The tool processes invoice data, finds gaps (cancelled/missing invoices) and duplicates, reports them clearly, and gives a ready-to-copy Table 13 output that can be pasted into Excel. The problem has now evolved — we need a multi-document-type engine that can handle multiple types of documents in one go, reading data from Excel and understanding the series and document types from the data itself. The old paste-and-process method will be kept but with improvements. Features like continuity checking against previous GSTR-1 and auto-detect pattern are not used in practice — auto-detect only works when there is one doc type and a single series, which is too limited for real-world use.

---

## 2. WHO USES THIS AND HOW

- **Primary user:** Me and my team (articles and interns) at Goyal Tax Services
- **Technical comfort:** Non-coders. Must work with simple clicks, no terminal commands.
- **Frequency of use:** Monthly — heaviest from 1st to 11th of the month (GSTR-1 filing window), but used on as-needed basis beyond that.
- **Environment:** Windows desktops on nComputing setup (multiple nodes sharing one PC's resources), separate file server. Multiple instances per node allowed — app is lightweight. Personal laptop also used.
- **Workflow (old — paste method):** Select document type → enter pattern → paste invoices → generate → copy output
- **Workflow (new — Excel method):** Open Excel → open app → connect Excel to app → select range in Excel → pull data into app → process → copy output

---

## 3. FEATURE DECISIONS

| Feature | Audit Ref | Decision | Notes |
|---------|-----------|----------|-------|
| Pattern Parsing | F1 | KEEP BUT IMPROVE | Works fine for paste method. For Excel method, the app must understand series from the data without manual pattern input. |
| Invoice Processing & Series Grouping | F2 | KEEP BUT IMPROVE | Grouping logic is essential — data from clients is unsorted, articles enter in no particular order. Must work automatically after extraction, whether from paste or Excel, without needing a manual pattern for Excel mode. |
| Series Analysis (Gap Detection & Table 13 Generation) | F3 | KEEP AS-IS | Doing its job — gap detection, duplicate finding, and Table 13 output all work. |
| Pattern Auto-Detection | F4 | REBUILD DIFFERENTLY | Drop as a user-facing button — not helpful in practice because it only works with one doc type and a single series, which is too limited for real-world use. But the concept of looking at invoice numbers and figuring out series automatically becomes the internal engine powering the Excel method's automatic series recognition. Current buggy implementation gets thrown out, idea lives on inside the new feature. |
| Previous GSTR-1 Excel Reader | F5 | DROP | Continuity checking is redundant, nobody uses it. If required later, rebuild from scratch with a different perspective. |
| Continuity Checking | F6 | DROP | Redundant — same as F5. Nobody uses it. Rebuild from scratch if ever needed. |
| Financial Year Utilities | F7 | KEEP BUT IMPROVE | FY logic (April–March) is fundamental to GST work. Current implementation is clean. Repurposed to serve the new Excel method's needs rather than continuity checking. |
| UI Scaling | F8 | REBUILD DIFFERENTLY | Drop the manual 75%–110% scale dropdown. Auto-adjust UI to screen size like CombiMatch — works across different nComputing node resolutions without user intervention. |
| Copy Functionality | F9 | KEEP BUT IMPROVE | Copy is for pasting into Excel (DocIssued sheet) only, not for the GST Portal. N3 defines the new copy format (Cols D–H). Ctrl+C on selected cells and copy missing invoice lists stay. |

---

## 4. NEW FEATURES TO ADD

| New Feature | What it should do | Why I need it | Priority |
|-------------|-------------------|---------------|----------|
| N1: Excel COM Connection with Multi-Document-Type Engine | Connect to live Excel workbook. User selects columns D (Doc Type) to F (Doc No) including headers. App validates headers — errors/warns if "Doc Type" or "Doc No" headers are missing or differently named. Reads Doc Type and Doc No (ignores Sale Type in Column E). Groups documents by Doc Type automatically, finds series within each type, detects gaps and duplicates, produces Table 13 output for ALL document types in one shot. No manual document type selection or pattern entry needed — the data tells the app everything. Uses CombiMatch's battle-tested Excel COM pattern (SpecialCells(12), single-cell bypass, filtered cell reading). | Articles receive mixed data from clients — invoices, credit notes, debit notes jumbled together. No time to segregate manually. This is the heart of the rebuild. | MUST HAVE |
| N2: Doc Type Mapping | Auto-map simplified Excel Doc Types to full Table 13 names: "Invoice" → "Invoice for outward supply", "Credit Note" → "Credit Note", "Debit Note" → "Debit Note", etc. User doesn't have to think about the translation. | Data from Excel uses short names, T13 needs full official names. | MUST HAVE |
| N3: Copy for DocIssued Sheet | One-click copy button that copies Doc Type, From, To, Total, Cancelled (Columns D–H of DocIssued sheet) in format ready to paste directly into the DocIssued sheet of the workbook. No manual range selection needed. | Faster workflow — user shouldn't have to select data manually every time to copy. | MUST HAVE |
| N4: Automatic Series Detection from Data | When the app reads Doc No values grouped by Doc Type, it automatically figures out the series patterns — no manual pattern entry. E.g., credit notes "CN/001", "CN/002", "CN/005" and invoices "INV/24-25/001", "INV/24-25/003" are detected as separate series with their own patterns. This is where F4 (auto-detect concept) lives on as the internal engine. The valves of the heart (N1). | Without this, the multi-document-type engine can't work. The app must understand series from the data itself. | MUST HAVE |
| N5: Same-Series-Different-DocType Handling | When the same number series (e.g., 1–100) exists for both invoices and credit notes, the app keeps them separate. Grouping happens by Doc Type FIRST, then series detection within each type. Never mix document types even if numbers overlap. | Real-world data has overlapping number series across document types — legally valid per Rule 46 CGST Rules 2017. Without this, the multi-document-type engine breaks. Another valve of the heart. | MUST HAVE |
| N6: Results Grouped by Doc Type in Output | Output panel shows results organized by document type — "Invoices for outward supply" with its series and gaps, then "Credit Notes" with its series and gaps, etc. Each category clearly separated, not one flat list. | Multi-doc-type output needs clear structure for review and per-category copy. | MUST HAVE |
| N7: Paste Method Upgrade — Multi-Mode Input | Old paste method upgraded to support multiple input modes: (1) 3 columns — Doc Type, Sale Type, Doc No (lazy paste from D to F), (2) 2 columns — Doc Type, Doc No (Sale Type stripped), (3) 1 column — just Doc No (old way, with manual document type and pattern selection). App auto-detects which mode by counting tabs per line — Excel pastes as tab-separated text. No manual mode selection needed. Input panel has both "Connect to Excel" button and a paste text area — user picks whichever is convenient. | User is lazy and shall select D to F for paste too. Paste method should have feature parity with Excel method. | MUST HAVE |
| N8: Unrecognized Doc Type Error | If the data contains a Doc Type that doesn't map to any Table 13 type (typo, invalid entry), throw an error. Excel template has dropdown validation so this is unlikely, but if it slips through, the app catches it. Defensive check. | Safety net — garbage in, error out. | NICE TO HAVE |
| N9: Background Processing for Large Datasets | Process invoices on a background thread so UI never freezes, regardless of dataset size (30,000+ invoices). No warning dialogs, no size limits — just handle it silently. | Articles paste huge datasets. App must stay responsive. | MUST HAVE |

---

## 5. BUSINESS RULES — KEEP / CHANGE / ADD

### Rules to KEEP exactly as-is:
- **R3 — Gap Analysis & Statistics:** Total = max−min+1, Missing = numbers not present in range, Cancelled = count of missing, Net Issued = unique invoices, From/To uses original invoice strings. Pure T13 arithmetic, audit confirmed bug-free. No discussion needed — GST law mandates the formula.
- **R4 — Padding Detection:** CHANGED. Old rule: if any sequence starts with '0', series is padded. New rule: If ALL sequences in a series start with '0' (like "001", "002"), treat as padded. If sequences are plain numbers (67, 109), don't pad. Never split a series because digit length changed — natural number growth (67 → 109) is one continuous series. [AUDIT CORRECTION: Original padding logic was too simplistic.]
- **R8 — Financial Year Rules:** Core FY rules stay as-is — Indian FY April–March, tax period MMYYYY, valid range 2000–2100, display as "2024-25". Statutory, no room for interpretation. ADD: Auto-detection engine (N4) must recognize FY variations inside document numbers — YY-YY (24-25), YYYY-YY (2024-25), YYYYYY (2425), and other formats clients use. These must be treated as fixed parts of the invoice pattern, not as sequence numbers.
- **R9 — Document Types (12 types per GST Table 13):** KEEP. All 12 types are from GST law, hardcoded. ADD mapping layer from simplified Excel names ("Invoice", "Credit Note", etc.) to full T13 names ("Invoice for outward supply", etc.) — already covered by N2.

### Rules to CHANGE:
- **R1 — Invoice Pattern Notation:** Old rule: User must manually type pattern using `[NNN]` and `*` notation. New rule: Auto-detect pattern from data first, always — even in single-column paste mode. Manual pattern entry stays as a hidden last-resort fallback only if auto-detection fails, not the primary method. Why: Articles struggle with the notation, no manual intervention preferred.
- **R2 — Series Grouping:** Old rule: Group by series key (fixed parts + wildcard values). New rule: Group by Doc Type FIRST, then by series key within each Doc Type. Internal mechanics (whitespace trimming, empty line skipping, Windows/Mac line ending handling) stay as-is — audit confirmed they work correctly, articles never interact with them directly. Change is only the addition of Doc Type as the first grouping level, which follows from the multi-doc-type engine (N5).
- **R5 — Warning Thresholds:** Old rule: Yellow warning boxes for >20% cancellation, ≥50 consecutive gaps, etc. New rule: Drop threshold-based warning boxes. Instead, show the actual list of missing/cancelled invoices at the bottom (already exists, keep it), AND add a duplicate invoices list showing which invoices appeared more than once. Show the data, don't just warn about it.
- **R6 — Excel File Validation:** DROPPED. Was tied to F5 (Previous GSTR-1 Excel Reader) which is dropped. New Excel COM connection (N1) has its own validation — header checking, not filename checking.
- **R7 — Continuity Checking Rules:** DROPPED. Tied to F6 which is dropped.
- **R10 — UI Layout Constants:** DROPPED as rigid constants. Auto-scaling (F8 rebuild) and the new multi-doc-type layout will determine these naturally during the build phase.

### Rules to ADD (not in original):
- **R11 — Header Validation for Excel COM:** When reading selected range, first row must contain "Doc Type" and "Doc No" in expected positions. If headers are missing or named differently, throw error for correct usage.
- **R12 — Doc Type Mapping Table:** "Invoice" → "Invoice for outward supply", "Credit Note" → "Credit Note", "Debit Note" → "Debit Note", "Refund Voucher" → "Refund Voucher", "Advance Received" → "Receipt Voucher". "Advance Adjusted" → SKIP entirely, does not go into T13.
- **R13 — Tab Detection for Paste Mode:** Count tabs per line to auto-detect input format: 2 tabs = 3 columns (D to F), 1 tab = 2 columns, no tabs = single column (old way). No manual mode selection needed.
- **R14 — Rule 46(b) CGST Rules 2017 Compliance:** The app's logic must respect the following statutory rules for invoice serial numbers: (1) Must be consecutive — gaps = cancellations, which is what T13 reports. (2) Max 16 characters. (3) One or multiple series per taxpayer is legal and expected. (4) Allowed characters: alphabets, numerals, hyphen (-) and slash (/) only. (5) Must be unique within a financial year — same number can legally repeat across FYs. (6) New series typically starts at FY boundary (April 1st) but restarting from 1 is not mandatory. The auto-detection engine (N4) must treat different FY series (e.g., "INV/24-25/001" and "INV/25-26/001") as separate series, not duplicates.

---

## 6. EDGE CASES — LESSONS FROM THE AUDIT

### Must handle (were handled in original — keep):
- **Duplicate invoices:** Duplicates come from multi-line-item invoices (same invoice, different items/rates = multiple rows in Sales sheet). Deduplicate for counting (one invoice = one count), but show which invoices appeared multiple times for transparency. Not an error — normal data behaviour.
- **Empty lines and whitespace in pasted data:** Silently skip empty lines, trim whitespace. Basic hygiene for messy paste jobs. Invisible to user, just works.
- **Doc Type present but Doc No missing:** If a row has a Doc Type but Doc No is blank/empty, throw error. Bad data — don't process silently.
- **Single invoice in a series:** From = To, Total = 1. Legitimate scenario (e.g., one refund voucher). Works correctly, keep.
- **Windows line endings (CRLF):** Handle CRLF in pasted text. Windows only — no Mac/Linux considerations needed.
- **Natural number growth across digit lengths:** Invoice 67 and invoice 109 are the same series — the client kept counting, not switched formats. App must NOT treat digit-length changes as series breaks or force padding. 67, 68... 99, 100, 101... 109 = one continuous series. [AUDIT CORRECTION: Audit described padding detection as checking if sequence starts with '0'. The real issue is broader — natural number growth within a series must be handled without splitting or forced padding.]

### Must handle (were NOT handled — gaps that bit you):
- **Auto-detection failure messaging:** If the auto-detection engine (N4) can't figure out a series pattern from the data, tell the user clearly — "Couldn't identify a series pattern in this data" — instead of producing garbage output. Only then fall back to manual pattern entry.
- **Bad data quality in invoice numbers:** Special characters beyond hyphen (-) and slash (/), spaces in the middle, or other non-Rule-46-compliant characters — throw error listing the offending entries so user can fix source data before processing. Don't silently process garbage.

### Not worth handling (over-engineering for my use case):
- **Adjacent wildcard ambiguity:** Users typing `**[1]` caused ambiguous regex. With auto-detection replacing manual pattern entry, this problem source is gone.
- **UI freeze on large datasets:** Already addressed by N9 (background processing).
- **Cross-OS compatibility (Linux/Mac):** Windows only. No need to handle missing Segoe UI fonts or batch file alternatives.

---

## 7. DESIGN PREFERENCES

- **Framework:** PyQt5 (same as CombiMatch and current tool)
- **Interface style:** Single page, no tabs. Left-right split — input on the left (Excel connect button, paste area, process button), results on the right (grouped by doc type, with copy button). Auto-scaling to screen size like CombiMatch.
- **Output format:** Results displayed in the app, grouped by Doc Type. One-click copy for DocIssued sheet format (Cols D–H) for pasting into Excel. Missing invoices list and duplicate invoices list shown per series.
- **File handling:** Excel COM connection for live workbook reading. No file browse dialogs for the primary workflow — connect to open Excel directly.
- **Error display:** Errors shown in the main window (bad headers, invalid Doc Types, Rule 46 violations in invoice numbers, Doc Type without Doc No). No silent failures.
- **OS:** Windows only. Segoe UI font. No cross-platform considerations.

---

## 8. WHAT I LEARNED (from the audit and rebuild discussion)

The biggest realization is that the original tool was solving yesterday's problem. It handled one document type at a time, which worked when we had time to segregate data manually. We don't have that time anymore — the multi-document-type engine is the real need now. The core math (gap detection, duplicate finding, Table 13 generation) is solid and doesn't need changing — the input method is what was holding us back. Two features that felt important during the build (continuity checking, auto-detect button) turned out to be unused in practice — features should earn their place through daily use, not theoretical usefulness. The pattern notation `[NNN]` and `*` was built for a developer's brain, not an article's — the rebuild should require zero manual pattern entry as default. Rule 46 of CGST Rules 2017 should be the legal backbone guiding how the app handles series, not just an afterthought. One principle above all: the app should understand the data, not ask the user to explain the data to it.

### Build Learnings from CombiMatch (apply to this rebuild):
- **Excel COM is fragile — build defensively.** SpecialCells(12) for filtered cells, single-cell bypass, duplicate grab prevention (don't re-add same source data), check if Excel is still open before grabbing. Use the battle-tested pattern from CombiMatch's excel_handler.py.
- **UI thread must never block.** Background processing (N9) is not optional. CombiMatch's stop button caused "Not Responding" because processing ran on the main thread. Use QThread properly from day one.
- **Auto-scaling must be tested on actual nComputing nodes.** Text size, layout, and widget spacing all looked different on different resolution nodes. Test on at least two screen sizes during build.
- **Background colour matters.** Don't use plain white — use a soft, non-painful background colour. CombiMatch switched mid-build.
- **Sub-phase build approach.** Build in small pieces, pause for manual testing after each sub-phase. Automated tests prove logic; manual testing proves experience. Both matter.
- **No bare `except:` clauses.** Always use `except Exception:` — bare except catches SystemExit and KeyboardInterrupt. CombiMatch had this issue repeatedly.
- **Features must actually work, not just show.** CombiMatch's smart bounds hints were showing but not functioning. If a feature is in the UI, it must be wired up and tested — no cosmetic stubs.

---

## 9. PARKING LOT

| Idea | When it came up | Priority | Status |
|------|----------------|----------|--------|
| Excel reading format — detailed spec for how the tool reads multi-document-type data from Excel | Section 1 | MUST HAVE | ADDRESSED in Section 4 (N1) |
| Rule 46 CGST Rules 2017 — Extract as a SKILL.md for reuse across GST tools (invoice numbering rules, series requirements, FY boundaries) | Section 4 (N5 discussion) | NICE TO HAVE | Parked — post-rebuild action item |
| Excel COM filtered-cell-reading SKILL.md — Extract the battle-tested pattern from CombiMatch (SpecialCells(12), single-cell bypass, bulk read with fallback, format detection) for reuse | CombiMatch build learnings | NICE TO HAVE | Parked — post-rebuild action item |

---
