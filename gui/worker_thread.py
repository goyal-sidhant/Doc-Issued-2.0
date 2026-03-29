"""
FILE: gui/worker_thread.py

PURPOSE: N9 -- Background processing thread using QThread. Runs the full
         pipeline (paste_reader/excel_com_reader -> invoice_processor ->
         series_analyzer) off the main UI thread so the app never freezes,
         even with 30,000+ invoices.

CONTAINS:
- ProcessingWorker         -- QThread subclass that runs the pipeline
- _process_paste_input()   -- Pipeline for paste text input
- _process_excel_input()   -- Pipeline for Excel COM input

DEPENDS ON:
- readers/paste_reader.py      -> parse_pasted_text()
- readers/excel_com_reader.py  -> ExcelDocIssuedReader
- core/invoice_processor.py    -> process_documents()
- core/series_analyzer.py      -> analyze_doc_type()
- models/results.py            -> FullResult, DocTypeResult

USED BY:
- gui/main_window.py           -> Creates and starts worker on "Process" click

CHANGE LOG:
| Date       | Change                                    | Why                              |
|------------|-------------------------------------------|----------------------------------|
| 28-03-2026 | Created -- QThread processing worker      | Phase 5D: Worker Thread          |
"""

from PyQt5.QtCore import QThread, pyqtSignal

from models.results import FullResult, DocTypeResult


