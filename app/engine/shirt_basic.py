"""
Basic Shirt Parametric Pattern
Industrial-style block for a simple long-sleeve shirt (no collars complexity yet).

Rules (not AI):
- Body ease applied to chest/waist
- Back length, front length, shoulder, armhole depth derived from parameters
- Sleeve built from armhole circumference approximation
- All dimensions in cm
- Recalculates only affected geometry when parameters change
"""
from __future__ import annotations
from dataclasses import dataclass, asdict, fields
from typing import Dict, Any, Optional
from .geometry import Point, Line, Curve, PatternPiece, PatternDocument


@dataclass
class ShirtParameters:
    # Body
    chest: float = 100.0          # tour de poitrine (cm)
    waist: float = 90.0
    hips: float = 100.0           # used lightly for shirt length balance
    back_length: float = 75.0     # nuque to hem
    front_length: float = 72.0
    shoulder_width: float = 15.0  # one shoulder (neck to shoulder point)
    across_back: float = 38.0
    neck_circ: float = 40.0

    # Sleeve
    sleeve_length: float = 62.0
    arm_circ: float = 32.0
    wrist_circ: float = 22.0

    # Design
    ease_chest: float = 8.0       # total ease around chest
    ease_waist: float = 6.0
    seam_allowance: float = 1.0
    hem_allowance: float = 2.5
    shoulder_slope: float = 3.5   # drop from neck to shoulder point
    armhole_depth: float = 22.0
    cuff_height: float = 6.0

    # Fit
    fit: str = "regular"          # slim | regular | relaxed

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ShirtParameters":
        valid = {f.name for f in fields(cls)}
        filtered = {k: float(v) if k != "fit" else v for k, v in data.items() if k in valid}
        return cls(**filtered)

    def apply_fit_preset(self):
        if self.fit == "slim":
            self.ease_chest = 4.0
            self.ease_waist = 2.0
        elif self.fit == "relaxed":
            self.ease_chest = 14.0
            self.ease_waist = 12.0
        else:
            self.ease_chest = 8.0
            self.ease_waist = 6.0


