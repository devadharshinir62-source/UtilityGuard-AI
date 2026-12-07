from enum import Enum
from typing import List, Optional, Literal
from pydantic import BaseModel, Field, field_validator

# ----------------------------------------------------------------------
# Core enumerations and data structures – defined first to avoid forward refs
# ----------------------------------------------------------------------
class EquipmentType(str, Enum):
    AIR_COMPRESSOR = "Air Compressor"
    VRV_UNIT = "VRV Unit"
    CHILLER = "Chiller"

class SupportedLanguage(str, Enum):
    ENGLISH = "English"
    TAMIL = "Tamil"
    HINDI = "Hindi"

class ActionType(str, Enum):
    ASK_QUESTION = "ask_question"
    DIAGNOSE = "diagnose"
    ESCALATE = "escalate"

class Slot(str, Enum):
    MANUFACTURER = "manufacturer"
    MODEL = "model"
    ERROR_CODE = "error_code"
    SYMPTOMS = "symptoms"
    START_TIME = "start_time"
    FREQUENCY = "frequency"
    OPERATING_CONDITIONS = "operating_conditions"
    RECENT_MAINTENANCE = "recent_maintenance"
    USER_ATTEMPTS = "user_attempts"

class Likelihood(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"

class SafeCheck(BaseModel):
    instruction: str = Field(..., description="Operator‑safe check.")
    reason: str = Field(..., description="Why this check matters.")
    source_ids: List[int] = Field(default_factory=list, description="Evidence source IDs.")

class PossibleCause(BaseModel):
    description: str = Field(..., description="Potential root‑cause description.")
    likelihood: Likelihood = Field(..., description="Estimated likelihood.")
    source_ids: List[int] = Field(default_factory=list, description="Indices of evidence sources.")

class TechnicianNotes(BaseModel):
    inspect_items: Optional[str] = Field(None, description="Items the technician should look at.")
    manual_references: Optional[str] = Field(None, description="References to manuals, drawings or URLs.")

class SourceDetail(BaseModel):
    title: str = Field(..., description="Human‑readable title of the source.")
    url: str = Field(..., description="Full URL to the source document.")
    domain: Optional[str] = Field(None, description="Domain name, e.g. 'example.com'.")
    source_class: Optional[Literal["manufacturer", "general", "unverified"]] = Field(
        None, description="Classification such as 'manufacturer', 'general', 'unverified'."
    )

class TechnicianHandoff(BaseModel):
    equipment_type: str
    equipment_model: Optional[str] = None
    error_code: Optional[str] = None
    symptoms: List[str] = Field(default_factory=list)
    unknown_fields: List[str] = Field(default_factory=list)
    operating_conditions: Optional[str] = None
    attempted_actions: List[str] = Field(default_factory=list)
    reported_hazard: Optional[str] = None
    raw_message: Optional[str] = None
    likely_causes: List[str] = Field(default_factory=list)
    inspect_items: Optional[str] = None
    manual_references: Optional[str] = None
    sources: List[SourceDetail] = Field(default_factory=list)

# ----------------------------------------------------------------------
# Collected information model – unchanged from original but kept here for order
# ----------------------------------------------------------------------
class CollectedInfo(BaseModel):
    equipment_model: Optional[str] = Field(
        default=None, description="Model number or series of the equipment"
    )
    error_code: Optional[str] = Field(
        default=None, description="Error code or alarm displayed on the unit"
    )
    symptoms: List[str] = Field(
        default_factory=list, description="Observed issues, noises, temperatures, pressures, etc."
    )
    operating_conditions: Optional[str] = Field(
        default=None, description="Ambient temp, load, runtime hours, maintenance status"
    )
    unknown_fields: List[str] = Field(
        default_factory=list, description="Fields that the user explicitly stated they do not know"
    )

# ----------------------------------------------------------------------
# LLMResponse – original fields plus additive optional fields (no free‑form objects)
# ----------------------------------------------------------------------
class LLMResponse(BaseModel):
    action: ActionType = Field(
        ..., description="The next action: ask_question, diagnose, or escalate"
    )
    question: Optional[str] = Field(
        default=None, description="The single next question to ask the user, if action is ask_question"
    )
    collected_info: CollectedInfo = Field(
        default_factory=CollectedInfo, description="Structured info gathered so far"
    )
    confidence: float = Field(
        default=0.0, ge=0.0, le=1.0, description="Confidence score from 0.0 to 1.0"
    )
    possible_causes: List[str] = Field(
        default_factory=list, description="Potential root causes identified"
    )
    troubleshooting_steps: List[str] = Field(
        default_factory=list, description="Step‑by‑step resolution or diagnostic steps"
    )
    safety_warning: Optional[str] = Field(
        default=None, description="Crucial safety warnings for the user"
    )
    escalation_reason: Optional[str] = Field(
        default=None, description="Reason for escalation if action is escalate"
    )
    sources: List[str] = Field(
        default_factory=list, description="Approved technical manual citations (when RAG is active)"
    )
    evidence_summary: Optional[str] = Field(
        default=None,
        description=(
            "Summary of what technical evidence was found "
            "and how it applies to this equipment and issue. "
            "Null when no search was performed."
        ),
    )
    evidence_gaps: List[str] = Field(
        default_factory=list,
        description=(
            "Specific information that is missing or could not "
            "be verified. Helps the technician understand what "
            "additional information would improve the diagnosis."
        ),
    )
    # ------------------- additive fields (optional) -------------------
    safe_checks: List[SafeCheck] = Field(
        default_factory=list,
        description="Operator‑safe steps that the model recommends."
    )
    escalation_triggers: List[str] = Field(
        default_factory=list,
        description="Situations in which the user should stop and contact a qualified technician."
    )
    asking_slot: Optional[Slot] = Field(
        None, description="If the model needs more information, the slot it is asking for."
    )
    technician_notes: Optional[TechnicianNotes] = Field(
        None, description="Optional free‑text notes for the on‑site technician."
    )
    cause_assessments: List[PossibleCause] = Field(
        default_factory=list,
        description="Typed cause assessments with likelihood and source IDs."
    )

# ----------------------------------------------------------------------
# API‑side extensions – contain evidence_label (never sent to Gemini)
# ----------------------------------------------------------------------
class APISafeCheck(SafeCheck):
    evidence_label: Literal["manufacturer", "general", "unverified"] = "unverified"

class APIPossibleCause(PossibleCause):
    evidence_label: Literal["manufacturer", "general", "unverified"] = "unverified"

class GuidanceBasis(str, Enum):
    MANUFACTURER = "manufacturer"
    GENERAL = "general"
    UNVERIFIED = "unverified"

class FinalStatus(str, Enum):
    RESOLVED = "resolved"
    ESCALATED = "escalated"
    UNRESOLVED = "unresolved"

class ApiResponse(LLMResponse):
    guidance_basis: GuidanceBasis = GuidanceBasis.UNVERIFIED
    final_status: FinalStatus = FinalStatus.UNRESOLVED
    technician_handoff: Optional[TechnicianHandoff] = None
    sources_detail: List[SourceDetail] = Field(default_factory=list)
    # API‑side lists that carry evidence labels
    safe_checks: List[APISafeCheck] = Field(default_factory=list)
    cause_assessments: List[APIPossibleCause] = Field(default_factory=list)

# ----------------------------------------------------------------------
# Request / response payloads used by the FastAPI endpoints
# ----------------------------------------------------------------------
class StartRequest(BaseModel):
    equipment_type: EquipmentType
    language: Optional[SupportedLanguage] = SupportedLanguage.ENGLISH

class StartResponse(BaseModel):
    session_id: str
    response: ApiResponse

    @field_validator("response", mode="before")
    def convert_response(cls, v):
        if isinstance(v, LLMResponse):
            return ApiResponse.model_validate(v.model_dump())
        return v

class ChatRequest(BaseModel):
    session_id: str
    message: str

class ChatResponse(BaseModel):
    session_id: str
    response: ApiResponse

    @field_validator("response", mode="before")
    def convert_response(cls, v):
        if isinstance(v, LLMResponse):
            return ApiResponse.model_validate(v.model_dump())
        return v

# ----------------------------------------------------------------------
# Helper to convert a raw LLMResponse into the API response, filling server fields
# ----------------------------------------------------------------------
def to_api_response(llm_response: LLMResponse, session) -> ApiResponse:
    """Wrap *llm_response* into an ApiResponse, copying any stored hand‑off.
    The *session* argument is the SessionState instance.
    """
    api = ApiResponse.model_validate(llm_response.model_dump())
    if getattr(session, "technician_handoff", None):
        api.technician_handoff = session.technician_handoff
    return api

# Compatibility alias – LLMResponse is also known as ModelOutput for Gemini.
ModelOutput = LLMResponse
