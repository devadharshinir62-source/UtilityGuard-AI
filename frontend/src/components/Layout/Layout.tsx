import React from 'react';
import Header from './Header';

interface LayoutProps {
  children: React.ReactNode;
}

const Layout: React.FC<LayoutProps> = ({ children }) => {
  return (
    <div className="flex flex-col h-screen bg-[#080c1a] text-gray-100 overflow-hidden font-sans">
      <Header />
      <main className="flex-1 min-h-0 block lg:flex lg:flex-col overflow-y-auto lg:overflow-hidden bg-[#080c1a]">
        {children}
      </main>
    </div>
  );
};

export default Layout;
