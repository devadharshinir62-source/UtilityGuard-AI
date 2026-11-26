import { useContext } from 'react';
import { ThemeContext } from '../../context/ThemeContext';
import { Sun, Moon } from 'lucide-react';

const Header: React.FC = () => {
  const { darkMode, toggleTheme } = useContext(ThemeContext);

  return (
    <header className="flex items-center justify-between bg-navy px-4 py-2 shadow-md">
      <div className="text-sm font-semibold text-teal">AI POWERED TROUBLESHOOTING ASSISTANT</div>
      <button
        onClick={toggleTheme}
        className="flex items-center gap-2 rounded-md bg-charcoal px-3 py-1 text-gray-200 hover:bg-gray-700 transition-colors"
        aria-label="Toggle dark mode"
      >
        {darkMode ? <Moon size={20} /> : <Sun size={20} />}
        <span>{darkMode ? 'Dark' : 'Light'} Mode</span>
      </button>
    </header>
  );
};

export default Header;
