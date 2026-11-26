import pytest
from pydantic import ValidationError
from backend.schemas import ActionType, CollectedInfo, EquipmentType, LLMResponse
from backend.llm_client import pydantic_to_gemini_schema


def test_valid_llm_response_schema():
    payload = {
        "action": "ask_question",
        "question": "What is the model number of your Air Compressor?",
        "collected_info": {
            "equipment_model": None,
            "error_code": None,
            "symptoms": ["Overheating"],
            "operating_conditions": "Continuous load",
            "unknown_fields": [],
        },
        "confidence": 0.3,
        "possible_causes": [],
        "troubleshooting_steps": [],
        "safety_warning": None,
        "escalation_reason": None,
        "sources": [],
    }
    response = LLMResponse.model_validate(payload)
    assert response.action == ActionType.ASK_QUESTION
    assert response.question == "What is the model number of your Air Compressor?"
    assert response.confidence == 0.3
    assert response.collected_info.symptoms == ["Overheating"]


def test_invalid_action_rejected():
    payload = {
        "action": "invalid_action",
        "question": "Test?",
    }
    with pytest.raises(ValidationError):
        LLMResponse.model_validate(payload)


def test_confidence_range_validation():
    # Confidence > 1.0 must fail
    with pytest.raises(ValidationError):
        LLMResponse(
            action=ActionType.ASK_QUESTION,
            confidence=1.5,
        )

    # Confidence < 0.0 must fail
    with pytest.raises(ValidationError):
        LLMResponse(
            action=ActionType.ASK_QUESTION,
            confidence=-0.1,
        )


def test_gemini_schema_derivation():
    schema = pydantic_to_gemini_schema(LLMResponse)
    assert schema["type"] == "OBJECT"
    assert "properties" in schema
    assert "action" in schema["properties"]
    assert "collected_info" in schema["properties"]
    assert "unknown_fields" in schema["properties"]["collected_info"]["properties"]
    # Check that $defs and $ref are completely stripped/resolved
    schema_str = str(schema)
    assert "$defs" not in schema_str
    assert "$ref" not in schema_str
