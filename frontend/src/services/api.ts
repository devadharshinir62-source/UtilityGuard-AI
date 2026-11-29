import type { Equipment } from '../types/equipment';
import type { FaultRecord } from '../types/fault';
import type { DiagnosisState } from '../types/chat';
import type {
  EquipmentType,
  SupportedLanguage,
  StartResponse,
  ChatResponse,
  HealthResponse,
} from '../types/troubleshooting';

// Load sample JSON data (static imports for dashboard & tables)
import compressorsData from '../data/compressors.json';
import vrvUnitsData from '../data/vrvUnits.json';
import faultsData from '../data/faults.json';
import maintenanceData from '../data/maintenance.json';

// Simulated latency helper for local mock data
const delay = (ms: number) => new Promise((res) => setTimeout(res, ms));

// ==========================================
// 1. Static Dashboard & Equipment Services
// ==========================================

export const getCompressors = async (): Promise<Equipment[]> => {
  return compressorsData as Equipment[];
};

export const getVRVUnits = async (): Promise<Equipment[]> => {
  return vrvUnitsData as Equipment[];
};

export const getFaults = async (): Promise<FaultRecord[]> => {
  return faultsData as FaultRecord[];
};

export const getMaintenanceRecords = async (): Promise<any[]> => {
  return maintenanceData as any[];
};

export const getDashboardMetrics = async () => {
  try {
    const [compressors, vrvUnits, faults] = await Promise.all([
      getCompressors(),
      getVRVUnits(),
      getFaults(),
    ]);
    const totalEquipment = compressors.length + vrvUnits.length;
    const reportedFaults = faults.length;
    const openInvestigations = faults.filter((f) => f.status !== 'resolved').length;
    const resolvedCases = faults.filter((f) => f.status === 'resolved').length;
    const recentActivities = faults
      .sort((a, b) => new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime())
      .slice(0, 5);
    return {
      totalEquipment,
      reportedFaults,
      openInvestigations,
      resolvedCases,
      recentActivities,
    };
  } catch (err) {
    console.error('⚠️ getDashboardMetrics failed:', err);
    throw err;
  }
};

// ==========================================
// 2. Real FastAPI Backend Troubleshooting API
// ==========================================

export const API_BASE_URL: string =
  (import.meta.env.VITE_API_BASE_URL as string) || 'http://localhost:8000';

/**
 * Health check to verify FastAPI backend is running and reachable.
 */
export const getBackendHealth = async (): Promise<HealthResponse> => {
  const res = await fetch(`${API_BASE_URL}/health`, {
    method: 'GET',
    headers: { 'Content-Type': 'application/json' },
  });
  if (!res.ok) {
    throw new Error(`Backend health check failed with status ${res.status}`);
  }
  return res.json();
};

/**
 * Start a new troubleshooting session with the chosen equipment type.
 * Calls POST /start on the FastAPI backend.
 */
export const startTroubleshootingSession = async (
  equipmentType: EquipmentType,
  language: SupportedLanguage = 'English',
): Promise<StartResponse> => {
  const res = await fetch(`${API_BASE_URL}/start`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ equipment_type: equipmentType, language }),
  });

  if (!res.ok) {
    const errorData = await res.json().catch(() => ({}));
    const message = errorData.detail || `Server error (${res.status})`;
    throw new Error(message);
  }

  return res.json();
};

/**
 * Send a user message to the active troubleshooting session.
 * Calls POST /chat on the FastAPI backend.
 */
export const sendTroubleshootingMessage = async (
  sessionId: string,
  message: string,
): Promise<ChatResponse> => {
  const res = await fetch(`${API_BASE_URL}/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ session_id: sessionId, message }),
  });

  if (!res.ok) {
    const errorData = await res.json().catch(() => ({}));
    const errorMessage = errorData.detail || `Server error (${res.status})`;
    throw new Error(errorMessage);
  }

  return res.json();
};

// ==========================================
// 3. Legacy Mock Helpers (Preserved for compatibility)
// ==========================================

let mockDiagnosisState: DiagnosisState = {
  status: 'Information Gathering',
};

export const resetDiagnosis = () => {
  mockDiagnosisState = { status: 'Information Gathering' };
};

export const sendChatMessage = async (
  userMessage: string,
  imageBase64?: string,
): Promise<{
  assistantMessage: string;
  suggestedQuestions: string[];
  possibleCauses?: string[];
  verificationStatus: DiagnosisState['status'];
  requestMissing?: keyof DiagnosisState;
}> => {
  await delay(300);
  const lower = userMessage.toLowerCase();

  if (imageBase64) {
    mockDiagnosisState.imageBase64 = imageBase64;
  }
  if (lower.includes('compressor')) {
    mockDiagnosisState.equipmentType = 'compressor';
  }
  if (lower.includes('vrv')) {
    mockDiagnosisState.equipmentType = 'vrv';
  }
  const errorMatch = lower.match(/error[-\s]?code[:\s]*([a-z0-9-]+)/);
  if (errorMatch) {
    mockDiagnosisState.errorCode = errorMatch[1];
  }
  const symptomMatch = lower.match(/symptom[:\s]*(.+)/);
  if (symptomMatch) {
    mockDiagnosisState.symptom = symptomMatch[1];
  }

  const required: (keyof DiagnosisState)[] = ['equipmentType', 'errorCode', 'symptom'];
  const missing = required.find((k) => !(mockDiagnosisState as any)[k]);

  if (missing) {
    return {
      assistantMessage: `[Mock AI] Please provide the ${String(missing).replace(/([A-Z])/g, ' $1').toLowerCase()}.`,
      suggestedQuestions: [],
      verificationStatus: 'Information Gathering',
      requestMissing: missing,
    };
  }

  mockDiagnosisState.status = 'Verification Pending';
  return {
    assistantMessage: `[Mock AI] All required information collected. You may now click "Run Verification".`,
    suggestedQuestions: [],
    verificationStatus: mockDiagnosisState.status,
  };
};

export const runVerification = async (): Promise<{
  assistantMessage: string;
  possibleCauses: string[];
  verificationStatus: DiagnosisState['status'];
}> => {
  await delay(300);
  const causes = mockDiagnosisState.errorCode?.startsWith('e')
    ? ['Seal wear', 'Overpressure', 'Valve failure']
    : ['Coolant leak', 'Sensor drift', 'Compressor overload'];
  mockDiagnosisState.possibleCauses = causes;
  mockDiagnosisState.status = 'Mock Verification Completed';
  return {
    assistantMessage: `[Mock AI] Mock verification completed. Possible causes are listed.`,
    possibleCauses: causes,
    verificationStatus: mockDiagnosisState.status,
  };
};

export const escalateFault = async (): Promise<{ success: boolean }> => {
  await delay(200);
  mockDiagnosisState.status = 'Escalated';
  return { success: true };
};
