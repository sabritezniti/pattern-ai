"""
Phase 8 — Production export
SVG (print-ready), minimal DXF (R12 polylines), PDF via reportlab if available
else print-ready HTML/SVG bundle.
Coordinates in cm. DXF uses mm (×10) for common CAD convention.
"""
from __future__ import annotations
from typing import List, Dict, Any, Optional, Tuple
from .geometry import PatternDocument, PatternPiece, Line, Curve, Point
import io
import math


def _iter_segments(piece: PatternPiece) -> List[Tuple[float, float, float, float]]:
    """Flatten outlines to line segments (curves sampled)."""
    segs = []
    for el in piece.outlines:
        if isinstance(el, Line):
            segs.append((el.start.x, el.start.y, el.end.x, el.end.y))
        elif isinstance(el, Curve) and len(el.points) >= 2:
            pts = el.points
            # sample quadratic/cubic as polyline
            if len(pts) == 3:
                samples = _sample_quad(pts[0], pts[1], pts[2], 8)
            elif len(pts) >= 4:
                samples = _sample_cubic(pts[0], pts[1], pts[2], pts[3], 10)
            else:
                samples = pts
            for i in range(len(samples) - 1):
                segs.append((samples[i].x, samples[i].y, samples[i + 1].x, samples[i + 1].y))
    return segs


def _sample_quad(p0: Point, p1: Point, p2: Point, n: int) -> List[Point]:
    out = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        x = u * u * p0.x + 2 * u * t * p1.x + t * t * p2.x
        y = u * u * p0.y + 2 * u * t * p1.y + t * t * p2.y
        out.append(Point(x, y))
    return out


def _sample_cubic(p0: Point, p1: Point, p2: Point, p3: Point, n: int) -> List[Point]:
    out = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        x = u**3 * p0.x + 3 * u**2 * t * p1.x + 3 * u * t**2 * p2.x + t**3 * p3.x
        y = u**3 * p0.y + 3 * u**2 * t * p1.y + 3 * u * t**2 * p2.y + t**3 * p3.y
        out.append(Point(x, y))
    return out


def export_svg_download(doc: PatternDocument, scale_px_per_cm: float = 10.0) -> str:
    """Full SVG with piece labels, grainlines, scale bar (1 cm)."""
    svg = doc.to_svg(scale=scale_px_per_cm, margin_cm=2.0)
    # inject scale bar note
    note = (
        f'<text x="12" y="34" font-size="10" fill="#64748b" font-family="sans-serif">'
        f'Scale on screen is approximate. For 1:1 print use PDF/DXF or set print scale. '
        f'Unit: cm · {doc.version}</text>'
    )
    svg = svg.replace("</svg>", note + "\n</svg>")
    return svg


def export_dxf(doc: PatternDocument) -> str:
    """
    Minimal AutoCAD DXF R12 — LINE entities in millimeters.
    Open in LibreCAD / AutoCAD / most CAM tools.
    """
    lines = [
        "0", "SECTION", "2", "HEADER",
        "9", "$INSUNITS", "70", "4",  # millimeters
        "0", "ENDSEC",
        "0", "SECTION", "2", "TABLES", "0", "ENDSEC",
        "0", "SECTION", "2", "BLOCKS", "0", "ENDSEC",
        "0", "SECTION", "2", "ENTITIES",
    ]

    cursor_x = 0.0  # cm packing
    gap = 3.0

    for piece in doc.pieces:
        minx, miny, maxx, maxy = piece.bounding_box()
        ox = cursor_x - minx
        oy = -miny  # keep y positive-ish
        layer = piece.code or "PATTERN"

        for x1, y1, x2, y2 in _iter_segments(piece):
            # cm → mm
            lines.extend([
                "0", "LINE",
                "8", layer,
                "10", f"{(x1 + ox) * 10:.4f}",
                "20", f"{(y1 + oy) * 10:.4f}",
                "30", "0.0",
                "11", f"{(x2 + ox) * 10:.4f}",
                "21", f"{(y2 + oy) * 10:.4f}",
                "31", "0.0",
            ])

        # grainline
        if piece.grainline:
            g = piece.grainline
            lines.extend([
                "0", "LINE",
                "8", f"{layer}_GRAIN",
                "10", f"{(g.start.x + ox) * 10:.4f}",
                "20", f"{(g.start.y + oy) * 10:.4f}",
                "30", "0.0",
                "11", f"{(g.end.x + ox) * 10:.4f}",
                "21", f"{(g.end.y + oy) * 10:.4f}",
                "31", "0.0",
            ])

        cursor_x += (maxx - minx) + gap

    lines.extend(["0", "ENDSEC", "0", "EOF"])
    return "\n".join(lines)



