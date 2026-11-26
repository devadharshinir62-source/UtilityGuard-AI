// src/types/chat.d.ts

export interface DiagnosisState {
  status: 'Information Gathering' | 'Verification Pending' | 'Mock Verification Completed' | 'Escalated';
  equipmentType?: 'compressor' | 'vrv';
  errorCode?: string;
  symptom?: string;
  imageBase64?: string; // optional preview image
  possibleCauses?: string[];
}
