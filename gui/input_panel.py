"""
FILE: gui/input_panel.py

PURPOSE: Left panel of the main window -- all input controls. Provides two
         ways to feed data into the processing pipeline:
         1. "Read from Excel" button -- reads active selection via Excel COM
         2. Paste text area -- user pastes tab-separated data from Excel

         Also contains the "Process" button that triggers the pipeline, a
         live line counter, and a hidden manual pattern fallback field that
         only appears if auto-detection fails on single-column paste input.

CONTAINS:
- InputPanel               -- QWidget with all input controls
- _build_excel_section()   -- Excel connection button and status label
- _build_paste_section()   -- Paste text area with line counter
- _build_pattern_section() -- Hidden manual pattern fallback
- _build_action_section()  -- Process and Clear buttons

DEPENDS ON:
- config/settings.py       -> Colours, fonts, sizing constants
- config/constants.py      -> RULE_46_MAX_LENGTH (for pattern placeholder)
- PyQt5                    -> Widgets, signals, timers

USED BY:
- gui/main_window.py       -> Placed in left side of splitter

CHANGE LOG:
| Date       | Change                                    | Why                              |
|------------|-------------------------------------------|----------------------------------|
| 28-03-2026 | Created -- input panel with all controls  | Phase 5B: Input Panel            |
"""

from PyQt5.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QPlainTextEdit,
    QLineEdit,
    QComboBox,
    QFrame,
    QSizePolicy,
    QMessageBox,
)
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, pyqtSlot
from PyQt5.QtGui import QFont, QColor

from config.settings import (
    DEFAULT_FONT_FAMILY,
    DEFAULT_FONT_SIZE,
    MONOSPACE_FONT_FAMILY,
    MONOSPACE_FONT_SIZE,
    BACKGROUND_COLOR,
    PRIMARY_BUTTON_COLOR,
    PRIMARY_BUTTON_HOVER,
    PRIMARY_BUTTON_TEXT,
    COLOR_SUCCESS,
    COLOR_ERROR,
    COLOR_WARNING,
    COLOR_INFO,
    STATUS_BAR_CONNECTED,
    STATUS_BAR_DISCONNECTED,
)


# ---------------------------------------------------------------------------
# Line counter update delay (ms) -- prevents lag on rapid typing/pasting
# ---------------------------------------------------------------------------
LINE_COUNTER_DELAY_MS: int = 30


