"""
Phase 6 — AI Garment Recognition (assistant layer)

Principles (from master spec):
- AI suggests and classifies; geometry engine does real measurements/patterns.
- Never invent dimensions or internal construction not present in data.
- Every attribute has a status: confirmed | probable | to_confirm | unknown
- User can override every suggestion.
- Optional LLM provider (e.g. Ollama) can be plugged later; default is
  deterministic heuristics + Knowledge Base matching (precise, offline).
"""
from __future__ import annotations
from dataclasses import dataclass, field, asdict
from typing import Dict, Any, List, Optional, Tuple
from pathlib import Path
from collections import Counter
import json

try:
    from PIL import Image, ImageStat, ImageFilter
    HAS_PIL = True
except ImportError:
    HAS_PIL = False


STATUSES = ("confirmed", "probable", "to_confirm", "unknown")


@dataclass
class AttributeGuess:
    key: str
    value: Any
    status: str = "to_confirm"  # confirmed | probable | to_confirm | unknown
    confidence: float = 0.0     # 0..1 informational only
    source: str = "heuristic"   # heuristic | user | kb | llm
    notes: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class RecognitionResult:
    image_id: Optional[int] = None
    attributes: List[AttributeGuess] = field(default_factory=list)
    missing_requests: List[str] = field(default_factory=list)
    similar_model_ids: List[int] = field(default_factory=list)
    similar_scores: List[float] = field(default_factory=list)
    raw_hints: Dict[str, Any] = field(default_factory=dict)
    provider: str = "heuristic_v1"

    def to_dict(self) -> dict:
        return {
            "image_id": self.image_id,
            "provider": self.provider,
            "attributes": [a.to_dict() for a in self.attributes],
            "attributes_map": {a.key: a.to_dict() for a in self.attributes},
            "missing_requests": self.missing_requests,
            "similar_model_ids": self.similar_model_ids,
            "similar_scores": self.similar_scores,
            "raw_hints": self.raw_hints,
            "disclaimer": (
                "Suggestions only. No invented measurements or internal structure. "
                "Confirm or correct before using in pattern engine."
            ),
        }

    def get(self, key: str, default=None):
        for a in self.attributes:
            if a.key == key:
                return a.value
        return default


# ---------- Image heuristics (no neural net required) ----------

