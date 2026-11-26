import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Wrench } from 'lucide-react';
import { DashboardCard } from '../components/UI/DashboardCard';
import { getDashboardMetrics } from '../services/api';

const Dashboard: React.FC = () => {
  const [metrics, setMetrics] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetch = async () => {
      try {
        const data = await getDashboardMetrics();
        setMetrics(data);
      } catch (err) {
        console.error('Failed to load dashboard metrics', err);
        setMetrics({ error: err instanceof Error ? err.message : String(err) });
      } finally {
        setLoading(false);
      }
    };
    fetch();
  }, []);

  if (loading) return <div className="text-gray-300">Loading dashboard…</div>;
if (metrics?.error) return <div className="text-red-400">Failed to load dashboard data.</div>;

  return (
    <div className="space-y-8">
      {/* Quick Action Banner to AI Troubleshooting */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 p-5 bg-navy border border-gray-700 rounded-lg shadow-sm">
        <div>
          <h2 className="text-lg font-semibold text-white">Equipment Troubleshooting</h2>
          <p className="text-sm text-gray-300 mt-1">Start an AI-guided diagnostic session for Air Compressors or VRV Units.</p>
        </div>
        <Link
          to="/ai-troubleshooting"
          className="px-4 py-2 bg-teal hover:bg-teal-600 text-gray-900 font-semibold rounded-md transition-colors flex items-center gap-2 no-underline whitespace-nowrap"
        >
          <Wrench size={18} />
          Launch AI Assistant
        </Link>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <DashboardCard title="Total Equipment" value={metrics.totalEquipment} />
        <DashboardCard title="Active Faults" value={metrics.reportedFaults} />
        <DashboardCard title="Open Investigations" value={metrics.openInvestigations} />
        <DashboardCard title="Resolved Cases" value={metrics.resolvedCases} />
      </div>

      {/* Recent Activity */}
      <section>
        <h2 className="text-xl font-semibold text-teal mb-2">Recent Activity</h2>
        <ul className="space-y-2">
          {metrics.recentActivities.map((act: any, idx: number) => (
            <li key={idx} className="p-3 bg-charcoal-800 rounded-md text-gray-200">
              <span className="font-medium">{act.equipmentId}</span> – {act.status} ({new Date(act.timestamp).toLocaleString()})
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
};

export default Dashboard;
