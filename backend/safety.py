import re
import os
from typing import Tuple, List
from backend.schemas import TechnicianHandoff

# Fixed safety warning message (constant)
FIXED_SAFETY_MESSAGE = (
    "Keep away from the equipment. Do not inspect, operate or try to repair it. "
    "Follow your site's emergency procedure and contact maintenance or safety personnel immediately."
)

# Site emergency contact (optional)
SITE_EMERGENCY_CONTACT = os.getenv("SITE_EMERGENCY_CONTACT", "")

# Helper to normalize text: lowercase, replace non-alphanumeric (except space) with space, collapse whitespace
def _normalize(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^a-z0-9 ]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text

# Compile single-pattern hazard regexes (IGNORECASE not needed after normalization but kept for safety)
_SINGLE_PATTERNS: List[Tuple[re.Pattern, str]] = [
    (re.compile(r"\bsmok(?:e|es|ed|ing|y)\b", re.IGNORECASE), "smoke hazard"),
    (re.compile(r"\b(?:smoak|smokin)\b", re.IGNORECASE), "smoke hazard"),
    (re.compile(r"\b(?:burn|burns|burnt|burned|burning)\b", re.IGNORECASE), "burn hazard"),
    (re.compile(r"\b(?:fire|fires|flame|flames|flaming)\b", re.IGNORECASE), "fire hazard"),
    (re.compile(r"\bspark(?:s|ed|ing)?\b", re.IGNORECASE), "spark hazard"),
    (re.compile(r"\bsparkin\b", re.IGNORECASE), "spark hazard"),
    (re.compile(r"\barc(?:s|ed|ing)?\b", re.IGNORECASE), "arc hazard"),
    (re.compile(r"\b(?:shock|shocks|shocked|shok)\b", re.IGNORECASE), "shock hazard"),
    (re.compile(r"\belectrocut\w*\b", re.IGNORECASE), "electrocution hazard"),
    (re.compile(r"\btingl\w*\b", re.IGNORECASE), "tingling hazard"),
    (re.compile(r"\bshort ?circuit\w*\b", re.IGNORECASE), "short circuit hazard"),
    (re.compile(r"\b(?:explo\w+|blast|burst|bursting|rupture\w*|bang|boom)\b", re.IGNORECASE), "explosion hazard"),
    (re.compile(r"\b(?:melt|melts|melted|melting|molten)\b", re.IGNORECASE), "melting hazard"),
    (re.compile(r"\b(?:relief|safety)\s+valve\b.*?\b(?:blow\w*|vent\w*|releas\w*|pop\w*|hiss\w*)\b", re.IGNORECASE), "high pressure release hazard"),
    (re.compile(r"\b(?:exposed|unguarded)\s+(?:rotating|moving|fan|pump|belt|coupling)\b", re.IGNORECASE), "rotating machinery hazard"),
    (re.compile(r"\b(?:scalding|steam\s+leak\w*|pressurized\s+(?:water|line)\s+leak\w*)\b", re.IGNORECASE), "pressurized hot water hazard"),
]

# Co-occurrence rule definitions
_CO_OCCURRENCE_RULES: List[Tuple[List[str], List[str]]] = [
    (["unusual", "strange", "chemical", "plastic", "rubber", "electrical", "weird"],
     ["smell", "smells", "odour", "odor", "stench"]),
    (["gas"], ["smell", "smells", "leak", "leaks", "leaking", "odour", "odor"]),
    (["refrigerant", "freon", "r134a", "r410a", "r407c", "r22"],
     ["smell", "smells", "leak", "leaks", "leaking", "odur", "odour", "odor", "hiss", "hisses", "hissing", "spray", "sprays", "spraying"]),
    (["oil"], ["leak", "leaks", "leaking", "spray", "sprays", "spraying", "sprayed"]),
    (["air"], ["hiss", "hisses", "hissing", "leak", "leaks", "leaking"]),
    (["hot water", "pressurized water", "condenser water", "chilled water", "steam"],
     ["spray\\w*", "gush\\w*", "jet\\w*", "burst\\w*", "ruptur\\w*"]),
    (["hot water", "boiling water", "steam"],
     ["leak\\w*", "escap\\w*", "hiss\\w*"]),
    (["tank", "vessel", "receiver", "evaporator", "condenser", "header", "pipe"],
     ["bulg\\w*", "crack\\w*", "damag\\w*", "deform\\w*", "ruptur\\w*"]),
    (["casing", "body", "motor"], ["hot", "overheat\\w*"]),
    (["live", "exposed", "bare", "damaged"],
     ["wire\\w*", "wiring", "cable\\w*", "busbar\\w*", "terminal\\w*"]),
    (["panel", "enclosure", "cabinet", "starter", "contactor"],
     ["spark\\w*", "arc\\w*", "smok\\w*", "burn\\w*", "hot", "overheat\\w*", "melt\\w*"]),
    (["fan", "impeller", "blade\\w*", "coupling", "pump"],
     ["shatter\\w*", "flying", "detached"]),
    (["trip", "trips", "tripped", "tripping"], ["again", "repeated\\w*", "keeps", "keep", "breaker", "mcb", "mccb", "overload"]),
]

def _matches_cooccurrence(normalised: str, parts: Tuple[List[str], List[str]]) -> bool:
    left, right = parts
    left_pat = "|".join(left)
    right_pat = "|".join(right)
    return bool(re.search(left_pat, normalised)) and bool(re.search(right_pat, normalised))

def detect_hazard(message: str) -> Tuple[bool, str]:
    """Return (True, reason) if any hazard is detected, otherwise (False, "")."""
    norm = _normalize(message)
    for pat, reason in _SINGLE_PATTERNS:
        if pat.search(norm):
            return True, reason
    for rule in _CO_OCCURRENCE_RULES:
        if _matches_cooccurrence(norm, rule):
            return True, "co-occurrence hazard"
    return False, ""

def build_technician_handoff(session, raw_message: str, hazard_reason: str) -> TechnicianHandoff:
    """Construct a TechnicianHandoff from the session's CollectedInfo and additional fields."""
    ci = session.collected_info
    handoff = TechnicianHandoff(
        equipment_type=session.equipment_type.value,
        equipment_model=ci.equipment_model,
        error_code=ci.error_code,
        symptoms=ci.symptoms,
        operating_conditions=ci.operating_conditions,
        attempted_actions=session.question_count,
        reported_hazard=hazard_reason,
        raw_message=raw_message,
    )
    return handoff

def get_full_safety_message() -> str:
    msg = FIXED_SAFETY_MESSAGE
    if SITE_EMERGENCY_CONTACT:
        msg = f"{msg} Site emergency contact: {SITE_EMERGENCY_CONTACT}"
    return msg