class ProcessingWorker(QThread):
    """
    WHAT:
        Background worker that runs the full processing pipeline in a
        separate thread. Emits results_ready when done (with a FullResult),
        or error_occurred if something goes fatally wrong.

        The pipeline:
        1. Parse input (paste text or Excel COM data)
        2. Run invoice_processor.process_documents() -> grouped series
        3. Run series_analyzer.analyze_doc_type() for each doc type
        4. Assemble FullResult and emit

    WHY ADDED:
        N9: Processing 30,000+ invoices can take seconds. Running this
        on the main thread freezes the UI. QThread keeps the app responsive.

    CALLED BY:
        -> gui/main_window.py -> creates, configures, and starts this worker

    SIGNALS:
        results_ready(object):
            Emitted with a FullResult when processing completes successfully.
        error_occurred(str):
            Emitted with an error message if processing fails fatally.
        status_update(str):
            Emitted with progress messages during processing.
    """

    results_ready = pyqtSignal(object)
    error_occurred = pyqtSignal(str)
    status_update = pyqtSignal(str)

    def __init__(self, parent=None) -> None:
        """
        WHAT: Initialises the worker with default empty state.
        """
        super().__init__(parent)
        self._source: str = "paste"
        self._paste_text: str = ""
        self._pattern: str = ""
        self._doc_type_override: str = ""
        self._excel_rows: list[dict] | None = None

    def configure(
        self,
        source: str,
        paste_text: str = "",
        pattern: str = "",
        doc_type_override: str = "",
        excel_rows: list[dict] | None = None,
    ) -> None:
        """
        WHAT:
            Configures the worker before starting. Must be called before
            start(). Sets the input source and data.

        CALLED BY:
            -> gui/main_window.py -> before calling worker.start()

        PARAMETERS:
            source (str): "paste" or "excel" — determines which input path.
            paste_text (str): Raw paste text (used when source="paste").
            pattern (str): Manual pattern override (empty = auto-detect).
            doc_type_override (str): Doc Type to apply to all rows in 1-col
                paste mode. Empty = no override (doc type comes from paste data).
            excel_rows (list[dict] | None): Pre-read Excel rows
                (used when source="excel"). Each dict has "doc_type" and "doc_no".
        """
        self._source = source
        self._paste_text = paste_text
        self._pattern = pattern
        self._doc_type_override = doc_type_override
        self._excel_rows = excel_rows

    def run(self) -> None:
        """
        WHAT:
            The main processing method. Runs in the background thread.
            Calls the appropriate input parser, then runs the processing
            pipeline, assembles a FullResult, and emits it.

        WHY ADDED:
            QThread.run() is the entry point for the background thread.
            All heavy work happens here, keeping the UI thread free.

        CALLED BY:
            -> QThread framework after start() is called

        EDGE CASES HANDLED:
            - Empty input -> error_occurred signal
            - Paste parse failure -> error_occurred signal
            - Processing failure -> error with details
            - Exception in any step -> caught, emitted as error
        """
        try:
            if self._source == "paste":
                self._process_paste_input()
            elif self._source == "excel":
                self._process_excel_input()
            else:
                self.error_occurred.emit(f"Unknown input source: {self._source}")
        except Exception as e:
            self.error_occurred.emit(f"Unexpected error during processing: {str(e)}")

    # ------------------------------------------------------------------
    # Internal: Paste input pipeline
    # ------------------------------------------------------------------

    def _process_paste_input(self) -> None:
        """
        WHAT:
            Full pipeline for paste text input:
            1. Parse pasted text -> rows
            2. Process documents (group by type, detect series)
            3. Analyze each doc type (gaps, Table 13 rows)
            4. Assemble and emit FullResult

        CALLED BY: run() when source="paste"
        """
        from readers.paste_reader import parse_pasted_text
        from core.invoice_processor import process_documents
        from core.series_analyzer import analyze_doc_type

        # Step 1: Parse paste text
        self.status_update.emit("Parsing pasted text...")
        parse_result = parse_pasted_text(self._paste_text)

        if not parse_result["success"]:
            self.error_occurred.emit(parse_result["error"])
            return

        rows = parse_result["data"]["rows"]
        paste_mode = parse_result["data"]["mode"]
        total_lines = parse_result["data"]["total_lines"]
        skipped_lines = parse_result["data"]["skipped_lines"]

        # N7: In 1-col mode, rows have no doc_type. Inject the user's
        # selected Doc Type into every row so the processor can group them.
        if paste_mode == "1-col" and self._doc_type_override:
            for row in rows:
                row["doc_type"] = self._doc_type_override

        # Step 2: Process documents
        self.status_update.emit(f"Processing {total_lines} rows...")
        self._run_pipeline(rows, total_lines, skipped_lines)

    # ------------------------------------------------------------------
    # Internal: Excel input pipeline
    # ------------------------------------------------------------------

    def _process_excel_input(self) -> None:
        """
        WHAT:
            Full pipeline for Excel COM input. Uses pre-read rows
            (already extracted by the Excel read step in main_window).

        CALLED BY: run() when source="excel"

        ASSUMPTIONS:
            *** ASSUMPTION: Excel rows are already read and stored in
                self._excel_rows before the worker starts. The actual
                COM reading happens on the main thread (before the worker
                is started) because COM objects can't cross thread
                boundaries on Windows. ***
        """
        from core.invoice_processor import process_documents
        from core.series_analyzer import analyze_doc_type

        if not self._excel_rows:
            self.error_occurred.emit("No Excel data to process.")
            return

        total_rows = len(self._excel_rows)
        self.status_update.emit(f"Processing {total_rows} rows from Excel...")
        self._run_pipeline(self._excel_rows, total_rows, 0)

    # ------------------------------------------------------------------
    # Internal: Shared pipeline
    # ------------------------------------------------------------------

    def _run_pipeline(
        self,
        rows: list[dict],
        total_read: int,
        skipped_from_input: int,
    ) -> None:
        """
        WHAT:
            Shared processing pipeline used by both paste and Excel paths.
            Runs invoice_processor -> series_analyzer -> assembles FullResult.

        CALLED BY: _process_paste_input(), _process_excel_input()

        PARAMETERS:
            rows (list[dict]): Rows with "doc_type" and "doc_no" keys.
            total_read (int): Total rows read from input.
            skipped_from_input (int): Rows skipped during input parsing.
        """
        from core.invoice_processor import process_documents
        from core.series_analyzer import analyze_doc_type

        # --- Step 1: Process documents (grouping + series detection) ---
        proc_result = process_documents(rows)

        if not proc_result["success"]:
            # If there's data with errors, still build a partial result
            if proc_result["data"]:
                full_result = FullResult(
                    global_errors=[proc_result["error"]] if proc_result["error"] else [],
                    total_rows_read=total_read,
                    total_rows_skipped=skipped_from_input + proc_result["data"].get("skipped_count", 0),
                    total_rows_processed=0,
                    is_success=False,
                )
                # Include non-fatal errors from processing
                full_result.global_errors.extend(proc_result["data"].get("errors", []))
                self.results_ready.emit(full_result)
            else:
                self.error_occurred.emit(proc_result["error"] or "Processing failed")
            return

        proc_data = proc_result["data"]
        doc_type_groups = proc_data["doc_type_groups"]
        doc_type_enums = proc_data["doc_type_enums"]
        rule46_warnings = proc_data["rule46_warnings"]
        proc_errors = proc_data["errors"]
        proc_skipped = proc_data["skipped_count"]
        proc_processed = proc_data["processed_count"]

        # --- Step 2: Analyze each doc type ---
        self.status_update.emit("Analyzing series...")
        doc_type_results: list[DocTypeResult] = []
        analysis_errors: list[str] = []

        for full_name, series_groups in doc_type_groups.items():
            doc_type_enum = doc_type_enums.get(full_name)

            analysis_result = analyze_doc_type(
                full_name, series_groups, doc_type_enum
            )

            if analysis_result["success"]:
                doc_type_results.append(analysis_result["data"])
            else:
                analysis_errors.append(analysis_result["error"])

        # --- Step 3: Assemble FullResult ---
        all_errors = proc_errors + analysis_errors
        total_skipped = skipped_from_input + proc_skipped

        full_result = FullResult(
            doc_type_results=doc_type_results,
            global_warnings=rule46_warnings,
            global_errors=all_errors,
            total_rows_read=total_read,
            total_rows_skipped=total_skipped,
            total_rows_processed=proc_processed,
            is_success=True,
        )

        self.status_update.emit("Done!")
        self.results_ready.emit(full_result)
