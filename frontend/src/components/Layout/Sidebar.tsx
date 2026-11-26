
import { NavLink } from 'react-router-dom';
import { LayoutDashboard, Wrench, ListChecks } from 'lucide-react';

interface SidebarProps {
  isOpen: boolean;
  toggle: () => void;
}

const Sidebar: React.FC<SidebarProps> = ({ isOpen, toggle }) => {
  const navItems = [
    { name: 'AI Troubleshooting', path: '/ai-troubleshooting', icon: Wrench },
    { name: 'Dashboard', path: '/dashboard', icon: LayoutDashboard },
  ];

  return (
    <nav className="h-full flex flex-col">
      {/* Toggle button */}
      <button
        onClick={toggle}
        className="p-2 text-gray-300 hover:text-white focus:outline-none"
        aria-label={isOpen ? 'Collapse sidebar' : 'Expand sidebar'}
      >
        {isOpen ? <ListChecks size={20} /> : <ListChecks size={20} />}
      </button>
             <ul className="mt-4 flex-1 space-y-2 list-none pl-2">
        {navItems.map((item) => {
          const Icon = item.icon;
          return (
            <li key={item.path}>
              <NavLink
                to={item.path}
                className={({ isActive }) =>
                  `flex items-center gap-3 px-4 py-2 rounded-md transition-colors no-underline ${
                    isActive ? 'bg-teal text-gray-900' : 'text-gray-300 hover:bg-gray-700 hover:text-white'
                  }`
                }
              >
                                 <Icon size={20} className="flex-shrink-0 mr-2" />
                {isOpen && <span className="whitespace-nowrap">{item.name}</span>}
              </NavLink>
            </li>
          );
        })}
      </ul>
    </nav>
  );
};

export default Sidebar;
