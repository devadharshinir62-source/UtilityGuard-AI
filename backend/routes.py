
import json

from fastapi import APIRouter, HTTPException

from backend.llm_client import ProviderError, get_llm_client
from backend.prompts import build_system_prompt
from backend.schemas import (
    ChatRequest,
    ChatResponse,
    StartRequest,
    StartResponse,
    SupportedLanguage,
)
from backend.search_client import TavilySearchClient, SearchError
from backend.session_manager import session_manager


router = APIRouter()

# Create one reusable Tavily search client
search_client = TavilySearchClient()


@router.post("/start", response_model=StartResponse)
async def start_session(request: StartRequest):
    """Initialize a troubleshooting session."""

    chosen_language = request.language or SupportedLanguage.ENGLISH
    session = session_manager.create_session(request.equipment_type, language=chosen_language)
    system_prompt = build_system_prompt(request.equipment_type, language=chosen_language)

    seed_message = (
        f"The user selected {request.equipment_type.value}. "
        f"Preferred communication language: {chosen_language.value}. "
        "Ask the first question."
    )

    session.messages.append({
        "role": "user",
        "content": seed_message,
    })

    try:
        client = get_llm_client()

        raw_response = await client.generate_response(
            system_prompt,
            session.messages,
        )

    except ProviderError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.message,
        )

    except Exception:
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
    """Process messages and retrieve error-code search evidence."""

    session = session_manager.get_session(request.session_id)

    if not session:
        raise HTTPException(
            status_code=404,
            detail=(
                f"Session '{request.session_id}' not found. "
                "Please start a new session."
            ),
        )

    system_prompt = build_system_prompt(session.equipment_type, language=session.language)

    session.messages.append({
        "role": "user",
        "content": request.message,
    })

    state_context = {
        "current_question_count": session.question_count,
        "current_collected_info": session.collected_info.model_dump(),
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

    # If session already escalated, return stored response without further processing
    if session.escalated and session.escalated_response:
        return ChatResponse(session_id=session.session_id, response=session.escalated_response)

    # Safety check: detect hazardous user input before any external calls
    from backend.safety import detect_hazard, get_full_safety_message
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
        session_manager.update_session_with_response(session, response)
        session.messages.append({
            "role": "assistant",
            "content": response.safety_warning,
        })
        return ChatResponse(session_id=session.session_id, response=response)

    try:
        client = get_llm_client()

        # First AI call: understand the user's message
        raw_response = await client.generate_response(
            system_prompt,
            messages_with_state,
        )

        incoming_info = raw_response.collected_info

        session.collected_info = (
            session_manager.merge_collected_info(
                session.collected_info,
                incoming_info,
            )
        )

        equipment_model = session.collected_info.equipment_model
        error_code = session.collected_info.error_code

        # Search whenever an error code is available.
        if error_code:

            search_key = (
                f"{session.equipment_type.value.lower()}|"
                f"{(equipment_model or 'unknown').strip().lower()}|"
                f"{error_code.strip().lower()}"
            )

            # Search only for a new equipment/model/error combination.
            if session.last_searched_error != search_key:

                try:
                    search_results = (
                        await search_client.search_error_code(
                            equipment_type=session.equipment_type.value,
                            equipment_model=equipment_model,
                            error_code=error_code,
                        )
                    )

                    # Separate preliminary domain classifications.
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

                session.last_searched_error = search_key

                session.messages.append({
                    "role": "user",
                    "content": (
                        "[SEARCH EVIDENCE CONTEXT]: "
                        f"{json.dumps(evidence_context, ensure_ascii=False)}"
                    ),
                })

                updated_state = {
                    "current_question_count": session.question_count,
                    "current_collected_info": (
                        session.collected_info.model_dump()
                    ),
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

                # Second AI call: evaluate search evidence.
                raw_response = await client.generate_response(
                    system_prompt,
                    messages_with_evidence,
                )

        response = session_manager.update_session_with_response(
            session,
            raw_response,
        )

    except ProviderError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.message,
        )

    except Exception:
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

    return ChatResponse(
        session_id=session.session_id,
        response=response,
    )
