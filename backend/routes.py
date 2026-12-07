
import json
import logging
import time

from fastapi import APIRouter, HTTPException

from backend.llm_client import ProviderError, get_llm_client
from backend.prompts import build_system_prompt
from backend.knowledge_base import (
    get_zt275_knowledge_context,
    get_error_code_knowledge_context,
    get_chiller_knowledge_context,
)
from backend.schemas import (
    ChatRequest,
    ChatResponse,
    EquipmentType,
    StartRequest,
    StartResponse,
    SupportedLanguage,
)
from backend.search_client import TavilySearchClient, SearchError
from backend.session_manager import session_manager


router = APIRouter()
logger = logging.getLogger(__name__)

# Reusable Tavily search client.
search_client = TavilySearchClient()


@router.post("/start", response_model=StartResponse)
async def start_session(request: StartRequest):
    """Initialize a troubleshooting session."""

    chosen_language = request.language or SupportedLanguage.ENGLISH

    session = session_manager.create_session(
        request.equipment_type,
        language=chosen_language,
    )

    system_prompt = build_system_prompt(
        request.equipment_type,
        language=chosen_language,
    )

    seed_message = (
        f"The user selected {request.equipment_type.value}. "
        f"Preferred communication language: {chosen_language.value}. "
        "Ask the first question."
    )

    session.messages.append({
        "role": "user",
        "content": seed_message,
    })

    started = time.perf_counter()

    try:
        client = get_llm_client()

        raw_response = await client.generate_response(
            system_prompt,
            session.messages,
        )

        logger.info(
            "[TIMING] Start AI call: %.2f seconds",
            time.perf_counter() - started,
        )

    except ProviderError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.message,
        )

    except Exception:
        logger.exception("Failed to initialize troubleshooting session")
        raise HTTPException(
            status_code=502,
            detail="Failed to communicate with the AI service.",
        )

    response = session_manager.update_session_with_response(
        session,
        raw_response,
    )

    session.messages.append({
        "role": "assistant",
        "content": response.question or (
            f"Action: {response.action.value}. "
            f"Steps: {', '.join(response.troubleshooting_steps)}"
        ),
    })

    return StartResponse(
        session_id=session.session_id,
        response=response,
    )


