// equipment.d.ts
export interface Equipment {
  id: string;
  name: string;
  manufacturer: string;
  model: string;
  status: 'operational' | 'maintenance' | 'fault';
  /** Optional equipment type/category */
  type?: string;
  /** Optional location description */
  location?: string;
  /** Optional last maintenance date */
  lastMaintenance?: string;
}


