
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
        rf"[\s:â€“-]*"
        rf"(?:code[\s:â€“-]*)?"
        rf"{re.escape(error_normalized)}$"
    )

    return bool(
        re.match(pattern, symptom_normalized, re.IGNORECASE)
    )


_STOPWORDS = {
    "a", "an", "and", "any", "are", "around", "at", "be", "by", "can",
    "chiller", "currently", "do", "does", "for", "from", "have", "if",
    "in", "is", "it", "me", "of", "on", "or", "please", "tell", "the",
    "there", "this", "to", "unit", "what", "when", "which", "with", "you",
    "your",
}

_UNKNOWN_EXACT_PHRASES = {
    "i don't know",
    "i dont know",
    "i do not know",
    "don't know",
    "dont know",
    "do not know",
    "idk",
    "not sure",
    "i'm not sure",
    "im not sure",
    "i am not sure",
    "no idea",
    "unknown",
    "not available",
    "unavailable",
    "n/a",
    "na",
    "none",
    "can't check",
    "cannot check",
    "can't tell",
    "cannot tell",
    "unable to check",
    "தெரியாது",
    "पता नहीं",
    "मालूम नहीं",
}

_TOPIC_TO_UNKNOWN_FIELD = {
    "manufacturer_model": "manufacturer_and_model",
    "alarm_code": "error_code",
    "symptoms": "symptoms",
    "operating_conditions": "operating_conditions",
    "water_temperatures": "chilled_water_temperatures",
    "water_flow_pressure": "water_flow_or_pressure",
    "running_status": "operating_status",
    "visible_leakage": "visible_leakage",
    "alarm_active": "alarm_active_status",
    "chilled_water_supply": "chilled_water_supply_status",
}

_DICV_CHILLER_LOTO_WARNING = (
    "Do not disconnect electrical supplies or open panels yourself. "
    "Electrical isolation, panel inspection, refrigerant handling, and internal maintenance "
    "must be performed only by qualified and authorized personnel following approved DICV LOTO procedures."
)

