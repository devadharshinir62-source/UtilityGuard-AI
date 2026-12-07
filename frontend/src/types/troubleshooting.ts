export type EquipmentType = 'Air Compressor' | 'VRV Unit' | 'Chiller';

export type SupportedLanguage = 'English' | 'Tamil' | 'Hindi';

export type ActionType = 'ask_question' | 'diagnose' | 'escalate';

export interface CollectedInfo {
  equipment_model: string | null;
  error_code: string | null;
  symptoms: string[];
  operating_conditions: string | null;
  unknown_fields: string[];
}

export interface LLMResponse {
  action: ActionType;
  question: string | null;
  collected_info: CollectedInfo;
  confidence: number;
  possible_causes: string[];
  troubleshooting_steps: string[];
  safety_warning: string | null;
  escalation_reason: string | null;
  sources: string[];
  evidence_summary?: string | null;
  evidence_gaps?: string[];
}

export interface StartRequest {
  equipment_type: EquipmentType;
  language?: SupportedLanguage;
}

export interface StartResponse {
  session_id: string;
  response: LLMResponse;
}

export interface ChatRequest {
  session_id: string;
  message: string;
}

export interface ChatResponse {
  session_id: string;
  response: LLMResponse;
}

export interface HealthResponse {
  status: string;
  service?: string;
  configured_provider?: string;
  configured_model?: string;
}