class BasicShirtPattern:
    """
    Generates Front, Back, and Sleeve pieces for a basic shirt.
    Geometry is explicit and reproducible.
    """

    def __init__(self, params: Optional[ShirtParameters] = None):
        self.params = params or ShirtParameters()
        self.params.apply_fit_preset()

    def generate(self) -> PatternDocument:
        p = self.params
        pieces = [
            self._build_back(),
            self._build_front(),
            self._build_sleeve(),
        ]
        notes = [
            "Seam allowance included in outlines where applicable is approximate; "
            "final production files should re-apply exact SA.",
            f"Fit: {p.fit} | Chest ease: {p.ease_chest} cm | Waist ease: {p.ease_waist} cm",
            "This is a basic industrial block — collar and placket not yet included (Phase 4 scope).",
        ]
        return PatternDocument(
            name="Basic Shirt",
            garment_type="shirt",
            parameters=p.to_dict(),
            pieces=pieces,
            notes=notes,
            version="4.0-shirt-basic",
        )

    # ---------- BACK ----------
    def _build_back(self) -> PatternPiece:
        p = self.params
        # Half back width at chest with ease
        half_chest = (p.chest + p.ease_chest) / 4.0
        half_waist = (p.waist + p.ease_waist) / 4.0
        neck_w = p.neck_circ / 6.0 + 0.5   # back neck width approx
        neck_depth = 2.0

        # Key points (origin at center-back neck)
        # y increases downward (pattern convention for this engine)
        A = Point(0, 0, "CB_neck")                    # center back neck
        B = Point(neck_w, 0, "neck_side")             # neck side
        C = Point(neck_w + p.shoulder_width, p.shoulder_slope, "shoulder")
        D = Point(half_chest, p.armhole_depth, "armhole_side")
        E = Point(half_waist, p.back_length - 5, "waist_side")
        F = Point(half_chest * 0.95, p.back_length, "hem_side")
        G = Point(0, p.back_length, "CB_hem")

        # Neck curve (simple quadratic)
        neck_ctrl = Point(neck_w * 0.55, -0.3)
        neck_curve = Curve([A, neck_ctrl, B], kind="seam", name="back_neck")

        # Shoulder line
        shoulder = Line(B, C, kind="seam", name="shoulder")

        # Armhole curve (approx)
        ah_ctrl1 = Point(C.x + (D.x - C.x) * 0.25, C.y + (D.y - C.y) * 0.35)
        ah_ctrl2 = Point(C.x + (D.x - C.x) * 0.75, C.y + (D.y - C.y) * 0.75)
        armhole = Curve([C, ah_ctrl1, ah_ctrl2, D], kind="seam", name="back_armhole")

        side_upper = Line(D, E, kind="seam", name="side_seam_upper")
        side_lower = Line(E, F, kind="seam", name="side_seam_lower")
        hem = Line(F, G, kind="cut", name="hem")
        center = Line(G, A, kind="fold", name="center_back_fold")

        grain = Line(Point(2, 5), Point(2, p.back_length - 5), kind="grainline")

        piece = PatternPiece(
            name="Dos (Back)",
            code="B",
            quantity=1,
            mirrored=False,
            seam_allowance_cm=p.seam_allowance,
            grainline=grain,
            outlines=[neck_curve, shoulder, armhole, side_upper, side_lower, hem, center],
            notches=[Point(D.x, D.y, "side_notch"), Point(C.x * 0.5 + B.x * 0.5, C.y * 0.5, "shoulder_notch")],
            labels=[{"text": "BACK", "x": half_chest * 0.3, "y": p.back_length * 0.4}],
            metadata={"half_chest_cm": half_chest, "length_cm": p.back_length},
        )
        return piece

    # ---------- FRONT ----------
    def _build_front(self) -> PatternPiece:
        p = self.params
        half_chest = (p.chest + p.ease_chest) / 4.0
        half_waist = (p.waist + p.ease_waist) / 4.0
        neck_w = p.neck_circ / 6.0
        neck_depth = 7.5  # deeper front neck

        A = Point(0, neck_depth, "CF_neck")           # center front at neck bottom
        B = Point(neck_w, 0, "neck_side")
        C = Point(neck_w + p.shoulder_width, p.shoulder_slope, "shoulder")
        D = Point(half_chest, p.armhole_depth, "armhole_side")
        E = Point(half_waist, p.front_length - 5, "waist_side")
        F = Point(half_chest * 0.95, p.front_length, "hem_side")
        G = Point(0, p.front_length, "CF_hem")
        H = Point(0, 0, "CF_top")  # for placket reference

        neck_ctrl = Point(neck_w * 0.4, neck_depth * 0.55)
        neck_curve = Curve([A, neck_ctrl, B], kind="seam", name="front_neck")
        shoulder = Line(B, C, kind="seam", name="shoulder")

        ah_ctrl1 = Point(C.x + (D.x - C.x) * 0.2, C.y + (D.y - C.y) * 0.4)
        ah_ctrl2 = Point(C.x + (D.x - C.x) * 0.7, C.y + (D.y - C.y) * 0.85)
        armhole = Curve([C, ah_ctrl1, ah_ctrl2, D], kind="seam", name="front_armhole")

        side_upper = Line(D, E, kind="seam", name="side_seam_upper")
        side_lower = Line(E, F, kind="seam", name="side_seam_lower")
        hem = Line(F, G, kind="cut", name="hem")
        center = Line(G, A, kind="cut", name="center_front")  # opening / placket line

        grain = Line(Point(2, neck_depth + 3), Point(2, p.front_length - 5), kind="grainline")

        piece = PatternPiece(
            name="Devant (Front)",
            code="F",
            quantity=1,
            mirrored=True,  # cut 2 or cut on fold depending on design
            seam_allowance_cm=p.seam_allowance,
            grainline=grain,
            outlines=[neck_curve, shoulder, armhole, side_upper, side_lower, hem, center],
            notches=[Point(D.x, D.y, "side_notch")],
            labels=[{"text": "FRONT", "x": half_chest * 0.3, "y": p.front_length * 0.45}],
            metadata={"half_chest_cm": half_chest, "length_cm": p.front_length, "neck_depth_cm": neck_depth},
        )
        return piece

    # ---------- SLEEVE ----------
    def _build_sleeve(self) -> PatternPiece:
        p = self.params
        # Simplified sleeve: width from arm circ + ease, cap height from armhole depth ratio
        sleeve_width = (p.arm_circ + 6.0) / 2.0   # half width at bicep
        wrist_half = (p.wrist_circ + 3.0) / 2.0
        cap_height = p.armhole_depth * 0.55
        under_length = p.sleeve_length - cap_height

        # Origin at cap top center
        T = Point(0, 0, "cap_top")
        # Cap curves left/right
        L_cap = Point(-sleeve_width, cap_height, "cap_left")
        R_cap = Point(sleeve_width, cap_height, "cap_right")
        L_wrist = Point(-wrist_half, p.sleeve_length, "wrist_left")
        R_wrist = Point(wrist_half, p.sleeve_length, "wrist_right")

        # Cap curve (approximate)
        left_ctrl = Point(-sleeve_width * 0.55, cap_height * 0.35)
        right_ctrl = Point(sleeve_width * 0.55, cap_height * 0.35)
        left_cap = Curve([T, left_ctrl, L_cap], kind="seam", name="sleeve_cap_left")
        right_cap = Curve([T, right_ctrl, R_cap], kind="seam", name="sleeve_cap_right")

        under_l = Line(L_cap, L_wrist, kind="seam", name="under_sleeve_left")
        under_r = Line(R_cap, R_wrist, kind="seam", name="under_sleeve_right")
        wrist = Line(L_wrist, R_wrist, kind="cut", name="wrist")

        grain = Line(Point(0, 2), Point(0, p.sleeve_length - 2), kind="grainline")

        piece = PatternPiece(
            name="Manche (Sleeve)",
            code="S",
            quantity=2,
            mirrored=False,
            seam_allowance_cm=p.seam_allowance,
            grainline=grain,
            outlines=[left_cap, right_cap, under_l, under_r, wrist],
            notches=[Point(0, 0, "cap_notch"), Point(L_cap.x, L_cap.y, "bicep_notch")],
            labels=[{"text": "SLEEVE", "x": -2, "y": p.sleeve_length * 0.5}],
            metadata={
                "sleeve_length_cm": p.sleeve_length,
                "cap_height_cm": cap_height,
                "bicep_half_cm": sleeve_width,
            },
        )
        return piece
