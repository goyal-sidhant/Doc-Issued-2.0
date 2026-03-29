"""
FILE: gui/output_panel.py

PURPOSE: Right panel of the main window -- displays processing results grouped
         by document type (N6). Shows Table 13 tables, stat cards, missing and
         duplicate invoice lists, warnings, and copy buttons (F9/N3).

CONTAINS:
- OutputPanel              -- QWidget with all output display sections
- _build_stat_cards()      -- Summary cards (Total, Cancelled, Series)
- _build_results_area()    -- Scrollable area for doc-type-grouped results
- _build_doc_type_section() -- One section per doc type with table + details
- _build_copy_buttons()    -- Copy for Excel, Copy Table, Copy Missing
- _build_attention_panel() -- 5I: Per-series grouped warnings/duplicates
- _build_collapsible_missing() -- 5J: Collapsible one-line missing preview
- display_results()        -- Populates the panel from a FullResult
- clear_results()          -- Resets the panel to empty state

DEPENDS ON:
- config/settings.py       -> Colours, fonts, sizing constants
- models/results.py        -> FullResult, DocTypeResult
- models/series.py         -> Table13Row, SeriesAnalysis
- writers/clipboard_writer.py -> format functions, copy_to_clipboard

USED BY:
- gui/main_window.py       -> Placed in right side of splitter

CHANGE LOG:
| Date       | Change                                    | Why                              |
|------------|-------------------------------------------|----------------------------------|
| 28-03-2026 | Created -- output panel with grouped view | Phase 5C: Output Panel           |
| 29-03-2026 | 5I: Attention panel with per-series grouping | Phase 5I: warnings/dupes grouped |
| 29-03-2026 | 5J: Collapsible missing + clickable cancelled | Phase 5J: missing UX overhaul   |
"""

from PyQt5.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QFrame,
    QScrollArea,
    QSizePolicy,
    QAbstractItemView,
)
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QFont, QColor, QCursor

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
    COLOR_WARNING_BG,
    COLOR_INFO,
    MISSING_SECTION_BG,
    DUPLICATE_SECTION_BG,
)

from models.results import FullResult, DocTypeResult
from models.series import Table13Row, SeriesAnalysis


