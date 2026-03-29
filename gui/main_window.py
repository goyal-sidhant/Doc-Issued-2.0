"""
FILE: gui/main_window.py

PURPOSE: Main application window -- skeleton layout with left-right splitter,
         dark header bar, status bar, and soft background. This is the shell
         that holds the input panel (left) and output panel (right). In Phase
         5A it contains placeholder panels; real panels replace them in 5B/5C.

CONTAINS:
- MainWindow              -- QMainWindow subclass: splitter, header, status bar
- _build_header()         -- Dark header bar with app title
- _build_splitter()       -- Left-right QSplitter with placeholder panels
- _calculate_window_size() -- Auto-scale to 85% of screen (capped at max)

DEPENDS ON:
- config/settings.py      -> All UI sizing, colour, and font constants
- PyQt5                   -> QMainWindow, QSplitter, QLabel, etc.

USED BY:
- main.py                 -> Creates and shows MainWindow

CHANGE LOG:
| Date       | Change                                    | Why                              |
|------------|-------------------------------------------|----------------------------------|
| 28-03-2026 | Created -- skeleton window with splitter  | Phase 5A: GUI Skeleton           |
| 28-03-2026 | Replaced left placeholder with InputPanel | Phase 5B: Input Panel            |
| 28-03-2026 | Replaced right placeholder with OutputPanel, wired signals | Phase 5C+5D: Output + Wiring |
"""

