import { useGlanceStore } from '../store/useGlanceStore';
import { AppWindow, Monitor, FileCode, ShieldCheck } from 'lucide-react';

export function ContextTab() {
  const { capturedState } = useGlanceStore();

  if (!capturedState) {
    return (
      <div className="flex flex-col items-center justify-center flex-1 p-8 text-center text-zinc-500 dark:text-zinc-400">
        <div className="w-10 h-10 rounded-xl bg-black/[0.04] dark:bg-white/[0.04] border border-black/[0.08] dark:border-white/[0.08] flex items-center justify-center mb-3">
          <Monitor className="w-4.5 h-4.5 text-zinc-500 dark:text-zinc-400 stroke-[1.6]" />
        </div>
        <p className="text-[13px] font-medium text-zinc-800 dark:text-zinc-200">No screen context captured</p>
        <p className="text-[11.5px] text-zinc-500 mt-1 max-w-[260px]">
          Highlight text on screen or press Alt+G to inspect active window context.
        </p>
      </div>
    );
  }

  const screenshot = capturedState.screenshot_b64 || capturedState.image;

  return (
    <div className="flex-1 p-4 space-y-3 overflow-y-auto min-h-0">
      {/* Target Application Card */}
      <div className="p-3 rounded-xl bg-white/80 dark:bg-white/[0.025] border border-black/[0.07] dark:border-white/[0.07] space-y-1.5">
        <div className="flex items-center gap-2 text-zinc-700 dark:text-zinc-300 text-[11.5px] font-medium">
          <AppWindow className="w-3.5 h-3.5 text-zinc-500 dark:text-zinc-400" />
          <span>Active Window</span>
        </div>
        <p className="text-[12px] text-zinc-800 dark:text-zinc-200 font-mono break-all bg-black/[0.04] dark:bg-black/30 px-2.5 py-1.5 rounded-lg border border-black/[0.06] dark:border-white/[0.05] select-text">
          {capturedState.window_title || 'Unknown Window'}
        </p>
      </div>

      {/* Target Snippet */}
      {capturedState.selected_text && (
        <div className="p-3 rounded-xl bg-white/80 dark:bg-white/[0.025] border border-black/[0.07] dark:border-white/[0.07] space-y-1.5">
          <div className="flex items-center justify-between text-zinc-700 dark:text-zinc-300 text-[11.5px] font-medium">
            <div className="flex items-center gap-2">
              <FileCode className="w-3.5 h-3.5 text-zinc-500 dark:text-zinc-400" />
              <span>Extracted Target</span>
            </div>
            <span className="text-[10px] text-zinc-500 font-normal tabular-nums">
              {capturedState.selected_text.length} chars
            </span>
          </div>
          <div className="text-[12px] text-zinc-800 dark:text-zinc-300 font-mono bg-black/[0.04] dark:bg-black/30 p-2.5 rounded-lg border border-black/[0.06] dark:border-white/[0.05] max-h-36 overflow-y-auto whitespace-pre-wrap break-words select-text">
            {capturedState.selected_text}
          </div>
        </div>
      )}

      {/* Surrounding Context */}
      {capturedState.page_context && (
        <div className="p-3 rounded-xl bg-white/80 dark:bg-white/[0.025] border border-black/[0.07] dark:border-white/[0.07] space-y-1.5">
          <div className="flex items-center gap-2 text-zinc-700 dark:text-zinc-300 text-[11.5px] font-medium">
            <ShieldCheck className="w-3.5 h-3.5 text-zinc-500 dark:text-zinc-400" />
            <span>Accessibility & OCR Context</span>
          </div>
          <div className="text-[11.5px] text-zinc-600 dark:text-zinc-400 bg-black/[0.04] dark:bg-black/30 p-2.5 rounded-lg border border-black/[0.06] dark:border-white/[0.05] max-h-28 overflow-y-auto whitespace-pre-wrap break-words select-text">
            {capturedState.page_context}
          </div>
        </div>
      )}

      {/* Attached Document Context */}
      {capturedState.attached_doc_text && (
        <div className="p-3 rounded-xl bg-white/80 dark:bg-white/[0.025] border border-black/[0.07] dark:border-white/[0.07] space-y-1.5">
          <div className="flex items-center justify-between text-zinc-700 dark:text-zinc-300 text-[11.5px] font-medium">
            <div className="flex items-center gap-2">
              <FileCode className="w-3.5 h-3.5 text-zinc-500 dark:text-zinc-400" />
              <span>Attached Document ({capturedState.attached_doc_name || 'Document'})</span>
            </div>
            <span className="text-[10px] text-zinc-500 font-normal tabular-nums">
              {capturedState.attached_doc_text.length} chars
            </span>
          </div>
          <div className="text-[11.5px] text-zinc-700 dark:text-zinc-300 bg-black/[0.04] dark:bg-black/30 p-2.5 rounded-lg border border-black/[0.06] dark:border-white/[0.05] max-h-36 overflow-y-auto whitespace-pre-wrap break-words select-text">
            {capturedState.attached_doc_text}
          </div>
        </div>
      )}

      {/* Visual Context Preview */}
      {screenshot && (
        <div className="p-3 rounded-xl bg-white/80 dark:bg-white/[0.025] border border-black/[0.07] dark:border-white/[0.07] space-y-2">
          <div className="flex items-center justify-between text-zinc-700 dark:text-zinc-300 text-[11.5px] font-medium">
            <span>Visual Context</span>
            <span className="text-[10px] text-zinc-500">Privacy Redacted</span>
          </div>
          <div className="rounded-lg overflow-hidden border border-black/[0.08] dark:border-white/[0.08] bg-zinc-900 dark:bg-black max-h-48 flex items-center justify-center">
            <img
              src={`data:image/jpeg;base64,${screenshot}`}
              alt="Screen Context"
              className="w-full object-contain max-h-48"
            />
          </div>
        </div>
      )}
    </div>
  );
}
