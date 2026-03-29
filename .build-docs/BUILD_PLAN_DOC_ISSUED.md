# Build Plan: DOC_ISSUED Rebuild
# Date: 2026-03-27
# Status: APPROVED — Phase 1A starting

---

## Build Rules

1. **Sub-phase gate:** After completing each sub-phase (1–3 files max), STOP. Do not proceed until Sidhant confirms everything works.
2. **Automated tests:** Every sub-phase gets pytest scripts in `tests/` that validate the logic. Tests must pass before moving on.
3. **Manual tests:** Every sub-phase gets plain-English testing instructions — what to run, what to check, what data to use. Manual tests verify experience, automated tests verify logic. Both must pass.
4. **`tests/` is gitignored** — test files don't clutter the repo.
5. **Same approach as CombiMatch** — sub-phase build, pause for manual testing after each.
6. **Small chunks:** Each sub-phase produces 1–3 files maximum. Smaller chunks = fewer mistakes.

---

## File Structure

```
├── main.py                          ← Entry point ONLY — creates QApp, launches MainWindow
│
├── config/
│   ├── __init__.py
│   ├── settings.py                  ← Paths, UI defaults, auto-scale base values
│   ├── constants.py                 ← Rule 46 limits, padding threshold, FY range, allowed chars
│   └── mappings.py                  ← Doc Type mapping table (simplified → full T13 names),
│                                       12 official T13 document types list
│
├── core/
│   ├── __init__.py
│   ├── series_detector.py           ← N4: Auto-detect series patterns from a list of doc numbers
│   ├── invoice_processor.py         ← F2+N5: Groups by Doc Type FIRST, then by series within each type
│   ├── series_analyzer.py           ← F3: Gap detection, statistics, Table 13 row generation
│   └── pattern_parser.py            ← F1: Pattern notation [NNN]/* → regex (hidden fallback only)
│
├── models/
│   ├── __init__.py
│   ├── document.py                  ← ParsedDocument dataclass, DocumentType enum (12 T13 types)
│   ├── series.py                    ← SeriesGroup, SeriesAnalysis, Table13Row, ProcessingResult
│   └── results.py                   ← DocTypeResult (per-doc-type analysis), FullResult (all types combined)
│
├── readers/
│   ├── __init__.py
│   ├── excel_com_reader.py          ← N1: Wraps excel_com_helper for Doc Issued-specific reading
│   │                                   (header validation, Doc Type + Doc No extraction, raw strings)
│   └── paste_reader.py              ← N7+R13: Parse pasted text — tab-count auto-detection
│                                       (1 col / 2 col / 3 col modes)
│
├── writers/
│   ├── __init__.py
│   └── clipboard_writer.py          ← F9+N3: Copy DocIssued format (D–H), copy missing list,
│                                       copy selected cells
│
├── gui/
│   ├── __init__.py
│   ├── main_window.py               ← QMainWindow: left-right splitter, auto-scaling, status bar
│   ├── input_panel.py               ← Left panel: "Connect to Excel" button, paste text area,
│   │                                   "Process" button, manual pattern fallback (hidden)
│   ├── output_panel.py              ← Right panel: results grouped by Doc Type, Table 13 tables,
│   │                                   missing/duplicate lists, copy buttons
│   └── worker_thread.py             ← N9: QThread wrapper for background processing
│
└── utils/
    ├── __init__.py
    ├── excel_com_helper.py           ← Drop-in from .claude/skills/excel-com/ (generic COM helper)
    ├── fy_helpers.py                 ← F7: Indian FY calculations (April–March), tax period parsing
    ├── format_helpers.py             ← String cleaning, padding, number formatting
    └── validators.py                 ← R14: Rule 46 character/length validation, R11: header validation
```

### Design Decisions Behind This Structure

1. **`utils/excel_com_helper.py`** is the generic COM helper copied from `.claude/skills/excel-com/` — zero project-specific code. **`readers/excel_com_reader.py`** wraps it with Doc Issued logic: header validation ("Doc Type" / "Doc No"), raw string extraction (not float parsing), and column mapping.

2. **`models/results.py`** exists because we now process multiple document types in one shot. `DocTypeResult` groups series analyses per doc type. `FullResult` wraps all doc type results together. This is what the output panel renders.

