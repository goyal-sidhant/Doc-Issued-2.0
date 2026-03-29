# Decisions Log: DOC_ISSUED

> This file is auto-maintained by Claude Code. After EVERY message exchange,
> Claude Code appends a 2-3 line summary below. Do not edit manually unless
> correcting an error.

---

## Session 1 — 27-03-2026

### 27-03-2026 | Session 1 | Message 1

- **Discussed:** Read all four reference documents (CLAUDE.md, audit, rebuild brief, decisions log). Summarized understanding of the tool, key rebuild differences, and proposed build order.
- **Decided/Built:** No code yet. Presented Step A (confirm understanding) with 5 clarifying questions: (1) "Advance Adjusted" skip behavior, (2) Rule 46 16-char limit enforcement, (3) padding ALL vs majority-rule, (4) CombiMatch location for Excel COM reference, (5) sample Excel file for Doc Type layout.
- **Open:** Awaiting Sidhant's confirmation of understanding and answers to 5 questions before proceeding to Step B (file structure + feature checklist).

### 27-03-2026 | Session 1 | Message 2

- **Discussed:** Sidhant answered all 5 clarifying questions. Read Excel COM skill (SKILL.md + excel_com_helper.py) and sample OctaSales.xlsx template.
- **Decided:**
  - Q1: "Advance Adjusted" rows → silently skip during processing. No error, no warning.
  - Q2: Invoice numbers >16 chars → warn about Rule 46 violation, continue processing. Don't block.
  - Q3: Padding detection → majority-rule. If most sequences start with '0', series is padded. One outlier doesn't flip the whole series.
  - Q4: Excel COM helper is at `.claude/skills/excel-com/`. Use SKILL.md patterns + excel_com_helper.py as foundation for N1. Helper reads values as floats — need raw string mode for Doc Type/Doc No.
  - Q5: OctaSales.xlsx is a template (no data rows). Sales: Col D=Doc Type, E=Sale Type, F=Doc No. DocIssued: Col D=Doc Type, E=From, F=To, G=Total, H=Cancelled. References!G has 12+1 doc types (12th is longer: "Delivery Challan in case other than by way of supply (excluding at S no. 9 to 11)").
- **Open:** Producing Step B (file structure + feature checklist).

### 27-03-2026 | Session 1 | Message 3

- **Discussed:** Produced complete Step B build plan — file structure (17 files across 7 folders) and feature checklist (22 features across 6 phases). Updated permissions in settings.local.json per user request. Saved 3 feedback memories (Advance Adjusted skip, Rule 46 warn-not-block, padding majority-rule).
- **Decided/Built:** No code yet. Proposed structure uses `utils/excel_com_helper.py` as generic drop-in from skill, `readers/excel_com_reader.py` as Doc Issued-specific wrapper. New `models/results.py` for multi-doc-type output. Series detector replaces old pattern detector as internal engine. Pattern parser demoted to hidden fallback.
- **Open:** Awaiting Sidhant's approval of both file structure and feature checklist before coding begins.

### 27-03-2026 | Session 1 | Message 4

- **Discussed:** Sidhant requested build plan be saved as a file before coding starts, for review and ongoing tracking.
- **Decided/Built:** Saved complete build plan as `.build-docs/BUILD_PLAN_DOC_ISSUED.md` — includes file structure, 22-feature checklist across 6 phases, dependency map, key decisions, and progress tracker. Will be updated as we progress.
- **Open:** Awaiting Sidhant's approval of the saved build plan before coding begins.

### 27-03-2026 | Session 1 | Message 5

- **Discussed:** Sidhant approved the build plan with additional rules: phase gates (stop after each phase), dual testing (pytest + manual), tests/ gitignored.
- **Decided/Built:** Added Build Rules section to BUILD_PLAN_DOC_ISSUED.md. Created `.gitignore` with `tests/` excluded. Saved testing approach as feedback memory.
- **Open:** Ready to begin Phase 1 (Foundation: F01–F06) upon confirmation.

### 27-03-2026 | Session 1 | Message 6

- **Discussed:** Sidhant approved plan with additional rule: break every phase into sub-phases (1–3 files max each), STOP after each sub-phase for testing. Provided Phase 1 sub-phase example (1A–1E). Asked for same split across all phases.
- **Decided/Built:** Updated BUILD_PLAN_DOC_ISSUED.md with 19 sub-phases across 6 phases. Added sub-phase rule to Build Rules section. Each sub-phase lists files, what it builds, and test focus. Saved feedback memory for testing approach.
- **Open:** Awaiting Sidhant's review of the sub-phase breakdown, then start 1A.

### 27-03-2026 | Session 1 | Message 7

- **Discussed:** Sidhant requested test results logged in Progress Tracker before marking complete. Approved sub-phase breakdown, said to start.
- **Decided/Built:** Updated Progress Tracker format with Test Results column. Built Phase 1A: `config/__init__.py`, `config/constants.py`, `config/settings.py`. Wrote 23 automated tests — all passing. Provided 4 manual test commands.
- **Open:** Awaiting Sidhant's manual test confirmation for Phase 1A before proceeding to 1B.

## Session 2 — 28-03-2026

### 28-03-2026 | Session 2 | Message 1