def _analyze_image_file(path: Path) -> Dict[str, Any]:
    """Lightweight visual hints from the image itself. Never returns garment measurements."""
    hints: Dict[str, Any] = {"exists": path.exists()}
    if not path.exists() or not HAS_PIL:
        hints["error"] = "file_missing_or_no_pillow"
        return hints

    try:
        with Image.open(path) as im:
            im = im.convert("RGB")
            w, h = im.size
            hints["width"] = w
            hints["height"] = h
            hints["aspect"] = round(w / h, 3) if h else None
            hints["orientation"] = "portrait" if h >= w else "landscape"

            # Color statistics
            stat = ImageStat.Stat(im)
            means = stat.mean  # R,G,B
            hints["mean_rgb"] = [round(x, 1) for x in means]
            brightness = sum(means) / 3.0
            hints["brightness"] = round(brightness, 1)
            # Simple saturation proxy
            mx, mn = max(means), min(means)
            hints["colorfulness"] = round(mx - mn, 1)

            # Edge density as proxy for detail/texture (not garment type certainty)
            gray = im.convert("L")
            edges = gray.filter(ImageFilter.FIND_EDGES)
            edge_stat = ImageStat.Stat(edges)
            hints["edge_density"] = round(edge_stat.mean[0], 2)

            # Dominant-ish brightness zones (top/mid/bottom thirds) — silhouette proxy
            thirds = []
            for i in range(3):
                box = (0, h * i // 3, w, h * (i + 1) // 3)
                crop = gray.crop(box)
                thirds.append(round(ImageStat.Stat(crop).mean[0], 1))
            hints["vertical_brightness"] = thirds

    except Exception as e:
        hints["error"] = str(e)
    return hints


def _guess_from_image_type_and_hints(
    image_type: Optional[str],
    hints: Dict[str, Any],
    filename: str = "",
) -> List[AttributeGuess]:
    """
    Deterministic suggestions. Low confidence unless strong signals.
    Does NOT output cm measurements.
    """
    attrs: List[AttributeGuess] = []
    fn = (filename or "").lower()
    itype = (image_type or "other").lower()

    # Category hints from filename / type labels (common workshop naming)
    category = None
    cat_status = "unknown"
    cat_conf = 0.0
    keywords = {
        "shirt": ["shirt", "chemise", "قميص", "camisa"],
        "pants": ["pant", "trousers", "pantalon", "بنطلون"],
        "dress": ["dress", "robe", "فستان"],
        "jacket": ["jacket", "veste", "جاكيت", "blazer"],
        "skirt": ["skirt", "jupe", "تنورة"],
    }
    for cat, keys in keywords.items():
        if any(k in fn for k in keys):
            category = cat
            cat_status = "probable"
            cat_conf = 0.55
            break

    if category is None and itype in ("front", "back", "mannequin"):
        # Cannot know category from view type alone
        category = None
        cat_status = "to_confirm"
        cat_conf = 0.1

    attrs.append(AttributeGuess(
        key="category",
        value=category or "unknown",
        status=cat_status if category else "to_confirm",
        confidence=cat_conf,
        source="heuristic",
        notes="From filename keywords if any; otherwise needs user confirm",
    ))

    # View / image role
    view_map = {
        "front": "front", "back": "back", "side": "side",
        "mannequin": "on_mannequin", "details": "detail",
        "collar": "collar_detail", "sleeve": "sleeve_detail",
        "pocket": "pocket_detail", "pattern_paper": "paper_pattern",
    }
    view_val = view_map.get(itype, itype)
    attrs.append(AttributeGuess(
        key="image_view",
        value=view_val,
        status="probable" if itype != "other" else "to_confirm",
        confidence=0.7 if itype != "other" else 0.3,
        source="user_or_upload_type",
    ))

    # Sleeve guess only if filename suggests
    sleeve = "unknown"
    sleeve_status = "unknown"
    if any(k in fn for k in ["long", "longue", "طويل"]):
        sleeve, sleeve_status = "long_sleeve", "probable"
    elif any(k in fn for k in ["short", "courte", "قصير"]):
        sleeve, sleeve_status = "short_sleeve", "probable"
    attrs.append(AttributeGuess("sleeve", sleeve, sleeve_status, 0.4 if sleeve != "unknown" else 0.0))

    # Collar
    collar = "unknown"
    collar_status = "unknown"
    if any(k in fn for k in ["collar", "col", "ياقة"]):
        collar, collar_status = "present_detail_shot", "probable"
    attrs.append(AttributeGuess("collar", collar, collar_status, 0.35 if collar != "unknown" else 0.0))

    # Closure
    attrs.append(AttributeGuess("closure", "unknown", "unknown", 0.0, notes="Needs user or clearer image"))

    # Fit — never invent
    attrs.append(AttributeGuess("fit", "unknown", "to_confirm", 0.0, notes="User or body/garment comparison"))

    # Visual quality flags (not garment structure)
    if hints.get("brightness") is not None:
        bright = hints["brightness"]
        quality = "ok"
        if bright < 40:
            quality = "dark"
        elif bright > 220:
            quality = "overexposed"
        attrs.append(AttributeGuess("image_quality", quality, "probable", 0.6, source="heuristic"))

    if hints.get("edge_density") is not None and hints["edge_density"] < 5:
        attrs.append(AttributeGuess(
            "detail_level", "low_edges", "probable", 0.45,
            notes="Image may be blurry or low contrast — more photos recommended",
        ))

    return attrs


def _missing_requests(attrs: List[AttributeGuess], image_type: Optional[str]) -> List[str]:
    reqs = []
    cat = next((a for a in attrs if a.key == "category"), None)
    if not cat or cat.value in (None, "unknown") or cat.status in ("unknown", "to_confirm"):
        reqs.append("Confirm garment category (shirt, pants, dress...)")
    if image_type not in ("front", "back"):
        reqs.append("Upload a clear front photo of the garment")
        reqs.append("Upload a clear back photo of the garment")
    sleeve = next((a for a in attrs if a.key == "sleeve"), None)
    if not sleeve or sleeve.status in ("unknown", "to_confirm"):
        reqs.append("Confirm sleeve type or upload sleeve detail photo")
    collar = next((a for a in attrs if a.key == "collar"), None)
    if not collar or collar.status in ("unknown", "to_confirm"):
        reqs.append("Confirm collar type or upload collar detail photo")
    reqs.append("Do not use AI output as measurements — enter body profile or known sizes")
    return reqs


# ---------- Knowledge Base similarity (attribute matching) ----------

def score_kb_model(model: Any, attrs: List[AttributeGuess]) -> float:
    """
    Simple precise matching against KB fields — not embedding magic.
    model: GarmentModelKB-like object with garment_type, category, name, description
    """
    score = 0.0
    weight_total = 0.0

    def add(w, ok):
        nonlocal score, weight_total
        weight_total += w
        if ok:
            score += w

    cat = next((a.value for a in attrs if a.key == "category"), None)
    gtype = (getattr(model, "garment_type", None) or "").lower()
    mcat = (getattr(model, "category", None) or "").lower()
    name = (getattr(model, "name", None) or "").lower()
    desc = (getattr(model, "description", None) or "").lower()

    if cat and cat != "unknown":
        add(3.0, cat in gtype or cat in name or cat in desc or cat in mcat)

    # token overlap on name
    for a in attrs:
        if a.key in ("sleeve", "collar", "closure") and a.value and a.value != "unknown":
            val = str(a.value).lower().replace("_", " ")
            add(1.0, val in name or val in desc or val in gtype)

    if weight_total <= 0:
        return 0.0
    return round(score / weight_total, 3)


def find_similar_models(session, attrs: List[AttributeGuess], limit: int = 5) -> Tuple[List[int], List[float]]:
    from app.models import GarmentModelKB
    from sqlmodel import select

    models = session.exec(select(GarmentModelKB)).all()
    scored = []
    for m in models:
        # Prefer validated / in_progress
        s = score_kb_model(m, attrs)
        if m.status == "validated":
            s += 0.15
        elif m.status == "rejected":
            s -= 0.2
        if s > 0:
            scored.append((m.id, s))
    scored.sort(key=lambda x: -x[1])
    top = scored[:limit]
    return [t[0] for t in top], [t[1] for t in top]


# ---------- Public API ----------

def recognize_image(
    session,
    file_path: Optional[Path],
    image_type: Optional[str] = None,
    filename: str = "",
    image_id: Optional[int] = None,
    user_hints: Optional[Dict[str, Any]] = None,
) -> RecognitionResult:
    hints = _analyze_image_file(file_path) if file_path else {}
    attrs = _guess_from_image_type_and_hints(image_type, hints, filename)

    # Apply user hints as confirmed overrides
    if user_hints:
        for k, v in user_hints.items():
            if v is None or v == "":
                continue
            # replace or append
            found = False
            for a in attrs:
                if a.key == k:
                    a.value = v
                    a.status = "confirmed"
                    a.confidence = 1.0
                    a.source = "user"
                    found = True
                    break
            if not found:
                attrs.append(AttributeGuess(k, v, "confirmed", 1.0, source="user"))

    missing = _missing_requests(attrs, image_type)
    sim_ids, sim_scores = find_similar_models(session, attrs)

    return RecognitionResult(
        image_id=image_id,
        attributes=attrs,
        missing_requests=missing,
        similar_model_ids=sim_ids,
        similar_scores=sim_scores,
        raw_hints={k: v for k, v in hints.items() if k != "error"},
        provider="heuristic_v1",
    )


# Optional Ollama hook (not required)
def try_ollama_enrich(result: RecognitionResult, prompt_context: str = "") -> RecognitionResult:
    """
    If Ollama is running at localhost:11434, optionally refine category text.
    Failure = no change. Never blocks the pipeline.
    """
    try:
        import urllib.request
        payload = json.dumps({
            "model": "llama3.2",
            "prompt": (
                "You classify garments. Reply with one JSON object keys: "
                "category, sleeve, collar, closure, fit. Use unknown if unsure. "
                "No measurements. Context: " + prompt_context
            ),
            "stream": False,
            "format": "json",
        }).encode()
        req = urllib.request.Request(
            "http://127.0.0.1:11434/api/generate",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode())
        text = data.get("response") or "{}"
        parsed = json.loads(text) if isinstance(text, str) else text
        if isinstance(parsed, dict):
            for k in ("category", "sleeve", "collar", "closure", "fit"):
                if k in parsed and parsed[k]:
                    val = parsed[k]
                    for a in result.attributes:
                        if a.key == k and a.source != "user":
                            a.value = val
                            a.status = "probable"
                            a.confidence = max(a.confidence, 0.5)
                            a.source = "llm_ollama"
            result.provider = "heuristic_v1+ollama"
    except Exception:
        pass  # Ollama optional
    return result
