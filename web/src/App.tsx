import { OverlayPanel } from "./components/OverlayPanel"

function App() {
  return (
    <div className="min-h-screen bg-transparent">
      {/* We use bg-transparent here so when embedded in QWebEngineView it's transparent */}
      <OverlayPanel />
    </div>
  )
}

export default App
