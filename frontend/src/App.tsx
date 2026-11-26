import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import { ThemeProvider } from './context/ThemeContext';
import Layout from './components/Layout/Layout';
import Dashboard from './pages/Dashboard';
import AITroubleshooting from './pages/AITroubleshooting';

function App() {
  return (
    <ThemeProvider>
      <Router>
        <Layout>
          <Routes>
            {/* Primary application landing route */}
            <Route path="/" element={<Navigate to="/ai-troubleshooting" replace />} />
            <Route path="/ai-troubleshooting" element={<AITroubleshooting />} />
            <Route path="/dashboard" element={<Dashboard />} />

            {/* Fallback redirect */}
            <Route path="*" element={<Navigate to="/ai-troubleshooting" replace />} />
          </Routes>
        </Layout>
      </Router>
    </ThemeProvider>
  );
}

export default App;