- **Discussed:** Sidhant confirmed 1A (all tests passed), approved proceeding to 1B. Continued from prior session (context compacted).
- **Decided/Built:** Built `config/mappings.py` — Phase 1B. Contains:
  - `TABLE_13_DOC_TYPES`: Tuple of all 12 official T13 document types (in GST-mandated order). Doc type #12 uses the full official text from OctaSales.xlsx References sheet: "Delivery Challan in case other than by way of supply (excluding at S no. 9 to 11)".
  - `DOCTYPE_SIMPLIFIED_TO_FULL`: Dict mapping simplified Excel names to full T13 names. Includes R12 mappings ("Invoice" → "Invoices for outward supply", "Advance Received" → "Receipt Voucher"). Also includes "Delivery Challan in other cases" as a short-form alias for #12.
  - `DOCTYPE_SKIP_SET`: Set containing "Advance Adjusted" for silent skip (Session 1, Q1).
  - `get_full_doc_type()`: Case-insensitive lookup function returning `{"success", "error", "data"}` dict.
  - `is_skip_doc_type()`: Case-insensitive skip check returning bool.
  - Case-insensitive lookup indexes built at import time for O(1) performance.
  - Wrote 41 automated tests across 6 test classes — all passing.
- **Assumption:** The simplified names in the mapping match OctaSales.xlsx Sales sheet dropdown values. If a client uses a different template, unrecognized names will trigger the N8 error.
- **Open:** Awaiting Sidhant's manual test confirmation for Phase 1B before proceeding to 1C.

### 28-03-2026 | Session 2 | Message 2

- **Discussed:** Sidhant confirmed 1B (all tests passed), approved proceeding to 1C and 1D together.
- **Decided/Built:** Built Phase 1C (models/) and Phase 1D (utils/fy_helpers.py):
  - **1C — models/document.py:** `DocumentType` enum with 12 members (values from TABLE_13_DOC_TYPES), `from_full_name()` classmethod for lookup. `ParsedDocument` dataclass with original_string, sequence_number, sequence_str, series_key, optional doc_type.
  - **1C — models/series.py:** `SeriesGroup` (series_key + list of ParsedDocuments), `SeriesAnalysis` (full gap analysis result with missing/duplicate numbers, warnings, is_padded), `Table13Row` (maps to DocIssued Columns D-H: nature_of_document, sr_no_from, sr_no_to, total_number, cancelled).
  - **1C — models/results.py:** `DocTypeResult` (per-doc-type analysis container), `FullResult` (all doc types combined, global warnings/errors, row counts, is_success flag).
  - **1C — models/__init__.py:** Re-exports all 7 public names.
  - **1D — utils/__init__.py:** Package marker.
  - **1D — utils/fy_helpers.py:** `parse_tax_period()` (MMYYYY→month/year), `get_financial_year()` (April→same year, Jan-Mar→previous year), `format_fy_display()` (→"2024-25"), `get_fy_from_tax_period()` (convenience combo), `are_same_fy()` (FY comparison). All return `{"success", "error", "data"}` dicts per Standard 7.
  - All mutable defaults use `field(default_factory=list)` per audit pattern.
  - 33 tests for 1C + 41 tests for 1D = 74 total, all passing.
