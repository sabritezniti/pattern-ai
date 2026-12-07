"""
2D Pattern Geometry primitives
All coordinates in centimeters. Origin typically at a construction reference.
Portable pure-Python — no GUI dependency.
"""
from __future__ import annotations
from dataclasses import dataclass, field, asdict
from typing import List, Optional, Dict, Any, Tuple
import math
import json


@dataclass
class Point:
    x: float
    y: float
    name: Optional[str] = None

    def offset(self, dx: float, dy: float) -> "Point":
        return Point(self.x + dx, self.y + dy, self.name)

    def distance_to(self, other: "Point") -> float:
        return math.hypot(self.x - other.x, self.y - other.y)

    def to_dict(self) -> dict:
        d = {"x": round(self.x, 4), "y": round(self.y, 4)}
        if self.name:
            d["name"] = self.name
        return d


@dataclass
class Line:
    start: Point
    end: Point
    kind: str = "seam"  # seam | cut | fold | grainline | construction | notch
    name: Optional[str] = None

    def length(self) -> float:
        return self.start.distance_to(self.end)

    def to_dict(self) -> dict:
        return {
            "type": "line",
            "start": self.start.to_dict(),
            "end": self.end.to_dict(),
            "kind": self.kind,
            "name": self.name,
            "length_cm": round(self.length(), 3),
        }


@dataclass
class Curve:
    """Quadratic or cubic approximation via control points (for armholes, necklines...)."""
    points: List[Point]  # at least 2; 3 = quadratic, 4 = cubic
    kind: str = "seam"
    name: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "type": "curve",
            "points": [p.to_dict() for p in self.points],
            "kind": self.kind,
            "name": self.name,
        }


@dataclass
class PatternPiece:
    name: str
    code: str
    quantity: int = 1
    mirrored: bool = False
    seam_allowance_cm: float = 1.0
    grainline: Optional[Line] = None
    outlines: List[Any] = field(default_factory=list)  # Line | Curve
    notches: List[Point] = field(default_factory=list)
    labels: List[Dict[str, Any]] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def bounding_box(self) -> Tuple[float, float, float, float]:
        xs, ys = [], []
        for el in self.outlines:
            if isinstance(el, Line):
                xs.extend([el.start.x, el.end.x])
                ys.extend([el.start.y, el.end.y])
            elif isinstance(el, Curve):
                for p in el.points:
                    xs.append(p.x)
                    ys.append(p.y)
        if not xs:
            return (0, 0, 0, 0)
        return (min(xs), min(ys), max(xs), max(ys))

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "code": self.code,
            "quantity": self.quantity,
            "mirrored": self.mirrored,
            "seam_allowance_cm": self.seam_allowance_cm,
            "grainline": self.grainline.to_dict() if self.grainline else None,
            "outlines": [o.to_dict() for o in self.outlines],
            "notches": [n.to_dict() for n in self.notches],
            "labels": self.labels,
            "metadata": self.metadata,
            "bbox_cm": self.bounding_box(),
        }

    def to_svg_path(self, offset_x: float = 0, offset_y: float = 0, scale: float = 10) -> str:
        """Generate SVG path commands. scale = pixels per cm."""
        parts = []
        for el in self.outlines:
            if isinstance(el, Line):
                x1 = (el.start.x + offset_x) * scale
                y1 = (el.start.y + offset_y) * scale
                x2 = (el.end.x + offset_x) * scale
                y2 = (el.end.y + offset_y) * scale
                parts.append(f"M {x1:.2f} {y1:.2f} L {x2:.2f} {y2:.2f}")
            elif isinstance(el, Curve) and len(el.points) >= 2:
                pts = el.points
                x0 = (pts[0].x + offset_x) * scale
                y0 = (pts[0].y + offset_y) * scale
                parts.append(f"M {x0:.2f} {y0:.2f}")
                if len(pts) == 3:
                    x1 = (pts[1].x + offset_x) * scale
                    y1 = (pts[1].y + offset_y) * scale
                    x2 = (pts[2].x + offset_x) * scale
                    y2 = (pts[2].y + offset_y) * scale
                    parts.append(f"Q {x1:.2f} {y1:.2f} {x2:.2f} {y2:.2f}")
                elif len(pts) >= 4:
                    x1 = (pts[1].x + offset_x) * scale
                    y1 = (pts[1].y + offset_y) * scale
                    x2 = (pts[2].x + offset_x) * scale
                    y2 = (pts[2].y + offset_y) * scale
                    x3 = (pts[3].x + offset_x) * scale
                    y3 = (pts[3].y + offset_y) * scale
                    parts.append(f"C {x1:.2f} {y1:.2f} {x2:.2f} {y2:.2f} {x3:.2f} {y3:.2f}")
                else:
                    for p in pts[1:]:
                        parts.append(f"L {(p.x+offset_x)*scale:.2f} {(p.y+offset_y)*scale:.2f}")
        return " ".join(parts)