# ISO 216 sizes in points (1 pt = 1/72 inch). reportlab also provides these.
PAPER_SIZES_MM = {
    "A0": (841, 1189),
    "A1": (594, 841),
    "A2": (420, 594),
    "A3": (297, 420),
    "A4": (210, 297),
}

SUPPORTED_PAPER = tuple(PAPER_SIZES_MM.keys())


def _page_size_pts(paper: str, orientation: str):
    """Return (width, height) in points for reportlab."""
    paper = (paper or "A4").upper()
    if paper not in PAPER_SIZES_MM:
        paper = "A4"
    w_mm, h_mm = PAPER_SIZES_MM[paper]
    # mm to points: 1 inch = 25.4 mm = 72 pt → 1 mm = 72/25.4 pt
    mm = 72.0 / 25.4
    w, h = w_mm * mm, h_mm * mm
    if (orientation or "landscape").lower() == "portrait":
        return (min(w, h), max(w, h))
    return (max(w, h), min(w, h))  # landscape: wider side horizontal


def export_pdf_bytes(
    doc: PatternDocument,
    paper: str = "A0",
    orientation: str = "landscape",
) -> Optional[bytes]:
    """
    PDF at geometric 1:1 (1 cm pattern = 1 cm on paper).
    paper: A0 | A1 | A2 | A3 | A4
    orientation: landscape | portrait
    Large pieces that do not fit one sheet are tiled across multiple pages
    with overlap marks and page indices.
    """
    try:
        from reportlab.pdfgen import canvas
        from reportlab.lib.units import cm as RL_CM, mm as RL_MM
    except ImportError:
        return None

    paper = (paper or "A0").upper()
    if paper not in PAPER_SIZES_MM:
        paper = "A4"
    orientation = (orientation or "landscape").lower()
    if orientation not in ("landscape", "portrait"):
        orientation = "landscape"

    page_w, page_h = _page_size_pts(paper, orientation)
    margin = 1.5 * RL_CM
    usable_w = page_w - 2 * margin
    usable_h = page_h - 3.2 * RL_CM  # header + scale bar + footer

    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=(page_w, page_h))

    def draw_header(page_idx: int, total_hint: str = ""):
        c.setFont("Helvetica-Bold", 11)
        c.drawString(margin, page_h - 1.0 * RL_CM, f"{doc.name} — {doc.garment_type}")
        c.setFont("Helvetica", 8)
        c.drawString(
            margin,
            page_h - 1.45 * RL_CM,
            f"Paper {paper} {orientation} · 1:1 scale · {doc.version} · page {page_idx}{total_hint}",
        )
        # 10 cm scale bar
        bar_y = page_h - 2.0 * RL_CM
        c.setStrokeColorRGB(0.15, 0.15, 0.15)
        c.setLineWidth(1)
        c.line(margin, bar_y, margin + 10 * RL_CM, bar_y)
        for i in range(11):
            x = margin + i * RL_CM
            c.line(x, bar_y - 3, x, bar_y + 3)
        c.setFont("Helvetica", 7)
        c.drawString(margin, bar_y - 12, "0")
        c.drawString(margin + 10 * RL_CM - 14, bar_y - 12, "10 cm")
        c.drawString(margin + 4 * RL_CM, bar_y - 12, "SCALE 1:1 — measure this bar")

    def draw_footer():
        c.setFont("Helvetica", 7)
        c.setFillColorRGB(0.3, 0.3, 0.3)
        c.drawString(
            margin,
            0.8 * RL_CM,
            "My Industry AI Pattern · Verify 1:1 with ruler before cutting · Align tiled pages on crop marks",
        )
        c.setFillColorRGB(0, 0, 0)

    def new_page(page_idx: int):
        if page_idx > 1:
            c.showPage()
        draw_header(page_idx)
        draw_footer()

    # Layout: pack pieces; if a single piece > usable area, tile it
    page_idx = 1
    new_page(page_idx)
    cursor_x = margin
    cursor_y = page_h - 2.8 * RL_CM
    row_h = 0.0
    gap = 0.6 * RL_CM

    for piece in doc.pieces:
        minx, miny, maxx, maxy = piece.bounding_box()
        w_cm = max(maxx - minx, 0.1)
        h_cm = max(maxy - miny, 0.1)
        w_pt = w_cm * RL_CM
        h_pt = h_cm * RL_CM

        # Tile if piece larger than usable area
        if w_pt > usable_w + 1 or h_pt > usable_h + 1:
            # Multi-page tile for this piece
            tiles_x = max(1, int(math.ceil(w_pt / usable_w)))
            tiles_y = max(1, int(math.ceil(h_pt / usable_h)))
            overlap = 1.0 * RL_CM  # 1 cm overlap for alignment
            for ty in range(tiles_y):
                for tx in range(tiles_x):
                    if not (tx == 0 and ty == 0 and page_idx == 1 and cursor_x == margin):
                        page_idx += 1
                        new_page(page_idx)
                    # region of piece in cm
                    x0 = tx * (usable_w - overlap) / RL_CM
                    y0 = ty * (usable_h - overlap) / RL_CM
                    x1 = min(w_cm, x0 + usable_w / RL_CM)
                    y1 = min(h_cm, y0 + usable_h / RL_CM)

                    ox = margin
                    oy = page_h - 2.8 * RL_CM

                    c.setFont("Helvetica-Bold", 9)
                    c.drawString(
                        margin,
                        oy + 6,
                        f"{piece.name} ({piece.code}) tile {tx+1},{ty+1} / {tiles_x}x{tiles_y}",
                    )
                    c.setStrokeColorRGB(0.05, 0.05, 0.05)
                    c.setLineWidth(0.8)
                    for x1s, y1s, x2s, y2s in _iter_segments(piece):
                        # local coords relative to piece min
                        lx1, ly1 = x1s - minx, y1s - miny
                        lx2, ly2 = x2s - minx, y2s - miny
                        # only draw if segment intersects tile (simple accept)
                        px1 = ox + (lx1 - x0) * RL_CM
                        py1 = oy - (ly1 - y0) * RL_CM
                        px2 = ox + (lx2 - x0) * RL_CM
                        py2 = oy - (ly2 - y0) * RL_CM
                        c.line(px1, py1, px2, py2)

                    # crop / alignment marks
                    c.setStrokeColorRGB(0.8, 0.2, 0.2)
                    c.setLineWidth(0.5)
                    c.line(margin, page_h - 2.8 * RL_CM, margin + 5, page_h - 2.8 * RL_CM)
                    c.line(margin, page_h - 2.8 * RL_CM, margin, page_h - 2.8 * RL_CM - 5)
                    c.setStrokeColorRGB(0, 0, 0)

            cursor_x = margin
            cursor_y = page_h - 2.8 * RL_CM
            row_h = 0.0
            continue

        # Normal packing
        if cursor_x + w_pt + margin > page_w:
            cursor_x = margin
            cursor_y -= row_h + gap + 0.5 * RL_CM
            row_h = 0.0

        if cursor_y - h_pt < margin + 0.5 * RL_CM:
            page_idx += 1
            new_page(page_idx)
            cursor_x = margin
            cursor_y = page_h - 2.8 * RL_CM
            row_h = 0.0

        ox, oy = cursor_x, cursor_y
        c.setFont("Helvetica", 8)
        c.drawString(ox, oy + 4, f"{piece.name} ({piece.code}) x{piece.quantity}")
        c.setStrokeColorRGB(0.05, 0.05, 0.05)
        c.setLineWidth(0.8)
        for x1, y1, x2, y2 in _iter_segments(piece):
            px1 = ox + (x1 - minx) * RL_CM
            py1 = oy - (y1 - miny) * RL_CM
            px2 = ox + (x2 - minx) * RL_CM
            py2 = oy - (y2 - miny) * RL_CM
            c.line(px1, py1, px2, py2)

        if piece.grainline:
            g = piece.grainline
            c.setDash(3, 2)
            c.setStrokeColorRGB(0.4, 0.4, 0.45)
            c.line(
                ox + (g.start.x - minx) * RL_CM,
                oy - (g.start.y - miny) * RL_CM,
                ox + (g.end.x - minx) * RL_CM,
                oy - (g.end.y - miny) * RL_CM,
            )
            c.setDash()
            c.setStrokeColorRGB(0, 0, 0)

        cursor_x += w_pt + gap
        row_h = max(row_h, h_pt)

    c.save()
    return buffer.getvalue()


def export_piece_mapping(doc: PatternDocument) -> List[Dict[str, Any]]:
    """Metadata to link 2D pieces to 3D regions (progressive — names/codes)."""
    mapping = []
    for p in doc.pieces:
        mapping.append({
            "piece_code": p.code,
            "piece_name": p.name,
            "quantity": p.quantity,
            "mirrored": p.mirrored,
            "bbox_cm": p.bounding_box(),
            "suggested_3d_region": {
                "B": "back_body",
                "F": "front_body",
                "S": "sleeve",
            }.get(p.code, "unknown"),
            "note": "Manual/ progressive binding — mesh alone does not define seams",
        })
    return mapping