_CHILLER_QUESTION_PROGRESSION = [
    (
        "running_status",
        {
            SupportedLanguage.ENGLISH: "Is the chiller currently running or stopped?",
            SupportedLanguage.TAMIL: "சில்லர் தற்போது இயங்கிக்கொண்டிருக்கிறதா அல்லது நிறுத்தப்பட்டுள்ளதா?",
            SupportedLanguage.HINDI: "क्या चिलर अभी चल रहा है या बंद है?",
        },
    ),
    (
        "alarm_active",
        {
            SupportedLanguage.ENGLISH: "Is the alarm still displayed on the chiller controller?",
            SupportedLanguage.TAMIL: "சில்லர் கட்டுப்பாட்டுத் திரையில் எச்சரிக்கை இன்னும் காட்டப்படுகிறதா?",
            SupportedLanguage.HINDI: "क्या चिलर कंट्रोलर पर अलार्म अभी भी दिखाई दे रहा है?",
        },
    ),
    (
        "visible_leakage",
        {
            SupportedLanguage.ENGLISH: "Is there any visible water leakage around the unit from a safe observation distance?",
            SupportedLanguage.TAMIL: "பாதுகாப்பான தூரத்தில் இருந்து பார்க்கும்போது சில்லரைச் சுற்றி நீர் கசிவு ஏதேனும் தெரிகிறதா?",
            SupportedLanguage.HINDI: "सुरक्षित दूरी से देखने पर क्या चिलर के आसपास कहीं पानी का रिसाव दिखाई दे रहा है?",
        },
    ),
    (
        "chilled_water_supply",
        {
            SupportedLanguage.ENGLISH: "Is the chilled-water supply available to the connected equipment?",
            SupportedLanguage.TAMIL: "இணைக்கப்பட்டுள்ள உபகரணங்களுக்கு குளிர்ந்த நீர் விநியோகம் கிடைக்கிறதா?",
            SupportedLanguage.HINDI: "क्या जुड़े हुए उपकरणों को चिल्ड-वॉटर सप्लाई मिल रही है?",
        },
    ),
    (
        "symptoms",
        {
            SupportedLanguage.ENGLISH: "Are you noticing any unusual sounds, vibration, or display messages from a safe distance?",
            SupportedLanguage.TAMIL: "பாதுகாப்பான தூரத்தில் இருந்து அசாதாரண சத்தம், அதிர்வு அல்லது திரை செய்திகள் ஏதேனும் தெரிகிறதா?",
            SupportedLanguage.HINDI: "क्या सुरक्षित दूरी से कोई असामान्य आवाज़, कंपन या डिस्प्ले संदेश दिखाई दे रहा है?",
        },
    ),
    (
        "operating_conditions",
        {
            SupportedLanguage.ENGLISH: "When did this issue begin — during startup, normal cooling load, or after running for a while?",
            SupportedLanguage.TAMIL: "இந்த பிரச்சினை எப்போது தொடங்கியது — இயக்கும்போதா, சாதாரண குளிரூட்டும் சுமையிலா, அல்லது சிறிது நேரம் இயங்கிய பிறகா?",
            SupportedLanguage.HINDI: "यह समस्या कब शुरू हुई — स्टार्टअप के समय, सामान्य कूलिंग लोड पर, या कुछ देर चलने के बाद?",
        },
    ),
    (
        "water_temperatures",
        {
            SupportedLanguage.ENGLISH: "If visible on the display, what are the chilled water inlet and outlet temperatures?",
            SupportedLanguage.TAMIL: "திரையில் தெரிந்தால், குளிர்ந்த நீர் உள்வரும் மற்றும் வெளியேறும் வெப்பநிலை அளவுகள் என்ன?",
            SupportedLanguage.HINDI: "यदि डिस्प्ले पर दिख रहा हो, तो चिल्ड वॉटर इनलेट और आउटलेट तापमान क्या हैं?",
        },
    ),
    (
        "water_flow_pressure",
        {
            SupportedLanguage.ENGLISH: "If visible on the controller or gauges, is there any water flow or pressure reading shown?",
            SupportedLanguage.TAMIL: "கட்டுப்படுத்தி அல்லது மீட்டர்களில் தெரிந்தால், நீர் ஓட்டம் அல்லது அழுத்த அளவு ஏதேனும் காட்டப்படுகிறதா?",
            SupportedLanguage.HINDI: "यदि कंट्रोलर या गेज पर दिख रहा हो, तो क्या कोई वॉटर फ्लो या प्रेशर रीडिंग दिख रही है?",
        },
    ),
    (
        "manufacturer_model",
        {
            SupportedLanguage.ENGLISH: "What are the Chiller manufacturer and model number from the nameplate, if visible?",
            SupportedLanguage.TAMIL: "பெயர்ப்பலகையில் தெரிந்தால், சில்லரின் உற்பத்தியாளர் மற்றும் மாதிரி எண் என்ன?",
            SupportedLanguage.HINDI: "यदि नेमप्लेट पर दिख रहा हो, तो चिलर का निर्माता और मॉडल नंबर क्या है?",
        },
    ),
    (
        "alarm_code",
        {
            SupportedLanguage.ENGLISH: "Is there an error or alarm code currently shown on the chiller controller?",
            SupportedLanguage.TAMIL: "சில்லர் கட்டுப்பாட்டுத் திரையில் பிழை அல்லது எச்சரிக்கை குறியீடு ஏதேனும் காட்டப்படுகிறதா?",
            SupportedLanguage.HINDI: "क्या चिलर कंट्रोलर पर कोई एरर या अलार्म कोड दिखाई दे रहा है?",
        },
    ),
]


def is_unknown_reply(message: Optional[str]) -> bool:
    """Detect whether an operator message indicates unknown/unavailable info."""
    if not message:
        return False

    cleaned = re.sub(r"[\s]+", " ", message.strip().lower()).rstrip(".!?")
    if cleaned in _UNKNOWN_EXACT_PHRASES:
        return True

    if re.match(
        r"^(?:i\s+)?(?:don'?t|do\s+not)\s+know(?:\s+(?:that|it|this|any|anything|about\s+\w+|the\s+[\w\s]{1,30}))?$",
        cleaned,
    ):
        return True

    if re.match(
        r"^(?:i\s*am\s+|i'?m\s+)?not\s+sure(?:\s+(?:about\s+)?(?:that|it|this|any|the\s+[\w\s]{1,30}))?$",
        cleaned,
    ):
        return True

    return False


