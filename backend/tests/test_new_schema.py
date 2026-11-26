import pytest
from pydantic import ValidationError
from backend.schemas import LLMResponse, ApiResponse, TechnicianHandoff, SafeCheck, PossibleCause, TechnicianNotes, Slot, Likelihood
from backend.llm_client import pydantic_to_gemini_schema

def test_apiresponse_inherits_llmresponse_fields():
    # Ensure ApiResponse includes all original fields
    fields = ApiResponse.model_fields.keys()
    for orig in LLMResponse.model_fields.keys():
        assert orig in fields

def test_technician_handoff_raw_message_optional():
    th = TechnicianHandoff(equipment_type="Air Compressor")
    assert th.raw_message is None

def test_safecheck_and_possiblecause_models():
    sc = SafeCheck(instruction="Check filter", reason="Prevent clog", source_ids=[1,2])
    pc = PossibleCause(description="Low refrigerant", likelihood=Likelihood.HIGH, source_ids=[3])
    assert sc.instruction == "Check filter"
    assert pc.likelihood == Likelihood.HIGH

def test_gemini_schema_no_free_form_objects():
    schema = pydantic_to_gemini_schema(LLMResponse)
    schema_str = str(schema)
    assert "Dict" not in schema_str
    assert "additionalProperties" not in schema_str
    assert "evidence_label" not in schema_str