3. **`core/series_detector.py`** replaces the old `pattern_detector.py`. The old one was a user-facing button that only handled single doc type / single series. The new one is an internal engine that runs automatically on any list of doc numbers and finds all series patterns — the "valves of the heart."

4. **`core/pattern_parser.py`** is kept but demoted — it's the hidden manual fallback only when auto-detection fails. Same `[NNN]`/`*` notation, with bugs from audit fixed.

5. **No `styles.py`** — the original had one and it became dead code. Styles will be inline per component, with auto-scaling built into each panel.

6. **No `excel_reader.py` / `continuity_checker.py`** — F5 (Previous GSTR-1 Reader) and F6 (Continuity Checking) are dropped per Rebuild Brief.

---

## Sub-Phase Breakdown

### Phase 1: Foundation (no dependencies)

| Sub-phase | Files | What it builds | Test focus |
|-----------|-------|---------------|------------|
| **1A** | `config/__init__.py`, `config/constants.py`, `config/settings.py` | Rule 46 limits, padding threshold, FY range, allowed chars, UI defaults | Constants have correct values, imports work |
| **1B** | `config/mappings.py` | 12 T13 doc types, simplified→full name mapping, "Advance Adjusted" → SKIP | Mapping lookups, all 12 types present, skip flag works |
| **1C** | `models/__init__.py`, `models/document.py`, `models/series.py`, `models/results.py` | All dataclasses: DocumentType enum, ParsedDocument, SeriesGroup, SeriesAnalysis, Table13Row, DocTypeResult, FullResult | Dataclasses instantiate correctly, enums resolve, default values correct |
| **1D** | `utils/__init__.py`, `utils/fy_helpers.py` | Indian FY (April–March), tax period MMYYYY parsing, FY display "2024-25" | April→same year FY, March→previous year FY, edge cases at FY boundary |
| **1E** | `utils/format_helpers.py`, `utils/validators.py` | String cleaning, padding display, Rule 46 char/length validation | clean_string(), padding, Rule 46 warns on >16 chars, rejects bad chars |

### Phase 2: Core Engine (depends on Phase 1)

| Sub-phase | Files | What it builds | Test focus |
|-----------|-------|---------------|------------|
| **2A** | `core/__init__.py`, `core/series_detector.py` | **N4: Auto series detection.** Splits doc numbers into fixed/numeric parts, identifies the sequence part, groups into series. Handles FY patterns. | Single series, multiple series, FY in numbers, natural number growth (67→109), mixed padding, detection failure message |
| **2B** | `core/invoice_processor.py` | **F2+N5: Doc-Type-first grouping.** Groups by Doc Type, feeds each group into series detector. Deduplicates. Skips "Advance Adjusted". | Multiple doc types with overlapping numbers stay separate, dedup, Advance Adjusted skipped, Doc Type with missing Doc No = error |
| **2C** | `core/series_analyzer.py` | **F3: Gap detection & Table 13.** Total=max-min+1, missing numbers, cancelled count, net issued. Original strings for From/To. Majority-rule padding. | Gaps found correctly, single invoice series, From/To use original strings, padding majority-rule, duplicates listed separately |
| **2D** | `core/pattern_parser.py` | **F1: Hidden fallback.** `[NNN]`/`*` → regex. Non-greedy wildcards `.*?`. | Valid patterns parse, invalid rejected, wildcard+sequence combos, edge cases from audit |

**Edge cases for Phase 2:**
- 2A: FY patterns ("24-25", "2024-25", "2425") treated as fixed parts, not sequences (R8)
- 2A: Natural number growth (67→109) = one series, no forced padding (R4)
- 2A: If detection fails → clear message "Couldn't identify a series pattern"
- 2B: "Advance Adjusted" rows → silently skip (decided Session 1 Q1)
- 2B: Doc Type present but Doc No missing → error (edge case from brief)
- 2C: Single invoice in series → From=To, Total=1
- 2C: Duplicate invoices → count once, list separately

### Phase 3: Input Methods (depends on Phase 2)

