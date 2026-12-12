import { useEffect } from 'react';
import { IncidentDetail } from './components/IncidentDetail';
import { IncidentQueue } from './components/IncidentQueue';
import { Login } from './components/Login';
import { NetworkHealth, ResourcesPanel, SheltersPanel, SimulatorPanel } from './components/SidePanels';
import { TopBar } from './components/TopBar';
import { MapView } from './map/MapView';
import { MobilePage } from './pages/MobilePage';
import { RelayPage } from './pages/RelayPage';
import { useApp } from './state/store';

export default function App() {
  const { phase, mode, view, boot, refresh, toast } = useApp();

  useEffect(() => {
    void boot();
  }, [boot]);

  useEffect(() => {
    if (phase !== 'ready') return;
    // Live: polling is the fallback for the WebSocket channel. Demo: keeps "last sync" honest.
    const t = window.setInterval(() => void refresh(), mode === 'live' ? 10_000 : 15_000);
    return () => window.clearInterval(t);
  }, [phase, mode, refresh]);

  if (phase === 'booting')
    return (
      <div className="gate">
        <div className="muted">Connecting to the Disaster OS API…</div>
      </div>
    );
  if (phase === 'login')
    return (
      <>
        <Login />
        {toast && <div className="toast">{toast}</div>}
      </>
    );

  return (
    <div className="app">
      <TopBar />
      {view === 'overview' && (
        <main className="overview">
          <IncidentQueue />
          <div style={{ position: 'relative', minHeight: 0, display: 'grid' }}>
            <MapView />
            <IncidentDetail />
          </div>
          <aside className="col right">
            <SimulatorPanel />
            <NetworkHealth />
            <SheltersPanel />
            <ResourcesPanel />
          </aside>
        </main>
      )}
      {view === 'relay' && <RelayPage />}
      {view === 'mobile' && (
        <main style={{ overflow: 'auto' }}>
          <div style={{ padding: '14px 26px 0', display: 'flex', gap: 10, alignItems: 'center' }}>
            <span className="demo-badge">MOBILE APP UI PROTOTYPE</span>
            <span className="muted">
              Browser render of the Android screens, driven by the{' '}
              {mode === 'live' ? 'live server simulation' : 'local demo world'} (real SOS packet, real
              evacuation plan). The Android app implements these screens in React Native.
            </span>
          </div>
          <MobilePage />
        </main>
      )}
      {toast && <div className="toast">{toast}</div>}
    </div>
  );
}