from PyQt5.QtWidgets import (
    QMainWindow,
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QLabel,
    QSplitter,
    QStatusBar,
    QScrollArea,
    QSizePolicy,
    QShortcut,
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont, QScreen, QKeySequence

from config.settings import (
    APP_NAME,
    APP_SUBTITLE,
    APP_VERSION,
    DEFAULT_FONT_FAMILY,
    DEFAULT_FONT_SIZE,
    WINDOW_MIN_WIDTH,
    WINDOW_MIN_HEIGHT,
    WINDOW_MAX_WIDTH,
    WINDOW_MAX_HEIGHT,
    WINDOW_SCREEN_FRACTION,
    SPLITTER_INPUT_RATIO,
    SPLITTER_OUTPUT_RATIO,
    INPUT_PANEL_MIN_WIDTH,
    OUTPUT_PANEL_MIN_WIDTH,
    BACKGROUND_COLOR,
    HEADER_BACKGROUND,
    HEADER_TEXT,
    STATUS_BAR_READY,
    STATUS_BAR_PROCESSING,
)


# Scrollbar width in pixels -- visible, not blended into background
SCROLLBAR_WIDTH: int = 14

# Scrollbar stylesheet applied to all scroll areas
_SCROLLBAR_STYLE: str = f"""
    QScrollBar:vertical {{
        width: {SCROLLBAR_WIDTH}px;
        background: #e5e7eb;
        border: none;
        border-radius: 4px;
        margin: 2px;
    }}
    QScrollBar::handle:vertical {{
        background: #9ca3af;
        border-radius: 4px;
        min-height: 30px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: #6b7280;
    }}
    QScrollBar::add-line:vertical,
    QScrollBar::sub-line:vertical {{
        height: 0px;
    }}
    QScrollBar:horizontal {{
        height: {SCROLLBAR_WIDTH}px;
        background: #e5e7eb;
        border: none;
        border-radius: 4px;
        margin: 2px;
    }}
    QScrollBar::handle:horizontal {{
        background: #9ca3af;
        border-radius: 4px;
        min-width: 30px;
    }}
    QScrollBar::handle:horizontal:hover {{
        background: #6b7280;
    }}
    QScrollBar::add-line:horizontal,
    QScrollBar::sub-line:horizontal {{
        width: 0px;
    }}
"""


class MainWindow(QMainWindow):
    """
    WHAT:
        Main application window. Sets up the skeleton layout:
        - Dark header bar at top with app title
        - Left-right QSplitter (input panel left, output panel right)
        - Status bar at bottom
        - Soft background, Segoe UI font, auto-scaled to screen size

        In Phase 5A, the left and right panels are placeholders (QLabel).
        Phases 5B and 5C replace them with InputPanel and OutputPanel.

    WHY ADDED:
        The app needs a main window shell before any functional panels
        can be added. Building the skeleton first lets us verify layout,
        sizing, fonts, and colours before wiring up complex widgets.

    CALLED BY:
        -> main.py -> creates and shows MainWindow
    """

    def __init__(self) -> None:
        """
        WHAT: Initialises the main window: size, title, header, splitter,
              status bar, and global styles.
        """
        super().__init__()

        self._setup_window()
        self._setup_styles()
        self._build_ui()

    # ------------------------------------------------------------------
    # Window setup
    # ------------------------------------------------------------------

    def _setup_window(self) -> None:
        """
        WHAT: Sets window title, icon, minimum and default sizes.
        CALLED BY: __init__()
        """
        self.setWindowTitle(f"{APP_NAME} -- {APP_SUBTITLE}")
        self.setMinimumSize(WINDOW_MIN_WIDTH, WINDOW_MIN_HEIGHT)

        # Auto-scale: use 85% of screen, capped at max
        screen_width, screen_height = self._calculate_window_size()
        self.resize(screen_width, screen_height)

        # Centre the window on screen
        self._centre_on_screen()

    def _calculate_window_size(self) -> tuple[int, int]:
        """
        WHAT: Calculates default window size as 85% of screen dimensions,
              clamped between minimum and maximum.
        CALLED BY: _setup_window()
        RETURNS: (width, height) in pixels.

        ASSUMPTIONS:
            *** ASSUMPTION: Primary screen is the target screen. On multi-
                monitor setups, the window opens on the primary screen.
                If the user drags it to another screen, Qt handles it. ***
        """
        from PyQt5.QtWidgets import QApplication
        screen = QApplication.primaryScreen()
        if screen is None:
            return WINDOW_MIN_WIDTH, WINDOW_MIN_HEIGHT

        available = screen.availableGeometry()
        target_width = int(available.width() * WINDOW_SCREEN_FRACTION)
        target_height = int(available.height() * WINDOW_SCREEN_FRACTION)

        # Clamp to min/max
        width = max(WINDOW_MIN_WIDTH, min(target_width, WINDOW_MAX_WIDTH))
        height = max(WINDOW_MIN_HEIGHT, min(target_height, WINDOW_MAX_HEIGHT))

        return width, height

    def _centre_on_screen(self) -> None:
        """
        WHAT: Centres the window on the primary screen.
        CALLED BY: _setup_window()
        """
        from PyQt5.QtWidgets import QApplication
        screen = QApplication.primaryScreen()
        if screen is None:
            return

        available = screen.availableGeometry()
        frame = self.frameGeometry()
        frame.moveCenter(available.center())
        self.move(frame.topLeft())

    # ------------------------------------------------------------------
    # Styles
    # ------------------------------------------------------------------

    def _setup_styles(self) -> None:
        """
        WHAT: Applies global stylesheet -- soft background, scrollbar style.
        CALLED BY: __init__()
        """
        self.setStyleSheet(f"""
            QMainWindow {{
                background-color: {BACKGROUND_COLOR};
            }}
            {_SCROLLBAR_STYLE}
        """)

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        """
        WHAT: Assembles all UI components: header, splitter, status bar.
        CALLED BY: __init__()
        """
        # Central widget wraps everything in a vertical layout
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # 1. Dark header bar
        header = self._build_header()
        main_layout.addWidget(header)

        # 2. Left-right splitter (input | output)
        self._splitter = self._build_splitter()
        main_layout.addWidget(self._splitter, stretch=1)

        # 3. Status bar
        self._setup_status_bar()

        # 4. Wire signals (input -> processing -> output)
        self._wire_signals()

    def _build_header(self) -> QWidget:
        """
        WHAT: Creates the dark header bar with app title and subtitle.
        CALLED BY: _build_ui()
        RETURNS: QWidget -- the header bar.
        """
        header = QWidget()
        header.setFixedHeight(52)
        header.setStyleSheet(f"""
            QWidget {{
                background-color: {HEADER_BACKGROUND};
            }}
            QLabel {{
                color: {HEADER_TEXT};
                background-color: transparent;
            }}
        """)

        layout = QHBoxLayout(header)
        layout.setContentsMargins(16, 0, 16, 0)

        # App name (bold, larger)
        title_label = QLabel(APP_NAME)
        title_font = QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE + 5, QFont.Bold)
        title_label.setFont(title_font)

        # Subtitle (lighter weight)
        subtitle_label = QLabel(f"-- {APP_SUBTITLE}")
        subtitle_font = QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE + 1)
        subtitle_label.setFont(subtitle_font)
        subtitle_label.setStyleSheet(f"color: #94a3b8; background-color: transparent;")

        # Version (small, right-aligned)
        version_label = QLabel(f"v{APP_VERSION}")
        version_font = QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE - 2)
        version_label.setFont(version_font)
        version_label.setStyleSheet(f"color: #64748b; background-color: transparent;")

        layout.addWidget(title_label)
        layout.addWidget(subtitle_label)
        layout.addStretch()
        layout.addWidget(version_label)

        return header

    def _build_splitter(self) -> QSplitter:
        """
        WHAT: Creates the horizontal splitter with left (input) and right
              (output) panels. Phase 5A uses placeholder panels -- 5B/5C
              will replace them with real InputPanel and OutputPanel.
        CALLED BY: _build_ui()
        RETURNS: QSplitter with two panels.
        """
        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(5)
        splitter.setStyleSheet("""
            QSplitter::handle {
                background-color: #d1d5db;
            }
            QSplitter::handle:hover {
                background-color: #9ca3af;
            }
        """)

        # --- Left panel: Input ---
        from gui.input_panel import InputPanel
        self._input_panel = InputPanel()
        self._input_scroll = QScrollArea()
        self._input_scroll.setWidget(self._input_panel)
        self._input_scroll.setWidgetResizable(True)
        self._input_scroll.setMinimumWidth(INPUT_PANEL_MIN_WIDTH)
        self._input_scroll.setFrameShape(QScrollArea.NoFrame)
        self._input_scroll.setStyleSheet(f"""
            QScrollArea {{
                background-color: {BACKGROUND_COLOR};
                border: none;
            }}
        """)

        # --- Right panel: Output (with sticky copy buttons below scroll) ---
        from gui.output_panel import OutputPanel
        self._output_panel = OutputPanel()
        self._output_scroll = QScrollArea()
        self._output_scroll.setWidget(self._output_panel)
        self._output_scroll.setWidgetResizable(True)
        self._output_scroll.setMinimumWidth(OUTPUT_PANEL_MIN_WIDTH)
        self._output_scroll.setFrameShape(QScrollArea.NoFrame)
        self._output_scroll.setStyleSheet(f"""
            QScrollArea {{
                background-color: {BACKGROUND_COLOR};
                border: none;
            }}
        """)

        # 5K: Wrap output scroll + sticky copy buttons in a container
        # so buttons stay pinned at the bottom regardless of scroll
        self._output_wrapper = QWidget()
        output_wrapper_layout = QVBoxLayout(self._output_wrapper)
        output_wrapper_layout.setContentsMargins(0, 0, 0, 0)
        output_wrapper_layout.setSpacing(0)
        output_wrapper_layout.addWidget(self._output_scroll, stretch=1)

        # Reparent copy buttons from output_panel into the wrapper
        copy_btns = self._output_panel._copy_buttons_widget
        copy_btns.setParent(None)  # Remove from output_panel layout
        # Wrap in a container with padding matching output_panel margins
        self._sticky_copy_container = QWidget()
        self._sticky_copy_container.setStyleSheet(
            f"background-color: {BACKGROUND_COLOR}; "
            f"border-top: 1px solid #e5e7eb;"
        )
        sticky_layout = QVBoxLayout(self._sticky_copy_container)
        sticky_layout.setContentsMargins(16, 8, 16, 8)
        sticky_layout.setSpacing(0)
        sticky_layout.addWidget(copy_btns)
        output_wrapper_layout.addWidget(self._sticky_copy_container)

        splitter.addWidget(self._input_scroll)
        splitter.addWidget(self._output_wrapper)

        # Set 2:3 ratio (input:output)
        total = SPLITTER_INPUT_RATIO + SPLITTER_OUTPUT_RATIO
        splitter.setStretchFactor(0, SPLITTER_INPUT_RATIO)
        splitter.setStretchFactor(1, SPLITTER_OUTPUT_RATIO)

        # Prevent panels from collapsing completely
        splitter.setCollapsible(0, False)
        splitter.setCollapsible(1, False)

        return splitter

    def _create_scroll_panel(
        self,
        title: str,
        placeholder_text: str,
        min_width: int,
    ) -> QScrollArea:
        """
        WHAT: Creates a scrollable panel with a title and placeholder text.
              Used for both input and output panels in the 5A skeleton.
        CALLED BY: _build_splitter()

        PARAMETERS:
            title: Panel heading text.
            placeholder_text: Description shown in the placeholder.
            min_width: Minimum width in pixels.

        RETURNS:
            QScrollArea wrapping the placeholder content.
        """
        # Content widget inside the scroll area
        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(16, 16, 16, 16)
        content_layout.setSpacing(12)

        # Title
        title_label = QLabel(title)
        title_font = QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE + 2, QFont.Bold)
        title_label.setFont(title_font)
        title_label.setStyleSheet("color: #374151;")
        content_layout.addWidget(title_label)

        # Placeholder description
        desc_label = QLabel(placeholder_text)
        desc_font = QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE)
        desc_label.setFont(desc_font)
        desc_label.setStyleSheet("color: #6b7280;")
        desc_label.setWordWrap(True)
        content_layout.addWidget(desc_label)

        # Push everything to the top
        content_layout.addStretch()

        # Wrap in scroll area
        scroll = QScrollArea()
        scroll.setWidget(content)
        scroll.setWidgetResizable(True)
        scroll.setMinimumWidth(min_width)
        scroll.setFrameShape(QScrollArea.NoFrame)
        scroll.setStyleSheet(f"""
            QScrollArea {{
                background-color: {BACKGROUND_COLOR};
                border: none;
            }}
        """)

        return scroll

    # ------------------------------------------------------------------
    # Status bar
    # ------------------------------------------------------------------

    def _setup_status_bar(self) -> None:
        """
        WHAT: Creates and configures the status bar at the bottom.
              Uses a QLabel as permanent widget to support rich text (bold
              numbers) via UX #14.
        CALLED BY: _build_ui()
        """
        status_bar = QStatusBar()
        status_bar.setStyleSheet(f"""
            QStatusBar {{
                background-color: #f1f5f9;
                border-top: 1px solid #e2e8f0;
                color: #475569;
                font-family: {DEFAULT_FONT_FAMILY};
                font-size: {DEFAULT_FONT_SIZE - 1}pt;
                padding: 4px 12px;
            }}
        """)
        self.setStatusBar(status_bar)

        # UX #14: Rich-text label for bold numbers in status
        self._status_label = QLabel(STATUS_BAR_READY)
        self._status_label.setStyleSheet(
            f"color: #475569; font-family: {DEFAULT_FONT_FAMILY}; "
            f"font-size: {DEFAULT_FONT_SIZE - 1}pt;"
        )
        status_bar.addPermanentWidget(self._status_label, stretch=1)

    # ------------------------------------------------------------------
    # Public methods for status updates
    # ------------------------------------------------------------------

    def set_status(self, message: str) -> None:
        """
        WHAT: Updates the status bar message. Numbers in the message are
              automatically bolded for readability (UX #14).
        CALLED BY: gui/input_panel.py, gui/output_panel.py, worker_thread
        PARAMETERS:
            message (str): The message to display.
        """
        import re
        # UX #14: Bold all numbers (including comma-separated thousands)
        rich_text = re.sub(
            r'(\d[\d,]*)',
            r'<b>\1</b>',
            message,
        )
        self._status_label.setText(rich_text)

    # ------------------------------------------------------------------
    # Signal wiring (Phase 5D)
    # ------------------------------------------------------------------

    def _wire_signals(self) -> None:
        """
        WHAT: Connects input panel signals to processing logic, and sets
              up the worker thread for background processing.

        CALLED BY: _build_ui()

        CONNECTIONS:
            input_panel.process_requested -> _on_process_requested
            input_panel.clear_requested   -> _on_clear_requested
            input_panel.excel_read_requested -> _on_excel_read_requested
        """
        self._input_panel.process_requested.connect(self._on_process_requested)
        self._input_panel.clear_requested.connect(self._on_clear_requested)
        self._input_panel.excel_read_requested.connect(self._on_excel_read_requested)
        self._input_panel.excel_sheet_selected.connect(self._on_excel_sheet_selected)

        # 5F: Workbook dropdown change → populate sheets
        self._input_panel._workbook_combo.currentIndexChanged.connect(
            self._on_workbook_combo_changed
        )

        # UX #1: Ctrl+V auto-focuses paste area
        paste_shortcut = QShortcut(QKeySequence.Paste, self)
        paste_shortcut.activated.connect(self._on_global_paste)

        # UX #12: Ctrl+C context-aware copy
        copy_shortcut = QShortcut(QKeySequence.Copy, self)
        copy_shortcut.activated.connect(self._on_global_copy)

        # Worker thread (created fresh each time, not persistent)
        self._worker = None

        # Store Excel rows between read and process steps
        # (COM objects can't cross thread boundaries — read on main thread,
        #  process on worker thread)
        self._excel_rows: list[dict] | None = None

        # 5F: Persistent COM reader for dropdown workflow
        self._excel_reader = None

    def _on_process_requested(self, source: str, pattern: str) -> None:
        """
        WHAT: Handles the "Process" signal from the input panel. Creates
              and starts a worker thread with the appropriate input data.

        CALLED BY: _input_panel.process_requested signal

        PARAMETERS:
            source (str): "paste" or "excel"
            pattern (str): Manual pattern (empty = auto-detect)

        ASSUMPTIONS:
            *** ASSUMPTION: For Excel source, _excel_rows is already
                populated by a prior "Read from Excel" click. If the user
                clicks Process without reading first, we show an error. ***
        """
        from gui.worker_thread import ProcessingWorker

        # Validate input
        if source == "paste":
            paste_text = self._input_panel.get_paste_text()
            if not paste_text.strip():
                self.set_status("Nothing to process — paste some data first.")
                return
            # N7: In 1-col mode, the user must select a Doc Type
            if self._input_panel.is_single_column_mode:
                doc_type_override = self._input_panel.get_selected_doc_type()
                if not doc_type_override:
                    self.set_status(
                        "Select a Doc Type — single-column paste needs a document type."
                    )
                    return
            else:
                doc_type_override = ""
        elif source == "excel":
            doc_type_override = ""
            if not self._excel_rows:
                self.set_status("No Excel data — click 'Read from Excel' first.")
                return

        # Disable UI during processing
        self._input_panel.set_processing_state(True)
        self.set_status(STATUS_BAR_PROCESSING)

        # Create and configure worker
        self._worker = ProcessingWorker(self)
        self._worker.configure(
            source=source,
            paste_text=self._input_panel.get_paste_text() if source == "paste" else "",
            pattern=pattern,
            doc_type_override=doc_type_override,
            excel_rows=self._excel_rows if source == "excel" else None,
        )

        # Connect worker signals
        self._worker.results_ready.connect(self._on_results_ready)
        self._worker.error_occurred.connect(self._on_processing_error)
        self._worker.status_update.connect(self.set_status)
        self._worker.finished.connect(self._on_worker_finished)

        # Start processing
        self._worker.start()

    def _on_results_ready(self, full_result) -> None:
        """
        WHAT: Handles successful processing results from the worker thread.
              Displays results in the output panel.

        CALLED BY: worker.results_ready signal

        PARAMETERS:
            full_result (FullResult): The complete processing output.
        """
        self._output_panel.display_results(full_result)

        # Build status message
        doc_count = full_result.total_rows_processed
        type_count = len(full_result.doc_type_results)
        cancelled = sum(
            a.cancelled_count
            for dtr in full_result.doc_type_results
            for a in dtr.series_analyses
        )

        status = f"Done — {doc_count} documents, {type_count} doc type(s)"
        if cancelled > 0:
            status += f", {cancelled} cancelled"
        if full_result.global_errors:
            status += f"  |  {len(full_result.global_errors)} error(s)"
        self.set_status(status)

    def _on_processing_error(self, error_message: str) -> None:
        """
        WHAT: Handles fatal processing errors from the worker thread.
        CALLED BY: worker.error_occurred signal
        """
        self.set_status(f"Error: {error_message}")

    def _on_worker_finished(self) -> None:
        """
        WHAT: Restores UI state after worker thread completes (success or error).
        CALLED BY: worker.finished signal
        """
        self._input_panel.set_processing_state(False)

    def _on_clear_requested(self) -> None:
        """
        WHAT: Clears the output panel and resets state.
        CALLED BY: _input_panel.clear_requested signal
        """
        self._output_panel.clear_results()
        self._excel_rows = None
        # 5F: Disconnect COM reader on clear
        if self._excel_reader is not None:
            self._excel_reader.disconnect()
            self._excel_reader = None
        self.set_status(STATUS_BAR_READY)

    def _on_excel_read_requested(self) -> None:
        """
        WHAT: Connects to Excel via COM and populates workbook/sheet dropdowns.
              Does NOT read data yet — the user picks a sheet first, then
              clicks "Read Sheet". Phase 5F: dropdown-based sheet selection.

        CALLED BY: _input_panel.excel_read_requested signal
        """
        from readers.excel_com_reader import ExcelDocIssuedReader

        self.set_status("Connecting to Excel...")

        reader = ExcelDocIssuedReader()
        connect_result = reader.connect()
        if not connect_result["success"]:
            self._input_panel.set_excel_status(connect_result["error"], False)
            self.set_status("Excel connection failed")
            return

        # Get workbook list
        wb_result = reader.get_workbooks()
        if not wb_result["success"]:
            self._input_panel.set_excel_status(wb_result["error"], False)
            reader.disconnect()
            self.set_status("Could not list workbooks")
            return

        workbooks = wb_result["data"]["workbooks"]
        if not workbooks:
            self._input_panel.set_excel_status("No workbooks open in Excel.", False)
            reader.disconnect()
            self.set_status("No workbooks found")
            return

        # Store reader for later use (sheet reading)
        self._excel_reader = reader

        # Populate workbook dropdown
        self._input_panel.populate_workbooks(workbooks)
        self.set_status("Connected to Excel — select a workbook and sheet")

    def _on_workbook_combo_changed(self, index: int) -> None:
        """
        WHAT: When user picks a workbook from the dropdown, loads the
              sheet list for that workbook into the sheet dropdown.
        CALLED BY: _input_panel._workbook_combo.currentIndexChanged
        """
        if self._excel_reader is None:
            return

        workbook_name = self._input_panel._workbook_combo.currentText()
        if not workbook_name or workbook_name == "-- Select Workbook --":
            self._input_panel._sheet_combo.clear()
            self._input_panel._sheet_combo.addItem("-- Select Sheet --")
            return

        sheet_result = self._excel_reader.get_sheets(workbook_name)
        if not sheet_result["success"]:
            self._input_panel.set_excel_status(sheet_result["error"], False)
            return

        sheets = sheet_result["data"]["sheets"]
        self._input_panel.populate_sheets(sheets)

    def _on_excel_sheet_selected(
        self, workbook_name: str, sheet_name: str
    ) -> None:
        """
        WHAT: Reads data from the selected sheet, then immediately starts
              processing. This is the Phase 5F replacement for the old
              "one click = results" flow, but now the user picks the sheet.

        CALLED BY: _input_panel.excel_sheet_selected signal
        """
        from gui.worker_thread import ProcessingWorker

        if self._excel_reader is None:
            self._input_panel.set_excel_status(
                "Not connected to Excel. Click 'Read from Excel' first.", False
            )
            return

        self.set_status(f"Reading {workbook_name} / {sheet_name}...")

        # Read data from the selected sheet
        read_result = self._excel_reader.read_sheet_data(
            workbook_name, sheet_name
        )

        if not read_result["success"]:
            self._input_panel.set_excel_status(read_result["error"], False)
            self.set_status("Excel read failed")
            return

        # Store rows and show status
        self._excel_rows = read_result["data"]["rows"]
        row_count = read_result["data"]["total_rows"]

        self._input_panel.set_excel_data_loaded(
            row_count, workbook_name, sheet_name
        )

        # --- Immediately process ---
        self._input_panel.set_processing_state(True)
        self.set_status(
            f"Read {row_count} rows from {workbook_name} / {sheet_name} — processing..."
        )

        self._worker = ProcessingWorker(self)
        self._worker.configure(
            source="excel",
            excel_rows=self._excel_rows,
        )

        self._worker.results_ready.connect(self._on_results_ready)
        self._worker.error_occurred.connect(self._on_processing_error)
        self._worker.status_update.connect(self.set_status)
        self._worker.finished.connect(self._on_worker_finished)

        self._worker.start()

    # ------------------------------------------------------------------
    # UX #1: Global Ctrl+V — focus paste area and paste
    # ------------------------------------------------------------------

    def _on_global_paste(self) -> None:
        """
        WHAT: Handles Ctrl+V anywhere in the window. If the paste area does
              not already have focus, sets focus to it first so the paste
              lands in the right place.
        CALLED BY: Global Ctrl+V shortcut
        """
        paste_area = self._input_panel._paste_area
        if not paste_area.hasFocus():
            paste_area.setFocus()
            # Paste from clipboard into the now-focused paste area
            paste_area.paste()
        # If paste area already has focus, Qt's default Ctrl+V handles it

    # ------------------------------------------------------------------
    # UX #12: Global Ctrl+C — context-aware copy
    # ------------------------------------------------------------------

    def _on_global_copy(self) -> None:
        """
        WHAT: Handles Ctrl+C context-aware:
              - If paste area has focus and has selected text -> copy selection
              - If output panel has results -> trigger "Copy for Excel"
              - Otherwise -> do nothing
        CALLED BY: Global Ctrl+C shortcut
        """
        paste_area = self._input_panel._paste_area
        if paste_area.hasFocus() and paste_area.textCursor().hasSelection():
            paste_area.copy()
        elif self._output_panel.has_results:
            self._output_panel._on_copy_excel()
