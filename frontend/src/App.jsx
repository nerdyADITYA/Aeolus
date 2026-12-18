import { useState } from 'react';
import { SiteProvider } from './state/SiteContext.jsx';
import { useTheme } from './hooks/useTheme.js';
import TopBar from './components/layout/TopBar.jsx';
import DemoBanner from './components/layout/DemoBanner.jsx';
import { SiteChoiceContext, initialSlug, chooseSlug } from './components/layout/SiteSwitcher.jsx';
import Footer from './components/layout/Footer.jsx';
import Dashboard from './pages/Dashboard.jsx';
import TurbinePage from './pages/TurbinePage.jsx';
import { useRoute } from './hooks/useRoute.js';

export default function App() {
  const { theme, toggle } = useTheme();
  const route = useRoute();
  const [slug, setSlug] = useState(initialSlug);   // Aditya: which demo site is shown; null outside the online demo
  return (
    <SiteChoiceContext.Provider value={{ slug, choose: (s) => { chooseSlug(s); setSlug(s); } }}>
      <SiteProvider key={slug}>
        <div className="wrap">
          <DemoBanner />
          <TopBar theme={theme} onToggleTheme={toggle} route={route} />
          <main>
            {route === 'turbine' ? <TurbinePage /> : <Dashboard />}
          </main>
          <Footer />
        </div>
      </SiteProvider>
    </SiteChoiceContext.Provider>
  );
}
