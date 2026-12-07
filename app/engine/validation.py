"""
Phase 7 — Pattern Validation Engine
Independent from drawing. Precise geometric / construction checks.
Never marks a pattern "production ready" just because it was drawn.
"""
from __future__ import annotations
from dataclasses import dataclass, field, asdict
from typing import List, Dict, Any, Optional, Tuple
from .geometry import PatternDocument, PatternPiece, Line, Curve, Point
from .shirt_basic import ShirtParameters
import math


SEVERITY = ("info", "warning", "error", "needs_expert_review")


@dataclass
class CheckResult:
    code: str
    severity: str  # info | warning | error | needs_expert_review
    message: str
    piece_code: Optional[str] = None
    details: Optional[Dict[str, Any]] = None

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class ValidationReport:
    overall: str  # valid | warning | error | needs_expert_review
    checks: List[CheckResult] = field(default_factory=list)
    summary: Dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "overall": self.overall,
            "summary": self.summary,
            "checks": [c.to_dict() for c in self.checks],
            "disclaimer": (
                "Geometric validation only. Physical prototype validation "
                "requires a sewn sample reviewed by a specialist."
            ),
        }


class PatternValidator:
    """
    Runs deterministic checks on a PatternDocument + parameters.
    """

    def __init__(self, doc: PatternDocument, params: Optional[Dict[str, Any]] = None):
        self.doc = doc
        self.params = params or doc.parameters or {}

    def run(self) -> ValidationReport:
        checks: List[CheckResult] = []
        checks.extend(self._check_piece_presence())
        checks.extend(self._check_bounding_boxes())
        checks.extend(self._check_measurements_sanity())
        checks.extend(self._check_seam_lengths_related())
        checks.extend(self._check_armhole_sleeve_relation())
        checks.extend(self._check_grainlines())
        checks.extend(self._check_outline_closure_hint())

        summary = {"info": 0, "warning": 0, "error": 0, "needs_expert_review": 0}
        for c in checks:
            summary[c.severity] = summary.get(c.severity, 0) + 1

        if summary["error"] > 0:
            overall = "error"
        elif summary["needs_expert_review"] > 0:
            overall = "needs_expert_review"
        elif summary["warning"] > 0:
            overall = "warning"
        else:
            overall = "valid"

        return ValidationReport(overall=overall, checks=checks, summary=summary)

    def _check_piece_presence(self) -> List[CheckResult]:
        out = []
        codes = {p.code for p in self.doc.pieces}
        expected = {"F", "B", "S"}  # front, back, sleeve for basic shirt
        for code, name in [("F", "Front"), ("B", "Back"), ("S", "Sleeve")]:
            if code not in codes:
                out.append(CheckResult(
                    "MISSING_PIECE", "error",
                    f"Required piece missing: {name} ({code})",
                    piece_code=code,
                ))
        if not self.doc.pieces:
            out.append(CheckResult("NO_PIECES", "error", "Pattern has no pieces"))
        else:
            out.append(CheckResult(
                "PIECES_COUNT", "info",
                f"{len(self.doc.pieces)} pieces present",
            ))
        return out

    def _check_bounding_boxes(self) -> List[CheckResult]:
        out = []
        for p in self.doc.pieces:
            minx, miny, maxx, maxy = p.bounding_box()
            w, h = maxx - minx, maxy - miny
            if w <= 0.5 or h <= 0.5:
                out.append(CheckResult(
                    "DEGENERATE_BBOX", "error",
                    f"Piece {p.code} has near-zero size ({w:.2f}×{h:.2f} cm)",
                    p.code, {"width": w, "height": h},
                ))
            elif w > 150 or h > 200:
                out.append(CheckResult(
                    "UNUSUAL_SIZE", "warning",
                    f"Piece {p.code} unusually large ({w:.1f}×{h:.1f} cm) — verify units/parameters",
                    p.code, {"width": w, "height": h},
                ))
            else:
                out.append(CheckResult(
                    "BBOX_OK", "info",
                    f"{p.code} size ~ {w:.1f}×{h:.1f} cm",
                    p.code,
                ))
        return out

    def _check_measurements_sanity(self) -> List[CheckResult]:
        out = []
        p = self.params
        chest = float(p.get("chest") or 0)
        waist = float(p.get("waist") or 0)
        back = float(p.get("back_length") or 0)
        sleeve = float(p.get("sleeve_length") or 0)
        ease_c = float(p.get("ease_chest") or 0)

        if chest and (chest < 70 or chest > 160):
            out.append(CheckResult("CHEST_RANGE", "warning", f"Chest {chest} cm outside typical 70–160"))
        if waist and chest and waist > chest + 15:
            out.append(CheckResult(
                "WAIST_GT_CHEST", "warning",
                f"Waist ({waist}) much larger than chest ({chest}) — check inputs",
            ))
        if back and (back < 45 or back > 120):
            out.append(CheckResult("BACK_LENGTH_RANGE", "warning", f"Back length {back} cm unusual"))
        if sleeve and (sleeve < 30 or sleeve > 90):
            out.append(CheckResult("SLEEVE_RANGE", "warning", f"Sleeve length {sleeve} cm unusual"))
        if ease_c > 25:
            out.append(CheckResult("EASE_HIGH", "warning", f"Chest ease {ease_c} cm is very high"))
        if ease_c < 0:
            out.append(CheckResult("EASE_NEGATIVE", "error", "Negative ease_chest is invalid for this engine"))

        # Shoulder vs across-back rough consistency
        sh = float(p.get("shoulder_width") or 0)
        ab = float(p.get("across_back") or 0)
        if sh and ab and sh * 2 + 8 > ab + 20:
            out.append(CheckResult(
                "SHOULDER_BACK_RATIO", "warning",
                "Shoulder width vs across-back may be inconsistent",
                details={"shoulder_width": sh, "across_back": ab},
            ))
        if not out:
            out.append(CheckResult("PARAMS_SANITY", "info", "Core parameters within broad acceptable ranges"))
        return out

    def _piece_outline_length(self, piece: PatternPiece) -> float:
        total = 0.0
        for el in piece.outlines:
            if isinstance(el, Line):
                total += el.length()
            elif isinstance(el, Curve) and len(el.points) >= 2:
                for i in range(len(el.points) - 1):
                    total += el.points[i].distance_to(el.points[i + 1])
        return total

    def _check_seam_lengths_related(self) -> List[CheckResult]:
        """Compare side-seam-ish lengths front vs back (approximate via total height)."""
        out = []
        by_code = {p.code: p for p in self.doc.pieces}
        if "F" in by_code and "B" in by_code:
            fb = by_code["F"].bounding_box()
            bb = by_code["B"].bounding_box()
            fh = fb[3] - fb[1]
            bh = bb[3] - bb[1]
            diff = abs(fh - bh)
            if diff > 8:
                out.append(CheckResult(
                    "FRONT_BACK_LENGTH_DIFF", "warning",
                    f"Front/Back height differ by {diff:.1f} cm — may be intentional (neck drop) or error",
                    details={"front_h": round(fh, 2), "back_h": round(bh, 2)},
                ))
            else:
                out.append(CheckResult(
                    "FRONT_BACK_LENGTH", "info",
                    f"Front/Back heights close (Δ {diff:.1f} cm)",
                ))
        return out

    def _check_armhole_sleeve_relation(self) -> List[CheckResult]:
        """
        Rough check: sleeve cap width related to body half-chest.
        Not a full curve matching — flags extreme mismatches.
        """
        out = []
        by_code = {p.code: p for p in self.doc.pieces}
        if "S" not in by_code or "B" not in by_code:
            return out
        sleeve = by_code["S"]
        back = by_code["B"]
        sw = sleeve.bounding_box()
        sleeve_w = sw[2] - sw[0]
        half_chest_meta = back.metadata.get("half_chest_cm") if back.metadata else None
        if half_chest_meta:
            # sleeve full width at bicep should be in a plausible band vs body
            ratio = sleeve_w / max(half_chest_meta, 0.1)
            if ratio < 0.8 or ratio > 2.2:
                out.append(CheckResult(
                    "SLEEVE_BODY_RATIO", "warning",
                    f"Sleeve width vs back half-chest ratio {ratio:.2f} looks unusual",
                    "S",
                    {"sleeve_width": round(sleeve_w, 2), "half_chest": half_chest_meta},
                ))
            else:
                out.append(CheckResult(
                    "SLEEVE_BODY_RATIO", "info",
                    f"Sleeve/body width ratio plausible ({ratio:.2f})",
                    "S",
                ))
        out.append(CheckResult(
            "ARMHOLE_MATCH", "needs_expert_review",
            "Exact armhole↔sleeve cap curve matching requires specialist or sample test",
            "S",
        ))
        return out

    def _check_grainlines(self) -> List[CheckResult]:
        out = []
        for p in self.doc.pieces:
            if p.grainline is None:
                out.append(CheckResult(
                    "MISSING_GRAINLINE", "warning",
                    f"Piece {p.code} has no grainline",
                    p.code,
                ))
            else:
                gl = p.grainline.length()
                if gl < 2:
                    out.append(CheckResult(
                        "SHORT_GRAINLINE", "warning",
                        f"Grainline on {p.code} very short ({gl:.1f} cm)",
                        p.code,
                    ))
                else:
                    out.append(CheckResult(
                        "GRAINLINE_OK", "info",
                        f"Grainline present on {p.code}",
                        p.code,
                    ))
        return out

    def _check_outline_closure_hint(self) -> List[CheckResult]:
        """
        Soft check: first and last point of outlines not necessarily closed path
        (our engine uses segment lists). Flag if no outlines.
        """
        out = []
        for p in self.doc.pieces:
            if not p.outlines:
                out.append(CheckResult(
                    "NO_OUTLINES", "error",
                    f"Piece {p.code} has no outline geometry",
                    p.code,
                ))
            else:
                out.append(CheckResult(
                    "HAS_OUTLINES", "info",
                    f"{p.code}: {len(p.outlines)} outline elements",
                    p.code,
                ))
        return out


def validate_shirt_params_and_doc(
    params: Dict[str, Any],
    doc: PatternDocument,
) -> ValidationReport:
    return PatternValidator(doc, params).run()
