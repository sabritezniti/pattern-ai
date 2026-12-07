"""
Phase 5 — Precise Grading Engine
No uniform scaling. Each body measurement influences specific geometry
with explicit factors (industrial-style grade rules).

Base block is generated at a reference size; graded block is derived
by applying deltas to construction points / parameters, then regenerating.
"""
from __future__ import annotations
from dataclasses import dataclass, field, asdict
from typing import Dict, Any, Optional, List, Tuple
from .shirt_basic import ShirtParameters, BasicShirtPattern
from .geometry import PatternDocument


# Reference (base) size used as grade zero — typical men's medium block
REFERENCE_BODY: Dict[str, float] = {
    "chest": 100.0,
    "waist": 88.0,
    "hips": 100.0,
    "shoulders": 15.5,       # one shoulder width
    "across_back": 40.0,
    "back_length": 76.0,
    "front_length": 73.0,
    "arm_length": 63.0,
    "arm_circumference": 34.0,
    "wrist": 22.0,
    "neck": 40.0,
    "height": 175.0,
}


@dataclass
class GradeRule:
    """
    How one body measurement delta affects one pattern parameter.
    factor: portion of the body delta applied to the parameter.
    Example: chest +4 cm on body → pattern chest param +4 * 1.0 (full),
             or shoulder might get a smaller share of chest change.
    """
    body_key: str
    param_key: str
    factor: float = 1.0
    min_delta: Optional[float] = None
    max_delta: Optional[float] = None
    notes: str = ""


# Default industrial-inspired rules for basic shirt (precise, not uniform)
DEFAULT_GRADE_RULES: List[GradeRule] = [
    # Horizontal girths → pattern girth parameters
    GradeRule("chest", "chest", 1.0, notes="Full chest delta to pattern chest"),
    GradeRule("waist", "waist", 1.0),
    GradeRule("hips", "hips", 0.5, notes="Shirt hangs; partial hip influence"),

    # Widths
    GradeRule("shoulders", "shoulder_width", 1.0),
    GradeRule("across_back", "across_back", 1.0),
    GradeRule("neck", "neck_circ", 1.0),

    # Lengths
    GradeRule("back_length", "back_length", 1.0),
    GradeRule("front_length", "front_length", 1.0),
    GradeRule("arm_length", "sleeve_length", 1.0),

    # Arm
    GradeRule("arm_circumference", "arm_circ", 1.0),
    GradeRule("wrist", "wrist_circ", 1.0),

    # Secondary couplings (precise, small factors — not uniform scale)
    GradeRule("chest", "across_back", 0.25, notes="Back width tracks part of chest"),
    GradeRule("chest", "shoulder_width", 0.15, notes="Shoulder grows slightly with chest"),
    GradeRule("chest", "armhole_depth", 0.20, notes="Armhole deepens slightly with chest"),
    GradeRule("height", "back_length", 0.35, notes="Taller → longer back proportionally"),
    GradeRule("height", "front_length", 0.35),
    GradeRule("height", "sleeve_length", 0.20),
]


@dataclass
class GradeResult:
    body_profile_name: str
    body_measurements: Dict[str, float]
    reference_body: Dict[str, float]
    deltas: Dict[str, float]
    base_parameters: Dict[str, Any]
    graded_parameters: Dict[str, Any]
    applied_rules: List[Dict[str, Any]]
    pattern: Optional[PatternDocument] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "body_profile_name": self.body_profile_name,
            "body_measurements": self.body_measurements,
            "reference_body": self.reference_body,
            "deltas": {k: round(v, 3) for k, v in self.deltas.items()},
            "base_parameters": self.base_parameters,
            "graded_parameters": self.graded_parameters,
            "applied_rules": self.applied_rules,
            "pattern": self.pattern.to_dict() if self.pattern else None,
            "comparison": self._comparison(),
        }

    def _comparison(self) -> List[Dict[str, Any]]:
        keys = [
            "chest", "waist", "back_length", "front_length",
            "shoulder_width", "sleeve_length", "arm_circ", "neck_circ",
            "armhole_depth", "ease_chest", "ease_waist",
        ]
        rows = []
        for k in keys:
            b = self.base_parameters.get(k)
            g = self.graded_parameters.get(k)
            if b is None or g is None:
                continue
            try:
                b_f, g_f = float(b), float(g)
                rows.append({
                    "parameter": k,
                    "base": round(b_f, 2),
                    "graded": round(g_f, 2),
                    "delta": round(g_f - b_f, 2),
                })
            except (TypeError, ValueError):
                pass
        return rows


