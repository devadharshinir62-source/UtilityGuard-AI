import React, { useContext } from 'react';
import { ThemeContext } from '../../context/ThemeContext';
import { Sun, Moon, ShieldCheck, Activity } from 'lucide-react';

const Header: React.FC = () => {
  const { darkMode, toggleTheme } = useContext(ThemeContext);

  return (
    <header className="flex items-center justify-between bg-[#0a0f20]/95 backdrop-blur-md px-4 md:px-6 py-2 border-b border-gray-800/80 shadow-md flex-shrink-0 z-20">
      <div className="flex items-center gap-3">
        <div className="flex items-center justify-center w-7 h-7 rounded bg-teal-500/10 border border-teal-500/30 text-teal">
          <Activity className="w-4 h-4 text-teal" />
        </div>
        <div>
          <div className="flex items-center gap-2">
            <span className="text-xs font-black tracking-widest text-teal uppercase font-mono">DICV</span>
            <span className="text-gray-600">|</span>
            <span className="text-xs font-semibold tracking-wider text-gray-200 uppercase">
              AI Troubleshooting Assistant
            </span>
            <span className="hidden sm:inline-flex items-center gap-1 text-[10px] uppercase font-mono px-1.5 py-0.5 rounded bg-emerald-950/60 border border-emerald-500/30 text-emerald-400">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span>
              Operational
            </span>
          </div>
          <div className="text-[10px] text-gray-400 tracking-tight">
            Industrial Utility & Diagnostic Intelligence System
          </div>
        </div>
      </div>

      <div className="flex items-center gap-3">
        <div className="hidden md:flex items-center gap-1.5 text-[11px] text-gray-400 bg-charcoal-900/80 px-2.5 py-1 rounded border border-gray-800">
          <ShieldCheck className="w-3.5 h-3.5 text-teal" />
          <span>Safety LOTO Protocol Active</span>
        </div>

        <button
          onClick={toggleTheme}
          className="flex items-center gap-1.5 rounded-md bg-charcoal-800 hover:bg-charcoal-700 px-2.5 py-1 text-xs text-gray-300 hover:text-white border border-gray-700/60 transition shadow-sm"
          aria-label="Toggle theme"
        >
          {darkMode ? <Moon className="w-3.5 h-3.5 text-amber-300" /> : <Sun className="w-3.5 h-3.5 text-amber-400" />}
          <span className="hidden sm:inline">{darkMode ? 'Dark' : 'Light'}</span>
        </button>
      </div>
    </header>
  );
};

export default Header;
