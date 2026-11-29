
import re
import uuid
from typing import Dict, List, Optional

from pydantic import BaseModel, Field

from backend.schemas import (
    EquipmentType,
    CollectedInfo,
    ActionType,
    LLMResponse,
    SupportedLanguage,
)


def is_error_code_duplicate(
    symptom: str,
    error_code: Optional[str],
) -> bool:
    """Check whether a symptom merely repeats the error code."""

    if not error_code or not symptom:
        return False

    symptom_normalized = symptom.strip().lower()
    error_normalized = error_code.strip().lower()

    if not error_normalized:
        return False

    if symptom_normalized == error_normalized:
        return True

    pattern = (
        rf"^(?:(?:the\s+)?"
        rf"(?:control\s+panel\s+)?"
        rf"(?:displays\s+|shows\s+)?)?"
        rf"(?:error|fault|alarm|code)?"
        rf"[\s:–-]*"
        rf"(?:code[\s:–-]*)?"
        rf"{re.escape(error_normalized)}$"
    )

    return bool(
        re.match(pattern, symptom_normalized, re.IGNORECASE)
    )


class SessionState(BaseModel):
    session_id: str
    equipment_type: EquipmentType
    language: SupportedLanguage = SupportedLanguage.ENGLISH

    collected_info: CollectedInfo = Field(
        default_factory=CollectedInfo
    )

    messages: List[Dict[str, str]] = Field(
        default_factory=list
    )

    question_count: int = 0

    last_searched_error: Optional[str] = None
    last_search_key: Optional[str] = None

    extracted_content: Dict[str, str] = Field(
        default_factory=dict
    )

    escalated: bool = False
    escalated_response: Optional[LLMResponse] = None


class SessionManager:
    def __init__(self):
        self._sessions: Dict[str, SessionState] = {}

    def create_session(
        self,
        equipment_type: EquipmentType,
        language: SupportedLanguage = SupportedLanguage.ENGLISH,
    ) -> SessionState:
        """Create and store a new troubleshooting session."""

        session_id = str(uuid.uuid4())

        session = SessionState(
            session_id=session_id,
            equipment_type=equipment_type,
            language=language,
        )

        self._sessions[session_id] = session

        return session

    def get_session(
        self,
        session_id: str,
    ) -> Optional[SessionState]:
        """Retrieve a session by its ID."""

        return self._sessions.get(session_id)

    def merge_collected_info(
        self,
        current: CollectedInfo,
        incoming: CollectedInfo,
    ) -> CollectedInfo:
        """Merge new information with existing information, allowing updates/corrections."""

        # If incoming provides a non-empty field, it takes precedence (allowing user corrections).
        # Otherwise, preserve the current collected field.
        equipment_model = (
            incoming.equipment_model
            if incoming.equipment_model is not None and incoming.equipment_model != ""
            else current.equipment_model
        )

        error_code = (
            incoming.error_code
            if incoming.error_code is not None and incoming.error_code != ""
            else current.error_code
        )

        operating_conditions = (
            incoming.operating_conditions
            if incoming.operating_conditions is not None and incoming.operating_conditions != ""
            else current.operating_conditions
        )

        seen_symptoms = set()
        merged_symptoms = []

        for symptom in current.symptoms + incoming.symptoms:
            clean = symptom.strip()

            if not clean:
                continue

            if is_error_code_duplicate(clean, error_code):
                continue

            symptom_key = clean.lower()

            if symptom_key not in seen_symptoms:
                seen_symptoms.add(symptom_key)
                merged_symptoms.append(clean)

        seen_unknowns = set()
        merged_unknowns = []

        for field in (
            current.unknown_fields
            + incoming.unknown_fields
        ):
            clean = field.strip()

            if not clean:
                continue

            field_key = clean.lower()

            if field_key not in seen_unknowns:
                seen_unknowns.add(field_key)
                merged_unknowns.append(clean)

        # If a field was previously marked unknown but is now provided, remove it from unknown_fields
        if equipment_model:
            merged_unknowns = [
                f for f in merged_unknowns
                if f.lower() not in ("equipment_model", "model", "manufacturer", "manufacturer_model")
            ]
        if error_code:
            merged_unknowns = [
                f for f in merged_unknowns
                if f.lower() not in ("error_code", "error", "code")
            ]
        if operating_conditions:
            merged_unknowns = [
                f for f in merged_unknowns
                if f.lower() not in ("operating_conditions", "conditions")
            ]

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
        """Update session information and apply response rules."""

        session.collected_info = self.merge_collected_info(
            session.collected_info,
            response.collected_info,
        )

        response.collected_info = session.collected_info

        # Do not escalate solely because manufacturer/model is missing,
        # OR solely because an error code was not found or is unverified in search results
        # when symptoms have not yet been collected or investigated.
        reason_text = (
            response.escalation_reason or ""
        ).lower()

        hazard_terms = (
            "smoke",
            "burning smell",
            "electrical hazard",
            "refrigerant leak",
            "unusual pressure",
            "pressure hazard",
            "shock",
            "spark",
            "fire",
            "flame",
            "explosion",
        )

        explicit_hazard = any(
            term in reason_text
            for term in hazard_terms
        )

        missing_information_only = (
            response.action == ActionType.ESCALATE
            and "manufacturer" in reason_text
            and "model" in reason_text
            and any(
                word in reason_text
                for word in (
                    "unknown",
                    "unavailable",
                    "insufficient",
                )
            )
        )

        unverified_code_premature_escalation = (
            response.action == ActionType.ESCALATE
            and not explicit_hazard
            and len(session.collected_info.symptoms) == 0
            and any(
                phrase in reason_text
                for phrase in (
                    "unverified",
                    "not found",
                    "cannot be verified",
                    "could not be verified",
                    "not confirmed",
                    "no official documentation",
                    "insufficient evidence",
                    "search results",
                )
            )
        )

        if (
            (missing_information_only or unverified_code_premature_escalation)
            and not explicit_hazard
        ):
            error_code = (
                session.collected_info.error_code
            )

            if error_code:
                response.question = (
                    f"The error code {error_code} has not been verified against manufacturer documentation yet. "
                    "Are you noticing any symptoms such as unusual sounds, vibration, temperature changes, "
                    "leaks, or pressure issues?"
                )
            else:
                response.question = (
                    "Are you noticing any unusual sounds, "
                    "vibrations, temperature changes, "
                    "or other symptoms?"
                )

            response.action = ActionType.ASK_QUESTION
            response.escalation_reason = None

        # Low-confidence diagnosis may be presented as a preliminary diagnosis.
        # Only enforce escalation for very low confidence (<0.4).
        if (
            response.action == ActionType.DIAGNOSE
            and response.confidence < 0.4
        ):
            response.action = ActionType.ESCALATE
            response.question = None

            reason = (
                f"Diagnosis confidence "
                f"({response.confidence:.2f}) is below "
                "the required threshold (0.40)."
            )

            response.escalation_reason = (
                f"{response.escalation_reason} | {reason}"
                if response.escalation_reason
                else reason
            )

        # Limit the number of questions.
        if response.action == ActionType.ASK_QUESTION:
            session.question_count += 1

            if session.question_count >= 8:
                response.action = ActionType.ESCALATE
                response.question = None

                response.escalation_reason = (
                    "Maximum question limit (8) reached "
                    "without a definitive diagnosis."
                )

        # Permanently lock the session when escalation occurs.
        if response.action == ActionType.ESCALATE:
            session.escalated = True
            session.escalated_response = response

        return response


session_manager = SessionManager()
