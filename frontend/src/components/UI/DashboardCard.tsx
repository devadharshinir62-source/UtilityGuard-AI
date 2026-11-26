import React from 'react';
import classNames from 'classnames';

type DashboardCardProps = {
  title: string;
  value: string | number;
  icon?: React.ReactNode;
  className?: string;
};

export const DashboardCard: React.FC<DashboardCardProps> = ({ title, value, icon, className = '' }) => {
  return (
    <div className={classNames('flex items-center p-4 bg-charcoal-800 rounded-lg shadow-md', className)}>
      {icon && <div className="mr-4 text-teal-400">{icon}</div>}
      <div>
        <h3 className="text-sm font-medium text-gray-300">{title}</h3>
        <p className="text-2xl font-bold text-gray-100">{value}</p>
      </div>
    </div>
  );
};
