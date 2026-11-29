import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import { ThemeProvider } from './context/ThemeContext';
import Layout from './components/Layout/Layout';
import AITroubleshooting from './pages/AITroubleshooting';

function App() {
  return (
    <ThemeProvider>
      <Router>
        <Layout>
          <Routes>
            {/* Primary application landing route - direct entry to AI Troubleshooting */}
            <Route path="/" element={<AITroubleshooting />} />
            <Route path="/ai-troubleshooting" element={<AITroubleshooting />} />

            {/* Fallback redirect */}
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Layout>
      </Router>
    </ThemeProvider>
  );
}

export default App;
