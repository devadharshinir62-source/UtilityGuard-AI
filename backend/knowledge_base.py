
import json
import re
from pathlib import Path
from typing import Optional


KNOWLEDGE_BASE_PATH = (
    Path(__file__).resolve().parent.parent
    / "docs"
    / "air_compressor"
    / "atlas_copco_zt275_fault_knowledge_base.json"
)


def normalize_text(value: str) -> str:
    """Normalize text for case-insensitive matching."""
    value = value.lower()
    value = re.sub(r"[^a-z0-9\s]", " ", value)
    return " ".join(value.split())


def load_zt275_knowledge_base() -> dict:
    """Load the local Atlas Copco ZT275 knowledge base."""
    if not KNOWLEDGE_BASE_PATH.exists():
        raise FileNotFoundError(
            f"ZT275 knowledge base not found: {KNOWLEDGE_BASE_PATH}"
        )

    with KNOWLEDGE_BASE_PATH.open("r", encoding="utf-8") as file:
        return json.load(file)


def get_zt275_knowledge_context(
    user_message: str,
    equipment_model: Optional[str] = None,
    symptoms: Optional[list[str]] = None,
) -> Optional[str]:
    """
    Retrieve relevant manufacturer-manual information
    for an Atlas Copco ZT275 compressor.
    """

    model_text = normalize_text(equipment_model or "")

    # Do not apply this manual to unrelated equipment.
    if model_text and not (
        "zt275" in model_text
        and "atlas copco" in model_text
    ):
        # The model may be stored simply as ZT275.
        if model_text != "zt275":
            return None

    data = load_zt275_knowledge_base()

    search_text = normalize_text(
        " ".join(
            [user_message] + (symptoms or [])
        )
    )

    matched_messages = []
    matched_conditions = []

    # Match documented protection messages.
    for item in data.get("protection_messages", []):
        message = item.get("message", "")
        normalized_message = normalize_text(message)

        if normalized_message and normalized_message in search_text:
            matched_messages.append(item)

    # Match troubleshooting conditions and their fault descriptions.
    for item in data.get("troubleshooting_conditions", []):
        condition = item.get("condition", "")
        normalized_condition = normalize_text(condition)

        condition_words = set(normalized_condition.split())
        search_words = set(search_text.split())

        overlap = condition_words & search_words

        # Require a meaningful overlap to avoid unrelated matches.
        if (
            normalized_condition in search_text
            or (
                len(condition_words) >= 3
                and len(overlap) >= 3
                and len(overlap) / len(condition_words) >= 0.45
            )
        ):
            matched_conditions.append(item)
            continue

        for fault, remedy in item.get("faults", []):
            fault_words = set(normalize_text(fault).split())
            fault_overlap = fault_words & search_words

            if len(fault_words) >= 3 and len(fault_overlap) >= 3:
                matched_conditions.append(item)
                break

    if not matched_messages and not matched_conditions:
        return None

    metadata = data.get("metadata", {})

    context = [
        "LOCAL MANUFACTURER MANUAL EVIDENCE",
        f"Manufacturer: {metadata.get('manufacturer')}",
        f"Model: {metadata.get('model')}",
        f"Document: {metadata.get('document')}",
        f"Document number: {metadata.get('document_number')}",
        f"Revision: {metadata.get('revision')}",
        "",
        "IMPORTANT: This manual does not provide a universal numeric E-code list.",
        "Do not invent or infer numeric error-code meanings.",
    ]

    if matched_messages:
        context.append("\nMATCHED PROTECTION MESSAGES:")

        for item in matched_messages:
            context.append(
                f"- Message: {item.get('message')}"
            )

            if item.get("meaning"):
                context.append(
                    f"  Meaning: {item['meaning']}"
                )

            context.append(
                f"  Group: {item.get('group', 'Not specified')}"
            )
            context.append(
                f"  Source: Document 2920 1815 04, "
                f"printed page {item.get('printed_page')}"
            )

    if matched_conditions:
        context.append("\nMATCHED TROUBLESHOOTING CONDITIONS:")

        for item in matched_conditions:
            context.append(
                f"- Condition: {item.get('condition')}"
            )

            for fault, remedy in item.get("faults", []):
                context.append(f"  Possible fault: {fault}")
                context.append(f"  Manual remedy: {remedy}")

            context.append(
                f"  Source: Document 2920 1815 04, "
                f"printed page {item.get('printed_page')}"
            )

    context.extend([
        "",
        "SAFETY RULES:",
        "- Treat this information as manufacturer evidence, not proof of the actual fault.",
        "- Only provide operator-safe external observations and checks.",
        "- Do not instruct employees to perform electrical, internal, maintenance, replacement, or pressurized-system work.",
        "- Escalate such work to a qualified technician.",
        "- Confirm controller and installed options for option-dependent messages.",
        "- If no relevant manual evidence is found, do not claim the manual verified the issue.",
    ])

    return "\n".join(context)

