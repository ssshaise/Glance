import { useEffect, useRef, useState, useCallback } from 'react';
import { useGlanceStore } from '../store/useGlanceStore';
import { playVoice } from '../lib/voicePlayer';

export function useGlanceSocket() {
  const socketRef = useRef<WebSocket | null>(null);
  const [isConnected, setIsConnected] = useState(false);

  useEffect(() => {
    let active = true;

    async function initSocket() {
      try {
        if (!window.glanceAPI) return;
        const config = await window.glanceAPI.getBackendConfig();
        if (!active) return;
        useGlanceStore.getState().setBackendConfig(config);
        void useGlanceStore.getState().refreshAuthSession();

        // Fetch active model and voice preferences on connect
        fetch(`http://127.0.0.1:${config.port}/api/config`, {
          headers: { Authorization: `Bearer ${config.token}` }
        })
          .then((r) => r.json())
          .then((d) => {
            if (!active || !d) return;
            const store = useGlanceStore.getState();
            if (d.model && d.model !== 'default') {
              store.setActiveModel(d.model);
            }
            store.setTtsSettings({
              ttsEnabled: typeof d.tts_enabled === 'boolean' ? d.tts_enabled : undefined,
              ttsEngine: d.tts_engine === 'edge' ? 'edge' : d.tts_engine === 'piper' ? 'piper' : undefined,
              ttsVoice: typeof d.tts_voice === 'string' ? d.tts_voice : undefined,
              ttsSpeed: typeof d.tts_speed === 'number' ? d.tts_speed : undefined,
              ttsAutoRead: typeof d.tts_auto_read === 'boolean' ? d.tts_auto_read : undefined
            });
          })
          .catch(() => {});

        const wsUrl = `ws://127.0.0.1:${config.port}/ws?token=${config.token}`;
        const ws = new WebSocket(wsUrl);

        ws.onopen = () => {
          if (!active) return;
          setIsConnected(true);
        };

        ws.onmessage = (event) => {
          try {
            const payload = JSON.parse(event.data);
            const store = useGlanceStore.getState();

            if (payload.type === 'auth_required') {
              void store.refreshAuthSession();
              window.glanceAPI?.showOverlay?.();
              return;
            }

            if (payload.type === 'capture') {
              const state = payload.state;

              const isWaiting = Boolean(
                payload.waiting_for_selection ||
                !state.selected_text ||
                state.selected_text.startsWith('(No text') ||
                state.selected_text.startsWith('__GLANCE_SENTINEL_')
              );

              if (isWaiting) {
                // Do not wipe an active or streaming chat when Glance is restored without a new selection
                if (store.messages.length === 0 && !store.isStreaming) {
                  store.setCapturedState(state);
                  store.setWaitingForSelection(true);
                  store.resetStream();
                  store.setMessages([]);
                }
                store.setActiveTab('chat');
                window.glanceAPI?.showOverlay?.();
                return;
              }

              store.setCapturedState(state);
              store.setActiveTab('chat');
              store.setActiveToolCall(null);
              store.setWaitingForSelection(false);
              const reqId = `req_${Date.now()}`;
              store.setActiveRequestId(reqId);
              store.setMessages([]);
              store.startThinking(
                payload.is_snip || state.is_snip
                  ? 'Inspecting circled region...'
                  : 'Thinking & analyzing selection...'
              );
              ws.send(JSON.stringify({
                type: 'start_analysis',
                request_id: reqId,
                state
              }));
              window.glanceAPI?.showOverlay?.();
              return;
            }

            // Enforce request_id matching on streaming responses if request_id is present
            const activeRequestId = store.activeRequestId;
            if (!activeRequestId || (payload.request_id && payload.request_id !== activeRequestId)) {
              return;
            }

            switch (payload.type) {
              case 'token':
                store.addToken(payload.token || payload.content || '');
                break;
              case 'tool':
              case 'tool_call':
                store.setActiveToolCall({
                  tool: payload.tool || 'search',
                  status: payload.status || 'running',
                  query: payload.query,
                  results_count: payload.results_count,
                  summary: payload.summary
                });
                if (payload.status === 'running' && payload.query) {
                  store.appendThinkingStep(`Searching web: "${payload.query}"`);
                }
                break;
              case 'status':
                if (payload.content) {
                  store.appendThinkingStep(payload.content);
                }
                break;
              case 'plan':
                store.setThinkingPlan({
                  plan: payload.plan || '',
                  searchQueries: payload.search_queries || [],
                  classification: payload.classification || ''
                });
                break;
              case 'cancelled':
                store.setStreamComplete();
                break;
              case 'finished': {
                store.setStreamComplete();
                const state = useGlanceStore.getState();
                if (state.ttsAutoRead && state.ttsEnabled && state.messages.length > 0) {
                  const lastMsg = state.messages[state.messages.length - 1];
                  if (lastMsg?.sender === 'ai' && lastMsg.text.trim()) {
                    void playVoice(lastMsg.id, lastMsg.text);
                  }
                }
                break;
              }
              case 'error':
                store.setBackendError(payload.error || payload.content || 'An error occurred.');
                break;
            }
          } catch (e) {
            console.error('[Socket Message Error]', e);
          }
        };

        ws.onclose = () => {
          if (!active) return;
          setIsConnected(false);
          setTimeout(initSocket, 2500);
        };

        ws.onerror = (err) => {
          console.error('[WebSocket Error]', err);
        };

        socketRef.current = ws;
      } catch (err) {
        console.error('Failed to initialize socket connection:', err);
      }
    }

    const unsubAuth = window.glanceAPI?.onAuthUpdated?.(() => {
      void useGlanceStore.getState().refreshAuthSession();
    });

    initSocket();

    return () => {
      active = false;
      unsubAuth?.();
      if (socketRef.current) {
        socketRef.current.close();
      }
    };
  }, []);

  const sendCancel = useCallback((requestId: string) => {
    if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
      socketRef.current.send(JSON.stringify({ type: 'cancel_stream', request_id: requestId }));
    }
    useGlanceStore.getState().resetStream();
  }, []);

  const sendQuery = useCallback((query: string, currentState: any) => {
    if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
      const reqId = `req_${Date.now()}`;
      useGlanceStore.getState().setActiveRequestId(reqId);
      useGlanceStore.getState().startThinking('Thinking & planning response...');
      socketRef.current.send(JSON.stringify({
        type: 'user_query',
        request_id: reqId,
        query,
        state: currentState
      }));
    }
  }, []);

  return { isConnected, sendCancel, sendQuery, socketRef };
}
