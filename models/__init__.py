"""
FILE: models/__init__.py

PURPOSE: Package marker for data models. Re-exports all public dataclasses
         and enums so consumers can import directly from `models`.

DEPENDS ON:
- models/document.py  -> DocumentType, ParsedDocument
- models/series.py    -> SeriesGroup, SeriesAnalysis, Table13Row
- models/results.py   -> DocTypeResult, FullResult

USED BY:
- core/*              -> All core modules import models
- gui/*               -> Output panel renders these structures
- writers/*           -> Clipboard writer formats these structures

CHANGE LOG:
| Date       | Change                                    | Why                              |
|------------|-------------------------------------------|----------------------------------|
| 28-03-2026 | Created — package marker with re-exports  | Phase 1C: Foundation             |
"""

from models.document import DocumentType, ParsedDocument
from models.series import SeriesGroup, SeriesAnalysis, Table13Row
from models.results import DocTypeResult, FullResult

__all__ = [
    "DocumentType",
    "ParsedDocument",
    "SeriesGroup",
    "SeriesAnalysis",
    "Table13Row",
    "DocTypeResult",
    "FullResult",
]
