"""
Parametric Pattern Engine
Pure geometry + construction rules. No AI drawing.
Designed to run on server; results (SVG/JSON) consumed by any client (Web / Android).
"""
from .geometry import Point, Line, Curve, PatternPiece, PatternDocument
from .shirt_basic import BasicShirtPattern, ShirtParameters

__all__ = [
    "Point", "Line", "Curve", "PatternPiece", "PatternDocument",
    "BasicShirtPattern", "ShirtParameters",
]