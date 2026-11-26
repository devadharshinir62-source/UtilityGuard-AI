
import re
import uuid
from typing import Dict, List, Optional

from pydantic import BaseModel, Field

from backend.schemas import (
    EquipmentType,
    CollectedInfo,
    ActionType,
    LLMResponse,
)


def is_error_code_duplicate(symptom: str, error_code: Optional[str]) -> bool:
    """Check if a symptom string is merely duplicating or identifying the error code."""
    if not error_code or not symptom:
        return False
    s_norm = symptom.strip().lower()
    e_norm = error_code.strip().lower()
    if not e_norm:
        return False
    if s_norm == e_norm:
        return True
    pattern = rf"^(?:(?:the\s+)?(?:control\s+panel\s+)?(?:displays\s+|shows\s+)?)?(?:error|fault|alarm|code)?[\s:–-]*(?:code[\s:–-]*)?{re.escape(e_norm)}$"
    return bool(re.match(pattern, s_norm, re.IGNORECASE))


class SessionState(BaseModel):
    session_id: str
    equipment_type: EquipmentType
    collected_info: CollectedInfo = Field(default_factory=CollectedInfo)
    messages: List[Dict[str, str]] = Field(default_factory=list)
    question_count: int = 0
    last_searched_error: Optional[str] = None
    last_search_key: Optional[str] = None
    extracted_content: Dict[str, str] = Field(default_factory=dict)


class SessionManager:
    def __init__(self):
        self._sessions: Dict[str, SessionState] = {}

    def create_session(self, equipment_type: EquipmentType) -> SessionState:
        session_id = str(uuid.uuid4())
        session = SessionState(
            session_id=session_id,
            equipment_type=equipment_type,
        )
        self._sessions[session_id] = session
        return session

    def get_session(self, session_id: str) -> Optional[SessionState]:
        return self._sessions.get(session_id)

    def merge_collected_info(
        self,
        current: CollectedInfo,
        incoming: CollectedInfo,
    ) -> CollectedInfo:

        equipment_model = incoming.equipment_model or current.equipment_model
        error_code = incoming.error_code or current.error_code
        operating_conditions = (
            incoming.operating_conditions or current.operating_conditions
        )

        seen_symptoms = set()
        merged_symptoms = []

        for symptom in current.symptoms + incoming.symptoms:
            clean = symptom.strip()
            if not clean:
                continue
            if is_error_code_duplicate(clean, error_code):
                continue
            if clean.lower() not in seen_symptoms:
                seen_symptoms.add(clean.lower())
                merged_symptoms.append(clean)

        seen_unknowns = set()
        merged_unknowns = []

        for field in current.unknown_fields + incoming.unknown_fields:
            clean = field.strip()
            if clean and clean.lower() not in seen_unknowns:
                seen_unknowns.add(clean.lower())
                merged_unknowns.append(clean)

        return CollectedInfo(
            equipment_model=equipment_model,
            error_code=error_code,
            symptoms=merged_symptoms,
            operating_conditions=operating_conditions,
            unknown_fields=merged_unknowns,
        )

    def update_session_with_response(
        self,
        session: SessionState,
        response: LLMResponse,
    ) -> LLMResponse:

        session.collected_info = self.merge_collected_info(
            session.collected_info,
            response.collected_info,
        )
        response.collected_info = session.collected_info

        # Do not escalate solely because manufacturer/model or
        # matching documentation is unavailable.
        reason_text = (
            response.escalation_reason or ""
        ).lower()

        missing_information_only = (
            response.action == ActionType.ESCALATE
            and "manufacturer" in reason_text
            and "model" in reason_text
            and any(
                word in reason_text
                for word in ("unknown", "unavailable", "insufficient")
            )
        )

        hazard_terms = (
            "smoke",
            "burning smell",
            "electrical hazard",
            "refrigerant leak",
            "unusual pressure",
            "pressure hazard",
        )

        explicit_hazard = any(
            term in reason_text for term in hazard_terms
        )

        if missing_information_only and not explicit_hazard:
            response.action = ActionType.ASK_QUESTION
            response.question = (
                "Apart from error code E-204, are you noticing "
                "any unusual sounds, vibrations, temperature changes, "
                "or other symptoms?"
            )
            response.escalation_reason = None

        # Low-confidence diagnosis must be escalated.
        if (
            response.action == ActionType.DIAGNOSE
            and response.confidence < 0.6
        ):
            response.action = ActionType.ESCALATE
            response.question = None
            reason = (
                f"Diagnosis confidence ({response.confidence:.2f}) "
                "is below the required threshold (0.60)."
            )
            response.escalation_reason = (
                f"{response.escalation_reason} | {reason}"
                if response.escalation_reason
                else reason
            )

        if response.action == ActionType.ASK_QUESTION:
            session.question_count += 1

            if session.question_count >= 8:
                response.action = ActionType.ESCALATE
                response.question = None
                response.escalation_reason = (
                    "Maximum question limit (8) reached without "
                    "a definitive diagnosis."
                )

        return response


session_manager = SessionManager()


