# VRV Unit Knowledge Base (`docs/vrv/`)

This directory provides a standalone documentation and error-code knowledge-base structure exclusively for **VRV Unit** equipment in the DICV AI Troubleshooting Assistant.

It is completely separate from:
- `docs/air_compressor/` (`atlas_copco_zt275_fault_knowledge_base.json`, `error_code_knowledge_base.json`)
- `docs/chiller/` (`chiller_error_code_knowledge_base.json`)

## Current Documentation Status
- **Status:** `pending_verified_documentation`
- **Entries:** `0` (`"entries": []`)
- **Note:** No verified VRV manufacturer manual or error-code PDF has been provided yet. No manufacturers, error codes, fault descriptions, causes, or troubleshooting steps have been invented or copied from other equipment categories.

## Knowledge-Base File
- [vrv_error_code_knowledge_base.json](./vrv_error_code_knowledge_base.json)

## Multi-Manufacturer / Multi-Model JSON Schema
Each object added to the `"entries"` array must originate from verified official VRV OEM documentation and include the following fields:

| Field | Type | Description |
|---|---|---|
| `manufacturer` | `string` | Exact OEM name stated in the source manual |
| `model` | `string` | Exact VRV unit model or series covered by the manual |
| `error_code` | `string` | Exact error or alarm code displayed by the controller |
| `error_description` | `string` | Official error description from the source manual |
| `possible_causes` | `string[]` | Verified causes documented in the source manual |
| `recommended_actions` | `string[]` | Verified safe operator checks or qualified technician actions |
| `severity` | `string` | Fault severity classification (`info`, `warning`, `fault`, `critical`) |
| `source_document` | `string` | Official manual title, document number, and revision |
| `source_page` | `string \| number` | Exact printed page or section reference in `source_document` |

## Entry Template (Placeholders Only)
```json
{
  "manufacturer": "<Verified OEM Name>",
  "model": "<Verified VRV Model or Series>",
  "error_code": "<Verified Controller Error Code>",
  "error_description": "<Exact description from official manual>",
  "possible_causes": [
    "<Verified cause from official manual>"
  ],
  "recommended_actions": [
    "<Verified safe check or technician action from official manual>"
  ],
  "severity": "<info | warning | fault | critical>",
  "source_document": "<Official Manual Title / Document Number>",
  "source_page": "<Printed Page Reference>"
}
```

## Documentation Governance Rules
1. Only add entries extracted from verified official VRV manufacturer manuals or service PDFs supplied by DICV.
2. Never invent error-code meanings, fault causes, or repair procedures.
3. Never mix Air Compressor or Chiller codes into VRV documentation.
4. Clearly separate operator-safe observations from qualified-technician LOTO maintenance actions.
