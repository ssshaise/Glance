import { useGlanceStore } from '../store/useGlanceStore';

let activeAudio: HTMLAudioElement | null = null;
let activeBlobUrl: string | null = null;
let activeController: AbortController | null = null;
let activeRequestSeq = 0;

function cleanupAudioOnly() {
  if (activeController) {
    activeController.abort();
    activeController = null;
  }
  if (activeAudio) {
    activeAudio.onended = null;
    activeAudio.onerror = null;
    activeAudio.pause();
    activeAudio.src = '';
    activeAudio = null;
  }
  if (activeBlobUrl) {
    URL.revokeObjectURL(activeBlobUrl);
    activeBlobUrl = null;
  }
  if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
    try {
      window.speechSynthesis.cancel();
    } catch {
      // ignore speechSynthesis cleanup errors
    }
  }
}

export function stopVoice(): void {
  activeRequestSeq += 1;
  cleanupAudioOnly();

  const { backendConfig, setVoicePlayback } = useGlanceStore.getState();
  setVoicePlayback(null, null);

  if (backendConfig) {
    fetch(`http://127.0.0.1:${backendConfig.port}/api/tts/stop`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${backendConfig.token}` }
    }).catch(() => { });
  }
}

function stripRoughMarkdownForFallback(text: string): string {
  return text
    .replace(/\[POINT:\s*[\d.]+%?,\s*[\d.]+%?(?::\s*[^\]]+)?\]/gi, '')
    .replace(/```[\s\S]*?```/g, '. Code snippet omitted. ')
    .replace(/<br\s*\/?>/gi, '. ')
    .replace(/`([^`]+)`/g, '$1')
    .replace(/\[([^\]]+)\]\([^\)]+\)/g, '$1')
    .replace(/[*_#|>-]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

/**
 * Splits long text into short leading sentence(s) + manageable chunks
 * so Chunk 1 begins speaking almost instantly while Chunk 2+ prefetch in parallel.
 */
function splitIntoSpeechChunks(rawText: string): string[] {
  const preCleaned = rawText
    .replace(/\[POINT:\s*[\d.]+%?,\s*[\d.]+%?(?::\s*[^\]]+)?\]/gi, '')
    .replace(/```[\s\S]*?```/g, '. Code snippet omitted. ')
    .replace(/<br\s*\/?>/gi, '. ')
    .trim();

  if (!preCleaned) return [];
  if (preCleaned.length <= 180) return [preCleaned];

  const segments = preCleaned
    .split(/(?<=[.!?])\s+|\n{2,}|\n/)
    .map((s) => s.trim())
    .filter(Boolean);

  if (segments.length <= 1) return [preCleaned];

  const chunks: string[] = [];
  let current = '';

  for (const seg of segments) {
    const firstLimit = chunks.length === 0 ? 150 : 380;
    if (!current) {
      current = seg;
    } else if (current.length + 1 + seg.length <= firstLimit) {
      current = `${current} ${seg}`;
    } else {
      chunks.push(current);
      current = seg;
    }
  }
  if (current) chunks.push(current);
  return chunks;
}

function playOfflineFallback(messageId: string, rawText: string, speed: number, seq: number): void {
  const { backendConfig, setVoicePlayback } = useGlanceStore.getState();
  const clean = stripRoughMarkdownForFallback(rawText);
  if (!clean || seq !== activeRequestSeq) {
    setVoicePlayback(null, null);
    return;
  }

  if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
    try {
      const utter = new SpeechSynthesisUtterance(clean);
      utter.rate = Math.max(0.7, Math.min(1.8, speed || 1.0));
      utter.onend = () => {
        if (seq === activeRequestSeq) {
          useGlanceStore.getState().setVoicePlayback(null, null);
        }
      };
      utter.onerror = () => {
        if (seq === activeRequestSeq) {
          useGlanceStore.getState().setVoicePlayback(null, null);
        }
      };
      setVoicePlayback(messageId, null);
      window.speechSynthesis.speak(utter);
      return;
    } catch {
      // fall through to backend pyttsx3
    }
  }

  if (backendConfig) {
    setVoicePlayback(messageId, null);
    fetch(`http://127.0.0.1:${backendConfig.port}/api/tts/speak`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${backendConfig.token}`
      },
      body: JSON.stringify({ text: rawText })
    }).catch(() => {
      if (seq === activeRequestSeq) {
        useGlanceStore.getState().setVoicePlayback(null, null);
      }
    });
  } else {
    setVoicePlayback(null, null);
  }
}

async function fetchSynthesizedBlob(
  backendConfig: { port: number; token: string },
  chunkText: string,
  engine: 'piper' | 'edge',
  voice: string,
  speed: number,
  signal: AbortSignal
): Promise<Blob | null> {
  const res = await fetch(`http://127.0.0.1:${backendConfig.port}/api/tts/synthesize`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${backendConfig.token}`
    },
    body: JSON.stringify({ text: chunkText, engine, voice, speed }),
    signal
  });
  if (!res.ok) return null;
  return await res.blob();
}

function playAudioBlob(blob: Blob, seq: number): Promise<boolean> {
  return new Promise((resolve) => {
    if (seq !== activeRequestSeq) {
      resolve(false);
      return;
    }

    if (activeBlobUrl) {
      URL.revokeObjectURL(activeBlobUrl);
      activeBlobUrl = null;
    }
    const blobUrl = URL.createObjectURL(blob);
    activeBlobUrl = blobUrl;

    const audio = new Audio(blobUrl);
    activeAudio = audio;

    const done = (ok: boolean) => {
      if (activeAudio === audio) {
        audio.onended = null;
        audio.onerror = null;
        activeAudio = null;
      }
      if (activeBlobUrl === blobUrl) {
        URL.revokeObjectURL(blobUrl);
        activeBlobUrl = null;
      }
      resolve(ok);
    };

    audio.onended = () => done(true);
    audio.onerror = () => done(false);
    audio.play().catch(() => done(false));
  });
}

export async function playVoice(
  messageId: string,
  text: string,
  overrideOpts?: { engine?: 'piper' | 'edge'; voice?: string; speed?: number }
): Promise<void> {
  const store = useGlanceStore.getState();

  // Toggle off if the same message is already loading or speaking
  if (store.speakingMessageId === messageId || store.loadingVoiceMessageId === messageId) {
    stopVoice();
    return;
  }

  const chunks = splitIntoSpeechChunks(text);
  if (chunks.length === 0) return;

  cleanupAudioOnly();
  const seq = ++activeRequestSeq;
  store.setVoicePlayback(null, messageId);

  const { backendConfig, ttsEngine, ttsVoice, ttsSpeed } = useGlanceStore.getState();
  const engine = overrideOpts?.engine ?? ttsEngine;
  const voice = overrideOpts?.voice ?? ttsVoice;
  const speed = overrideOpts?.speed ?? ttsSpeed;

  if (!backendConfig) {
    playOfflineFallback(messageId, text, speed, seq);
    return;
  }

  const controller = new AbortController();
  activeController = controller;

  try {
    // Start synthesizing Chunk 1 immediately, and prefetch Chunk 2 in parallel
    let nextPromise: Promise<Blob | null> | null = fetchSynthesizedBlob(
      backendConfig,
      chunks[0],
      engine,
      voice,
      speed,
      controller.signal
    );

    for (let i = 0; i < chunks.length; i++) {
      if (seq !== activeRequestSeq || controller.signal.aborted) return;

      const currentBlobPromise = nextPromise!;
      nextPromise =
        i + 1 < chunks.length
          ? fetchSynthesizedBlob(backendConfig, chunks[i + 1], engine, voice, speed, controller.signal)
          : null;

      const blob = await currentBlobPromise;
      if (seq !== activeRequestSeq || controller.signal.aborted) return;

      if (!blob) {
        // If backend failed on Chunk 1, fall back cleanly to offline speechSynthesis
        if (i === 0) {
          playOfflineFallback(messageId, text, speed, seq);
          return;
        }
        break;
      }

      if (i === 0) {
        useGlanceStore.getState().setVoicePlayback(messageId, null);
      }
      const played = await playAudioBlob(blob, seq);
      if (!played || seq !== activeRequestSeq || controller.signal.aborted) break;
    }

    if (seq === activeRequestSeq) {
      cleanupAudioOnly();
      useGlanceStore.getState().setVoicePlayback(null, null);
    }
  } catch (err: any) {
    if (err?.name === 'AbortError' || seq !== activeRequestSeq) return;
    playOfflineFallback(messageId, text, speed, seq);
  }
}