class GradingEngine:
    """
    Applies measurement deltas to ShirtParameters using explicit rules.
    Then regenerates the pattern — geometry stays consistent with Phase 4 engine.
    """

    def __init__(
        self,
        rules: Optional[List[GradeRule]] = None,
        reference_body: Optional[Dict[str, float]] = None,
    ):
        self.rules = rules or list(DEFAULT_GRADE_RULES)
        self.reference_body = dict(reference_body or REFERENCE_BODY)

    def compute_deltas(self, body: Dict[str, float]) -> Dict[str, float]:
        deltas = {}
        for key, ref_val in self.reference_body.items():
            if key in body and body[key] is not None:
                try:
                    deltas[key] = float(body[key]) - float(ref_val)
                except (TypeError, ValueError):
                    pass
        return deltas

    def grade_parameters(
        self,
        body: Dict[str, float],
        base_params: Optional[ShirtParameters] = None,
        ease_chest: Optional[float] = None,
        ease_waist: Optional[float] = None,
        fit: str = "regular",
    ) -> Tuple[ShirtParameters, List[Dict[str, Any]], Dict[str, float]]:
        """
        Returns (graded ShirtParameters, list of applied rule traces, deltas).
        """
        base = base_params or ShirtParameters()
        base.fit = fit
        base.apply_fit_preset()
        if ease_chest is not None:
            base.ease_chest = ease_chest
        if ease_waist is not None:
            base.ease_waist = ease_waist

        # Start graded from base copy
        graded = ShirtParameters(**base.to_dict())
        deltas = self.compute_deltas(body)
        applied = []

        # Map body keys to param attributes that exist on ShirtParameters
        param_attrs = set(graded.to_dict().keys())

        for rule in self.rules:
            if rule.body_key not in deltas:
                continue
            if rule.param_key not in param_attrs:
                continue
            delta = deltas[rule.body_key]
            change = delta * rule.factor
            if rule.min_delta is not None:
                change = max(change, rule.min_delta)
            if rule.max_delta is not None:
                change = min(change, rule.max_delta)

            old_val = getattr(graded, rule.param_key)
            if not isinstance(old_val, (int, float)):
                continue
            new_val = float(old_val) + change
            # Safety clamps for pattern sanity
            new_val = self._clamp_param(rule.param_key, new_val)
            setattr(graded, rule.param_key, new_val)
            applied.append({
                "body_key": rule.body_key,
                "param_key": rule.param_key,
                "body_delta": round(delta, 3),
                "factor": rule.factor,
                "param_change": round(change, 3),
                "old": round(float(old_val), 3),
                "new": round(new_val, 3),
                "notes": rule.notes,
            })

        # Ease stays independent unless user overrides (already on base)
        graded.ease_chest = base.ease_chest
        graded.ease_waist = base.ease_waist
        graded.fit = base.fit

        return graded, applied, deltas

    def _clamp_param(self, key: str, value: float) -> float:
        clamps = {
            "chest": (70, 160),
            "waist": (55, 150),
            "hips": (70, 160),
            "back_length": (45, 120),
            "front_length": (45, 120),
            "shoulder_width": (8, 26),
            "across_back": (28, 55),
            "neck_circ": (28, 55),
            "sleeve_length": (35, 90),
            "arm_circ": (20, 55),
            "wrist_circ": (14, 40),
            "armhole_depth": (14, 36),
            "shoulder_slope": (1.0, 8.0),
        }
        if key in clamps:
            lo, hi = clamps[key]
            return max(lo, min(hi, value))
        return value

    def grade_and_generate(
        self,
        body: Dict[str, float],
        profile_name: str = "Custom",
        fit: str = "regular",
        ease_chest: Optional[float] = None,
        ease_waist: Optional[float] = None,
    ) -> GradeResult:
        base = ShirtParameters()
        base.fit = fit
        base.apply_fit_preset()
        if ease_chest is not None:
            base.ease_chest = ease_chest
        if ease_waist is not None:
            base.ease_waist = ease_waist

        graded_params, applied, deltas = self.grade_parameters(
            body, base_params=base, ease_chest=ease_chest, ease_waist=ease_waist, fit=fit
        )
        pattern = BasicShirtPattern(graded_params).generate()

        return GradeResult(
            body_profile_name=profile_name,
            body_measurements=dict(body),
            reference_body=dict(self.reference_body),
            deltas=deltas,
            base_parameters=base.to_dict(),
            graded_parameters=graded_params.to_dict(),
            applied_rules=applied,
            pattern=pattern,
        )


def body_from_profile_measurements(measurements: Dict[str, Any]) -> Dict[str, float]:
    """
    Normalize BodyProfile.measurements keys to grading body keys.
    Accepts both French-style and English keys from the UI.
    """
    aliases = {
        "chest": "chest",
        "tour_de_poitrine": "chest",
        "poitrine": "chest",
        "waist": "waist",
        "tour_de_taille": "waist",
        "taille": "waist",
        "hips": "hips",
        "tour_de_hanches": "hips",
        "hanches": "hips",
        "shoulders": "shoulders",
        "largeur_des_epaules": "shoulders",
        "shoulder_width": "shoulders",
        "across_back": "across_back",
        "back_length": "back_length",
        "longueur_du_dos": "back_length",
        "front_length": "front_length",
        "longueur_devant": "front_length",
        "arm_length": "arm_length",
        "longueur_des_bras": "arm_length",
        "sleeve_length": "arm_length",
        "arm_circumference": "arm_circumference",
        "tour_de_bras": "arm_circumference",
        "arm_circ": "arm_circumference",
        "wrist": "wrist",
        "tour_de_poignet": "wrist",
        "neck": "neck",
        "tour_de_cou": "neck",
        "neck_circ": "neck",
        "height": "height",
        "hauteur": "height",
    }
    out: Dict[str, float] = {}
    for k, v in (measurements or {}).items():
        key = aliases.get(str(k).lower().strip())
        if key is None:
            continue
        try:
            out[key] = float(v)
        except (TypeError, ValueError):
            pass
    return out