# ------------------------------------------------------------------
# SEPARATE ATLAS COPCO ERROR-CODE KNOWLEDGE BASE
# ------------------------------------------------------------------

ERROR_CODE_KNOWLEDGE_BASE_PATH = (
    Path(__file__).resolve().parent.parent
    / "docs"
    / "air_compressor"
    / "error_code_knowledge_base.json"
)


def load_error_code_knowledge_base() -> dict:
    """Load the separate 596-entry error-code reference."""
    if not ERROR_CODE_KNOWLEDGE_BASE_PATH.exists():
        raise FileNotFoundError(
            "Error-code knowledge base not found: "
            f"{ERROR_CODE_KNOWLEDGE_BASE_PATH}"
        )

    with ERROR_CODE_KNOWLEDGE_BASE_PATH.open(
        "r", encoding="utf-8"
    ) as file:
        return json.load(file)


def get_error_code_knowledge_context(
    error_code: Optional[str],
) -> Optional[str]:
    """
    Retrieve exact matching codes from the separate PDF-derived
    reference. Preserve duplicate entries.
    """

    if not error_code or not error_code.strip():
        return None

    requested_code = error_code.strip().casefold()

    data = load_error_code_knowledge_base()

    matches = [
        item
        for item in data.get("error_codes", [])
        if str(item.get("code", "")).strip().casefold()
        == requested_code
    ]

    if not matches:
        return None

    context = [
        "LOCAL ERROR-CODE REFERENCE EVIDENCE",
        f"Requested code: {error_code}",
        f"Matching entries: {len(matches)}",
        f"Manufacturer field: {data.get('manufacturer', 'Not specified')}",
        f"Equipment model: {data.get('equipment_model', 'Not specified')}",
        "",
        "IMPORTANT SOURCE LIMITATIONS:",
        "- This source does not establish that its codes apply to "
        "the Atlas Copco ZT275.",
        "- Confirm equipment model and controller applicability "
        "with an authorized manufacturer source.",
        "- Do not interpret missing information as a confirmed cause "
        "or corrective action.",
        "- Preserve and report all matching entries.",
    ]

    for item in matches:
        context.extend([
            "",
            f"Entry ID: {item.get('entry_id', 'Not specified')}",
            f"Code: {item.get('code', 'Not specified')}",
            f"Description: {item.get('description', 'Not specified')}",
            f"Alarm text: {item.get('alarm_text', 'Not specified')}",
            f"Alarm text 2: {item.get('alarm_text2', 'Not specified')}",
            f"Group: {item.get('group', 'Not specified')}",
            f"Text number: {item.get('text_number', 'Not specified')}",
            f"Type: {item.get('type_column_text', 'Not specified')}",
            f"Source PDF page: {item.get('source_page', 'Not specified')}",
            f"Applicability flags: {json.dumps(item.get('applicability_flags', {}), ensure_ascii=False)}",
        ])

        for field in (
            "possible_causes",
            "troubleshooting_steps",
            "corrective_actions",
            "safety_warnings",
        ):
            values = item.get(field, [])
            useful_values = [
                str(value)
                for value in values
                if value
                and str(value).strip().casefold()
                != "not specified in the source pdf"
            ]

            context.append(
                f"{field.replace('_', ' ').title()}: "
                + (
                    "; ".join(useful_values)
                    if useful_values
                    else "Not specified in the source PDF"
                )
            )

    return "\n".join(context)


# ------------------------------------------------------------------
# SEPARATE CHILLER KNOWLEDGE BASE ARCHITECTURE (docs/chiller/)
# ------------------------------------------------------------------

CHILLER_KB_DIR = (
    Path(__file__).resolve().parent.parent
    / "docs"
    / "chiller"
)

CHILLER_ERROR_CODE_KB_PATH = (
    CHILLER_KB_DIR / "chiller_error_code_knowledge_base.json"
)


def load_chiller_knowledge_base(
    kb_path: Optional[Path] = None,
) -> dict:
    """Load a Chiller JSON knowledge base safely without cross-contaminating compressor KBs."""
    target_path = kb_path or CHILLER_ERROR_CODE_KB_PATH
    if not target_path.exists():
        return {"metadata": {}, "error_codes": [], "troubleshooting_conditions": []}

    with target_path.open("r", encoding="utf-8") as file:
        data = json.load(file)
        if isinstance(data, dict):
            return data
        return {"metadata": {}, "error_codes": [], "troubleshooting_conditions": []}


