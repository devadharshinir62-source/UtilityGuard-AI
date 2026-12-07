# Chiller Knowledge Base (`docs/chiller/`)

This directory stores verified, manufacturer-specific documentation and error/alarm-code knowledge bases exclusively for **Chiller** equipment.

It is strictly isolated from the Air Compressor knowledge bases under `docs/air_compressor/` (`atlas_copco_zt275_fault_knowledge_base.json` and `error_code_knowledge_base.json`).

## Current Status
- **Status:** Pending verified DICV chiller documentation (`error_codes: []`).
- **Policy:** Do not invent alarm codes, assume manufacturers/models, or add unverified troubleshooting entries.
- When verified chiller manuals are unavailable, the assistant relies on cautious symptom-based guidance, clearly states evidence gaps, and uses live web search with strict source verification.

## Future JSON Integration Format
Any `*.json` file added to `docs/chiller/` is automatically loaded by `backend/knowledge_base.py` (`get_chiller_knowledge_context`) using the following structure:

```json
{
  "metadata": {
    "equipment_type": "Chiller",
    "manufacturer": "Exact OEM Name",
    "equipment_model": "Exact Model or Series",
    "document": "Manual Title / Document Number",
    "revision": "Revision or Date"
  },
  "error_codes": [
    {
      "entry_id": "unique-id",
      "code": "Exact Alarm Code",
      "manufacturer": "Exact OEM Name",
      "equipment_model": "Exact Model or Series",
      "description": "Verified manual description",
      "alarm_text": "Controller display text",
      "group": "Alarm category",
      "source_page": "Printed page reference",
      "possible_causes": ["Verified cause 1"],
      "troubleshooting_steps": ["Safe operator check 1"],
      "safety_warnings": ["Official safety precaution"]
    }
  ],
  "troubleshooting_conditions": [
    {
      "condition": "Documented symptom or operating condition",
      "printed_page": "Page number",
      "faults": [
        ["Verified fault cause", "Verified manual remedy"]
      ]
    }
  ]
}
```
