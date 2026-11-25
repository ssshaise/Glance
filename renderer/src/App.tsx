import { useState, useEffect } from 'react';
import { OverlayPanel } from './components/OverlayPanel';
import { SnipCanvas } from './components/SnipCanvas';
import { MicroPill } from './components/MicroPill';

function App() {
  const [route, setRoute] = useState(window.location.hash);

  useEffect(() => {
    const handleHashChange = () => {
      setRoute(window.location.hash);
    };
    window.addEventListener('hashchange', handleHashChange);
    return () => window.removeEventListener('hashchange', handleHashChange);
  }, []);

  if (route === '#/snip') {
    return <SnipCanvas />;
  }

  if (route === '#/pill') {
    return <MicroPill />;
  }

  return (
    <div className="h-screen w-screen bg-transparent overflow-hidden">
      <OverlayPanel />
    </div>
  );
}

export default App;