@dataclass
class PatternDocument:
    """Complete generated pattern ready for display / export."""
    name: str
    garment_type: str
    parameters: Dict[str, Any]
    pieces: List[PatternPiece] = field(default_factory=list)
    unit: str = "cm"
    notes: List[str] = field(default_factory=list)
    version: str = "1.0"

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "garment_type": self.garment_type,
            "parameters": self.parameters,
            "unit": self.unit,
            "notes": self.notes,
            "version": self.version,
            "pieces": [p.to_dict() for p in self.pieces],
        }

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)

    def to_svg(self, scale: float = 8.0, margin_cm: float = 2.0) -> str:
        """Multi-piece layout SVG (simple horizontal packing). Mobile-friendly."""
        if not self.pieces:
            return '<svg xmlns="http://www.w3.org/2000/svg"></svg>'

        gap = 3.0  # cm between pieces
        cursor_x = margin_cm
        layouts = []  # (piece, offset_x, offset_y, w, h)

        max_h = 0.0
        for piece in self.pieces:
            minx, miny, maxx, maxy = piece.bounding_box()
            w = maxx - minx
            h = maxy - miny
            # shift so piece starts at 0,0 relative
            ox = cursor_x - minx
            oy = margin_cm - miny
            layouts.append((piece, ox, oy, w, h))
            cursor_x += w + gap
            max_h = max(max_h, h)

        total_w = (cursor_x - gap + margin_cm) * scale
        total_h = (max_h + 2 * margin_cm + 3) * scale  # extra for labels

        paths = []
        labels = []
        for piece, ox, oy, w, h in layouts:
            path_d = piece.to_svg_path(offset_x=ox, offset_y=oy, scale=scale)
            color = "#1e293b"
            paths.append(
                f'<path d="{path_d}" fill="none" stroke="{color}" stroke-width="1.5" '
                f'stroke-linejoin="round" data-piece="{piece.code}"/>'
            )
            # grainline
            if piece.grainline:
                g = piece.grainline
                x1 = (g.start.x + ox) * scale
                y1 = (g.start.y + oy) * scale
                x2 = (g.end.x + ox) * scale
                y2 = (g.end.y + oy) * scale
                paths.append(
                    f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
                    f'stroke="#64748b" stroke-width="1" stroke-dasharray="6 4"/>'
                )
            # label
            minx, miny, _, _ = piece.bounding_box()
            lx = (minx + ox + 0.5) * scale
            ly = (miny + oy - 0.4) * scale
            labels.append(
                f'<text x="{lx:.1f}" y="{ly:.1f}" font-size="11" fill="#334155" '
                f'font-family="sans-serif">{piece.name} ({piece.code}) ×{piece.quantity}</text>'
            )

        title = f'{self.name} — {self.garment_type}'
        svg = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{total_w:.0f}" height="{total_h:.0f}" '
            f'viewBox="0 0 {total_w:.0f} {total_h:.0f}">',
            f'<rect width="100%" height="100%" fill="#f8fafc"/>',
            f'<text x="12" y="18" font-size="13" fill="#0f172a" font-family="sans-serif" font-weight="600">{title}</text>',
            *paths,
            *labels,
            '</svg>',
        ]
        return "\n".join(svg)
