"""
FILE: config/settings.py

PURPOSE: Application-level settings — UI defaults, window sizing, font
         configuration, and any environment-dependent values. These are
         values that affect how the app looks and behaves but are NOT
         business rules (business rules live in constants.py).

CONTAINS:
- APP_NAME                  — Display name shown in the window title
- APP_VERSION               — Current version string
- DEFAULT_FONT_FAMILY       — Segoe UI (Windows only)
- DEFAULT_FONT_SIZE         — Base font size in points
- WINDOW_MIN_WIDTH / HEIGHT — Minimum window dimensions in pixels
- WINDOW_SCREEN_FRACTION    — Fraction of screen to use for default size
- SPLITTER_RATIO            — Input:Output panel width ratio
- BACKGROUND_COLOR          — Soft background colour (not plain white)
- STATUS_BAR_READY_TEXT     — Default status bar message

DEPENDS ON:
- Nothing (leaf module — no imports from this project)

USED BY:
- gui/main_window.py        → All window sizing and font settings
- gui/input_panel.py         → Font settings, background colour
- gui/output_panel.py        → Font settings, background colour

CHANGE LOG:
| Date       | Change                                    | Why                              |
|------------|-------------------------------------------|----------------------------------|
| 27-03-2026 | Created — UI defaults and app identity    | Phase 1A: Foundation             |
"""

# ---------------------------------------------------------------------------
# Application Identity
# ---------------------------------------------------------------------------

APP_NAME: str = "Doc Issued"
APP_SUBTITLE: str = "Table 13 Generator"
APP_VERSION: str = "2.0.0"

# ---------------------------------------------------------------------------
# Font Configuration
# ---------------------------------------------------------------------------

# Windows-only app — Segoe UI is the standard Windows UI font.
# CombiMatch build learning: use Segoe UI, no cross-platform considerations.
DEFAULT_FONT_FAMILY: str = "Segoe UI"
DEFAULT_FONT_SIZE: int = 11

# Monospace font for invoice numbers, patterns, and code-like content
MONOSPACE_FONT_FAMILY: str = "Consolas"
MONOSPACE_FONT_SIZE: int = 10

# ---------------------------------------------------------------------------
# Window Sizing
# ---------------------------------------------------------------------------

# Minimum window size — below this the UI becomes unusable
WINDOW_MIN_WIDTH: int = 800
WINDOW_MIN_HEIGHT: int = 500

# Maximum window size — prevents oversized window on large monitors
WINDOW_MAX_WIDTH: int = 1600
WINDOW_MAX_HEIGHT: int = 1000

# Default window size as a fraction of the screen
# CombiMatch learning: auto-adjust to screen size, no manual intervention
WINDOW_SCREEN_FRACTION: float = 0.85

# ---------------------------------------------------------------------------
# Panel Layout
# ---------------------------------------------------------------------------

# Input:Output splitter ratio (left panel : right panel)
# 2:3 gives more space to results, which is what the user looks at most
SPLITTER_INPUT_RATIO: int = 2
SPLITTER_OUTPUT_RATIO: int = 3

# Minimum panel widths to prevent either panel from collapsing
INPUT_PANEL_MIN_WIDTH: int = 320
OUTPUT_PANEL_MIN_WIDTH: int = 400

# ---------------------------------------------------------------------------
# Colours
# ---------------------------------------------------------------------------

# CombiMatch learning: don't use plain white — use a soft, non-painful
# background colour.
BACKGROUND_COLOR: str = "#f8f9fa"

# Primary action button (Process / Generate)
PRIMARY_BUTTON_COLOR: str = "#2563eb"
PRIMARY_BUTTON_HOVER: str = "#1d4ed8"
PRIMARY_BUTTON_TEXT: str = "#ffffff"

# Header bar
HEADER_BACKGROUND: str = "#1e293b"
HEADER_TEXT: str = "#ffffff"

# Status colours for results and feedback
COLOR_SUCCESS: str = "#16a34a"
COLOR_ERROR: str = "#dc2626"
COLOR_WARNING: str = "#b45309"
COLOR_WARNING_BG: str = "#fef3c7"
COLOR_INFO: str = "#2563eb"

# Section backgrounds for output panel
MISSING_SECTION_BG: str = "#fef2f2"
DUPLICATE_SECTION_BG: str = "#fff7ed"

# ---------------------------------------------------------------------------
# Status Bar
# ---------------------------------------------------------------------------

STATUS_BAR_READY: str = "Ready"
STATUS_BAR_PROCESSING: str = "Processing..."
STATUS_BAR_CONNECTED: str = "Connected to Excel"
STATUS_BAR_DISCONNECTED: str = "Not connected to Excel"
