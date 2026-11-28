// Giữ danh sách thông báo + kết nối WebSocket realtime.
// Component khác có thể "lắng nghe" thông báo mới qua subscribe() (vd: board tự tải lại).
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";

import { notificationApi } from "../api/endpoints";
import type { NotificationRead } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { useToast } from "../components/ToastProvider";

type Listener = (notification: NotificationRead) => void;
export type ConnectionState = "connecting" | "open" | "closed";

interface NotificationState {
  items: NotificationRead[];
  unreadCount: number;
  connection: ConnectionState;
  refresh: () => Promise<void>;
  markRead: (id: number) => Promise<void>;
  markAllRead: () => Promise<void>;
  subscribe: (listener: Listener) => () => void;
}

const NotificationContext = createContext<NotificationState | null>(null);

const PING_INTERVAL_MS = 25_000;
const MAX_RETRY_DELAY_MS = 30_000;

export function NotificationProvider({ children }: { children: ReactNode }) {
  const { token } = useAuth();
  const toast = useToast();
  const [items, setItems] = useState<NotificationRead[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [connection, setConnection] = useState<ConnectionState>("closed");
  const listeners = useRef(new Set<Listener>());

  const refresh = useCallback(async () => {
    const data = await notificationApi.list(30);
    setItems(data.items);
    setUnreadCount(data.unread_count);
  }, []);

  // WebSocket: tự kết nối lại với độ trễ tăng dần khi mất kết nối
  useEffect(() => {
    if (!token) {
      setItems([]);
      setUnreadCount(0);
      return;
    }
    refresh().catch(() => undefined);

    let socket: WebSocket | null = null;
    let pingTimer: number | undefined;
    let retryTimer: number | undefined;
    let retryDelay = 1000;
    let stopped = false;

    const connect = () => {
      setConnection("connecting");
      const protocol = window.location.protocol === "https:" ? "wss" : "ws";
      socket = new WebSocket(`${protocol}://${window.location.host}/api/ws?token=${encodeURIComponent(token)}`);

      socket.onopen = () => {
        retryDelay = 1000;
        setConnection("open");
        pingTimer = window.setInterval(() => socket?.send("ping"), PING_INTERVAL_MS);
        refresh().catch(() => undefined); // bù các thông báo lỡ trong lúc mất kết nối
      };
      socket.onmessage = (event: MessageEvent<string>) => {
        if (event.data === "pong") return;
        try {
          const message = JSON.parse(event.data) as { type: string; data: NotificationRead };
          if (message.type !== "notification") return;
          setItems((current) => [message.data, ...current.filter((n) => n.id !== message.data.id)].slice(0, 50));
          setUnreadCount((count) => count + 1);
          toast.show("info", message.data.title, message.data.message);
          listeners.current.forEach((listener) => listener(message.data));
        } catch {
          /* bỏ qua message không đúng định dạng */
        }
      };
      socket.onclose = () => {
        window.clearInterval(pingTimer);
        setConnection("closed");
        if (stopped) return;
        retryTimer = window.setTimeout(connect, retryDelay);
        retryDelay = Math.min(retryDelay * 2, MAX_RETRY_DELAY_MS);
      };
    };
    connect();

    return () => {
      stopped = true;
      window.clearInterval(pingTimer);
      window.clearTimeout(retryTimer);
      socket?.close();
    };
  }, [token, refresh, toast]);

  const markRead = useCallback(
    async (id: number) => {
      await notificationApi.markRead(id);
      await refresh(); // lấy lại unread_count chuẩn từ server
    },
    [refresh],
  );

  const markAllRead = useCallback(async () => {
    await notificationApi.markAllRead();
    setItems((current) => current.map((n) => ({ ...n, is_read: true })));
    setUnreadCount(0);
  }, []);

  const subscribe = useCallback((listener: Listener) => {
    listeners.current.add(listener);
    return () => {
      listeners.current.delete(listener);
    };
  }, []);

  const value = useMemo(
    () => ({ items, unreadCount, connection, refresh, markRead, markAllRead, subscribe }),
    [items, unreadCount, connection, refresh, markRead, markAllRead, subscribe],
  );
  return <NotificationContext.Provider value={value}>{children}</NotificationContext.Provider>;
}

export function useNotifications(): NotificationState {
  const context = useContext(NotificationContext);
  if (!context) throw new Error("useNotifications phải nằm trong <NotificationProvider>");
  return context;
}
