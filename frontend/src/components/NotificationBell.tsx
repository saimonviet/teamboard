import { Bell, CheckCheck } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";

import { errorMessage } from "../api/client";
import type { NotificationRead } from "../api/types";
import { timeAgo } from "../lib/format";
import { NOTIFICATION_ICON, NOTIFICATION_TONE } from "../lib/icons";
import { useNotifications } from "../notifications/NotificationContext";
import { EmptyInboxIllustration } from "./illustrations";
import { useToast } from "./ToastProvider";

type Filter = "all" | "unread";

export function NotificationBell() {
  const { items, unreadCount, connection, markRead, markAllRead } = useNotifications();
  const [open, setOpen] = useState(false);
  const [filter, setFilter] = useState<Filter>("all");
  const container = useRef<HTMLDivElement>(null);
  const navigate = useNavigate();
  const toast = useToast();

  useEffect(() => {
    if (!open) return;
    const close = (event: MouseEvent) => {
      if (!container.current?.contains(event.target as Node)) setOpen(false);
    };
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", close);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  const openNotification = async (notification: NotificationRead) => {
    setOpen(false);
    try {
      if (!notification.is_read) await markRead(notification.id);
    } catch (error) {
      toast.show("error", "Không đánh dấu được", errorMessage(error));
    }
    if (notification.project_id) {
      const query = notification.task_id ? `?task=${notification.task_id}` : "";
      navigate(`/projects/${notification.project_id}${query}`);
    }
  };

  const visible = filter === "unread" ? items.filter((n) => !n.is_read) : items;
  const live = connection === "open";

  return (
    <div className="relative" ref={container}>
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        className={`relative flex h-10 w-10 items-center justify-center rounded-full transition-colors ${
          open ? "bg-slate-100 text-slate-900" : "text-slate-500 hover:bg-slate-100 hover:text-slate-900"
        }`}
        aria-label={`Thông báo, ${unreadCount} chưa đọc`}
        aria-expanded={open}
      >
        <Bell aria-hidden className="h-5 w-5" />
        {unreadCount > 0 && (
          <span className="absolute -right-0.5 -top-0.5 min-w-[1.25rem] rounded-full bg-red-500 px-1 text-center text-[11px] font-bold leading-5 text-white ring-2 ring-white">
            {unreadCount > 99 ? "99+" : unreadCount}
          </span>
        )}
        <span
          className={`absolute bottom-1.5 right-1.5 h-2 w-2 rounded-full ring-2 ring-white ${
            live ? "bg-emerald-500" : connection === "connecting" ? "bg-amber-400" : "bg-slate-400"
          }`}
          title={live ? "Đang nhận realtime" : "Mất kết nối realtime, đang thử lại"}
        />
      </button>

      {open && (
        <div className="absolute right-0 z-30 mt-2 w-[26rem] max-w-[calc(100vw-1.5rem)] animate-pop-in overflow-hidden rounded-2xl bg-white shadow-lift ring-1 ring-slate-900/5">
          <div className="flex items-center justify-between px-4 pb-2 pt-4">
            <div>
              <p className="text-sm font-semibold text-slate-900">Thông báo</p>
              <p className="flex items-center gap-1.5 text-xs text-slate-500">
                <span className={`h-1.5 w-1.5 rounded-full ${live ? "bg-emerald-500" : "bg-slate-400"}`} />
                {live ? "Cập nhật theo thời gian thực" : "Đang kết nối lại..."}
              </p>
            </div>
            <button
              type="button"
              className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-xs font-medium text-indigo-600 hover:bg-indigo-50 disabled:text-slate-400 disabled:hover:bg-transparent"
              disabled={unreadCount === 0}
              onClick={() => markAllRead().catch((e) => toast.show("error", "Lỗi", errorMessage(e)))}
            >
              <CheckCheck aria-hidden className="h-3.5 w-3.5" />
              Đánh dấu tất cả đã đọc
            </button>
          </div>

          <div className="flex gap-1 border-b border-slate-100 px-4" role="tablist">
            {(
              [
                ["all", "Tất cả"],
                ["unread", `Chưa đọc (${unreadCount})`],
              ] as [Filter, string][]
            ).map(([value, label]) => (
              <button
                key={value}
                type="button"
                role="tab"
                aria-selected={filter === value}
                onClick={() => setFilter(value)}
                className={`-mb-px border-b-2 px-2 pb-2 text-xs font-medium ${
                  filter === value ? "border-indigo-600 text-indigo-700" : "border-transparent text-slate-500 hover:text-slate-800"
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          <ul className="max-h-[26rem] overflow-y-auto scrollbar-thin">
            {visible.length === 0 && (
              <li className="flex flex-col items-center px-6 py-8 text-center">
                <EmptyInboxIllustration />
                <p className="mt-3 text-sm font-medium text-slate-700">
                  {filter === "unread" ? "Bạn đã đọc hết thông báo" : "Chưa có thông báo nào"}
                </p>
                <p className="text-xs text-slate-500">Khi được giao việc hay có bình luận mới, thông báo sẽ hiện ở đây.</p>
              </li>
            )}
            {visible.map((notification) => {
              const Icon = NOTIFICATION_ICON[notification.type];
              return (
                <li key={notification.id}>
                  <button
                    type="button"
                    onClick={() => void openNotification(notification)}
                    className={`flex w-full gap-3 px-4 py-3 text-left transition-colors hover:bg-slate-50 ${
                      notification.is_read ? "" : "bg-indigo-50/40"
                    }`}
                  >
                    <span className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-full ${NOTIFICATION_TONE[notification.type]}`}>
                      <Icon aria-hidden className="h-4 w-4" />
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="flex items-center gap-2">
                        <span className="text-sm font-semibold text-slate-900">{notification.title}</span>
                        {!notification.is_read && <span className="h-2 w-2 rounded-full bg-indigo-600" aria-label="chưa đọc" />}
                      </span>
                      <span className="mt-0.5 block text-sm text-slate-600">{notification.message}</span>
                      <span className="mt-1 block text-xs text-slate-400">{timeAgo(notification.created_at)}</span>
                    </span>
                  </button>
                </li>
              );
            })}
          </ul>
        </div>
      )}
    </div>
  );
}