class InputPanel(QWidget):
    """
    WHAT:
        Left panel containing all input controls: Excel read button, paste
        text area, line counter, hidden pattern fallback, and Process/Clear
        buttons.

        Emits signals when the user triggers processing or when input state
        changes. The main window or worker thread connects to these signals.

    WHY ADDED:
        N1/N7: The app needs two input paths (Excel COM and paste) with
        automatic mode detection. This panel provides both, with the paste
        area supporting 1/2/3-column auto-detection (R13).

    CALLED BY:
        -> gui/main_window.py -> placed in left side of QSplitter

    SIGNALS:
        process_requested(str, str):
            Emitted when user clicks "Process". Args:
            - source: "paste" or "excel"
            - pattern: manual pattern string (empty if auto-detect)
        clear_requested():
            Emitted when user clicks "Clear".
        excel_read_requested():
            Emitted when user clicks "Read from Excel".
    """

    # --- Signals ---
    process_requested = pyqtSignal(str, str)
    clear_requested = pyqtSignal()
    excel_read_requested = pyqtSignal()
    # 5F: Emitted when user picks a sheet from dropdown
    # Args: workbook_name, sheet_name
    excel_sheet_selected = pyqtSignal(str, str)

    def __init__(self, parent: QWidget | None = None) -> None:
        """
        WHAT: Initialises the input panel with all controls.
        """
        super().__init__(parent)

        # State tracking
        self._excel_data_loaded: bool = False
        self._excel_row_count: int = 0
        self._excel_connected: bool = False
        self._line_counter_timer: QTimer | None = None
        # 5G: Track paste expand state
        self._paste_expanded: bool = False

        self._build_ui()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        """
        WHAT: Assembles all sections of the input panel in order.
        CALLED BY: __init__()
        """
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(16)

        # Section 1: Excel connection
        layout.addWidget(self._build_excel_section())

        # Divider
        layout.addWidget(self._create_divider())

        # Section 2: Paste area with line counter
        layout.addWidget(self._build_paste_section())

        # Section 3: Doc Type selector (shown for 1-col paste mode)
        self._doc_type_section = self._build_doc_type_section()
        layout.addWidget(self._doc_type_section)
        self._doc_type_section.setVisible(False)

        # Section 4: Hidden manual pattern fallback
        self._pattern_section = self._build_pattern_section()
        layout.addWidget(self._pattern_section)
        self._pattern_section.setVisible(False)

        # Push action buttons to the bottom
        layout.addStretch()

        # Section 4: Process and Clear buttons
        layout.addWidget(self._build_action_section())

    # ------------------------------------------------------------------
    # Section 1: Excel connection
    # ------------------------------------------------------------------

    def _build_excel_section(self) -> QWidget:
        """
        WHAT: Creates the Excel section with:
              - "Read from Excel" button (connects to Excel, populates dropdowns)
              - Workbook dropdown (populated after connect)
              - Sheet dropdown (populated when workbook selected)
              - "Read Sheet" button (reads data from selected sheet)
              - Status bar (green success with × clear button)
              - Error label (red, no × button)
        CALLED BY: _build_ui()
        RETURNS: QWidget containing the Excel section.
        """
        section = QWidget()
        layout = QVBoxLayout(section)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        # Section title
        title = QLabel("Excel Input")
        title.setFont(QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE, QFont.Bold))
        title.setStyleSheet("color: #374151;")
        layout.addWidget(title)

        # Instruction text
        instruction = QLabel(
            "Open your Excel file, then click Read from Excel.\n"
            "Pick the workbook and sheet to read."
        )
        instruction.setFont(QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE - 1))
        instruction.setStyleSheet("color: #6b7280;")
        instruction.setWordWrap(True)
        layout.addWidget(instruction)

        # Read from Excel button (connect + populate dropdowns)
        self._excel_button = QPushButton("Read from Excel")
        self._excel_button.setFont(
            QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE, QFont.Bold)
        )
        self._excel_button.setCursor(Qt.PointingHandCursor)
        self._excel_button.setMinimumHeight(36)
        self._excel_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {PRIMARY_BUTTON_COLOR};
                color: {PRIMARY_BUTTON_TEXT};
                border: none;
                border-radius: 6px;
                padding: 8px 16px;
            }}
            QPushButton:hover {{
                background-color: {PRIMARY_BUTTON_HOVER};
            }}
            QPushButton:disabled {{
                background-color: #94a3b8;
                color: #e2e8f0;
            }}
        """)
        self._excel_button.clicked.connect(self._on_excel_read_clicked)
        layout.addWidget(self._excel_button)

        # --- Workbook + Sheet dropdowns (hidden until connected) ---
        self._excel_selectors = QWidget()
        selectors_layout = QVBoxLayout(self._excel_selectors)
        selectors_layout.setContentsMargins(0, 0, 0, 0)
        selectors_layout.setSpacing(6)

        _combo_style = f"""
            QComboBox {{
                background-color: #ffffff;
                border: 1px solid #d1d5db;
                border-radius: 6px;
                padding: 6px 10px;
                color: #1f2937;
            }}
            QComboBox:focus {{
                border-color: {PRIMARY_BUTTON_COLOR};
            }}
            QComboBox::drop-down {{
                border: none;
                padding-right: 8px;
            }}
        """

        # Workbook dropdown
        wb_label = QLabel("Workbook:")
        wb_label.setFont(QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE - 1))
        wb_label.setStyleSheet("color: #6b7280;")
        selectors_layout.addWidget(wb_label)

        self._workbook_combo = QComboBox()
        self._workbook_combo.setFont(QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE))
        self._workbook_combo.setMinimumHeight(32)
        self._workbook_combo.setStyleSheet(_combo_style)
        self._workbook_combo.currentIndexChanged.connect(
            self._on_workbook_changed
        )
        selectors_layout.addWidget(self._workbook_combo)

        # Sheet dropdown
        sh_label = QLabel("Sheet:")
        sh_label.setFont(QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE - 1))
        sh_label.setStyleSheet("color: #6b7280;")
        selectors_layout.addWidget(sh_label)

        self._sheet_combo = QComboBox()
        self._sheet_combo.setFont(QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE))
        self._sheet_combo.setMinimumHeight(32)
        self._sheet_combo.setStyleSheet(_combo_style)
        selectors_layout.addWidget(self._sheet_combo)

        # "Read Sheet" button + "× Disconnect" side-by-side
        btn_row = QWidget()
        btn_row_layout = QHBoxLayout(btn_row)
        btn_row_layout.setContentsMargins(0, 0, 0, 0)
        btn_row_layout.setSpacing(8)

        self._read_sheet_btn = QPushButton("Read Sheet")
        self._read_sheet_btn.setFont(
            QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE, QFont.Bold)
        )
        self._read_sheet_btn.setCursor(Qt.PointingHandCursor)
        self._read_sheet_btn.setMinimumHeight(34)
        self._read_sheet_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {COLOR_SUCCESS};
                color: #ffffff;
                border: none;
                border-radius: 6px;
                padding: 6px 16px;
            }}
            QPushButton:hover {{
                background-color: #15803d;
            }}
            QPushButton:disabled {{
                background-color: #94a3b8;
                color: #e2e8f0;
            }}
        """)
        self._read_sheet_btn.clicked.connect(self._on_read_sheet_clicked)
        btn_row_layout.addWidget(self._read_sheet_btn, stretch=1)

        self._excel_disconnect_btn = QPushButton("× Disconnect")
        self._excel_disconnect_btn.setFont(
            QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE - 1)
        )
        self._excel_disconnect_btn.setCursor(Qt.PointingHandCursor)
        self._excel_disconnect_btn.setMinimumHeight(34)
        self._excel_disconnect_btn.setToolTip(
            "Disconnect from Excel and re-select"
        )
        self._excel_disconnect_btn.setStyleSheet("""
            QPushButton {
                background-color: #f1f5f9;
                color: #6b7280;
                border: 1px solid #d1d5db;
                border-radius: 6px;
                padding: 6px 12px;
            }
            QPushButton:hover {
                background-color: #fee2e2;
                color: #dc2626;
                border-color: #fca5a5;
            }
        """)
        self._excel_disconnect_btn.clicked.connect(self._on_excel_clear_clicked)
        btn_row_layout.addWidget(self._excel_disconnect_btn)

        selectors_layout.addWidget(btn_row)

        self._excel_selectors.setVisible(False)
        layout.addWidget(self._excel_selectors)

        # Excel status bar: persistent label + × clear button
        self._excel_status_bar = QWidget()
        status_bar_layout = QHBoxLayout(self._excel_status_bar)
        status_bar_layout.setContentsMargins(8, 6, 8, 6)
        status_bar_layout.setSpacing(6)
        self._excel_status_bar.setStyleSheet(
            f"background-color: #ecfdf5; border: 1px solid #a7f3d0; "
            f"border-radius: 6px;"
        )

        self._excel_status_label = QLabel("")
        self._excel_status_label.setFont(
            QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE - 1)
        )
        self._excel_status_label.setStyleSheet(
            f"color: {COLOR_SUCCESS}; background: transparent; border: none;"
        )
        self._excel_status_label.setWordWrap(True)
        status_bar_layout.addWidget(self._excel_status_label, stretch=1)

        self._excel_clear_btn = QPushButton("×")
        self._excel_clear_btn.setFixedSize(22, 22)
        self._excel_clear_btn.setCursor(Qt.PointingHandCursor)
        self._excel_clear_btn.setToolTip("Clear Excel data and re-select")
        self._excel_clear_btn.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                color: #6b7280;
                border: 1px solid #d1d5db;
                border-radius: 4px;
                font-size: 14px;
                font-weight: bold;
                padding: 0;
            }
            QPushButton:hover {
                background-color: #fee2e2;
                color: #dc2626;
                border-color: #fca5a5;
            }
        """)
        self._excel_clear_btn.clicked.connect(self._on_excel_clear_clicked)
        status_bar_layout.addWidget(self._excel_clear_btn)

        self._excel_status_bar.setVisible(False)
        layout.addWidget(self._excel_status_bar)

        # Error-only status label (shown on failure, no × button)
        self._excel_error_label = QLabel("")
        self._excel_error_label.setFont(
            QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE - 1)
        )
        self._excel_error_label.setStyleSheet(f"color: {COLOR_ERROR};")
        self._excel_error_label.setWordWrap(True)
        self._excel_error_label.setVisible(False)
        layout.addWidget(self._excel_error_label)

        return section

    # ------------------------------------------------------------------
    # Section 2: Paste area
    # ------------------------------------------------------------------

    def _build_paste_section(self) -> QWidget:
        """
        WHAT: Creates the paste text area, live line counter, contextual
              status label (5G #4), and expand/shrink toggle (5G #8).
        CALLED BY: _build_ui()
        RETURNS: QWidget containing paste area, counter, status, and toggle.
        """
        section = QWidget()
        layout = QVBoxLayout(section)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        # Section title
        title = QLabel("Or Paste Data")
        title.setFont(QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE, QFont.Bold))
        title.setStyleSheet("color: #374151;")
        layout.addWidget(title)

        # Paste text area
        self._paste_area = QPlainTextEdit()
        self._paste_area.setFont(
            QFont(MONOSPACE_FONT_FAMILY, MONOSPACE_FONT_SIZE)
        )
        self._paste_area.setPlaceholderText(
            "Paste invoice data here...\n\n"
            "Supported formats (auto-detected):\n"
            "  3 columns:  Doc Type  Sale Type  Doc No\n"
            "  2 columns:  Doc Type  Doc No\n"
            "  1 column:   Doc No only"
        )
        self._paste_area.setMinimumHeight(120)
        self._paste_area.setLineWrapMode(QPlainTextEdit.NoWrap)
        self._paste_area.setStyleSheet(f"""
            QPlainTextEdit {{
                background-color: #ffffff;
                border: 1px solid #d1d5db;
                border-radius: 6px;
                padding: 8px;
                color: #1f2937;
            }}
            QPlainTextEdit:focus {{
                border-color: {PRIMARY_BUTTON_COLOR};
            }}
        """)
        self._paste_area.textChanged.connect(self._on_text_changed)
        layout.addWidget(self._paste_area)

        # Row below paste area: line counter (left) + expand toggle (right)
        bottom_row = QWidget()
        bottom_row_layout = QHBoxLayout(bottom_row)
        bottom_row_layout.setContentsMargins(0, 0, 0, 0)
        bottom_row_layout.setSpacing(8)

        # Line counter
        self._line_counter = QLabel("0 invoices")
        self._line_counter.setFont(
            QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE - 1)
        )
        self._line_counter.setStyleSheet("color: #6b7280;")
        bottom_row_layout.addWidget(self._line_counter)

        bottom_row_layout.addStretch()

        # 5G #8: Expand/Shrink toggle
        self._expand_toggle = QPushButton("↕ Expand")
        self._expand_toggle.setFont(
            QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE - 2)
        )
        self._expand_toggle.setCursor(Qt.PointingHandCursor)
        self._expand_toggle.setStyleSheet("""
            QPushButton {
                background: transparent;
                color: #6b7280;
                border: 1px solid #d1d5db;
                border-radius: 4px;
                padding: 2px 8px;
            }
            QPushButton:hover {
                background-color: #f1f5f9;
                color: #374151;
            }
        """)
        self._expand_toggle.clicked.connect(self._on_expand_toggle)
        bottom_row_layout.addWidget(self._expand_toggle)

        layout.addWidget(bottom_row)

        # 5G #4: Contextual status below paste area
        self._context_status = QLabel(
            "Paste data above, or click Read from Excel"
        )
        self._context_status.setFont(
            QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE - 1)
        )
        self._context_status.setStyleSheet(
            "color: #9ca3af; padding: 4px 0px;"
        )
        self._context_status.setWordWrap(True)
        layout.addWidget(self._context_status)

        return section

    # ------------------------------------------------------------------
    # Section 3: Doc Type selector (1-col mode)
    # ------------------------------------------------------------------

    def _build_doc_type_section(self) -> QWidget:
        """
        WHAT: Creates a Doc Type selector (QComboBox) that appears when the
              user pastes single-column data (no tabs). In 1-col mode, there
              is no Doc Type column in the paste — the user must select it
              manually before processing.

        WHY ADDED:
            N7: 1-column paste mode is the "old way" — just doc numbers.
            Without a Doc Type, the processor can't group or map to Table 13.
            Instead of erroring out, we ask the user to pick one.

        CALLED BY: _build_ui()
        RETURNS: QWidget containing the selector (hidden by default).
        """
        from config.mappings import DOC_TYPE_DISPLAY_NAMES

        section = QWidget()
        layout = QVBoxLayout(section)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        # Info label
        info_label = QLabel(
            "Single-column paste detected — no Doc Type column.\n"
            "Select the document type for all pasted numbers:"
        )
        info_label.setFont(QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE - 1))
        info_label.setStyleSheet(
            f"color: {COLOR_INFO}; background-color: #eff6ff; "
            f"border-radius: 4px; padding: 6px;"
        )
        info_label.setWordWrap(True)
        layout.addWidget(info_label)

        # Doc Type combo box
        self._doc_type_combo = QComboBox()
        self._doc_type_combo.setFont(QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE))
        self._doc_type_combo.setMinimumHeight(34)
        self._doc_type_combo.addItem("-- Select Doc Type --", "")
        for name in DOC_TYPE_DISPLAY_NAMES:
            self._doc_type_combo.addItem(name, name)
        self._doc_type_combo.setStyleSheet(f"""
            QComboBox {{
                background-color: #ffffff;
                border: 1px solid #d1d5db;
                border-radius: 6px;
                padding: 6px 10px;
                color: #1f2937;
            }}
            QComboBox:focus {{
                border-color: {PRIMARY_BUTTON_COLOR};
            }}
            QComboBox::drop-down {{
                border: none;
                padding-right: 8px;
            }}
        """)
        layout.addWidget(self._doc_type_combo)

        return section

    # ------------------------------------------------------------------
    # Section 4: Hidden manual pattern fallback
    # ------------------------------------------------------------------

    def _build_pattern_section(self) -> QWidget:
        """
        WHAT: Creates the manual pattern entry field, hidden by default.
              Only shown when auto-detection fails on single-column paste.
              Uses [NNN] for sequence, * for wildcard notation.
        CALLED BY: _build_ui()
        RETURNS: QWidget containing pattern field and validation feedback.

        ASSUMPTIONS:
            *** ASSUMPTION: This section is a last-resort fallback. The vast
                majority of users will never see it because N4 auto-detection
                handles most formats. Only shown for unusual formats where
                auto-detect cannot identify the sequence part. ***
        """
        section = QWidget()
        layout = QVBoxLayout(section)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        # Warning label explaining why this appeared
        self._pattern_warning = QLabel(
            "Auto-detection could not identify the invoice pattern.\n"
            "Enter the pattern manually below."
        )
        self._pattern_warning.setFont(
            QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE - 1)
        )
        self._pattern_warning.setStyleSheet(
            f"color: {COLOR_WARNING}; background-color: #fef3c7; "
            f"border-radius: 4px; padding: 6px;"
        )
        self._pattern_warning.setWordWrap(True)
        layout.addWidget(self._pattern_warning)

        # Pattern input field
        self._pattern_field = QLineEdit()
        self._pattern_field.setFont(
            QFont(MONOSPACE_FONT_FAMILY, MONOSPACE_FONT_SIZE)
        )
        self._pattern_field.setPlaceholderText(
            "e.g., GST/24-25/[0001]  or  [NNN]/*  or  INV-[001]"
        )
        self._pattern_field.setMinimumHeight(32)
        self._pattern_field.setStyleSheet(f"""
            QLineEdit {{
                background-color: #ffffff;
                border: 1px solid #d1d5db;
                border-radius: 6px;
                padding: 6px 8px;
                color: #1f2937;
            }}
            QLineEdit:focus {{
                border-color: {PRIMARY_BUTTON_COLOR};
            }}
        """)
        self._pattern_field.textChanged.connect(self._on_pattern_changed)
        layout.addWidget(self._pattern_field)

        # Pattern validation feedback
        self._pattern_feedback = QLabel("")
        self._pattern_feedback.setFont(
            QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE - 1)
        )
        self._pattern_feedback.setWordWrap(True)
        self._pattern_feedback.setVisible(False)
        layout.addWidget(self._pattern_feedback)

        return section

    # ------------------------------------------------------------------
    # Section 5: Action buttons
    # ------------------------------------------------------------------

    def _build_action_section(self) -> QWidget:
        """
        WHAT: Creates the Process and Clear buttons.
        CALLED BY: _build_ui()
        RETURNS: QWidget containing the action buttons.
        """
        section = QWidget()
        layout = QHBoxLayout(section)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        # Clear button (secondary)
        self._clear_button = QPushButton("Clear")
        self._clear_button.setFont(
            QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE)
        )
        self._clear_button.setCursor(Qt.PointingHandCursor)
        self._clear_button.setMinimumHeight(40)
        self._clear_button.setStyleSheet("""
            QPushButton {
                background-color: #f1f5f9;
                color: #475569;
                border: 1px solid #d1d5db;
                border-radius: 6px;
                padding: 8px 20px;
            }
            QPushButton:hover {
                background-color: #e2e8f0;
            }
        """)
        self._clear_button.clicked.connect(self._on_clear_clicked)
        layout.addWidget(self._clear_button)

        # Process button (primary)
        self._process_button = QPushButton("Process")
        self._process_button.setFont(
            QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE + 1, QFont.Bold)
        )
        self._process_button.setCursor(Qt.PointingHandCursor)
        self._process_button.setMinimumHeight(40)
        self._process_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {PRIMARY_BUTTON_COLOR};
                color: {PRIMARY_BUTTON_TEXT};
                border: none;
                border-radius: 6px;
                padding: 8px 32px;
            }}
            QPushButton:hover {{
                background-color: {PRIMARY_BUTTON_HOVER};
            }}
            QPushButton:disabled {{
                background-color: #94a3b8;
                color: #e2e8f0;
            }}
        """)
        self._process_button.clicked.connect(self._on_process_clicked)
        layout.addWidget(self._process_button, stretch=1)

        return section

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _create_divider(self) -> QFrame:
        """
        WHAT: Creates a thin horizontal divider line.
        CALLED BY: _build_ui()
        RETURNS: QFrame styled as a horizontal line.
        """
        divider = QFrame()
        divider.setFrameShape(QFrame.HLine)
        divider.setFrameShadow(QFrame.Plain)
        divider.setStyleSheet("color: #e5e7eb;")
        divider.setFixedHeight(1)
        return divider

    # ------------------------------------------------------------------
    # Slot: Excel read
    # ------------------------------------------------------------------

    def _on_excel_read_clicked(self) -> None:
        """
        WHAT: Handles "Read from Excel" button click. Emits signal for
              the main window to connect and populate dropdowns.
        CALLED BY: _excel_button.clicked signal
        """
        self.excel_read_requested.emit()

    def _on_workbook_changed(self, index: int) -> None:
        """
        WHAT: When user picks a workbook, emits signal so main_window
              can populate the sheet dropdown for that workbook.
        CALLED BY: _workbook_combo.currentIndexChanged signal
        """
        workbook_name = self._workbook_combo.currentText()
        if workbook_name and workbook_name != "-- Select Workbook --":
            # Signal main_window to load sheets for this workbook
            # Main window will call populate_sheets() after loading
            pass

    def _on_read_sheet_clicked(self) -> None:
        """
        WHAT: Emits excel_sheet_selected when user clicks "Read Sheet"
              after picking a workbook and sheet from the dropdowns.
        CALLED BY: _read_sheet_btn.clicked signal
        """
        workbook_name = self._workbook_combo.currentText()
        sheet_name = self._sheet_combo.currentText()
        if (
            workbook_name and workbook_name != "-- Select Workbook --"
            and sheet_name and sheet_name != "-- Select Sheet --"
        ):
            self.excel_sheet_selected.emit(workbook_name, sheet_name)

    def _on_excel_clear_clicked(self) -> None:
        """
        WHAT: Clears the loaded Excel data, hides dropdowns, resets state
              so the user can re-connect to a different workbook/sheet.
        CALLED BY: _excel_clear_btn.clicked, _excel_disconnect_btn.clicked
        """
        self._excel_data_loaded = False
        self._excel_row_count = 0
        self._excel_connected = False
        self._excel_status_bar.setVisible(False)
        self._excel_selectors.setVisible(False)
        self._excel_button.setVisible(True)
        self._workbook_combo.clear()
        self._sheet_combo.clear()
        self._update_process_button_text()
        self._update_context_status()

    def _on_expand_toggle(self) -> None:
        """
        WHAT: Toggles the paste area between normal (120px min) and
              expanded (400px min) height. 5G #8.
        CALLED BY: _expand_toggle.clicked signal
        """
        if self._paste_expanded:
            self._paste_area.setMinimumHeight(120)
            self._paste_area.setMaximumHeight(16777215)  # Qt default
            self._expand_toggle.setText("↕ Expand")
            self._paste_expanded = False
        else:
            self._paste_area.setMinimumHeight(400)
            self._paste_area.setMaximumHeight(16777215)
            self._expand_toggle.setText("↕ Shrink")
            self._paste_expanded = True

    # ------------------------------------------------------------------
    # Slot: Text changed (line counter)
    # ------------------------------------------------------------------

    def _on_text_changed(self) -> None:
        """
        WHAT: Defers line counter update by 30ms to avoid lag during
              rapid typing or large pastes.
        CALLED BY: _paste_area.textChanged signal
        """
        if self._line_counter_timer is not None:
            self._line_counter_timer.stop()

        self._line_counter_timer = QTimer()
        self._line_counter_timer.setSingleShot(True)
        self._line_counter_timer.timeout.connect(self._update_line_counter)
        self._line_counter_timer.start(LINE_COUNTER_DELAY_MS)

    def _update_line_counter(self) -> None:
        """
        WHAT: Counts non-empty lines in the paste area, updates the line
              counter label and Process button text, and detects whether
              paste is 1-col mode (no tabs) to show/hide the Doc Type selector.
        CALLED BY: _line_counter_timer timeout
        """
        text = self._paste_area.toPlainText()
        if not text.strip():
            self._line_counter.setText("0 invoices")
            self._doc_type_section.setVisible(False)
            self._update_process_button_text()
            return

        # Count non-empty lines (after stripping whitespace)
        lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        non_empty_lines = [line for line in lines if line.strip()]
        non_empty_count = len(non_empty_lines)
        label = "1 invoice" if non_empty_count == 1 else f"{non_empty_count} invoices"
        self._line_counter.setText(label)

        # Detect 1-col mode: if no lines contain tabs, it's single-column
        # Show the Doc Type selector so the user can pick one
        has_tabs = any("\t" in line for line in non_empty_lines)
        self._doc_type_section.setVisible(not has_tabs)

        # UX #2: Update Process button with count
        self._update_process_button_text()

        # 5G #4: Update contextual status
        self._update_context_status()

    def _update_process_button_text(self) -> None:
        """
        WHAT: Updates the Process button label to show the current invoice
              count ("Process 847 invoices"). Shows just "Process" when
              there is no data, or when the button is in processing state.
        CALLED BY: _update_line_counter(), set_excel_data_loaded(),
                   _on_excel_clear_clicked()
        """
        # Don't change text while processing
        if not self._process_button.isEnabled():
            return

        # Excel data takes priority over paste data
        if self._excel_data_loaded and self._excel_row_count > 0:
            count = self._excel_row_count
            noun = "invoice" if count == 1 else "invoices"
            self._process_button.setText(f"Process {count} {noun}")
            return

        # Check paste area
        text = self._paste_area.toPlainText()
        if text.strip():
            lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
            count = len([line for line in lines if line.strip()])
            if count > 0:
                noun = "invoice" if count == 1 else "invoices"
                self._process_button.setText(f"Process {count} {noun}")
                return

        self._process_button.setText("Process")

    # ------------------------------------------------------------------
    # Slot: Pattern changed
    # ------------------------------------------------------------------

    def _on_pattern_changed(self, text: str) -> None:
        """
        WHAT: Validates the manual pattern in real time and shows feedback.
        CALLED BY: _pattern_field.textChanged signal
        """
        if not text.strip():
            self._pattern_feedback.setVisible(False)
            return

        # Validate using pattern parser
        from core.pattern_parser import parse_pattern
        result = parse_pattern(text.strip())

        if result["success"]:
            self._pattern_feedback.setText("Pattern valid")
            self._pattern_feedback.setStyleSheet(f"color: {COLOR_SUCCESS};")
        else:
            self._pattern_feedback.setText(result["error"])
            self._pattern_feedback.setStyleSheet(f"color: {COLOR_ERROR};")

        self._pattern_feedback.setVisible(True)

    # ------------------------------------------------------------------
    # Slot: Process clicked
    # ------------------------------------------------------------------

    def _on_process_clicked(self) -> None:
        """
        WHAT: Handles "Process" button click. Determines input source
              (Excel or paste) and emits process_requested signal.
        CALLED BY: _process_button.clicked signal
        """
        pattern = ""
        if self._pattern_section.isVisible():
            pattern = self._pattern_field.text().strip()

        if self._excel_data_loaded:
            self.process_requested.emit("excel", pattern)
        else:
            self.process_requested.emit("paste", pattern)

    # ------------------------------------------------------------------
    # Slot: Clear clicked
    # ------------------------------------------------------------------

    def _on_clear_clicked(self) -> None:
        """
        WHAT: Confirms with the user if data exists, then resets all input
              controls to their default state.
        CALLED BY: _clear_button.clicked signal
        """
        # UX #3: Confirm before clearing if there is any data to lose
        if self.has_input and not self._confirm_clear():
            return

        self._do_clear()

    def _confirm_clear(self) -> bool:
        """
        WHAT: Shows a confirmation dialog before clearing. Returns True if
              the user confirmed, False if they cancelled.
        CALLED BY: _on_clear_clicked()

        ASSUMPTIONS:
            *** ASSUMPTION: Separated into its own method so tests can
                override it without triggering a modal dialog. ***
        """
        reply = QMessageBox.question(
            self,
            "Clear all data?",
            "This will clear all pasted data, Excel data, and results.\n\n"
            "Are you sure?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        return reply == QMessageBox.Yes

    def _do_clear(self) -> None:
        """
        WHAT: Actually resets all input controls. Separated from
              _on_clear_clicked so tests can call it without the dialog.
        CALLED BY: _on_clear_clicked() after confirmation
        """
        self._paste_area.clear()
        self._pattern_field.clear()
        self._pattern_section.setVisible(False)
        self._pattern_feedback.setVisible(False)
        self._doc_type_section.setVisible(False)
        self._doc_type_combo.setCurrentIndex(0)
        self._excel_status_bar.setVisible(False)
        self._excel_error_label.setVisible(False)
        self._excel_selectors.setVisible(False)
        self._excel_button.setVisible(True)
        self._workbook_combo.clear()
        self._sheet_combo.clear()
        self._excel_data_loaded = False
        self._excel_row_count = 0
        self._excel_connected = False
        self._line_counter.setText("0 invoices")
        self._process_button.setText("Process")
        # 5G: Reset contextual status and expand state
        self._update_context_status()
        if self._paste_expanded:
            self._paste_area.setMinimumHeight(120)
            self._expand_toggle.setText("↕ Expand")
            self._paste_expanded = False
        self.clear_requested.emit()

    # ------------------------------------------------------------------
    # Public methods (called by main_window / worker thread)
    # ------------------------------------------------------------------

    def _update_context_status(self) -> None:
        """
        WHAT: Updates the contextual status label below the paste area.
              Shows different messages depending on current state:
              - Default: "Paste data above, or click Read from Excel"
              - After Excel read: "✓ OctaSales.xlsx / Sales — 31 rows, 2 doc types"
              - After paste: "Detected: 3 columns" or "Detected: 1 column"
        CALLED BY: _update_line_counter(), set_excel_data_loaded(),
                   _on_excel_clear_clicked(), _do_clear()
        """
        # Excel data loaded takes priority
        if self._excel_data_loaded:
            # Status already set by set_excel_data_loaded — keep it
            return

        # Check paste area
        text = self._paste_area.toPlainText()
        if text.strip():
            lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
            non_empty = [line for line in lines if line.strip()]
            if non_empty:
                has_tabs = any("\t" in line for line in non_empty)
                if has_tabs:
                    # Count columns from first non-empty line
                    col_count = len(non_empty[0].split("\t"))
                    col_word = "column" if col_count == 1 else "columns"
                    self._context_status.setText(
                        f"Detected: {col_count} {col_word}"
                    )
                    self._context_status.setStyleSheet(
                        f"color: {COLOR_INFO}; padding: 4px 0px;"
                    )
                else:
                    self._context_status.setText("Detected: 1 column")
                    self._context_status.setStyleSheet(
                        f"color: {COLOR_INFO}; padding: 4px 0px;"
                    )
                return

        # Default helper text
        self._context_status.setText(
            "Paste data above, or click Read from Excel"
        )
        self._context_status.setStyleSheet(
            "color: #9ca3af; padding: 4px 0px;"
        )

    # ------------------------------------------------------------------
    # Public: Excel dropdown population (called by main_window)
    # ------------------------------------------------------------------

    def populate_workbooks(self, workbook_names: list[str]) -> None:
        """
        WHAT: Populates the workbook dropdown with workbook names.
              Shows the selector area, hides the "Read from Excel" button.
        CALLED BY: gui/main_window.py after successful Excel COM connect.

        PARAMETERS:
            workbook_names (list[str]): Names of all open workbooks.
        """
        self._excel_connected = True
        self._workbook_combo.blockSignals(True)
        self._workbook_combo.clear()
        self._workbook_combo.addItem("-- Select Workbook --")
        for name in workbook_names:
            self._workbook_combo.addItem(name)
        self._workbook_combo.blockSignals(False)

        self._sheet_combo.clear()
        self._sheet_combo.addItem("-- Select Sheet --")

        self._excel_selectors.setVisible(True)
        self._excel_button.setVisible(False)

        # Auto-select if only one workbook
        if len(workbook_names) == 1:
            self._workbook_combo.setCurrentIndex(1)

    def populate_sheets(self, sheet_names: list[str]) -> None:
        """
        WHAT: Populates the sheet dropdown with sheet names.
        CALLED BY: gui/main_window.py after workbook selection.

        PARAMETERS:
            sheet_names (list[str]): Names of sheets in the selected workbook.
        """
        self._sheet_combo.blockSignals(True)
        self._sheet_combo.clear()
        self._sheet_combo.addItem("-- Select Sheet --")
        for name in sheet_names:
            self._sheet_combo.addItem(name)
        self._sheet_combo.blockSignals(False)

        # Auto-select if only one sheet
        if len(sheet_names) == 1:
            self._sheet_combo.setCurrentIndex(1)

    def get_paste_text(self) -> str:
        """
        WHAT: Returns the current text from the paste area.
        CALLED BY: Worker thread to get paste input for processing.
        RETURNS: Raw text string from the paste area.
        """
        return self._paste_area.toPlainText()

    def set_excel_status(self, message: str, is_success: bool) -> None:
        """
        WHAT: Updates the Excel status display after a read attempt.
              Success: shows persistent green bar with × button.
              Failure: shows red error label (no × button).
        CALLED BY: Main window after Excel COM read completes.

        PARAMETERS:
            message (str): Status text to display.
            is_success (bool): True for success (green bar), False for error (red text).
        """
        if is_success:
            self._excel_status_label.setText(message)
            self._excel_status_bar.setVisible(True)
            self._excel_error_label.setVisible(False)
            self._excel_data_loaded = True
        else:
            self._excel_error_label.setText(message)
            self._excel_error_label.setVisible(True)
            self._excel_status_bar.setVisible(False)

    def set_excel_data_loaded(
        self,
        row_count: int,
        workbook_name: str = "",
        sheet_name: str = "",
    ) -> None:
        """
        WHAT: Marks that Excel data has been successfully loaded and shows
              persistent status with workbook/sheet details and × clear button.
        CALLED BY: Main window after successful Excel COM read.

        PARAMETERS:
            row_count (int): Number of data rows read from Excel.
            workbook_name (str): Name of the workbook read from.
            sheet_name (str): Name of the sheet read from.
        """
        self._excel_data_loaded = True
        self._excel_row_count = row_count

        # Build descriptive status: "OctaSales.xlsx / Sales (847 rows)"
        if workbook_name and sheet_name:
            status = f"{workbook_name} / {sheet_name} ({row_count} rows)"
        elif workbook_name:
            status = f"{workbook_name} ({row_count} rows)"
        else:
            status = f"{row_count} rows from Excel"

        self.set_excel_status(status, True)
        self._update_process_button_text()

        # 5G #4: Update contextual status with Excel connection info
        self._context_status.setText(f"✓ {status}")
        self._context_status.setStyleSheet(
            f"color: {COLOR_SUCCESS}; padding: 4px 0px;"
        )

    def get_selected_doc_type(self) -> str:
        """
        WHAT: Returns the selected Doc Type from the dropdown, or empty
              string if none selected (still at "-- Select Doc Type --").
        CALLED BY: Main window before starting worker thread.
        RETURNS: Simplified doc type name (e.g., "Invoice"), or "".
        """
        return self._doc_type_combo.currentData() or ""

    @property
    def is_single_column_mode(self) -> bool:
        """
        WHAT: Returns True if the Doc Type selector is visible, meaning
              the paste text is in 1-col mode (no tabs detected).
        CALLED BY: Main window to decide whether to pass doc_type_override.
        """
        return self._doc_type_section.isVisible()

    def show_pattern_fallback(self) -> None:
        """
        WHAT: Makes the hidden manual pattern section visible. Called when
              auto-detection fails on single-column paste data.
        CALLED BY: Worker thread / main window on auto-detect failure.
        """
        self._pattern_section.setVisible(True)

    def hide_pattern_fallback(self) -> None:
        """
        WHAT: Hides the manual pattern section.
        CALLED BY: _on_clear_clicked(), or when auto-detect succeeds.
        """
        self._pattern_section.setVisible(False)

    def set_processing_state(self, is_processing: bool) -> None:
        """
        WHAT: Toggles the Process button between normal and processing states.
              When restoring, recalculates the invoice count for the button text.
        CALLED BY: Worker thread start/finish.

        PARAMETERS:
            is_processing (bool): True to show "Processing...", False to restore.
        """
        if is_processing:
            self._process_button.setText("Processing...")
            self._process_button.setEnabled(False)
            self._excel_button.setEnabled(False)
        else:
            self._process_button.setEnabled(True)
            self._excel_button.setEnabled(True)
            # UX #2: Restore button text with count
            self._update_process_button_text()

    @property
    def has_input(self) -> bool:
        """
        WHAT: Returns True if there is any input data available
              (either paste text or loaded Excel data).
        CALLED BY: Main window to check before processing.
        """
        has_paste = bool(self._paste_area.toPlainText().strip())
        return has_paste or self._excel_data_loaded

    @property
    def is_excel_loaded(self) -> bool:
        """
        WHAT: Returns True if Excel data has been successfully loaded.
        CALLED BY: Main window to determine processing source.
        """
        return self._excel_data_loaded