def infer_question_topic(question: Optional[str]) -> Optional[str]:
    """Infer the canonical diagnostic topic of an assistant question."""
    if not question:
        return None

    q = question.strip().lower()

    if any(p in q for p in ("still displayed", "still active", "still showing", "still present", "still on the display")):
        return "alarm_active"
    if any(p in q for p in ("chilled-water supply", "chilled water supply", "connected equipment", "supply available")):
        return "chilled_water_supply"
    if any(p in q for p in ("symptom", "unusual sound", "abnormal noise", "noticing any", "observing any")):
        return "symptoms"
    if any(p in q for p in ("inlet", "outlet", "entering", "leaving", "water temp", "temperatures")):
        return "water_temperatures"
    if any(p in q for p in ("water flow", "flow rate", "flow switch", "water pressure", "differential pressure", "pressure reading", "gauges")):
        return "water_flow_pressure"
    if any(p in q for p in ("water leak", "leakage", "dripping", "puddle", "visible leak")):
        return "visible_leakage"
    if any(p in q for p in ("running or stopped", "currently running", "operating status", "still running", "powered on")):
        return "running_status"
    if any(p in q for p in ("operating condition", "when does the issue", "when did the issue", "when did this issue", "under load", "part-load", "part load", "cooling load", "during startup")):
        return "operating_conditions"
    if any(p in q for p in ("error code", "alarm code", "fault code", "error or alarm", "alarm or error", "code displayed", "code is shown", "what code", "which code")):
        return "alarm_code"
    if any(p in q for p in ("manufacturer", "brand", "nameplate", "model number", "exact model", "model")):
        return "manufacturer_model"

    return None


def _meaningful_tokens(text: str) -> set[str]:
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    return {t for t in tokens if t not in _STOPWORDS and len(t) > 1}


