// fault.d.ts
export interface FaultRecord {
  id: string;
  equipmentId: string;
  errorCode: string;
  symptom: string;
  severity: 'critical' | 'warning' | 'info';
  status: 'open' | 'investigating' | 'resolved';
  timestamp: string; // ISO string
}
