import { useState, useEffect } from 'react';
import { RefreshCw, DownloadCloud, CheckCircle2, X } from 'lucide-react';
import type { UpdateStatusPayload } from '../../../electron/preload/types';

export function UpdateBanner() {
  const [updateInfo, setUpdateInfo] = useState<UpdateStatusPayload | null>(null);
  const [dismissed, setDismissed] = useState(false);

  useEffect(() => {
    if (!window.glanceAPI) return;
    const unsub = window.glanceAPI.onUpdateStatus((payload) => {
      setUpdateInfo(payload);
      if (payload.status === 'available' || payload.status === 'downloaded') {
        setDismissed(false);
      }
    });
    return unsub;
  }, []);

  if (!updateInfo || dismissed || updateInfo.status === 'checking') {
    return null;
  }

  if (updateInfo.status === 'available') {
    return (
      <div className="bg-black/[0.04] dark:bg-white/[0.06] text-zinc-800 dark:text-zinc-200 px-3.5 py-1.5 flex items-center justify-between text-[11.5px] border-b border-black/[0.07] dark:border-white/[0.08] backdrop-blur-sm">
        <div className="flex items-center gap-1.5">
          <DownloadCloud className="w-3.5 h-3.5 text-zinc-600 dark:text-zinc-300" />
          <span>Glance v{updateInfo.version} is available.</span>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => window.glanceAPI?.downloadUpdate()}
            className="bg-zinc-900 text-white dark:bg-zinc-100 dark:text-zinc-950 font-semibold px-2 py-0.5 rounded text-[11px] hover:opacity-90 transition-opacity"
          >
            Download
          </button>
          <button onClick={() => setDismissed(true)} className="text-zinc-500 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-zinc-100">
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>
    );
  }

  if (updateInfo.status === 'downloading') {
    return (
      <div className="bg-black/[0.04] dark:bg-white/[0.05] text-zinc-800 dark:text-zinc-200 px-3.5 py-1.5 flex items-center justify-between text-[11.5px] border-b border-black/[0.07] dark:border-white/[0.08] backdrop-blur-sm">
        <div className="flex items-center gap-2">
          <RefreshCw className="w-3.5 h-3.5 animate-spin text-zinc-600 dark:text-zinc-300" />
          <span>Downloading update: {updateInfo.percent || 0}%</span>
        </div>
      </div>
    );
  }

  if (updateInfo.status === 'downloaded') {
    return (
      <div className="bg-emerald-600/90 text-white px-3.5 py-1.5 flex items-center justify-between text-[11.5px] border-b border-white/10 backdrop-blur-sm">
        <div className="flex items-center gap-1.5">
          <CheckCircle2 className="w-3.5 h-3.5" />
          <span>Update downloaded. Restart Glance to apply.</span>
        </div>
        <button
          onClick={() => window.glanceAPI?.quitAndInstall()}
          className="bg-white text-emerald-950 font-semibold px-2 py-0.5 rounded text-[11px] hover:bg-zinc-100 transition-colors"
        >
          Restart Now
        </button>
      </div>
    );
  }

  return null;
}