def _questions_too_similar(q1: str, q2: str) -> bool:
    norm1 = re.sub(r"\s+", " ", q1.strip().lower())
    norm2 = re.sub(r"\s+", " ", q2.strip().lower())
    if norm1 == norm2:
        return True

    t1 = _meaningful_tokens(norm1)
    t2 = _meaningful_tokens(norm2)
    if len(t1) >= 3 and len(t2) >= 3:
        union = t1 | t2
        if union and (len(t1 & t2) / len(union)) >= 0.65:
            return True
    return False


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

    asked_questions: List[str] = Field(
        default_factory=list
    )
    asked_topics: List[str] = Field(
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

    def record_asked_question(
        self,
        session: SessionState,
        question: Optional[str],
    ) -> None:
        """Track asked questions and inferred topics to avoid repetition."""
        if not question or not question.strip():
            return

        clean_q = question.strip()
        if clean_q not in session.asked_questions:
            session.asked_questions.append(clean_q)

        topic = infer_question_topic(clean_q)
        if topic and topic not in session.asked_topics:
            session.asked_topics.append(topic)

    def record_unknown_from_last_question(
        self,
        session: SessionState,
        user_message: str,
    ) -> None:
        """When operator replies unknown/unsure, record the last asked topic in unknown_fields."""
        if not is_unknown_reply(user_message):
            return

        last_topic = session.asked_topics[-1] if session.asked_topics else None
        if not last_topic and session.asked_questions:
            last_topic = infer_question_topic(session.asked_questions[-1])

        if not last_topic:
            return

        unknown_name = _TOPIC_TO_UNKNOWN_FIELD.get(last_topic, last_topic)
        existing_lower = {f.strip().lower() for f in session.collected_info.unknown_fields}
        if unknown_name.lower() not in existing_lower:
            session.collected_info.unknown_fields.append(unknown_name)

    def _is_topic_resolved_or_asked(
        self,
        session: SessionState,
        topic: str,
    ) -> bool:
        """Return True if topic was already asked, answered, or marked unknown."""
        if topic in session.asked_topics:
            return True

        ci = session.collected_info
        unknown_lower = {f.strip().lower() for f in ci.unknown_fields}
        canonical_unknown = _TOPIC_TO_UNKNOWN_FIELD.get(topic, topic).lower()
        if canonical_unknown in unknown_lower:
            return True

        if topic == "manufacturer_model":
            return bool(ci.equipment_model) or bool(
                unknown_lower & {"equipment_model", "model", "manufacturer", "manufacturer_model", "manufacturer_and_model"}
            )
        if topic == "alarm_code":
            return bool(ci.error_code) or bool(
                unknown_lower & {"error_code", "error", "code", "alarm_code"}
            )
        if topic == "symptoms":
            return len(ci.symptoms) > 0 or "symptoms" in unknown_lower
        if topic == "operating_conditions":
            return bool(ci.operating_conditions) or bool(
                unknown_lower & {"operating_conditions", "operating condition", "conditions"}
            )
        if topic == "water_temperatures":
            return bool(unknown_lower & {"chilled_water_temperatures", "water_temperatures", "temperatures"})
        if topic == "water_flow_pressure":
            return bool(unknown_lower & {"water_flow_or_pressure", "water_flow_pressure", "water_flow", "water_pressure"})
        return False

    def _next_chiller_question(
        self,
        session: SessionState,
    ) -> Optional[str]:
        """Return the next unasked simple Chiller observation question, or None if exhausted."""
        for topic, translations in _CHILLER_QUESTION_PROGRESSION:
            if not self._is_topic_resolved_or_asked(session, topic):
                return translations.get(session.language, translations[SupportedLanguage.ENGLISH])
        return None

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

        # Require operating conditions before allowing a diagnosis.
        # The user may explicitly mark this information as unknown.
        operating_conditions_unknown = any(
            field.strip().lower() in (
                "operating_conditions",
                "operating condition",
                "conditions",
            )
            for field in session.collected_info.unknown_fields
        )

        if (
            response.action == ActionType.DIAGNOSE
            and not session.collected_info.operating_conditions
            and not operating_conditions_unknown
        ):
            response.action = ActionType.ASK_QUESTION

            if "air compressor" in session.equipment_type.value.lower():
                response.question = (
                    "Before I assess possible causes, when does the issue occur: "
                    "during startup, normal running, under load, or unloading?"
                )
            elif "chiller" in session.equipment_type.value.lower():
                response.question = (
                    "Before I assess possible causes, when does the issue occur: "
                    "during startup, normal cooling load, part-load, or after running for a while?"
                )
            else:
                response.question = (
                    "Before I assess possible causes, when does the issue occur: "
                    "during startup, cooling, heating, or after running for a while?"
                )

            response.possible_causes = []
            response.troubleshooting_steps = []

        # Chiller anti-repetition & simple observation progression guard.
        if (
            session.equipment_type == EquipmentType.CHILLER
            and response.action == ActionType.ASK_QUESTION
        ):
            proposed = (response.question or "").strip()
            proposed_topic = infer_question_topic(proposed)
            is_duplicate_text = any(
                _questions_too_similar(proposed, prior)
                for prior in session.asked_questions
            )
            is_resolved_or_repeated_topic = (
                proposed_topic is not None
                and self._is_topic_resolved_or_asked(session, proposed_topic)
            )

            if not proposed or is_duplicate_text or is_resolved_or_repeated_topic:
                next_q = self._next_chiller_question(session)
                if next_q:
                    response.question = next_q
                else:
                    response.action = ActionType.ESCALATE
                    response.question = None
                    response.escalation_reason = (
                        "Unable to establish a safe Chiller diagnosis from the available operator observations."
                    )
                    if not response.safety_warning:
                        response.safety_warning = _DICV_CHILLER_LOTO_WARNING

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
                if (
                    session.equipment_type == EquipmentType.CHILLER
                    and not response.safety_warning
                ):
                    response.safety_warning = _DICV_CHILLER_LOTO_WARNING
            else:
                self.record_asked_question(session, response.question)

        # Permanently lock the session when escalation occurs.
        if response.action == ActionType.ESCALATE:
            if (
                session.equipment_type == EquipmentType.CHILLER
                and not response.safety_warning
            ):
                response.safety_warning = _DICV_CHILLER_LOTO_WARNING
            session.escalated = True
            session.escalated_response = response

        return response


session_manager = SessionManager()