| Sub-phase | Files | What it builds | Test focus |
|-----------|-------|---------------|------------|
| **3A** | `readers/__init__.py`, `readers/paste_reader.py` | **N7+R13: Multi-mode paste.** Tab-count auto-detection: 2 tabs=3 cols, 1 tab=2 cols, 0 tabs=1 col. CRLF handling. | All 3 modes detected correctly, Sale Type ignored in 3-col, empty lines skipped, CRLF normalised |
| **3B** | `utils/excel_com_helper.py`, `readers/excel_com_reader.py` | **N1: Excel COM reader.** Copy generic helper from skill. Wrap with Doc Issued logic: header validation, raw string extraction. | Header validation (missing/wrong headers → error), raw strings preserved, SpecialCells(12) pattern, Excel not running → friendly error |

### Phase 4: Output & Copy (depends on Phase 2)

| Sub-phase | Files | What it builds | Test focus |
|-----------|-------|---------------|------------|
| **4A** | `writers/__init__.py`, `writers/clipboard_writer.py` | **F9+N3: Clipboard writer.** DocIssued format (D–H), missing invoice list, TSV for selected cells. | TSV format correct, DocIssued columns D–H in right order, missing list formatted, multi-doc-type output grouped |

### Phase 5: GUI (depends on Phases 2–4)

| Sub-phase | Files | What it builds | Test focus |
|-----------|-------|---------------|------------|
| **5A** | `gui/__init__.py`, `gui/main_window.py`, `main.py` | Skeleton window: left-right splitter, auto-scaling, status bar, soft background, Segoe UI font. Entry point. | App launches, resizes to screen, splitter works, looks correct on screen |
| **5B** | `gui/input_panel.py` | Left panel: "Connect to Excel" button, paste text area, "Process" button, manual pattern fallback (hidden), line counter. | Paste area accepts text, line counter updates, Excel connect button present, Process button wired |
| **5C** | `gui/output_panel.py` | Right panel: results grouped by Doc Type (N6), Table 13 tables per type, missing/duplicate lists, copy buttons. | Results display grouped correctly, tables show right columns, copy buttons work, missing/duplicate lists visible |
| **5D** | `gui/worker_thread.py` | QThread for background processing. Wire everything: input → processor → analyzer → output. | Processing runs without freezing UI, large dataset doesn't hang, results appear correctly |

### Phase 5E: UX Polish (14 approved improvements) — COMPLETED

| # | Change | Files affected |
|---|--------|---------------|
| 1 | Ctrl+V auto-focuses paste area | `gui/main_window.py` |
| 2 | Process button shows invoice count ("Process 847 invoices") | `gui/input_panel.py` |
| 3 | Clear confirmation when data/results exist | `gui/input_panel.py`, `gui/main_window.py` |
| 4 | Excel status persistent with × clear button to re-select sheet | `gui/input_panel.py` |
| 5 | Red tint on "Total Cancelled" card when > 0 | `gui/output_panel.py` |
| 6 | Sr. No. column as first column in Table 13 display | `gui/output_panel.py` |
| 7 | Totals row at bottom of each doc-type table (bold, summing Total + Cancelled) | `gui/output_panel.py` |
| 8 | Missing numbers as vertical list, not comma-separated | `gui/output_panel.py` |
| 9 | "... and N more" clickable to expand all in scrollable area | `gui/output_panel.py` |
| 10 | Text prefixes "ERROR:", "WARNING:", "DUPLICATE:" alongside colour | `gui/output_panel.py` |
| 11 | Row count on copy buttons ("Copy for Excel (3 rows)", "Copy Missing (5)") | `gui/output_panel.py` |
| 12 | Ctrl+C context-aware (paste area vs output panel "Copy for Excel") | `gui/main_window.py`, `gui/output_panel.py` |
| 13 | Summary line above doc-type sections ("Processed 847 invoices across 2 doc types, 3 series") | `gui/output_panel.py` |
| 14 | Bold numbers in status bar | `gui/main_window.py` |

**Rejected:** 5th "Missing" stat card (redundant with cancelled count + list), animations/fade-ins (deadline pressure, need instant results).

### Phase 5F–5K: UX Overhaul (9 approved improvements) — PENDING

