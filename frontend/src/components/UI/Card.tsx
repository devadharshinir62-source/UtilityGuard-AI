import React from 'react';
import classNames from 'classnames';

type CardProps = {
  title?: string;
  children: React.ReactNode;
  className?: string;
};

export const Card: React.FC<CardProps> = ({ title, children, className = '' }) => (
  <div className={classNames('bg-navy rounded-lg shadow-lg p-4 text-gray-100', className)}>
    {title && <h2 className="text-lg font-medium mb-2 text-teal">{title}</h2>}
    {children}
  </div>
);