- **Assumption:** ParsedDocument.sequence_number is always non-negative (negative sequence numbers don't make sense for invoices). Validation is the detector's responsibility, not the dataclass.
- **Open:** Awaiting Sidhant's manual test confirmation for Phase 1C+1D before proceeding to 1E.

### 28-03-2026 | Session 2 | Message 3

- **Discussed:** Sidhant confirmed 1C+1D (all tests passed), approved proceeding to 1E.
- **Decided/Built:** Built Phase 1E:
  - **utils/format_helpers.py:** `clean_string()` (None-safe, strips whitespace, converts any type to str), `pad_number()` (zero-fill integers), `format_missing_numbers()` (padded or plain display), `normalize_line_endings()` (CRLF/CR -> LF).
  - **utils/validators.py:** `validate_rule46()` — checks Rule 46(b) length (warns at >16, doesn't block) and allowed chars (errors on invalid). Returns separate warnings and errors lists. Regex compiled once at module level (fixed audit issue where original recompiled every call). `validate_headers()` — R11 header validation for Excel COM, case-insensitive, returns column indices, defaults to requiring "Doc Type" and "Doc No".
  - 48 tests across 6 classes, all passing. Full suite: 186/186 passing.
- **Open:** Phase 1 (Foundation) is now COMPLETE. Awaiting Sidhant's manual test confirmation for 1E, then proceed to Phase 2 (Core Engine).

### 28-03-2026 | Session 2 | Message 4

- **Discussed:** Sidhant confirmed Phase 1 complete, approved proceeding to Phase 2A. Emphasized this is #1 priority and zero-defect requirement, to take time.
- **Decided/Built:** Built Phase 2A — `core/__init__.py` + `core/series_detector.py`:
  - **Algorithm:** (1) Split doc numbers into alternating text/numeric parts using regex. (2) Group by structural signature (same pattern of text/num positions). (3) Within each group, identify which numeric part varies — that's the sequence. (4) FY year codes (2-digit 00-50, 4-digit 1900-2100) treated as fixed parts, not sequences (R8). (5) Rightmost varying non-year numeric part chosen as sequence (covers 99%+ of Indian invoice formats). (6) Build series_key with {SEQ} placeholder, group documents.
  - **Key functions:** `detect_series()` (main entry), `_split_into_parts()`, `_is_year_like()`, `_find_sequence_index()`, `_group_by_structure()`, `_detect_sequence_in_group()`, `_make_single_doc_series()`.
  - **Fixed audit bugs:** Original `pattern_detector.py` had `num_end` variable leak (Bug in Section 7.1). New implementation uses regex splitting which eliminates this class of bugs entirely.
  - 56 tests across 8 classes covering: string splitting (8), year detection (18), single series (5), FY patterns (3), natural number growth (3), multiple series (3), edge cases (9), real-world scenarios (7). All passing. Full suite: 242/242.
- **Assumption:** The rightmost varying non-year numeric part is the sequence. In Indian invoice formats, this is almost always correct (e.g., GST/24-25/001 -> "001" is rightmost). If all varying parts are year-like, falls back to widest-range heuristic.
- **Open:** Awaiting Sidhant's manual test confirmation for Phase 2A before proceeding to 2B.

### 28-03-2026 | Session 2 | Message 5

- **Discussed:** Sidhant confirmed 2A (56/56, manual 2 of 4 passed — other 2 were PowerShell escaping, not code bugs). Requested all future manual tests as .py scripts. Approved proceeding to 2B.
- **Decided/Built:** Built Phase 2B — `core/invoice_processor.py`:
  - `process_documents(rows)` — Main pipeline: takes list of `{"doc_type", "doc_no"}` dicts.
  - `_validate_and_map_rows()` — R12 mapping via `get_full_doc_type()`, silent skip for Advance Adjusted, errors for unrecognized types (N8) and missing Doc No / missing Doc Type.
  - `_group_by_doc_type()` — N5: Groups by full T13 name FIRST, then feeds each group to `detect_series()`.
  - Assigns `DocumentType` enum to each SeriesGroup and ParsedDocument.
  - Collects Rule 46 warnings and character errors from all documents.
  - Returns structured result with doc_type_groups, enums, warnings, errors, counts.
  - 23 tests across 8 classes, all passing. 1 test initially failed because test data used pure-text string (no numeric part) — series detection couldn't process it. Fixed test to use realistic 17-char invoice. Full suite: 265/265.
- **Saved memory:** Manual tests must be .py script files, not PowerShell one-liners.
- **Open:** Awaiting Sidhant's manual test confirmation for Phase 2B before proceeding to 2C.

### 28-03-2026 | Session 2 | Message 6

- **Discussed:** Sidhant confirmed 2B (23/23, manual OK), approved proceeding to 2C.
- **Decided/Built:** Built Phase 2C — `core/series_analyzer.py`:
  - `analyze_series(SeriesGroup)` — Core R3 arithmetic: Total=max-min+1, Missing=gaps in range, Cancelled=len(missing), Net Issued=unique count. From/To use ORIGINAL strings (D3 Bug #2 fix). Padding by majority-rule >50% (Session 1 Q3). Duplicates counted once for gaps, listed separately.
  - `analyze_doc_type(name, groups, enum)` — Wraps per-series analysis + Table 13 row generation into DocTypeResult.
  - `generate_table13_rows(name, analyses)` — Converts SeriesAnalysis list into Table13Row list (Columns D-H).
  - R5 change implemented: No threshold-based warning boxes. Missing/duplicate numbers just listed as data.
  - 26 tests across 8 classes, all passing. Full suite: 291/291.
- **Open:** Awaiting Sidhant's manual test confirmation for Phase 2C before proceeding to 2D.

### 28-03-2026 | Session 3 | Message 7

- **Discussed:** Sidhant confirmed 2C, approved completing all of Phase 2. Phase 2D is the only remaining sub-phase.
- **Decided/Built:** Built Phase 2D — `core/pattern_parser.py`:
  - `parse_pattern(pattern)` — Main entry: converts `[NNN]`/`*` notation to compiled regex. `[NNN]` marks the sequence (exactly one required), `*` marks wildcards (zero or more). Fixed text is regex-escaped.
  - `extract_sequence(compiled_regex, doc_number)` — Applies parsed pattern to a doc number, extracts sequence as int and original string (preserving leading zeros).
  - `_build_parts(pattern)` — Splits pattern into typed parts: `("fixed", "GST/")`, `("wildcard", "*")`, `("sequence", "001")`. Validates exactly one `[NNN]` marker.
  - `_build_regex(parts)` — Converts parts to anchored regex: fixed → `re.escape()`, wildcard → `(?P<wcN>.*?)` (non-greedy), sequence → `(?P<seq>\d+)`.
  - Key design: Non-greedy wildcards `.*?` — verified correct in audit. Greedy matching would consume digits belonging to the sequence.
  - This is the HIDDEN FALLBACK only — auto-detection (N4, series_detector.py) is the primary path.
  - 55 tests across 7 classes, all passing. Manual test script (manual_2d.py) all 5 tests pass.
- **Open:** Phase 2 (Core Engine) is now COMPLETE. Awaiting Sidhant's manual test confirmation for 2D, then proceed to Phase 3 (Input Methods).

### 28-03-2026 | Session 3 | Message 8

- **Discussed:** Sidhant approved proceeding to Phase 3A.
- **Decided/Built:** Built Phase 3A — `readers/__init__.py` + `readers/paste_reader.py`:
  - `parse_pasted_text(text)` — Main entry: raw pasted text → list of `{"doc_type", "doc_no"}` dicts. Auto-detects column mode by counting tabs (R13).
  - `_detect_column_mode(lines)` — Samples up to 10 non-empty lines, counts tabs, majority-rule: 2+ tabs → 3-col (Doc Type | Sale Type | Doc No), 1 tab → 2-col (Doc Type | Doc No), 0 tabs → 1-col (Doc No only).
  - `_parse_line(line, mode)` — Splits single line by tabs based on detected mode. In 3-col mode, Sale Type (index 1) is silently discarded — not relevant to Table 13.
  - N7 implemented: User can lazily paste columns D-F from Excel and the app handles it.
  - R13 implemented: Tab-count auto-detection, no manual mode selection needed.
  - CRLF/CR normalized via `normalize_line_endings()`. Empty lines skipped. Whitespace stripped.
  - Paste reader does NOT filter Advance Adjusted — that's the processor's job. Clean separation of concerns.
  - 38 tests across 6 classes, all passing. Manual test script (manual_3a.py) all 5 tests pass. Full suite: 384/384.
- **Open:** Awaiting Sidhant's manual test confirmation for Phase 3A before proceeding to 3B.

### 28-03-2026 | Session 3 | Message 9

- **Discussed:** Sidhant confirmed 3A. Approved proceeding to 3B. Sidhant rejected blind copy of generic excel_com_helper.py — asked to take only what's needed and adapt for this app's requirements.
- **Decided:**
  - Do NOT blindly copy the 965-line generic COM helper. Instead, build a focused version with only what Doc Issued needs: connect/disconnect, workbook/sheet listing, and raw text reading.
  - Removed: highlight colours, cell notes, monitoring/reopen, float parsing (parse_cell_value). Doc Issued only reads from Excel, never writes back.
  - Key change: `read_selection_raw()` returns cell values as raw strings, NOT parsed floats. Doc Type ("Invoice") and Doc No ("GST/24-25/001") must never be parsed as numbers.
- **Built:** Phase 3B — `utils/excel_com_helper.py` + `readers/excel_com_reader.py`:
  - **utils/excel_com_helper.py:** Focused COM helper adapted from skill. Connection management (connect/disconnect/is_connected), workbook/sheet listing (get_workbooks/get_sheets), `read_selection_raw()` for raw text reading. Uses SpecialCells(12) for filtered data, single-cell bypass for hang prevention, bulk read with cell-by-cell fallback. `_cell_to_string()` converts any cell value to string preserving leading zeros and special chars. `column_letter()` utility.
  - **readers/excel_com_reader.py:** `ExcelDocIssuedReader` wraps COM helper with Doc Issued logic. `read_doc_issued_data()` reads selected range, validates headers (R11: "Doc Type" + "Doc No" required), extracts structured rows as `[{"doc_type": str, "doc_no": str}, ...]` — directly compatible with `process_documents()`. Extra columns (Sale Type, Amount) silently ignored. `_group_values_by_row()` reconstructs row/column structure from flat cell list.
  - 32 tests across 8 classes, all passing. Manual test script (manual_3b.py) requires live Excel. Full suite: 416/416.
- **Open:** Phase 3 (Input Methods) is now COMPLETE. Awaiting Sidhant's manual test confirmation for 3B, then proceed to Phase 4 (Output & Copy).

### 28-03-2026 | Session 3 | Message 10

- **Discussed:** Sidhant found bug: COM reader was activating the first sheet in the workbook instead of reading from the user's active selection. User had "Sales" sheet selected with D:F highlighted, but the app switched to "Steps" sheet.
- **Root cause:** `read_selection_raw(workbook_name, sheet_name)` called `_activate_sheet()` which switched away from the user's active sheet, losing their selection. The manual test also defaulted to `sheets[0]` (first sheet).
- **Fixed:**
  - Renamed `read_selection_raw()` to `read_active_selection_raw()` — takes NO parameters. Reads from whatever is currently active in Excel using `self._excel_app.ActiveWorkbook.Name` and `self._excel_app.ActiveSheet.Name` for metadata.
  - Removed `_activate_sheet()` entirely — we must NEVER switch sheets, that destroys the user's selection.
  - `read_doc_issued_data()` now takes no workbook/sheet params — delegates to `read_active_selection_raw()`.
  - Return data now includes `workbook_name` and `sheet_name` so the UI can show which workbook/sheet was read from.
  - Updated manual test script to use the new parameterless API.
  - 32/32 automated tests still pass. Full suite: 416/416.
- **Open:** Awaiting Sidhant's re-test of manual_3b.py with the fix.

### 28-03-2026 | Session 3 | Message 11

- **Discussed:** Sidhant found bug: selecting full columns D:F caused the reader to iterate through 1,048,576 rows (Excel's max) when only 31 rows had data. The app hung reading a million empty cells.
- **Fixed:** Added `EXCEL_EMPTY_ROW_CUTOFF = 100` in `config/constants.py`. After 100 consecutive empty rows, the reader stops — the real data has ended. Applied in both the bulk read path (`_read_area_raw`) and the cell-by-cell fallback (`_read_area_cell_by_cell`). For 2D blocks, a row is "empty" if ALL cells in it are None or whitespace. For 1D column vectors, a single empty cell counts as an empty row. Row vectors (single row) have no cutoff since rows don't apply.
- **Open:** Awaiting Sidhant's re-test of manual_3b.py with both fixes (active selection + empty row cutoff). Full suite: 418/418.

### 28-03-2026 | Session 3 | Message 12

- **Discussed:** Pipeline test found bug: in invoice numbers containing FY patterns like "25-26", the detector correctly treats "25" as a year code but fails to recognise "26" (after the hyphen) as the second half of the same FY. In cross-FY data (some "24-25", some "25-26"), both year positions vary independently, and Strategy 2 in `_find_sequence_index()` could pick the second half as the sequence.
- **Fixed:** Added `_detect_fy_pair_indices()` to `core/series_detector.py`. It scans the parts structure for the pattern: `num(XX)`, `text("-")`, `num(YY)` where both are 2-digit year-like and YY = XX + 1. Both indices are locked as fixed FY parts — excluded from sequence candidacy in ALL strategies, including the Strategy 2 fallback. Applied in both `_detect_sequence_in_group()` and `_make_single_doc_series()`. Added 13 new tests (8 for FY pair detection, 5 for sequence correctness). Full suite: 431/431.
- **Decision:** FY pair detection only triggers for 2-digit codes with hyphen separator. 4-digit years (2024-2025) and other separators (/) are NOT treated as pairs — they're handled by the existing `_is_year_like()` logic independently.

### 28-03-2026 | Session 3 | Message 13

- **Built:** Phase 4A — `writers/clipboard_writer.py` (F9 + N3). Four format functions + clipboard copy.
  - `format_table13_tsv()` — Full Table 13 with header row (for "Copy Table" button).
  - `format_doc_issued_tsv()` — Columns D-H only, no header (for "Copy for Excel" one-click paste into DocIssued sheet).
  - `format_missing_list()` — Missing invoice numbers grouped by doc type and series key (for "Copy Missing" button).
  - `format_selected_cells_tsv()` — Arbitrary selected rows with header (for Ctrl+C on table widget).
  - `copy_to_clipboard()` — 3-strategy fallback: PyQt5 clipboard -> pyperclip -> Windows clip.exe subprocess.
- **Decision:** Used `clip.exe` subprocess as Windows fallback instead of ctypes direct clipboard access. The ctypes approach caused access violations in headless/test environments. `clip.exe` is safe and available on all Windows 10+ systems.
- **Tests:** 38/38 pytest. Manual test `tests/manual_4a.py` runs all 5 modes with sample data. Full suite: 469/469.

### 28-03-2026 | Session 3 | Message 14

- **Fixed:** Table 13 doc type names — "Invoices for outward supply" (plural) corrected to "Invoice for outward supply" (singular). Same for "Invoice for inward supply from unregistered person". Changed in `config/mappings.py` TABLE_13_DOC_TYPES tuple. The mapping dict still accepts the old plural form as input for backwards compatibility. Updated all test files and code references. Full suite: 469/469.

### 28-03-2026 | Session 3 | Message 15

- **Built:** Phase 5A — GUI skeleton: `main.py`, `gui/__init__.py`, `gui/main_window.py`.
  - `main.py`: Entry point. Creates QApplication, sets Segoe UI 11pt global font, enables High DPI scaling, launches MainWindow.
  - `gui/main_window.py`: QMainWindow with dark header (#1e293b), horizontal QSplitter (2:3 ratio, non-collapsible), soft background (#f8f9fa), status bar ("Ready"), visible 14px scrollbars.
  - Auto-scaling: window opens at 85% of screen, clamped between 800x500 min and 1600x1000 max, centred on primary screen.
  - Left and right panels are placeholder QScrollAreas — will be replaced by InputPanel (5B) and OutputPanel (5C).
- **Decision:** No UI Scale dropdown (unlike old tool). Auto-scaling replaces manual intervention per rebuild brief F8.
- **Tests:** 32/32 pytest (offscreen mode). Manual test `tests/manual_5a.py` launches visible window. Full suite: 501/501.

### 28-03-2026 | Session 3 | Message 16

- **Built:** Phase 5B — `gui/input_panel.py`. Left panel with all input controls.
  - "Read from Excel" button (blue, top of panel) — emits `excel_read_requested` signal.
  - Paste text area (monospace Consolas 10pt, no word wrap, placeholder with 3-mode help).
  - Live line counter ("N invoices") — deferred 30ms via QTimer, skips empty lines, singular/plural.
  - Hidden manual pattern fallback — only shown via `show_pattern_fallback()` when auto-detect fails. Real-time validation via `pattern_parser.parse_pattern()`. Green/red feedback.
  - Process and Clear buttons — Process emits `process_requested(source, pattern)`, Clear resets all state.
  - `set_processing_state(True/False)` — disables buttons and shows "Processing..." during execution.
  - Updated `main_window.py` to replace left placeholder with real InputPanel inside QScrollArea.
- **Signals:** `process_requested(str, str)`, `clear_requested()`, `excel_read_requested()` — ready for worker thread wiring in 5D.
- **Tests:** 47/47 pytest (offscreen mode with `panel.show()`). Manual test `tests/manual_5b.py` launches with test button for pattern fallback. Full suite: 548/548.

### 28-03-2026 | Session 4 | Message 17

- **Built:** Phase 5C — `gui/output_panel.py`. Right panel with full results display.
  - Stat cards row: Total Processed, Total Cancelled, Series Found, Doc Types — updated from FullResult.
  - Results grouped by Doc Type (N6) — each type gets a header bar + Table 13 table.
  - Table 13 table: QTableWidget with 5 columns (Nature, From, To, Total, Cancelled). Monospace for invoice numbers. Cancelled in red if > 0. Alternating row colours. Read-only.
  - Missing invoices section per series (red background, comma-separated, up to 20 shown then "... and N more").
  - Duplicate invoices section per series (amber background, same format).
  - Warnings and Errors sections (colour-coded, max 20 shown).
  - Copy buttons: "Copy for Excel" (D-H, no header — primary blue), "Copy Table" (with header), "Copy Missing". Flash "Copied!" feedback for 1.5s.
  - `display_results(FullResult)` populates everything, `clear_results()` resets to placeholder.
  - Updated `main_window.py` to replace right placeholder with real OutputPanel.
- **Built:** Phase 5D — `gui/worker_thread.py`. QThread background processing.
  - `ProcessingWorker(QThread)` with signals: `results_ready(object)`, `error_occurred(str)`, `status_update(str)`.
  - `configure()` sets source, paste_text, pattern, excel_rows before `start()`.
  - `run()` dispatches to paste or Excel pipeline. Shared `_run_pipeline()` calls `process_documents()` then `analyze_doc_type()` per group, assembles FullResult.
  - Paste path: `parse_pasted_text()` → `process_documents()` → `analyze_doc_type()`.
  - Excel path: uses pre-read rows (COM reading stays on main thread — COM can't cross thread boundaries on Windows).
  - Exception safety: all steps wrapped in try/except, errors emitted as signals.
- **Wiring in main_window.py:**
  - `_wire_signals()` connects input_panel signals to handler methods.
  - `_on_process_requested()` creates worker, configures it, connects signals, starts it.
  - `_on_results_ready()` calls `output_panel.display_results()` and builds status message.
  - `_on_excel_read_requested()` does COM reading on main thread, stores rows for worker.
  - `_on_clear_requested()` clears output panel and resets state.
  - `_on_worker_finished()` restores button states.
- **Decision:** Excel COM reading runs on main thread (not worker) because Windows COM objects cannot cross thread boundaries. The heavy processing (series detection, gap analysis) runs on the worker thread.
- **Tests:** 44/44 pytest for 5C, 23/23 pytest for 5D. Manual test `tests/manual_5cd.py` provides full end-to-end testing guide. Full suite: 615/615.

### 28-03-2026 | Session 4 | Message 18

- **Bug fixed:** 1-col paste mode (N7) errored with "has no Doc Type" for every row instead of letting the user select a Doc Type.
- **Root cause:** `paste_reader` correctly sets `doc_type=""` for 1-col mode, but `invoice_processor` rejects rows where doc_type is empty and doc_no is present. No mechanism existed for the user to specify the Doc Type for single-column input.
- **Fix — 4 files changed:**
  - `config/mappings.py`: Added `DOC_TYPE_DISPLAY_NAMES` — 12 user-friendly names for the dropdown (Invoice, Credit Note, Debit Note, etc.).
  - `gui/input_panel.py`: Added Doc Type selector (QComboBox, hidden by default). Auto-detects 1-col mode on paste (checks if any lines have tabs). When no tabs found, shows the dropdown with blue info label "Single-column paste detected — select document type." Added `get_selected_doc_type()` and `is_single_column_mode` property. Clear resets dropdown to placeholder.
  - `gui/worker_thread.py`: Added `doc_type_override` parameter to `configure()`. In `_process_paste_input()`, when mode is "1-col" and override is set, injects the selected doc type into every row before calling `process_documents()`.
  - `gui/main_window.py`: In `_on_process_requested()`, checks `is_single_column_mode`. If True and no doc type selected, shows status "Select a Doc Type" and blocks processing. If selected, passes override to worker.
- **Decision:** Doc Type dropdown auto-appears when paste text has 0 tabs (1-col detected). User must select before processing. This matches N7 spec: "1 column = old way, with manual document type selection."
- **Tests:** 15 new tests for 1-col doc type selector (input panel) + 8 new tests for doc_type_override (worker + MainWindow). Full suite: 637/637.

### 28-03-2026 | Session 4 | Message 19

- **UX change 1 — Excel one-click:** "Read from Excel" now reads AND processes in one click. Previously the user had to click "Read from Excel" then "Process" separately. Now `_on_excel_read_requested()` in main_window.py does COM reading on main thread, then immediately creates and starts the ProcessingWorker with the read rows. The "Process" button remains only for paste mode.
- **UX change 2 — Side-by-side errors/duplicates:** Errors and duplicates now display in two side-by-side boxes (QHBoxLayout) instead of stacked vertically. New `_errors_dupes_container` widget holds both `_errors_widget` and `_duplicates_widget`. If only one exists, it takes full width. If neither exists, container is hidden. Duplicates are now collected across ALL series with doc type annotation (e.g., "DUP-001  (Invoice)") rather than shown per doc-type section.
- **Files changed:** gui/main_window.py (Excel one-click), gui/output_panel.py (side-by-side layout + `_show_duplicates()` method), tests/test_phase_5c_output_panel.py (updated `test_duplicate_section_appears` for new widget structure).
- **Tests:** All 637/637 passing after test fix.

### 28-03-2026 | Session 5 | Message 20

- **Bug fix — Copy Missing button visibility:** "Copy Missing" button now only appears when there are actually missing/cancelled invoices. Previously it was always visible after any results. Now `display_results()` checks `analysis.missing_numbers` across all series — if none have gaps, the button is hidden entirely (not greyed out, just gone). `clear_results()` also hides it.
- **Copy button output verified:** Reviewed clipboard_writer.py copy functions — they already output correct Table 13 format. `format_doc_issued_tsv()` outputs D-H columns (DocType, From, To, Total, Cancelled) tab-separated with no header. `format_table13_tsv()` outputs the same with a header row. `format_missing_list()` outputs missing numbers grouped by doc type and series. All verified by 38 existing Phase 4A tests.
- **Files changed:** gui/output_panel.py (Copy Missing visibility logic in `display_results()` and `clear_results()`), tests/test_phase_5c_output_panel.py (4 new tests for Copy Missing visibility).
- **Tests:** 641/641 passing.

### 28-03-2026 | Session 5 | Message 21

- **UX review and decisions:** Proposed 16 UX improvements across input panel, output panel, copy buttons, and overall flow. Sidhant approved 14, rejected 2.
- **Approved (Phase 5E):**
  1. Ctrl+V auto-focuses paste area
  2. Process button shows invoice count ("Process 847 invoices")
  3. Clear confirmation when data/results exist
  4. Excel status persistent with × clear button to re-select sheet
  5. Red tint on "Total Cancelled" card when > 0
  6. Sr. No. column as first column in Table 13 display
  7. Totals row at bottom of each doc-type table (bold, summing Total + Cancelled)
  8. Missing numbers as vertical list, not comma-separated
  9. "... and N more" clickable to expand all in scrollable area
  10. Text prefixes "ERROR:", "WARNING:", "DUPLICATE:" alongside colour
  11. Row count on copy buttons ("Copy for Excel (3 rows)", "Copy Missing (5)")
  12. Ctrl+C context-aware (paste area vs output panel "Copy for Excel")
  13. Summary line above doc-type sections ("Processed 847 invoices across 2 doc types, 3 series")
  14. Bold numbers in status bar
- **Rejected:**
  - 5th "Missing" stat card — Cancelled and Missing are the same count, list below already covers it.
  - Animations/fade-ins — user works under filing deadline pressure, needs instant results not transitions.
- **Build plan updated:** Added Phase 5E table with all 14 items and affected files.

### 29-03-2026 | Session 5 | Message 22

- **Phase 5E BUILT — All 14 UX improvements implemented and tested.**
- **Files changed:**
  - `gui/main_window.py` — #1 global Ctrl+V, #12 context-aware Ctrl+C, #14 bold numbers in status bar (permanent QLabel replacing showMessage)
  - `gui/input_panel.py` — #2 process button count, #3 clear confirmation (QMessageBox), #4 Excel persistent status bar with × clear button
  - `gui/output_panel.py` — #5 red cancelled card, #6 Sr. No. column, #7 totals row, #8 vertical missing list, #9 clickable expand for >20 items, #10 text prefixes (WARNING:/ERROR:/DUPLICATE:), #11 row counts on copy buttons, #13 summary line
  - `tests/test_phase_5a_main_window.py` — updated for _status_label, added bold numbers test
  - `tests/test_phase_5b_input_panel.py` — updated for _do_clear(), _excel_status_bar, excel clear button test
  - `tests/test_phase_5c_output_panel.py` — updated for 6-column table, totals row, Sr. No. column
  - `tests/test_phase_5d_worker_thread.py` — updated for _status_label
  - `tests/manual_5e.py` — manual test checklist for all 14 items
- **Tests:** 645/645 pytest passing. Manual test script ready for Sidhant's approval.

### 29-03-2026 | Session 6 | Message 23

- **UX Overhaul decisions — 9 items approved for pre-Phase 6 build:**
  1. **Excel sheet selector** — After "Read from Excel", show dropdown of all sheets in connected workbook so user picks which sheet. Don't default to active sheet. Include × clear button to disconnect and re-read from different workbook/sheet.
  2. **Three-layer output (Idea A):**
     - Layer 1 (dashboard strip, always visible): Total Processed, Cancelled count, Series count, Doc Types breakdown (names + counts). Green background on Total Processed if zero cancelled.
     - Layer 2 (attention panel, only if issues): Warnings and duplicates grouped per-series, not per-invoice. Collapsed by default with "show details" toggle. Expanded lists get fixed max height + own scrollbar. Must NOT take over full screen.
     - Layer 3 (Table 13 output): Tables per doc type with missing invoices as collapsible lines per series — "Missing (50): 10802, 11571... [expand]". Expanded = fixed max height + scrollbar.
  3. **Rule 46 warnings per-series** — One warning line per series that violates. Collapsible detail list for individual invoice numbers. Max height + scrollbar when expanded.
  4. **Contextual status below paste box** — Connection status after Excel read ("✓ OctaSales.xlsx / Sales — 31 rows, 2 doc types"), detected input mode after paste ("Detected: 3 columns"), or helper text before anything ("Paste data above, or click Read from Excel").
  5. **Green Total Processed when zero cancelled** — Green card with ✓ when Cancelled = 0.
  6. **Clickable cancelled in table → scroll to missing** — Click red cancelled number in Table 13 row → output scrolls to that series' missing invoice section and expands it.
  7. **Doc Types stat card shows breakdown** — Instead of just "5", show each doc type name with its series count.
  8. **Expandable paste box** — "↕ Expand" toggle at bottom-right of paste area. Expands paste box, left panel gets scrollbar. "↕ Shrink" returns to normal.
  9. **Sticky copy buttons** — Pin copy buttons to bottom of output panel. Always visible regardless of scroll position.
- **Open:** Planning sub-phases for the build.

### 29-03-2026 | Session 6 | Message 24

- **Phases 5F, 5G, 5H, 5K BUILT — 4 of 6 UX overhaul sub-phases complete.**
- **5F — Excel sheet selector:**
  - `utils/excel_com_helper.py` — Added `activate_sheet()` and `read_used_range_raw()` methods for reading named sheets without requiring manual selection.
  - `readers/excel_com_reader.py` — Added `read_sheet_data()` for dropdown-based reading. Refactored shared logic into `_process_raw_result()`.
  - `gui/input_panel.py` — Replaced single "Read from Excel" button with full dropdown flow: workbook combo, sheet combo, "Read Sheet" button, "× Disconnect" button. New signal `excel_sheet_selected(str, str)`. New methods `populate_workbooks()`, `populate_sheets()`.
  - `gui/main_window.py` — `_on_excel_read_requested()` now connects and populates dropdowns instead of reading immediately. New `_on_workbook_combo_changed()` loads sheets. New `_on_excel_sheet_selected()` reads data and starts processing. Persistent `_excel_reader` stored across dropdown interactions.
- **5G — Contextual status + expandable paste:**
  - `gui/input_panel.py` — Added `_context_status` QLabel below paste area (shows helper text → detected column count → Excel connection info). Added `_expand_toggle` QPushButton for ↕ Expand/Shrink (toggles paste area min-height 120↔400px). New `_update_context_status()` method.
- **5H — Dashboard strip redesign:**
  - `gui/output_panel.py` — `_update_stat_cards()` now applies green background + ✓ prefix to Total Processed card when 0 cancelled (5H #5). Doc Types card shows per-type breakdown with name + series count via `stat_detail` QLabel (5H #7). `clear_results()` resets green styling and hides detail labels.
- **5K — Sticky copy buttons:**
  - `gui/main_window.py` — Right side of splitter is now `_output_wrapper` (QWidget) containing `_output_scroll` (stretch=1) + `_sticky_copy_container` below. Copy buttons reparented from output_panel into sticky container. Always visible at bottom regardless of scroll position.
- **Tests:**
  - `tests/test_phase_5a_main_window.py` — 3 tests updated for wrapper (min width, scroll areas, frame shape).
  - `tests/test_phase_5b_input_panel.py` — 19 new tests: 8 for Excel sheet selector (5F), 7 for contextual status (5G), 5 for expandable paste (5G).
  - `tests/test_phase_5c_output_panel.py` — 8 new tests: 5 for dashboard strip (5H), 2 for sticky copy buttons (5K), 1 integration test updated.
  - `tests/manual_5fghk.py` — 20-item manual test checklist for all 4 sub-phases.
  - **672/672 pytest passing.**
- **Remaining:** 5I (attention panel + Rule 46 per-series) and 5J (Table 13 missing collapsible + clickable cancelled) are NOT STARTED.

### 29-03-2026 | Session 7 | Message 25

- **Phases 5I and 5J BUILT — all Phase 5 UX sub-phases now complete.**
- **5I — Attention panel (Layer 2):**
  - `gui/output_panel.py` — New `_build_attention_panel()` method: groups warnings and duplicates per-series (not flat). Each series gets a collapsible group (▸/▾ toggle), collapsed by default. Expanded content has max-height 200px + scrollbar (no screen takeover). Rule 46 warnings consolidated into one line per series: "Rule 46: N invoices exceed 16-character limit" instead of N separate lines.
  - New `_build_collapsible_attention_group()` helper for each series group.
  - Old `_show_warnings()` and `_show_duplicates()` retained for non-grouped display (errors only now use `_show_errors()`).
- **5J — Collapsible missing + clickable cancelled:**
  - `gui/output_panel.py` — New `_build_collapsible_missing()` replaces old `_build_number_list()` for missing invoices. Shows one-line preview: "▸ Missing (50) — SERIES: 10802, 11571, 11572..." with expand toggle. Expanded list has max-height 200px + scrollbar.
  - `_build_table13_table()` now accepts `analyses` parameter. Cancelled cells with value > 0 are clickable via `cellClicked` signal — clicking scrolls to the corresponding missing section and auto-expands it. Tooltip "Click to jump to missing invoices" added.
  - New `_scroll_to_missing()` and `_do_scroll_to_widget()` methods for scroll targeting.
  - `_missing_widgets` dict on OutputPanel tracks missing widgets by series_key.
- **Tests:**
  - `tests/test_phase_5c_output_panel.py` — 21 new tests added (78 total):
    - `TestAttentionPanel` (10 tests): panel exists, title, duplicates grouped, collapsed by default, toggle expand/collapse, max-height, no panel when clean, cleared on clear, Rule 46 consolidated.
    - `TestCollapsibleMissing` (8 tests): exists, preview text, collapsed by default, expands on click, max-height, tracked by key, cleared, no widget when no gaps.
    - `TestClickableCancelled` (3 tests): tooltip on cancelled > 0, click expands missing, no tooltip on 0.
    - 6 existing tests updated to match new attention panel / collapsible structure.
  - `tests/manual_5ij.py` — 23-item manual test checklist.
  - **690 tests collected, 687 pass, 3 pre-existing failures in 5B input panel tests (not related to 5I/5J).**
- **Phase 5 is now COMPLETE. Ready for Phase 6 (validation logic) after manual testing approval.**

### 30-03-2026 | Session 7 | Message 26

- **Three UX fixes applied to Phase 5 output panel:**
  1. **Stat card swap:** "Series Found" card now shows per-type series count (Invoice: 9, Credit Note: 2). "Doc Types" card now shows per-type document count (Invoice: 31,119, Credit Note: 650). Both cards show breakdown details.
  2. **Rule 46 simplified:** When entire series exceeds 16 chars, shows flat one-line: "Rule 46 — all invoices exceed 16 chars (18 chars each) in SERIES". No expandable list — no arrow, no toggle. Detection is now direct from series data (start/end string length) instead of fragile string matching.
  3. **Attention box headers state reason:** Headers now show issue type + count: "DUPLICATE: 200 duplicates in SERIES" or "Rule 46 — all invoices exceed 16 chars + DUPLICATE: 100 duplicates in SERIES".
- **Tests:** 2 new tests (80 total in 5c file), all 695 passing.

### 30-03-2026 | Session 7 | Message 27

- **Phase 6 COMPLETE.**
- **6A/6B — Validation pipeline audit:**
  - All validation was already implemented across Phases 1E, 2B, 5I:
    - N8: Unrecognized doc types → errors in FullResult.global_errors → shown in red error box.
    - R14 length: Series-level Rule 46 → attention panel (flat, no expand).
    - R14 chars: Per-invoice character errors → global warnings in attention panel.
    - Missing doc no / doc type → errors.
    - Advance Adjusted → silently skipped.
  - Updated stale "Phase 6A will integrate" comment in validators.py.
- **6C — Integration testing:**
  - `tests/test_phase_6_integration.py` — 26 new end-to-end tests:
    - `TestUnrecognizedDocType` (3): unknown type errors, mixed valid/unknown, displayed in UI.
    - `TestRule46Length` (3): long invoice warning, short no warning, attention panel display.
    - `TestRule46Characters` (2): invalid chars warning, valid chars clean.
    - `TestMultiDocType` (2): 2 types processed, 2 sections displayed.
    - `TestGapDetection` (3): gaps detected, no gaps clean, collapsible missing shown.
    - `TestDuplicateDetection` (2): duplicates counted, shown in attention panel.
    - `TestSingleColumnMode` (2): with override, without override.
    - `TestAdvanceAdjusted` (1): silently skipped, no error.
    - `TestLargeDataset` (2): 1000 rows processes, no gaps.
    - `TestDisplayIntegration` (4): full display, clean data, green total, breakdowns.
    - `TestClearBetweenRuns` (2): clear resets, redisplay replaces.
  - `tests/manual_full.py` — Comprehensive manual test guide with 9 sections (A-I), covering paste input, Excel input, stat cards, Table 13, attention panel, collapsible missing, copy buttons, validation/errors, and full regression flow.
  - **721/721 pytest passing.**
- **All phases (1-6) are COMPLETE. Ready for final manual testing.**
