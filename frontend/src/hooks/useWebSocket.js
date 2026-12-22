import { useEffect, useRef, useState } from "react";
import { tokenStorage } from "../services/api";

function resolveWsUrl(token) {
  const configured = import.meta.env.VITE_WS_URL;
  if (configured) {
    return `${configured}?token=${encodeURIComponent(token)}`;
  }
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${protocol}//${window.location.host}/ws/dashboard?token=${encodeURIComponent(token)}`;
}

export function useWebSocket(onEvent) {
  const [status, setStatus] = useState("disconnected");
  const handlerRef = useRef(onEvent);
  handlerRef.current = onEvent;

  useEffect(() => {
    let ws = null;
    let reconnectTimer = null;
    let pingTimer = null;
    let cancelled = false;
    let attempt = 0;

    const connect = () => {
      const token = tokenStorage.getAccess();
      if (!token || cancelled) return;

      setStatus("connecting");
      try {
        ws = new WebSocket(resolveWsUrl(token));
      } catch {
        setStatus("error");
        return;
      }

      ws.onopen = () => {
        if (cancelled) return;
        attempt = 0;
        setStatus("connected");
        pingTimer = setInterval(() => {
          if (ws?.readyState === WebSocket.OPEN) {
            ws.send("ping");
          }
        }, 25000);
      };

      ws.onmessage = (event) => {
        try {
          const parsed = JSON.parse(event.data);
          if (parsed?.event && parsed.event !== "pong") {
            handlerRef.current?.(parsed.event, parsed.data);
          }
        } catch {
          // ignore malformed messages
        }
      };

      ws.onerror = () => {
        setStatus("error");
      };

      ws.onclose = () => {
        if (pingTimer) clearInterval(pingTimer);
        if (cancelled) return;
        setStatus("disconnected");
        attempt += 1;
        const delay = Math.min(1000 * 2 ** Math.min(attempt, 5), 30000);
        reconnectTimer = setTimeout(connect, delay);
      };
    };

    connect();

    return () => {
      cancelled = true;
      if (pingTimer) clearInterval(pingTimer);
      if (reconnectTimer) clearTimeout(reconnectTimer);
      if (ws) ws.close();
    };
  }, []);

  return status;
}