def _chiller_model_compatible(
    entry_manufacturer: Optional[str],
    entry_model: Optional[str],
    requested_model: Optional[str],
) -> bool:
    """Verify whether a Chiller KB entry applies to the user's reported model/manufacturer."""
    if not requested_model:
        return True

    req_norm = normalize_text(requested_model)
    if not req_norm:
        return True

    req_tokens = set(req_norm.split())
    mfg_norm = normalize_text(entry_manufacturer or "")
    mod_norm = normalize_text(entry_model or "")

    # If entry specifies a model, check token/substring overlap when user gave a model
    if mod_norm:
        mod_tokens = set(mod_norm.split())
        if mod_norm in req_norm or req_norm in mod_norm or bool(req_tokens & mod_tokens):
            return True
        if mfg_norm and mfg_norm in req_norm:
            return True
        return False

    if mfg_norm:
        return mfg_norm in req_norm

    return True


def get_chiller_knowledge_context(
    error_code: Optional[str] = None,
    equipment_model: Optional[str] = None,
    symptoms: Optional[list[str]] = None,
    kb_dir: Optional[Path] = None,
) -> Optional[str]:
    """
    Retrieve verified Chiller manual / error-code evidence from docs/chiller/.

    Returns None when no verified Chiller entries match (never falls back to
    Air Compressor knowledge bases).
    """
    target_dir = kb_dir or CHILLER_KB_DIR
    if not target_dir.exists():
        return None

    json_files = sorted(target_dir.glob("*.json"))
    if not json_files:
        return None

    requested_code = error_code.strip().casefold() if error_code and error_code.strip() else None
    search_text = normalize_text(" ".join(symptoms or []))

    matched_codes = []
    matched_conditions = []

    for json_file in json_files:
        data = load_chiller_knowledge_base(json_file)
        metadata = data.get("metadata") or {}
        file_mfg = metadata.get("manufacturer") or data.get("manufacturer")
        file_model = metadata.get("equipment_model") or metadata.get("model") or data.get("equipment_model")

        if requested_code:
            for item in data.get("error_codes", []):
                code_val = str(item.get("code", "")).strip().casefold()
                if code_val != requested_code:
                    continue
                item_mfg = item.get("manufacturer") or file_mfg
                item_model = item.get("equipment_model") or file_model
                if _chiller_model_compatible(item_mfg, item_model, equipment_model):
                    matched_codes.append((metadata, item))

        if search_text:
            for item in data.get("troubleshooting_conditions", []):
                if not _chiller_model_compatible(file_mfg, file_model, equipment_model):
                    continue
                condition = item.get("condition", "")
                normalized_condition = normalize_text(condition)
                condition_words = set(normalized_condition.split())
                search_words = set(search_text.split())
                overlap = condition_words & search_words
                if (
                    normalized_condition and normalized_condition in search_text
                ) or (
                    len(condition_words) >= 3
                    and len(overlap) >= 3
                    and len(overlap) / len(condition_words) >= 0.45
                ):
                    matched_conditions.append((metadata, item))

    if not matched_codes and not matched_conditions:
        return None

    context = [
        "LOCAL CHILLER KNOWLEDGE-BASE EVIDENCE",
        "IMPORTANT: Confirm Chiller manufacturer, exact model, and controller applicability.",
    ]

    for metadata, item in matched_codes:
        context.extend([
            "",
            f"Manufacturer: {item.get('manufacturer') or metadata.get('manufacturer') or 'Not specified'}",
            f"Equipment model: {item.get('equipment_model') or metadata.get('equipment_model') or 'Not specified'}",
            f"Document: {metadata.get('document') or 'Not specified'}",
            f"Code: {item.get('code', 'Not specified')}",
            f"Description: {item.get('description', 'Not specified')}",
            f"Alarm text: {item.get('alarm_text', 'Not specified')}",
            f"Source page: {item.get('source_page', 'Not specified')}",
        ])
        for field in ("possible_causes", "troubleshooting_steps", "safety_warnings"):
            values = [str(v) for v in item.get(field, []) if v]
            if values:
                context.append(f"{field.replace('_', ' ').title()}: {'; '.join(values)}")

    for metadata, item in matched_conditions:
        context.extend([
            "",
            f"Manufacturer: {metadata.get('manufacturer') or 'Not specified'}",
            f"Document: {metadata.get('document') or 'Not specified'}",
            f"Condition: {item.get('condition')}",
            f"Source page: {item.get('printed_page', 'Not specified')}",
        ])
        for fault, remedy in item.get("faults", []):
            context.append(f"  Possible fault: {fault}")
            context.append(f"  Manual remedy: {remedy}")

    return "\n".join(context)