@router.post("/chat", response_model=ChatResponse)
async def chat_message(request: ChatRequest):
    """Process messages using local manual evidence and external search."""

    total_started = time.perf_counter()

    session = session_manager.get_session(request.session_id)

    if not session:
        raise HTTPException(
            status_code=404,
            detail=(
                f"Session '{request.session_id}' not found. "
                "Please start a new session."
            ),
        )

    system_prompt = build_system_prompt(
        session.equipment_type,
        language=session.language,
    )

    session.messages.append({
        "role": "user",
        "content": request.message,
    })

    if session.equipment_type == EquipmentType.CHILLER:
        session_manager.record_unknown_from_last_question(
            session,
            request.message,
        )

    state_context = {
        "current_question_count": session.question_count,
        "current_collected_info": session.collected_info.model_dump(),
        "previously_asked_questions": session.asked_questions,
        "previously_asked_topics": session.asked_topics,
    }

    messages_with_state = [
        {
            "role": "user",
            "content": (
                "[SYSTEM STATE CONTEXT]: "
                f"{json.dumps(state_context)}"
            ),
        }
    ] + session.messages

    # Return the stored response if the session has already escalated.
    if session.escalated and session.escalated_response:
        return ChatResponse(
            session_id=session.session_id,
            response=session.escalated_response,
        )

    # Safety check before external calls.
    from backend.safety import (
        detect_hazard,
        get_full_safety_message,
    )

    hazard, reason = detect_hazard(request.message)

    if hazard:
        from backend.schemas import LLMResponse, ActionType

        response = LLMResponse(
            action=ActionType.ESCALATE,
            escalation_reason=reason,
            safety_warning=get_full_safety_message(),
        )

        session.escalated = True
        session.escalated_response = response

        session_manager.update_session_with_response(
            session,
            response,
        )

        session.messages.append({
            "role": "assistant",
            "content": response.safety_warning,
        })

        logger.info(
            "[TIMING] Total chat processing (safety): %.2f seconds",
            time.perf_counter() - total_started,
        )

        return ChatResponse(
            session_id=session.session_id,
            response=response,
        )

    try:
        client = get_llm_client()

        # FIRST AI CALL: understand the employee's message.
        first_ai_started = time.perf_counter()

        raw_response = await client.generate_response(
            system_prompt,
            messages_with_state,
        )

        logger.info(
            "[TIMING] First AI call: %.2f seconds",
            time.perf_counter() - first_ai_started,
        )

        # Collect information extracted by the AI.
        incoming_info = raw_response.collected_info

        session.collected_info = (
            session_manager.merge_collected_info(
                session.collected_info,
                incoming_info,
            )
        )

        equipment_model = session.collected_info.equipment_model
        error_code = session.collected_info.error_code

        evidence_added = False

        # LOCAL MANUFACTURER KNOWLEDGE-BASE RETRIEVAL.
        if (
            session.equipment_type.value == "Air Compressor"
            and equipment_model
        ):
            local_started = time.perf_counter()

            local_context = get_zt275_knowledge_context(
                user_message=request.message,
                equipment_model=equipment_model,
                symptoms=session.collected_info.symptoms,
            )

            logger.info(
                "[TIMING] Local manual retrieval: %.2f seconds",
                time.perf_counter() - local_started,
            )

            if local_context:
                evidence_already_added = any(
                    message.get("content", "")
                    == (
                        "[LOCAL MANUFACTURER MANUAL EVIDENCE]:\n"
                        f"{local_context}"
                    )
                    for message in session.messages
                )

                if not evidence_already_added:
                    session.messages.append({
                        "role": "user",
                        "content": (
                            "[LOCAL MANUFACTURER MANUAL EVIDENCE]:\n"
                            f"{local_context}"
                        ),
                    })

                    evidence_added = True

        # LOCAL PDF-DERIVED ERROR-CODE REFERENCE.
        if (
            session.equipment_type.value == "Air Compressor"
            and error_code
        ):
            error_code_started = time.perf_counter()

            error_code_context = get_error_code_knowledge_context(
                error_code=error_code,
            )

            logger.info(
                "[TIMING] Local error-code retrieval: %.2f seconds",
                time.perf_counter() - error_code_started,
            )

            if error_code_context:
                error_code_evidence = (
                    "[LOCAL PDF ERROR-CODE REFERENCE EVIDENCE]:\n"
                    f"{error_code_context}"
                )

                evidence_already_added = any(
                    message.get("content", "") == error_code_evidence
                    for message in session.messages
                )

                if not evidence_already_added:
                    session.messages.append({
                        "role": "user",
                        "content": error_code_evidence,
                    })

                    evidence_added = True

        # LOCAL CHILLER KNOWLEDGE-BASE RETRIEVAL (strictly isolated from Air Compressor KBs).
        if (
            session.equipment_type.value == "Chiller"
            and (error_code or equipment_model or session.collected_info.symptoms)
        ):
            chiller_local_started = time.perf_counter()

            chiller_context = get_chiller_knowledge_context(
                error_code=error_code,
                equipment_model=equipment_model,
                symptoms=session.collected_info.symptoms,
            )

            logger.info(
                "[TIMING] Local chiller KB retrieval: %.2f seconds",
                time.perf_counter() - chiller_local_started,
            )

            if chiller_context:
                chiller_evidence = (
                    "[LOCAL CHILLER KNOWLEDGE-BASE EVIDENCE]:\n"
                    f"{chiller_context}"
                )

                evidence_already_added = any(
                    message.get("content", "") == chiller_evidence
                    for message in session.messages
                )

                if not evidence_already_added:
                    session.messages.append({
                        "role": "user",
                        "content": chiller_evidence,
                    })

                    evidence_added = True

        # TAVILY ERROR-CODE SEARCH.
        if error_code:
            search_key = (
                f"{session.equipment_type.value.lower()}|"
                f"{(equipment_model or 'unknown').strip().lower()}|"
                f"{error_code.strip().lower()}"
            )

            # Search only for a new equipment/model/error combination.
            if session.last_searched_error != search_key:
                search_started = time.perf_counter()

                try:
                    search_results = (
                        await search_client.search_error_code(
                            equipment_type=session.equipment_type.value,
                            equipment_model=equipment_model,
                            error_code=error_code,
                        )
                    )

                    known_domain_results = [
                        result for result in search_results
                        if result.get("source_classification")
                        == "known_manufacturer_domain"
                    ]

                    third_party_results = [
                        result for result in search_results
                        if result.get("source_classification")
                        != "known_manufacturer_domain"
                    ]

                    evidence_context = {
                        "type": "EXTERNAL_WEB_SEARCH_RESULTS",
                        "equipment_type": session.equipment_type.value,
                        "equipment_model": equipment_model,
                        "error_code": error_code,
                        "model_confirmed": bool(equipment_model),
                        "search_summary": {
                            "total_results": len(search_results),
                            "known_manufacturer_domain_count": len(
                                known_domain_results
                            ),
                            "third_party_count": len(
                                third_party_results
                            ),
                        },
                        "known_manufacturer_domain_results": (
                            known_domain_results
                        ),
                        "third_party_results": third_party_results,
                        "important_source_rules": [
                            "Domain classification is preliminary only.",
                            "A recognized domain does not prove that "
                            "a particular page is official documentation.",
                            "Inspect the actual source content when available.",
                            "Check manufacturer, equipment model and "
                            "error-code applicability.",
                            "Third-party sources may provide background "
                            "information but cannot independently confirm "
                            "a fault-code meaning or diagnosis.",
                            "Search snippets alone are insufficient "
                            "to confirm a diagnosis.",
                            "Never invent technical information.",
                            "If reliable evidence is insufficient, "
                            "explain that the code is unverified "
                            "and escalate when appropriate.",
                        ],
                    }

                except SearchError:
                    evidence_context = {
                        "type": "EXTERNAL_WEB_SEARCH_FAILURE",
                        "equipment_type": session.equipment_type.value,
                        "equipment_model": equipment_model,
                        "error_code": error_code,
                        "message": (
                            "External search failed. The error-code "
                            "meaning has not been verified."
                        ),
                    }

                finally:
                    logger.info(
                        "[TIMING] Tavily search: %.2f seconds",
                        time.perf_counter() - search_started,
                    )

                session.last_searched_error = search_key

                session.messages.append({
                    "role": "user",
                    "content": (
                        "[SEARCH EVIDENCE CONTEXT]: "
                        f"{json.dumps(evidence_context, ensure_ascii=False)}"
                    ),
                })

                evidence_added = True

        # SECOND AI CALL: evaluate the available evidence.
        if evidence_added:
            updated_state = {
                "current_question_count": session.question_count,
                "current_collected_info": (
                    session.collected_info.model_dump()
                ),
                "previously_asked_questions": session.asked_questions,
                "previously_asked_topics": session.asked_topics,
            }

            messages_with_evidence = [
                {
                    "role": "user",
                    "content": (
                        "[SYSTEM STATE CONTEXT]: "
                        f"{json.dumps(updated_state)}"
                    ),
                }
            ] + session.messages

            second_ai_started = time.perf_counter()

            raw_response = await client.generate_response(
                system_prompt,
                messages_with_evidence,
            )

            logger.info(
                "[TIMING] Second AI call: %.2f seconds",
                time.perf_counter() - second_ai_started,
            )

        # Update session with the final AI response.
        response = session_manager.update_session_with_response(
            session,
            raw_response,
        )

    except ProviderError as exc:
        logger.exception("AI provider request failed")

        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.message,
        )

    except Exception:
        logger.exception("Troubleshooting request failed")

        raise HTTPException(
            status_code=502,
            detail="Failed to communicate with the AI or search service.",
        )

    session.messages.append({
        "role": "assistant",
        "content": response.question or (
            f"Action: {response.action.value}. "
            f"Reason: {response.escalation_reason or 'Completed'}"
        ),
    })

    logger.info(
        "[TIMING] Total chat processing: %.2f seconds",
        time.perf_counter() - total_started,
    )

    return ChatResponse(
        session_id=session.session_id,
        response=response,
    )