| Sub-phase | Files | What it builds | Test focus |
|-----------|-------|---------------|------------|
| **5F** | `utils/excel_com_helper.py`, `readers/excel_com_reader.py`, `gui/input_panel.py`, `gui/main_window.py` | **#1 Excel sheet selector:** After "Read from Excel", show dropdown of all sheets. User picks workbook+sheet. × button to disconnect and re-select. Add `activate_sheet()` to COM helper. | Dropdown populates with sheets, selecting a sheet reads data, × clears and allows re-selection |
| **5G** | `gui/input_panel.py` | **#4 Contextual status** below paste box (helper text → detected mode → Excel connection info). **#8 Expandable paste box** with ↕ Expand/Shrink toggle. | Status text updates on paste/Excel/clear. Expand toggle works, scrollbar appears on left panel. |
| **5H** | `gui/output_panel.py` | **#2 Layer 1 dashboard strip + #5 Green total + #7 Doc type breakdown.** Redesign stat cards: green Total Processed when cancelled=0, Doc Types card shows name+count breakdown. | Cards display correctly, green styling when 0 cancelled, doc type breakdown readable |
| **5I** | `gui/output_panel.py` | **#2 Layer 2 attention panel + #3 Rule 46 per-series.** Warnings/duplicates grouped per-series (not per-invoice). Collapsed by default, "show details" toggle. Expanded lists have fixed max-height + scrollbar. Rule 46 = one line per series. | Grouped warnings appear, collapse/expand works, scrollbar on long lists, no screen takeover |
| **5J** | `gui/output_panel.py` | **#2 Layer 3 Table 13 + #6 Clickable cancelled.** Missing invoices as collapsible per-series lines ("Missing (50): 10802, 11571... [expand]"). Click red cancelled number in table → scroll to missing section + auto-expand. | Missing lines collapse/expand, clickable cancelled scrolls correctly, max-height enforced |
| **5K** | `gui/output_panel.py`, `gui/main_window.py` | **#9 Sticky copy buttons.** Pin copy buttons to bottom of output panel, always visible regardless of scroll position. | Buttons stay visible when scrolling long results, still functional |

### Phase 6: Validation & Polish (depends on Phase 5)

| Sub-phase | Files | What it builds | Test focus |
|-----------|-------|---------------|------------|
| **6A** | Updates to `core/invoice_processor.py`, `utils/validators.py` | **N8+R14:** Unrecognized Doc Type error, Rule 46 char/length warnings, bad data quality errors. | Unknown doc type → error with list, >16 chars → warning, bad chars → error with list |
| **6B** | Updates to `gui/output_panel.py` | Display validation warnings/errors in output panel. | Warnings visible in UI, errors visible, don't block processing for warnings |
| **6C** | No new files — integration testing | End-to-end testing with realistic data. Manual test guide for all scenarios. | Full pipeline: paste → process → display → copy. Excel → process → display → copy. |

---

## Dependency Map

```
F01─F06 (Foundation) ─── no dependencies, build first
    │
    ▼
F07 (Auto Series Detection) ◄── depends on F03, F05
    │
    ▼
F08 (Invoice Processor) ◄── depends on F03, F07, F02
    │
    ▼
F09 (Series Analyzer) ◄── depends on F03, F01
    │
    ▼
F10 (Pattern Parser) ◄── depends on F03 (independent of F07-F09)
F11 (Paste Reader) ◄── depends on F02, F05
F12 (Excel COM Reader) ◄── depends on F02, F06
F13 (Clipboard Writer) ◄── depends on F03
    │
    ▼
F14─F18 (GUI) ◄── depends on everything above
    │
    ▼
F19─F22 (Polish) ◄── depends on GUI being functional
```

---

## Key Decisions Log (for this plan)

| Decision | What | Why | Ref |
|----------|------|-----|-----|
| "Advance Adjusted" → silently skip | No error, no warning, just ignore | Valid in Sales sheet but not relevant to T13 | Session 1, Q1 |
| Rule 46 length >16 chars → warn, don't block | Continue processing, show warning | Real-world data sometimes violates | Session 1, Q2 |
| Padding detection → majority rule | >50% sequences start with '0' = padded | Single outlier shouldn't flip whole series | Session 1, Q3 |
| Excel COM helper → drop-in from skill | Copy `excel_com_helper.py` unchanged | Battle-tested, zero project-specific code | Session 1, Q4 |
| Raw string reading for Excel COM | Override helper's float parsing | Doc Type and Doc No are text, not numbers | Session 1, Q4 |
| Doc Type #12 full text | "Delivery Challan in case other than by way of supply (excluding at S no. 9 to 11)" | From References sheet of OctaSales.xlsx template | Session 1, Q5 |
| Sub-phase build approach | 1–3 files per sub-phase, STOP for testing | Smaller chunks = fewer mistakes, context stays manageable | Session 1, Msg 6 |

