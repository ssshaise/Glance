export type SecretKeyName = 
  | 'OPENAI_API_KEY'
  | 'ANTHROPIC_API_KEY'
  | 'GEMINI_API_KEY'
  | 'GROQ_API_KEY'
  | 'TAVILY_API_KEY';

export interface BackendConfig {
  port: number;
  token: string;
  version: string;
}

export interface UpdateStatusPayload {
  status: 'checking' | 'available' | 'downloading' | 'downloaded' | 'error';
  version?: string;
  percent?: number;
  error?: string;
}

export interface SnipSubmitPayload {
  x: number;
  y: number;
  width: number;
  height: number;
  points: Array<[number, number]>;
  mode: 'freehand' | 'rect';
}

export interface GlanceAPI {
  getBackendConfig: () => Promise<BackendConfig>;
  showOverlay: () => void;
  hideOverlay: () => void;
  minimizeOverlay: () => void;
  recenterOverlay: () => void;
  setAlwaysOnTop: (enabled: boolean) => void;
  startRegionSnip: () => void;
  submitSnip: (payload: SnipSubmitPayload) => void;
  cancelSnip: () => void;
  dismissMicroPill: () => void;
  expandFromMicroPill: (captureId: string) => void;
  startPillDrag: () => void;
  movePillDrag: (dx: number, dy: number) => void;
  endPillDrag: () => void;
  setSecret: (key: SecretKeyName, value: string) => Promise<boolean>;
  hasSecret: (key: SecretKeyName) => Promise<boolean>;
  deleteSecret: (key: SecretKeyName) => Promise<boolean>;
  syncSecretsToBackend: () => Promise<boolean>;
  updateHotkey: (accelerator: string) => Promise<boolean>;
  getAutoLaunch: () => Promise<boolean>;
  setAutoLaunch: (enabled: boolean) => Promise<void>;
  openExternal: (url: string) => void;
  openLogsFolder: () => void;
  checkForUpdates: () => void;
  downloadUpdate: () => void;
  quitAndInstall: () => void;
  onUpdateStatus: (callback: (payload: UpdateStatusPayload) => void) => () => void;
  onOpenSettings: (callback: () => void) => () => void;
  onOpenHistory: (callback: () => void) => () => void;
  onBackendStatus: (callback: (status: string) => void) => () => void;
  onSnipComplete: (callback: (bounds: { x: number; y: number; width: number; height: number }) => void) => () => void;
}

declare global {
  interface Window {
    glanceAPI: GlanceAPI;
  }
}