class OutputPanel(QWidget):
    """
    WHAT:
        Right panel displaying all processing results. Results are grouped
        by document type (N6). Each doc type gets its own section with a
        Table 13 table, missing/duplicate lists, and per-section stats.

        Top-level stat cards show totals across all doc types. Copy buttons
        at the bottom allow one-click copying in different formats (F9/N3).

    WHY ADDED:
        N6: Results must be grouped by Doc Type for Table 13. The output
        panel is the primary thing the user looks at — it must be clear,
        well-organized, and have easy copy buttons.

    CALLED BY:
        -> gui/main_window.py -> placed in right side of QSplitter
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        """
        WHAT: Initialises the output panel with empty state.
        """
        super().__init__(parent)

        # Store the current result for copy operations
        self._current_result: FullResult | None = None

        # 5J: Map series_key -> missing widget for scroll-to-missing
        self._missing_widgets: dict[str, QWidget] = {}

        self._build_ui()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        """
        WHAT: Assembles all sections of the output panel.
        CALLED BY: __init__()
        """
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        # Title
        title = QLabel("Results")
        title.setFont(QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE + 2, QFont.Bold))
        title.setStyleSheet("color: #374151;")
        layout.addWidget(title)

        # Stat cards row
        self._stat_cards_widget = self._build_stat_cards()
        layout.addWidget(self._stat_cards_widget)
        self._stat_cards_widget.setVisible(False)

        # Results container (populated dynamically)
        self._results_container = QWidget()
        self._results_layout = QVBoxLayout(self._results_container)
        self._results_layout.setContentsMargins(0, 0, 0, 0)
        self._results_layout.setSpacing(16)
        layout.addWidget(self._results_container)

        # Placeholder message (shown when no results)
        self._placeholder = QLabel(
            "Table 13 results, missing invoices, and copy buttons\n"
            "will appear here after processing."
        )
        self._placeholder.setFont(QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE))
        self._placeholder.setStyleSheet("color: #9ca3af;")
        self._placeholder.setAlignment(Qt.AlignCenter)
        self._results_layout.addWidget(self._placeholder)

        # Warnings section (hidden until needed)
        self._warnings_widget = QWidget()
        self._warnings_layout = QVBoxLayout(self._warnings_widget)
        self._warnings_layout.setContentsMargins(8, 8, 8, 8)
        self._warnings_layout.setSpacing(4)
        self._warnings_widget.setStyleSheet(
            f"background-color: {COLOR_WARNING_BG}; border-radius: 6px;"
        )
        self._warnings_widget.setVisible(False)
        layout.addWidget(self._warnings_widget)

        # Errors + Duplicates side-by-side container
        self._errors_dupes_container = QWidget()
        self._errors_dupes_layout = QHBoxLayout(self._errors_dupes_container)
        self._errors_dupes_layout.setContentsMargins(0, 0, 0, 0)
        self._errors_dupes_layout.setSpacing(10)
        self._errors_dupes_container.setVisible(False)
        layout.addWidget(self._errors_dupes_container)

        # Errors box (left side, or full width if no duplicates)
        self._errors_widget = QWidget()
        self._errors_layout = QVBoxLayout(self._errors_widget)
        self._errors_layout.setContentsMargins(8, 8, 8, 8)
        self._errors_layout.setSpacing(4)
        self._errors_widget.setStyleSheet(
            f"background-color: {MISSING_SECTION_BG}; border-radius: 6px;"
        )
        self._errors_widget.setVisible(False)
        self._errors_dupes_layout.addWidget(self._errors_widget)

        # Duplicates box (right side, or full width if no errors)
        self._duplicates_widget = QWidget()
        self._duplicates_layout = QVBoxLayout(self._duplicates_widget)
        self._duplicates_layout.setContentsMargins(8, 8, 8, 8)
        self._duplicates_layout.setSpacing(4)
        self._duplicates_widget.setStyleSheet(
            f"background-color: {DUPLICATE_SECTION_BG}; border-radius: 6px;"
        )
        self._duplicates_widget.setVisible(False)
        self._errors_dupes_layout.addWidget(self._duplicates_widget)

        # Push content up
        layout.addStretch()

        # 5K: Copy buttons are built here but will be reparented to a
        # sticky container outside the scroll area by main_window.py.
        # If not reparented (e.g. in tests), they stay at the bottom.
        self._copy_buttons_widget = self._build_copy_buttons()
        self._copy_buttons_widget.setVisible(False)
        # Add to layout as fallback — main_window removes and reparents
        layout.addWidget(self._copy_buttons_widget)

    # ------------------------------------------------------------------
    # Stat cards
    # ------------------------------------------------------------------

    def _build_stat_cards(self) -> QWidget:
        """
        WHAT: Creates the dashboard strip — a row of stat cards showing totals.
              5H: Total Processed gets green background when 0 cancelled.
              5H #7: Doc Types card shows per-type name + series count breakdown.
        CALLED BY: _build_ui()
        RETURNS: QWidget containing the stat cards.
        """
        container = QWidget()
        layout = QHBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        # Total Processed card
        self._stat_total = self._create_stat_card("Total Processed", "0")
        layout.addWidget(self._stat_total)

        # Total Cancelled card
        self._stat_cancelled = self._create_stat_card("Total Cancelled", "0")
        layout.addWidget(self._stat_cancelled)

        # Series Count card
        self._stat_series = self._create_stat_card("Series Found", "0")
        layout.addWidget(self._stat_series)

        # Doc Types card — uses a detail label below the value for breakdown
        self._stat_doc_types = self._create_stat_card("Doc Types", "0")
        layout.addWidget(self._stat_doc_types)

        return container

    def _create_stat_card(self, label_text: str, value_text: str) -> QWidget:
        """
        WHAT: Creates one stat card with a label and a large value.
        CALLED BY: _build_stat_cards()
        RETURNS: QWidget styled as a compact card.
        """
        card = QWidget()
        card.setStyleSheet(
            "background-color: #ffffff; border: 1px solid #e5e7eb; "
            "border-radius: 8px; padding: 8px;"
        )
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(10, 8, 10, 8)
        card_layout.setSpacing(2)

        value_label = QLabel(value_text)
        value_label.setFont(QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE + 6, QFont.Bold))
        value_label.setStyleSheet("color: #1f2937; border: none; background: transparent;")
        value_label.setAlignment(Qt.AlignCenter)
        value_label.setObjectName("stat_value")
        card_layout.addWidget(value_label)

        text_label = QLabel(label_text)
        text_label.setFont(QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE - 2))
        text_label.setStyleSheet("color: #6b7280; border: none; background: transparent;")
        text_label.setAlignment(Qt.AlignCenter)
        card_layout.addWidget(text_label)

        # 5H #7: Detail label for doc type breakdown (hidden by default)
        detail_label = QLabel("")
        detail_label.setFont(QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE - 2))
        detail_label.setStyleSheet("color: #6b7280; border: none; background: transparent;")
        detail_label.setAlignment(Qt.AlignCenter)
        detail_label.setObjectName("stat_detail")
        detail_label.setWordWrap(True)
        detail_label.setVisible(False)
        card_layout.addWidget(detail_label)

        return card

    # ------------------------------------------------------------------
    # Copy buttons
    # ------------------------------------------------------------------

    def _build_copy_buttons(self) -> QWidget:
        """
        WHAT: Creates the row of copy buttons at the bottom.
        CALLED BY: _build_ui()
        RETURNS: QWidget containing copy buttons.
        """
        container = QWidget()
        layout = QHBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        # Copy for Excel (D-H, no header) — primary action
        self._copy_excel_btn = QPushButton("Copy for Excel")
        self._copy_excel_btn.setFont(
            QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE, QFont.Bold)
        )
        self._copy_excel_btn.setCursor(Qt.PointingHandCursor)
        self._copy_excel_btn.setMinimumHeight(38)
        self._copy_excel_btn.setStyleSheet(f"""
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
        """)
        self._copy_excel_btn.setToolTip(
            "Copy Table 13 data (Columns D-H) without header.\n"
            "Paste directly into the DocIssued sheet."
        )
        self._copy_excel_btn.clicked.connect(self._on_copy_excel)
        layout.addWidget(self._copy_excel_btn, stretch=1)

        # Copy Table (with header)
        self._copy_table_btn = QPushButton("Copy Table")
        self._copy_table_btn.setFont(QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE))
        self._copy_table_btn.setCursor(Qt.PointingHandCursor)
        self._copy_table_btn.setMinimumHeight(38)
        self._copy_table_btn.setStyleSheet("""
            QPushButton {
                background-color: #f1f5f9;
                color: #475569;
                border: 1px solid #d1d5db;
                border-radius: 6px;
                padding: 8px 12px;
            }
            QPushButton:hover {
                background-color: #e2e8f0;
            }
        """)
        self._copy_table_btn.setToolTip(
            "Copy full Table 13 with header row.\n"
            "For pasting into a fresh sheet or for review."
        )
        self._copy_table_btn.clicked.connect(self._on_copy_table)
        layout.addWidget(self._copy_table_btn)

        # Copy Missing
        self._copy_missing_btn = QPushButton("Copy Missing")
        self._copy_missing_btn.setFont(QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE))
        self._copy_missing_btn.setCursor(Qt.PointingHandCursor)
        self._copy_missing_btn.setMinimumHeight(38)
        self._copy_missing_btn.setStyleSheet("""
            QPushButton {
                background-color: #f1f5f9;
                color: #475569;
                border: 1px solid #d1d5db;
                border-radius: 6px;
                padding: 8px 12px;
            }
            QPushButton:hover {
                background-color: #e2e8f0;
            }
        """)
        self._copy_missing_btn.setToolTip(
            "Copy list of missing/cancelled invoice numbers."
        )
        self._copy_missing_btn.clicked.connect(self._on_copy_missing)
        layout.addWidget(self._copy_missing_btn)

        return container

    # ------------------------------------------------------------------
    # Public: Display results
    # ------------------------------------------------------------------

    def display_results(self, full_result: FullResult) -> None:
        """
        WHAT:
            Populates the output panel with processing results. Clears any
            previous results first, then builds stat cards, doc-type sections,
            warnings, errors, and shows copy buttons.

        WHY ADDED:
            The main interface between the processing pipeline and the UI.
            Called by the worker thread (via signal) after processing completes.

        CALLED BY:
            -> gui/main_window.py -> worker_thread.results_ready signal

        PARAMETERS:
            full_result (FullResult): The complete processing output.
        """
        self._current_result = full_result

        # Clear previous results (but keep the layout structure)
        self._clear_dynamic_content()

        # Remove placeholder
        self._placeholder.setVisible(False)

        # --- Stat cards ---
        self._update_stat_cards(full_result)
        self._stat_cards_widget.setVisible(True)

        # UX #13: Summary line above doc-type sections
        total_series = sum(
            len(dtr.series_analyses)
            for dtr in full_result.doc_type_results
        )
        type_count = len(full_result.doc_type_results)
        doc_count = full_result.total_rows_processed

        type_word = "doc type" if type_count == 1 else "doc types"
        series_word = "series" if total_series == 1 else "series"
        inv_word = "invoice" if doc_count == 1 else "invoices"
        summary_text = (
            f"Processed {doc_count} {inv_word} across "
            f"{type_count} {type_word}, {total_series} {series_word}."
        )
        self._summary_label = QLabel(summary_text)
        self._summary_label.setFont(
            QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE - 1)
        )
        self._summary_label.setStyleSheet("color: #6b7280;")
        self._summary_label.setObjectName("summary_label")
        self._results_layout.addWidget(self._summary_label)

        # --- Doc type sections ---
        for doc_type_result in full_result.doc_type_results:
            section = self._build_doc_type_section(doc_type_result)
            self._results_layout.addWidget(section)

        # --- 5I: Attention panel — per-series grouped warnings + duplicates ---
        attention_widget = self._build_attention_panel(full_result)
        if attention_widget:
            self._results_layout.addWidget(attention_widget)

        # --- Errors (processing errors, not warnings) ---
        all_errors = list(full_result.global_errors)
        for dtr in full_result.doc_type_results:
            all_errors.extend(dtr.errors)

        if all_errors:
            self._show_errors(all_errors)
            self._errors_dupes_container.setVisible(True)

        # --- Copy Missing: only show when there are missing invoices ---
        total_missing = sum(
            len(analysis.missing_numbers)
            for dtr in full_result.doc_type_results
            for analysis in dtr.series_analyses
        )
        has_missing = total_missing > 0
        self._copy_missing_btn.setVisible(has_missing)

        # UX #11: Row count on copy buttons
        total_t13_rows = sum(
            len(dtr.table13_rows)
            for dtr in full_result.doc_type_results
        )
        self._copy_excel_btn.setText(f"Copy for Excel ({total_t13_rows} rows)")
        self._copy_table_btn.setText(f"Copy Table ({total_t13_rows} rows)")
        if has_missing:
            self._copy_missing_btn.setText(f"Copy Missing ({total_missing})")

        # --- Copy buttons ---
        self._copy_buttons_widget.setVisible(True)

        # Push everything up
        self._results_layout.addStretch()

    def clear_results(self) -> None:
        """
        WHAT: Resets the output panel to its empty state.
        CALLED BY: gui/main_window.py -> clear_requested signal
        """
        self._current_result = None
        self._missing_widgets.clear()
        self._clear_dynamic_content()
        self._stat_cards_widget.setVisible(False)
        self._copy_buttons_widget.setVisible(False)
        self._copy_missing_btn.setVisible(False)
        # Reset copy button text to defaults
        self._copy_excel_btn.setText("Copy for Excel")
        self._copy_table_btn.setText("Copy Table")
        self._copy_missing_btn.setText("Copy Missing")
        self._warnings_widget.setVisible(False)
        self._errors_widget.setVisible(False)
        self._duplicates_widget.setVisible(False)
        self._errors_dupes_container.setVisible(False)
        self._placeholder.setVisible(True)

        # 5H: Reset Total Processed card styling back to default
        self._stat_total.setStyleSheet(
            "background-color: #ffffff; border: 1px solid #e5e7eb; "
            "border-radius: 8px; padding: 8px;"
        )
        total_value = self._stat_total.findChild(QLabel, "stat_value")
        if total_value:
            total_value.setStyleSheet(
                "color: #1f2937; border: none; background: transparent;"
            )
        # Hide breakdown details on both cards
        for card in (self._stat_series, self._stat_doc_types):
            detail = card.findChild(QLabel, "stat_detail")
            if detail:
                detail.setVisible(False)

    # ------------------------------------------------------------------
    # Internal: Build one doc type section
    # ------------------------------------------------------------------

    def _build_doc_type_section(self, doc_type_result: DocTypeResult) -> QWidget:
        """
        WHAT: Creates a section for one document type, containing a header,
              Table 13 table, and missing/duplicate lists.
        CALLED BY: display_results()
        RETURNS: QWidget containing the full section.
        """
        section = QWidget()
        section.setObjectName("doc_type_section")
        layout = QVBoxLayout(section)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        # Doc type header
        doc_type_name = (
            doc_type_result.doc_type.value
            if doc_type_result.doc_type
            else "Unknown"
        )
        header = QLabel(doc_type_name)
        header.setFont(
            QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE + 1, QFont.Bold)
        )
        header.setStyleSheet(
            "color: #1e293b; background-color: #e2e8f0; "
            "border-radius: 4px; padding: 6px 10px;"
        )
        layout.addWidget(header)

        # Table 13 table for this doc type
        # 5J: Pass series analyses + doc type name so cancelled cells can
        # link to missing widgets using a compound key (doc_type::series_key)
        # to prevent cross-doc-type collisions when two doc types share
        # the same invoice pattern.
        if doc_type_result.table13_rows:
            table = self._build_table13_table(
                doc_type_result.table13_rows,
                doc_type_result.series_analyses,
                doc_type_name,
            )
            layout.addWidget(table)

        # 5J: Per-series collapsible missing invoice lists
        for analysis in doc_type_result.series_analyses:
            if analysis.missing_numbers:
                missing_widget = self._build_collapsible_missing(
                    analysis.series_key,
                    analysis.missing_numbers,
                )
                layout.addWidget(missing_widget)
                # 5J: Store reference using compound key to avoid collisions
                # when different doc types share the same series_key pattern
                widget_key = f"{doc_type_name}::{analysis.series_key}"
                self._missing_widgets[widget_key] = missing_widget

        return section

    def _build_table13_table(
        self,
        rows: list[Table13Row],
        analyses: list[SeriesAnalysis] | None = None,
        doc_type_name: str = "",
    ) -> QTableWidget:
        """
        WHAT: Creates a QTableWidget displaying Table 13 rows for one doc type.
              Includes a Sr. No. column (#6) and a bold totals row (#7).
              5J: Cancelled cells with value > 0 are clickable — clicking
              scrolls to the corresponding missing invoice section.
        CALLED BY: _build_doc_type_section()
        RETURNS: QTableWidget with 6 columns: Sr.No, Nature, From, To, Total, Cancelled.
        """
        # +1 row for the totals row at the bottom
        display_row_count = len(rows) + 1

        table = QTableWidget()
        table.setColumnCount(6)
        table.setHorizontalHeaderLabels([
            "Sr. No.",
            "Nature of Document",
            "Sr. No. From",
            "Sr. No. To",
            "Total",
            "Cancelled",
        ])
        table.setRowCount(display_row_count)

        # Style
        table.setFont(QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE - 1))
        table.setAlternatingRowColors(True)
        table.setSelectionBehavior(QAbstractItemView.SelectRows)
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.verticalHeader().setVisible(False)
        table.setStyleSheet("""
            QTableWidget {
                background-color: #ffffff;
                border: 1px solid #e5e7eb;
                border-radius: 4px;
                gridline-color: #f3f4f6;
            }
            QTableWidget::item {
                padding: 4px 8px;
            }
            QTableWidget::item:selected {
                background-color: #dbeafe;
                color: #1e40af;
            }
            QHeaderView::section {
                background-color: #f8fafc;
                color: #475569;
                font-weight: bold;
                border: none;
                border-bottom: 2px solid #e2e8f0;
                padding: 6px 8px;
            }
        """)

        # Track totals for the summary row
        sum_total = 0
        sum_cancelled = 0

        # Populate data rows
        for row_idx, t13_row in enumerate(rows):
            # UX #6: Sr. No. column (1-based)
            sr_item = QTableWidgetItem(str(row_idx + 1))
            sr_item.setTextAlignment(Qt.AlignCenter | Qt.AlignVCenter)
            table.setItem(row_idx, 0, sr_item)

            # Nature of Document
            table.setItem(row_idx, 1, QTableWidgetItem(t13_row.nature_of_document))

            # From (monospace for invoice numbers)
            from_item = QTableWidgetItem(t13_row.sr_no_from)
            from_item.setFont(QFont(MONOSPACE_FONT_FAMILY, MONOSPACE_FONT_SIZE))
            table.setItem(row_idx, 2, from_item)

            # To (monospace)
            to_item = QTableWidgetItem(t13_row.sr_no_to)
            to_item.setFont(QFont(MONOSPACE_FONT_FAMILY, MONOSPACE_FONT_SIZE))
            table.setItem(row_idx, 3, to_item)

            # Total (right-aligned)
            total_item = QTableWidgetItem(str(t13_row.total_number))
            total_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            table.setItem(row_idx, 4, total_item)

            # Cancelled (right-aligned, red if > 0)
            cancelled_item = QTableWidgetItem(str(t13_row.cancelled))
            cancelled_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            if t13_row.cancelled > 0:
                cancelled_item.setForeground(QColor(COLOR_ERROR))
                cancelled_item.setFont(
                    QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE - 1, QFont.Bold)
                )
            table.setItem(row_idx, 5, cancelled_item)

            sum_total += t13_row.total_number
            sum_cancelled += t13_row.cancelled

        # UX #7: Bold totals row at the bottom
        totals_row = len(rows)
        bold_font = QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE - 1, QFont.Bold)
        totals_bg = QColor("#f1f5f9")

        # Empty Sr. No. for totals
        empty_item = QTableWidgetItem("")
        empty_item.setBackground(totals_bg)
        table.setItem(totals_row, 0, empty_item)

        # "Total" label spanning Nature column
        total_label = QTableWidgetItem("Total")
        total_label.setFont(bold_font)
        total_label.setBackground(totals_bg)
        table.setItem(totals_row, 1, total_label)

        # Empty From and To
        for col in (2, 3):
            empty = QTableWidgetItem("")
            empty.setBackground(totals_bg)
            table.setItem(totals_row, col, empty)

        # Sum of Total
        sum_total_item = QTableWidgetItem(str(sum_total))
        sum_total_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
        sum_total_item.setFont(bold_font)
        sum_total_item.setBackground(totals_bg)
        table.setItem(totals_row, 4, sum_total_item)

        # Sum of Cancelled
        sum_cancelled_item = QTableWidgetItem(str(sum_cancelled))
        sum_cancelled_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
        sum_cancelled_item.setFont(bold_font)
        sum_cancelled_item.setBackground(totals_bg)
        if sum_cancelled > 0:
            sum_cancelled_item.setForeground(QColor(COLOR_ERROR))
        table.setItem(totals_row, 5, sum_cancelled_item)

        # Resize columns
        header = table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeToContents)

        # Auto-fit height: header + data rows + totals row + small margin
        row_height = table.verticalHeader().defaultSectionSize()
        header_height = table.horizontalHeader().height()
        total_height = header_height + (row_height * display_row_count) + 4
        table.setFixedHeight(min(total_height, 400))

        # 5J: Make cancelled cells clickable — click scrolls to missing section
        # Store compound keys (doc_type::series_key) by row index for the
        # click handler. Compound key matches _missing_widgets keys to
        # prevent cross-doc-type collisions.
        if analyses:
            row_series_map = {}
            for idx, analysis in enumerate(analyses):
                if idx < len(rows) and analysis.cancelled_count > 0:
                    row_series_map[idx] = f"{doc_type_name}::{analysis.series_key}"

            def on_cell_clicked(row: int, col: int) -> None:
                """
                WHAT: Handles click on a table cell. If the clicked cell is
                      in the Cancelled column (col 5) and has a linked series,
                      scrolls to the missing widget and expands it.
                """
                if col == 5 and row in row_series_map:
                    series_key = row_series_map[row]
                    self._scroll_to_missing(series_key)

            table.cellClicked.connect(on_cell_clicked)

            # 5J: Set cursor to pointing hand on cancelled cells with values
            for idx in row_series_map:
                item = table.item(idx, 5)
                if item:
                    item.setToolTip("Click to jump to missing invoices")

        return table

    def _build_number_list(
        self,
        title: str,
        numbers: list[str],
        bg_color: str,
        title_color: str,
    ) -> QWidget:
        """
        WHAT: Creates a vertical list of invoice numbers (missing or
              duplicates) with a title and coloured background. Shows first
              20 items with a clickable "show all" link if there are more.
        CALLED BY: _build_doc_type_section()
        RETURNS: QWidget containing the list.
        """
        container = QWidget()
        container.setStyleSheet(
            f"background-color: {bg_color}; border-radius: 6px;"
        )
        layout = QVBoxLayout(container)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(2)

        # Title
        title_label = QLabel(title)
        title_label.setFont(
            QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE - 1, QFont.Bold)
        )
        title_label.setStyleSheet(
            f"color: {title_color}; background: transparent;"
        )
        layout.addWidget(title_label)

        # UX #8: Vertical list — one number per line
        display_limit = 20
        display_numbers = numbers[:display_limit]
        numbers_text = "\n".join(display_numbers)

        numbers_label = QLabel(numbers_text)
        numbers_label.setFont(QFont(MONOSPACE_FONT_FAMILY, MONOSPACE_FONT_SIZE))
        numbers_label.setStyleSheet("color: #374151; background: transparent;")
        numbers_label.setWordWrap(False)
        layout.addWidget(numbers_label)

        # UX #9: Clickable "... and N more" expands to show all
        if len(numbers) > display_limit:
            remaining = len(numbers) - display_limit
            expand_label = QLabel(
                f"<a href='#' style='color: {title_color};'>"
                f"... and {remaining} more — click to show all</a>"
            )
            expand_label.setFont(
                QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE - 1)
            )
            expand_label.setStyleSheet("background: transparent;")
            expand_label.setCursor(Qt.PointingHandCursor)

            # Store all numbers and references for the click handler
            all_numbers = numbers
            parent_label = numbers_label

            def on_expand():
                parent_label.setText("\n".join(all_numbers))
                expand_label.setVisible(False)

            expand_label.linkActivated.connect(lambda: on_expand())
            layout.addWidget(expand_label)

        return container

    # ------------------------------------------------------------------
    # 5I: Attention panel — per-series grouped warnings + duplicates
    # ------------------------------------------------------------------

    def _build_attention_panel(self, full_result: FullResult) -> QWidget | None:
        """
        WHAT:
            Builds the attention panel (Layer 2). Groups warnings and
            duplicates per-series. Each series group is collapsed by default
            with a "show details" toggle. Expanded content has fixed
            max-height (200px) with scrollbar to prevent screen takeover.

            Rule 46 warnings are consolidated: one line per series showing
            the count of violating invoices, not one line per invoice.

        WHY ADDED:
            5I: Per-series grouping makes it easy to find issues in a
            specific series. Collapsing by default prevents the attention
            panel from dominating the screen.

        CALLED BY:
            -> display_results()

        RETURNS:
            QWidget containing the attention panel, or None if no warnings
            or duplicates exist.
        """
        # --- Collect warnings per series ---
        # Structure: {series_key: [warning_text, ...]}
        series_warnings: dict[str, list[str]] = {}
        global_warnings: list[str] = []

        # Rule 46: Check directly from series data instead of parsing
        # warning strings. If start/end strings both exceed 16 chars,
        # the entire series violates (all invoices share the same pattern).
        from config.constants import RULE_46_MAX_LENGTH
        rule46_series: set[str] = set()

        for dtr in full_result.doc_type_results:
            for analysis in dtr.series_analyses:
                start_len = len(analysis.start_string)
                end_len = len(analysis.end_string)
                if start_len > RULE_46_MAX_LENGTH or end_len > RULE_46_MAX_LENGTH:
                    char_len = max(start_len, end_len)
                    rule46_series.add(analysis.series_key)
                    series_warnings.setdefault(analysis.series_key, []).append(
                        f"Rule 46: all invoices exceed 16 chars "
                        f"({char_len} chars each)"
                    )

        # Non-Rule-46 global warnings stay as global
        for warning in full_result.global_warnings:
            if "Rule 46" in warning:
                # Already handled above via direct series check — skip
                # individual per-invoice warnings
                pass
            else:
                global_warnings.append(warning)

        # Per-doc-type warnings
        for dtr in full_result.doc_type_results:
            for warning in dtr.warnings:
                # Assign to first series in this doc type (doc-type-level warnings)
                if dtr.series_analyses:
                    key = dtr.series_analyses[0].series_key
                    series_warnings.setdefault(key, []).append(warning)
                else:
                    global_warnings.append(warning)

        # Per-series warnings (excluding Rule 46 which is handled above)
        for dtr in full_result.doc_type_results:
            for analysis in dtr.series_analyses:
                for warning in analysis.warnings:
                    series_warnings.setdefault(analysis.series_key, []).append(
                        warning
                    )

        # --- Collect duplicates per series ---
        series_duplicates: dict[str, list[str]] = {}
        for dtr in full_result.doc_type_results:
            for analysis in dtr.series_analyses:
                if analysis.duplicate_numbers:
                    series_duplicates[analysis.series_key] = list(
                        analysis.duplicate_numbers
                    )

        # --- Check if there's anything to show ---
        has_warnings = bool(global_warnings) or bool(series_warnings)
        has_duplicates = bool(series_duplicates)
        if not has_warnings and not has_duplicates:
            return None

        # --- Build the attention panel ---
        panel = QWidget()
        panel.setObjectName("attention_panel")
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(0, 0, 0, 0)
        panel_layout.setSpacing(8)

        # Title
        total_items = (
            len(global_warnings)
            + sum(len(w) for w in series_warnings.values())
            + sum(len(d) for d in series_duplicates.values())
        )
        title = QLabel(f"Attention ({total_items})")
        title.setFont(
            QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE, QFont.Bold)
        )
        title.setStyleSheet(f"color: {COLOR_WARNING};")
        title.setObjectName("attention_title")
        panel_layout.addWidget(title)

        # Global warnings (not per-series) — shown flat
        if global_warnings:
            for warning in global_warnings:
                lbl = QLabel(f"  WARNING: {warning}")
                lbl.setFont(QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE - 1))
                lbl.setStyleSheet("color: #92400e;")
                lbl.setWordWrap(True)
                panel_layout.addWidget(lbl)

        # Per-series collapsible groups (warnings + duplicates combined)
        all_series_keys = sorted(
            set(list(series_warnings.keys()) + list(series_duplicates.keys()))
        )

        for series_key in all_series_keys:
            warnings_for_series = series_warnings.get(series_key, [])
            dupes_for_series = series_duplicates.get(series_key, [])

            group = self._build_collapsible_attention_group(
                series_key, warnings_for_series, dupes_for_series
            )
            panel_layout.addWidget(group)

        return panel

    def _build_collapsible_attention_group(
        self,
        series_key: str,
        warnings: list[str],
        duplicates: list[str],
    ) -> QWidget:
        """
        WHAT:
            Builds one collapsible group for a series within the attention
            panel. Header states the REASON for attention — e.g.,
            "DUPLICATE: 200 invoices in SERIES" or
            "WARNING: Rule 46 + DUPLICATE: 100 invoices in SERIES".
            Collapsed by default. Expanded content has max-height 200px
            + scrollbar.

        CALLED BY:
            -> _build_attention_panel()

        RETURNS:
            QWidget containing the collapsible group.
        """
        container = QWidget()
        container.setObjectName("attention_group")
        container.setStyleSheet(
            f"background-color: {COLOR_WARNING_BG}; border-radius: 6px;"
        )
        container_layout = QVBoxLayout(container)
        container_layout.setContentsMargins(10, 6, 10, 6)
        container_layout.setSpacing(4)

        # Build descriptive header that states WHY this needs attention
        # e.g. "WARNING: Rule 46 — series exceeds 16 chars"
        # e.g. "DUPLICATE: 200 invoices in SERIES"
        # e.g. "WARNING: Rule 46 + DUPLICATE: 100 invoices"
        reason_parts = []

        # Identify Rule 46 warnings specifically
        rule46_warnings = [w for w in warnings if "Rule 46" in w]
        other_warnings = [w for w in warnings if "Rule 46" not in w]

        if rule46_warnings:
            # Use the first Rule 46 warning text directly (already descriptive)
            reason_parts.append(f"Rule 46 — {rule46_warnings[0].replace('Rule 46: ', '')}")
        if other_warnings:
            count = len(other_warnings)
            word = "warning" if count == 1 else "warnings"
            reason_parts.append(f"{count} {word}")
        if duplicates:
            count = len(duplicates)
            word = "duplicate" if count == 1 else "duplicates"
            reason_parts.append(f"DUPLICATE: {count} {word}")

        reason_text = " + ".join(reason_parts)
        header_text = f"{reason_text} in {series_key}"

        header_btn = QPushButton(f"▸ {header_text}")
        header_btn.setFont(
            QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE - 1, QFont.Bold)
        )
        header_btn.setStyleSheet(
            "QPushButton { color: #92400e; background: transparent; "
            "border: none; text-align: left; padding: 2px 0; }"
            "QPushButton:hover { color: #78350f; }"
        )
        header_btn.setObjectName("attention_group_toggle")
        container_layout.addWidget(header_btn)

        # When only Rule 46 warnings (no other warnings, no duplicates),
        # the header already says everything — no expandable list needed.
        has_expandable_content = bool(other_warnings) or bool(duplicates)

        if has_expandable_content:
            header_btn.setCursor(QCursor(Qt.PointingHandCursor))

            # Expandable content area with max-height + scrollbar
            content_widget = QWidget()
            content_layout = QVBoxLayout(content_widget)
            content_layout.setContentsMargins(12, 4, 0, 4)
            content_layout.setSpacing(2)

            for warning in other_warnings:
                lbl = QLabel(f"WARNING: {warning}")
                lbl.setFont(QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE - 2))
                lbl.setStyleSheet("color: #92400e; background: transparent;")
                lbl.setWordWrap(True)
                content_layout.addWidget(lbl)

            for dup in duplicates:
                lbl = QLabel(f"DUPLICATE: {dup}")
                lbl.setFont(QFont(MONOSPACE_FONT_FAMILY, MONOSPACE_FONT_SIZE))
                lbl.setStyleSheet("color: #92400e; background: transparent;")
                lbl.setWordWrap(True)
                content_layout.addWidget(lbl)

            # Wrap in scroll area with max-height
            scroll = QScrollArea()
            scroll.setWidget(content_widget)
            scroll.setWidgetResizable(True)
            scroll.setMaximumHeight(200)
            scroll.setFrameShape(QScrollArea.NoFrame)
            scroll.setStyleSheet("background: transparent;")
            scroll.setObjectName("attention_group_content")

            # Start collapsed
            scroll.setVisible(False)
            container_layout.addWidget(scroll)

            # Toggle handler
            def toggle_group():
                is_visible = scroll.isVisible()
                scroll.setVisible(not is_visible)
                arrow = "▾" if not is_visible else "▸"
                header_btn.setText(f"{arrow} {header_text}")

            header_btn.clicked.connect(toggle_group)
        else:
            # Rule 46 only — no expandable content, just the header line
            # Remove the arrow since there's nothing to expand
            header_btn.setText(header_text)
            # Disable click behaviour — nothing to toggle
            header_btn.setCursor(Qt.ArrowCursor)

        return container

    # ------------------------------------------------------------------
    # 5J: Collapsible missing invoice lines
    # ------------------------------------------------------------------

    def _build_collapsible_missing(
        self,
        series_key: str,
        missing_numbers: list[str],
    ) -> QWidget:
        """
        WHAT:
            Builds a collapsible one-line missing invoice preview for a series.
            Format: "Missing (50): 10802, 11571, 11572... [expand]"
            Clicking expand shows the full list in a scrollable area with
            max-height 200px.

        WHY ADDED:
            5J: Collapsible missing lines prevent long lists from dominating
            the screen. The one-line preview shows enough context to identify
            the series at a glance.

        CALLED BY:
            -> _build_doc_type_section()

        RETURNS:
            QWidget containing the collapsible missing section.
        """
        count = len(missing_numbers)
        container = QWidget()
        container.setObjectName("collapsible_missing")
        container.setStyleSheet(
            f"background-color: {MISSING_SECTION_BG}; border-radius: 6px;"
        )
        container_layout = QVBoxLayout(container)
        container_layout.setContentsMargins(10, 6, 10, 6)
        container_layout.setSpacing(4)

        # One-line preview: "Missing (50) — SERIES: 10802, 11571, 11572..."
        preview_count = 5
        preview_nums = ", ".join(missing_numbers[:preview_count])
        if count > preview_count:
            preview_nums += "..."
        header_text = f"Missing ({count}) — {series_key}: {preview_nums}"

        header_btn = QPushButton(f"▸ {header_text}")
        header_btn.setFont(
            QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE - 1, QFont.Bold)
        )
        header_btn.setStyleSheet(
            f"QPushButton {{ color: {COLOR_ERROR}; background: transparent; "
            f"border: none; text-align: left; padding: 2px 0; }}"
            f"QPushButton:hover {{ color: #7f1d1d; }}"
        )
        header_btn.setCursor(QCursor(Qt.PointingHandCursor))
        header_btn.setObjectName("missing_toggle")
        container_layout.addWidget(header_btn)

        # Full list in scrollable area
        content_widget = QWidget()
        content_layout = QVBoxLayout(content_widget)
        content_layout.setContentsMargins(12, 4, 0, 4)
        content_layout.setSpacing(1)

        # Show all numbers, one per line
        numbers_label = QLabel("\n".join(missing_numbers))
        numbers_label.setFont(QFont(MONOSPACE_FONT_FAMILY, MONOSPACE_FONT_SIZE))
        numbers_label.setStyleSheet("color: #374151; background: transparent;")
        numbers_label.setWordWrap(False)
        content_layout.addWidget(numbers_label)

        scroll = QScrollArea()
        scroll.setWidget(content_widget)
        scroll.setWidgetResizable(True)
        scroll.setMaximumHeight(200)
        scroll.setFrameShape(QScrollArea.NoFrame)
        scroll.setStyleSheet("background: transparent;")
        scroll.setObjectName("missing_content")

        # Start collapsed
        scroll.setVisible(False)
        container_layout.addWidget(scroll)

        # Toggle handler
        def toggle_missing():
            is_visible = scroll.isVisible()
            scroll.setVisible(not is_visible)
            arrow = "▾" if not is_visible else "▸"
            header_btn.setText(f"{arrow} {header_text}")

        header_btn.clicked.connect(toggle_missing)

        # Store scroll ref on the container for external expand
        container._missing_scroll = scroll
        container._missing_toggle_btn = header_btn
        container._missing_header_text = header_text

        return container

    def _scroll_to_missing(self, series_key: str) -> None:
        """
        WHAT:
            Scrolls to the missing invoice widget for a given series key
            and auto-expands it if collapsed. Called when user clicks a
            red cancelled number in the Table 13 table.

        WHY ADDED:
            5J: Clickable cancelled numbers provide a direct link between
            the Table 13 summary and the detailed missing invoice list.

        CALLED BY:
            -> _build_table13_table() -> cellClicked handler
        """
        widget = self._missing_widgets.get(series_key)
        if not widget:
            return

        # Auto-expand if collapsed
        scroll = getattr(widget, "_missing_scroll", None)
        toggle_btn = getattr(widget, "_missing_toggle_btn", None)
        header_text = getattr(widget, "_missing_header_text", "")

        if scroll and not scroll.isVisible():
            scroll.setVisible(True)
            if toggle_btn:
                toggle_btn.setText(f"▾ {header_text}")

        # Scroll to make widget visible — need to find the parent scroll area
        widget.ensurePolished()
        # Use a short delay so layout settles before scrolling
        QTimer.singleShot(50, lambda: self._do_scroll_to_widget(widget))

    def _do_scroll_to_widget(self, widget: QWidget) -> None:
        """
        WHAT: Scrolls the output panel's parent QScrollArea to make
              the given widget visible.
        CALLED BY: _scroll_to_missing() via QTimer
        """
        # Walk up to find the QScrollArea parent
        parent = self.parent()
        while parent:
            if isinstance(parent, QScrollArea):
                parent.ensureWidgetVisible(widget, 50, 50)
                return
            parent = parent.parent()

    # ------------------------------------------------------------------
    # Internal: Update stat cards
    # ------------------------------------------------------------------

    def _update_stat_cards(self, full_result: FullResult) -> None:
        """
        WHAT: Updates the stat card values from the FullResult.
              5H #5: Green Total Processed card when 0 cancelled (with ✓).
              5H #7: Doc Types card shows per-type name + series count.
        CALLED BY: display_results()
        """
        # Total processed
        total_processed = full_result.total_rows_processed
        self._set_stat_value(self._stat_total, str(total_processed))

        # Total cancelled (sum across all series in all doc types)
        total_cancelled = 0
        total_series = 0
        for dtr in full_result.doc_type_results:
            total_series += len(dtr.series_analyses)
            for analysis in dtr.series_analyses:
                total_cancelled += analysis.cancelled_count

        self._set_stat_value(self._stat_cancelled, str(total_cancelled))

        # 5H #5: Green Total Processed card when 0 cancelled
        total_value = self._stat_total.findChild(QLabel, "stat_value")
        if total_value:
            if total_cancelled == 0:
                total_value.setText(f"✓ {total_processed}")
                total_value.setStyleSheet(
                    f"color: {COLOR_SUCCESS}; border: none; background: transparent;"
                )
                self._stat_total.setStyleSheet(
                    f"background-color: #ecfdf5; border: 1px solid #a7f3d0; "
                    f"border-radius: 8px; padding: 8px;"
                )
            else:
                total_value.setStyleSheet(
                    "color: #1f2937; border: none; background: transparent;"
                )
                self._stat_total.setStyleSheet(
                    "background-color: #ffffff; border: 1px solid #e5e7eb; "
                    "border-radius: 8px; padding: 8px;"
                )

        # UX #5: Red tint on Total Cancelled card when > 0
        cancelled_value = self._stat_cancelled.findChild(QLabel, "stat_value")
        if cancelled_value:
            if total_cancelled > 0:
                cancelled_value.setStyleSheet(
                    f"color: {COLOR_ERROR}; border: none; background: transparent;"
                )
            else:
                cancelled_value.setStyleSheet(
                    "color: #1f2937; border: none; background: transparent;"
                )

        self._set_stat_value(self._stat_series, str(total_series))
        self._set_stat_value(
            self._stat_doc_types, str(len(full_result.doc_type_results))
        )

        # Series Found card: breakdown shows series count per doc type
        # e.g. "Invoice: 9\nCredit Note: 2"
        series_detail = self._stat_series.findChild(QLabel, "stat_detail")
        if series_detail:
            if full_result.doc_type_results:
                parts = []
                for dtr in full_result.doc_type_results:
                    name = dtr.doc_type.value if dtr.doc_type else "Unknown"
                    short_name = name.split("(")[0].strip()
                    if len(short_name) > 20:
                        short_name = short_name[:18] + "..."
                    parts.append(f"{short_name}: {len(dtr.series_analyses)}")
                series_detail.setText("\n".join(parts))
                series_detail.setVisible(True)
            else:
                series_detail.setVisible(False)

        # Doc Types card: breakdown shows document count per doc type
        # e.g. "Invoice: 31,119\nCredit Note: 650"
        doc_type_detail = self._stat_doc_types.findChild(QLabel, "stat_detail")
        if doc_type_detail:
            if full_result.doc_type_results:
                parts = []
                for dtr in full_result.doc_type_results:
                    name = dtr.doc_type.value if dtr.doc_type else "Unknown"
                    short_name = name.split("(")[0].strip()
                    if len(short_name) > 20:
                        short_name = short_name[:18] + "..."
                    doc_count = dtr.total_documents
                    parts.append(f"{short_name}: {doc_count:,}")
                doc_type_detail.setText("\n".join(parts))
                doc_type_detail.setVisible(True)
            else:
                doc_type_detail.setVisible(False)

    def _set_stat_value(self, card: QWidget, value: str) -> None:
        """
        WHAT: Sets the value label on a stat card.
        CALLED BY: _update_stat_cards()
        """
        value_label = card.findChild(QLabel, "stat_value")
        if value_label:
            value_label.setText(value)

    # ------------------------------------------------------------------
    # Internal: Warnings and errors
    # ------------------------------------------------------------------

    def _show_warnings(self, warnings: list[str]) -> None:
        """
        WHAT: Displays warning messages in the warnings section.
        CALLED BY: display_results()
        """
        # Clear existing
        self._clear_layout(self._warnings_layout)

        title = QLabel(f"Warnings ({len(warnings)})")
        title.setFont(
            QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE - 1, QFont.Bold)
        )
        title.setStyleSheet(f"color: {COLOR_WARNING}; background: transparent;")
        self._warnings_layout.addWidget(title)

        for warning in warnings[:20]:
            # UX #10: Text prefix for accessibility
            lbl = QLabel(f"  WARNING: {warning}")
            lbl.setFont(QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE - 1))
            lbl.setStyleSheet("color: #92400e; background: transparent;")
            lbl.setWordWrap(True)
            self._warnings_layout.addWidget(lbl)

        if len(warnings) > 20:
            more = QLabel(f"  ... and {len(warnings) - 20} more warnings")
            more.setFont(QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE - 1))
            more.setStyleSheet("color: #92400e; background: transparent;")
            self._warnings_layout.addWidget(more)

        self._warnings_widget.setVisible(True)

    def _show_errors(self, errors: list[str]) -> None:
        """
        WHAT: Displays error messages in the errors box (left side of
              the errors+duplicates row, or full width if no duplicates).
        CALLED BY: display_results()
        """
        self._clear_layout(self._errors_layout)

        title = QLabel(f"Errors ({len(errors)})")
        title.setFont(
            QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE - 1, QFont.Bold)
        )
        title.setStyleSheet(f"color: {COLOR_ERROR}; background: transparent;")
        self._errors_layout.addWidget(title)

        for error in errors[:20]:
            # UX #10: Text prefix for accessibility
            lbl = QLabel(f"  ERROR: {error}")
            lbl.setFont(QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE - 1))
            lbl.setStyleSheet("color: #991b1b; background: transparent;")
            lbl.setWordWrap(True)
            self._errors_layout.addWidget(lbl)

        if len(errors) > 20:
            more = QLabel(f"  ... and {len(errors) - 20} more errors")
            more.setFont(QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE - 1))
            more.setStyleSheet("color: #991b1b; background: transparent;")
            self._errors_layout.addWidget(more)

        self._errors_widget.setVisible(True)

    def _show_duplicates(self, duplicates: list[str]) -> None:
        """
        WHAT: Displays duplicate invoice numbers in the duplicates box
              (right side of the errors+duplicates row, or full width
              if no errors).
        CALLED BY: display_results()
        """
        self._clear_layout(self._duplicates_layout)

        title = QLabel(f"Duplicates ({len(duplicates)})")
        title.setFont(
            QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE - 1, QFont.Bold)
        )
        title.setStyleSheet(f"color: {COLOR_WARNING}; background: transparent;")
        self._duplicates_layout.addWidget(title)

        for dup in duplicates[:20]:
            # UX #10: Text prefix for accessibility
            lbl = QLabel(f"  DUPLICATE: {dup}")
            lbl.setFont(QFont(MONOSPACE_FONT_FAMILY, MONOSPACE_FONT_SIZE))
            lbl.setStyleSheet("color: #92400e; background: transparent;")
            lbl.setWordWrap(True)
            self._duplicates_layout.addWidget(lbl)

        if len(duplicates) > 20:
            more = QLabel(f"  ... and {len(duplicates) - 20} more")
            more.setFont(QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE - 1))
            more.setStyleSheet("color: #92400e; background: transparent;")
            self._duplicates_layout.addWidget(more)

        self._duplicates_widget.setVisible(True)

    # ------------------------------------------------------------------
    # Slots: Copy buttons
    # ------------------------------------------------------------------

    def _on_copy_excel(self) -> None:
        """
        WHAT: Copies Table 13 data in DocIssued format (Columns D-H, no header).
        CALLED BY: _copy_excel_btn.clicked
        """
        if not self._current_result:
            return

        from writers.clipboard_writer import format_doc_issued_tsv, copy_to_clipboard
        result = format_doc_issued_tsv(self._current_result)
        if result["success"]:
            copy_result = copy_to_clipboard(result["data"])
            if copy_result["success"]:
                self._flash_button(self._copy_excel_btn, "Copied!")
            else:
                self._flash_button(self._copy_excel_btn, "Copy failed")
        else:
            self._flash_button(self._copy_excel_btn, result["error"])

    def _on_copy_table(self) -> None:
        """
        WHAT: Copies full Table 13 with header row.
        CALLED BY: _copy_table_btn.clicked
        """
        if not self._current_result:
            return

        from writers.clipboard_writer import format_table13_tsv, copy_to_clipboard
        result = format_table13_tsv(self._current_result)
        if result["success"]:
            copy_result = copy_to_clipboard(result["data"])
            if copy_result["success"]:
                self._flash_button(self._copy_table_btn, "Copied!")
            else:
                self._flash_button(self._copy_table_btn, "Copy failed")
        else:
            self._flash_button(self._copy_table_btn, result["error"])

    def _on_copy_missing(self) -> None:
        """
        WHAT: Copies the missing invoice list.
        CALLED BY: _copy_missing_btn.clicked
        """
        if not self._current_result:
            return

        from writers.clipboard_writer import format_missing_list, copy_to_clipboard
        result = format_missing_list(self._current_result)
        if result["success"]:
            copy_result = copy_to_clipboard(result["data"])
            if copy_result["success"]:
                self._flash_button(self._copy_missing_btn, "Copied!")
            else:
                self._flash_button(self._copy_missing_btn, "Copy failed")
        else:
            self._flash_button(self._copy_missing_btn, result["error"])

    def _flash_button(self, button: QPushButton, message: str) -> None:
        """
        WHAT: Temporarily changes button text to show feedback (e.g., "Copied!"),
              then restores after 1.5 seconds.
        CALLED BY: _on_copy_excel(), _on_copy_table(), _on_copy_missing()
        """
        from PyQt5.QtCore import QTimer
        original_text = button.text()
        button.setText(message)
        QTimer.singleShot(1500, lambda: button.setText(original_text))

    # ------------------------------------------------------------------
    # Internal: Layout helpers
    # ------------------------------------------------------------------

    def _clear_dynamic_content(self) -> None:
        """
        WHAT: Removes all dynamically added widgets from the results layout,
              keeping the placeholder label.
        CALLED BY: display_results(), clear_results()
        """
        # Remove all widgets except the placeholder
        while self._results_layout.count() > 0:
            item = self._results_layout.takeAt(0)
            widget = item.widget()
            if widget and widget is not self._placeholder:
                widget.deleteLater()
            elif widget is self._placeholder:
                # Re-add placeholder at the end
                pass

        # Re-add placeholder (hidden by display_results, shown by clear)
        self._results_layout.addWidget(self._placeholder)

        # Clear warnings, errors, and duplicates
        self._clear_layout(self._warnings_layout)
        self._warnings_widget.setVisible(False)
        self._clear_layout(self._errors_layout)
        self._errors_widget.setVisible(False)
        self._clear_layout(self._duplicates_layout)
        self._duplicates_widget.setVisible(False)
        self._errors_dupes_container.setVisible(False)

    def _clear_layout(self, layout: QVBoxLayout) -> None:
        """
        WHAT: Removes all widgets from a layout.
        CALLED BY: _clear_dynamic_content(), _show_warnings(), _show_errors()
        """
        while layout.count() > 0:
            item = layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()

    @property
    def has_results(self) -> bool:
        """
        WHAT: Returns True if results are currently displayed.
        CALLED BY: Main window to check state.
        """
        return self._current_result is not None