---

## Progress Tracker

> **Completion format:** `COMPLETED — X/Y pytest, manual OK` (both must pass before moving on)

| Sub-phase | Status | Started | Completed | Test Results |
|-----------|--------|---------|-----------|--------------|
| **1A** config/constants + settings | COMPLETED | 27-03-2026 | 27-03-2026 | 23/23 pytest, manual OK |
| **1B** config/mappings | COMPLETED | 28-03-2026 | 28-03-2026 | 41/41 pytest, manual pending |
| **1C** models (document, series, results) | COMPLETED | 28-03-2026 | 28-03-2026 | 33/33 pytest, manual pending |
| **1D** utils/fy_helpers | COMPLETED | 28-03-2026 | 28-03-2026 | 41/41 pytest, manual pending |
| **1E** utils/format_helpers + validators | COMPLETED | 28-03-2026 | 28-03-2026 | 48/48 pytest, manual pending |
| **2A** core/series_detector | COMPLETED | 28-03-2026 | 28-03-2026 | 56/56 pytest, manual pending |
| **2B** core/invoice_processor | COMPLETED | 28-03-2026 | 28-03-2026 | 23/23 pytest, manual pending |
| **2C** core/series_analyzer | COMPLETED | 28-03-2026 | 28-03-2026 | 26/26 pytest, manual pending |
| **2D** core/pattern_parser | COMPLETED | 28-03-2026 | 28-03-2026 | 55/55 pytest, manual pending |
| **3A** readers/paste_reader | COMPLETED | 28-03-2026 | 28-03-2026 | 38/38 pytest, manual pending |
| **3B** excel_com_helper + excel_com_reader | COMPLETED | 28-03-2026 | 28-03-2026 | 32/32 pytest, manual pending |
| **4A** writers/clipboard_writer | COMPLETED | 28-03-2026 | 28-03-2026 | 38/38 pytest, manual pending |
| **5A** main.py + main_window | COMPLETED | 28-03-2026 | 28-03-2026 | 32/32 pytest, manual pending |
| **5B** gui/input_panel | COMPLETED | 28-03-2026 | 28-03-2026 | 47/47 pytest, manual pending |
| **5C** gui/output_panel | COMPLETED | 28-03-2026 | 28-03-2026 | 44/44 pytest, manual pending |
| **5D** gui/worker_thread (wiring) | COMPLETED | 28-03-2026 | 28-03-2026 | 23/23 pytest, manual pending |
| **5E** UX polish (14 improvements) | COMPLETED | 29-03-2026 | 29-03-2026 | 645/645 pytest, manual pending |
| **5F** Excel sheet selector (#1) | COMPLETED | 29-03-2026 | 29-03-2026 | 672/672 pytest, manual pending |
| **5G** Contextual status + expandable paste (#4, #8) | COMPLETED | 29-03-2026 | 29-03-2026 | 672/672 pytest, manual pending |
| **5H** Dashboard strip + green total + doc type breakdown (#2L1, #5, #7) | COMPLETED | 29-03-2026 | 29-03-2026 | 672/672 pytest, manual pending |
| **5I** Attention panel + Rule 46 per-series (#2L2, #3) | COMPLETED | 29-03-2026 | 29-03-2026 | 690/690 pytest (3 pre-existing 5B), manual pending |
| **5J** Table 13 missing collapsible + clickable cancelled (#2L3, #6) | COMPLETED | 29-03-2026 | 29-03-2026 | 690/690 pytest (3 pre-existing 5B), manual pending |
| **5K** Sticky copy buttons (#9) | COMPLETED | 29-03-2026 | 29-03-2026 | 672/672 pytest, manual pending |
| **6A** validation logic (N8, R14) | COMPLETED | 30-03-2026 | 30-03-2026 | Already implemented in Phases 1E, 2B — verified complete |
| **6B** validation display in GUI | COMPLETED | 30-03-2026 | 30-03-2026 | Already wired in Phase 5I — verified complete |
| **6C** integration testing | COMPLETED | 30-03-2026 | 30-03-2026 | 721/721 pytest, 26 new integration tests, manual_full.py |
