import React from 'react';
import type { Equipment } from '../../types/equipment';
import { Badge } from '../UI/Badge';


interface EquipmentTableProps {
  data: Equipment[];
}

export const EquipmentTable: React.FC<EquipmentTableProps> = ({ data }) => {
  return (
    <div className="overflow-x-auto rounded-md shadow">
      <table className="min-w-full bg-charcoal-800 text-gray-200">
        <thead className="bg-charcoal-900">
          <tr>
            <th className="px-4 py-2 text-left">Equipment Name</th>
            <th className="px-4 py-2 text-left">Equipment Type</th>
            <th className="px-4 py-2 text-left">Manufacturer</th>
            <th className="px-4 py-2 text-left">Model</th>
            <th className="px-4 py-2 text-left">Location</th>
            <th className="px-4 py-2 text-left">Last Maintenance</th>
            <th className="px-4 py-2 text-left">Status</th>
          </tr>
        </thead>
        <tbody>
          {data.map((eq) => (
            <tr key={eq.id} className="border-b border-charcoal-700">
              <td className="px-4 py-2">{eq.name ?? 'Sample Name'}</td>
              <td className="px-4 py-2 capitalize">{eq.type ?? 'compressor'}</td>
              <td className="px-4 py-2">{eq.manufacturer ?? 'Sample Manufacturer'}</td>
              <td className="px-4 py-2">{eq.model ?? 'Sample Model'}</td>
              <td className="px-4 py-2">{eq.location ?? 'Sample Location'}</td>
              <td className="px-4 py-2">{eq.lastMaintenance ?? '2023-01-01'}</td>
              <td className="px-4 py-2">
                <Badge variant="primary">{eq.status ?? 'active'}</Badge>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
};
