import type { ProjectRole, TaskPriority, TaskStatus, TaskType } from "../api/types";

export const STATUS_ORDER: TaskStatus[] = ["todo", "in_progress", "review", "done"];

export const STATUS_LABEL: Record<TaskStatus, string> = {
  todo: "To Do",
  in_progress: "In Progress",
  review: "Review",
  done: "Done",
};

// Màu categorical theo thứ tự cố định (slot 1-4 của bảng màu đã kiểm tra CVD).
// Màu đi theo THỰC THỂ (trạng thái), dùng giống nhau ở board và mọi biểu đồ.
export const STATUS_COLOR: Record<TaskStatus, string> = {
  todo: "#257de0",
  in_progress: "#f47230",
  review: "#00b894",
  done: "#f2a600",
};

export const TYPE_LABEL: Record<TaskType, string> = { feature: "Feature", bug: "Bug", story: "Story" };

export const TYPE_STYLE: Record<TaskType, string> = {
  feature: "bg-sky-50 text-sky-700 ring-sky-200",
  bug: "bg-rose-50 text-rose-700 ring-rose-200",
  story: "bg-violet-50 text-violet-700 ring-violet-200",
};

export const TYPE_DESCRIPTION: Record<TaskType, string> = {
  feature: "Tính năng mới",
  bug: "Lỗi cần sửa",
  story: "Nhóm nhiều việc",
};

export const PRIORITY_LABEL: Record<TaskPriority, string> = {
  low: "Thấp",
  medium: "Trung bình",
  high: "Cao",
  urgent: "Khẩn cấp",
};

export const PRIORITY_STYLE: Record<TaskPriority, string> = {
  low: "text-slate-500",
  medium: "text-slate-700",
  high: "text-orange-700",
  urgent: "text-red-700 font-semibold",
};

export const ROLE_LABEL: Record<ProjectRole, string> = {
  owner: "Chủ dự án",
  manager: "Quản lý",
  member: "Thành viên",
};

/** Backend (SQLite) có thể trả datetime không múi giờ — coi là UTC. */
export function parseDate(value: string): Date {
  return new Date(/[zZ]|[+-]\d\d:\d\d$/.test(value) ? value : `${value}Z`);
}

export function formatDateTime(value: string | null): string {
  if (!value) return "—";
  return parseDate(value).toLocaleString("vi-VN", { dateStyle: "short", timeStyle: "short" });
}

export function formatDate(value: string | null): string {
  if (!value) return "—";
  return parseDate(value).toLocaleDateString("vi-VN", { day: "2-digit", month: "2-digit" });
}

export function formatFullDate(value: string | null): string {
  if (!value) return "—";
  return parseDate(value).toLocaleDateString("vi-VN", { day: "2-digit", month: "2-digit", year: "numeric" });
}

const relative = new Intl.RelativeTimeFormat("vi", { numeric: "auto" });

export function timeAgo(value: string): string {
  const seconds = Math.round((parseDate(value).getTime() - Date.now()) / 1000);
  const abs = Math.abs(seconds);
  if (abs < 60) return relative.format(seconds, "second");
  if (abs < 3600) return relative.format(Math.round(seconds / 60), "minute");
  if (abs < 86400) return relative.format(Math.round(seconds / 3600), "hour");
  return relative.format(Math.round(seconds / 86400), "day");
}

export function isOverdue(deadline: string | null, status: TaskStatus): boolean {
  return !!deadline && status !== "done" && parseDate(deadline).getTime() < Date.now();
}

/** <input type="datetime-local"> dùng giờ địa phương; backend nhận ISO có múi giờ. */
export function toLocalInput(value: string | null): string {
  if (!value) return "";
  const date = parseDate(value);
  const offset = date.getTimezoneOffset() * 60_000;
  return new Date(date.getTime() - offset).toISOString().slice(0, 16);
}

export function fromLocalInput(value: string): string | null {
  return value ? new Date(value).toISOString() : null;
}

/** Nhóm theo ngày cho dòng thời gian: "Hôm nay", "Hôm qua" hoặc ngày cụ thể. */
export function dayLabel(value: string): string {
  const date = parseDate(value);
  const today = new Date();
  const startOf = (d: Date) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
  const diffDays = Math.round((startOf(today) - startOf(date)) / 86_400_000);
  if (diffDays === 0) return "Hôm nay";
  if (diffDays === 1) return "Hôm qua";
  return date.toLocaleDateString("vi-VN", { weekday: "long", day: "2-digit", month: "2-digit", year: "numeric" });
}

/** "Còn 3 ngày" / "Trễ 2 ngày" / "Hôm nay" cho chip deadline. */
export function deadlineHint(deadline: string): string {
  const diffHours = (parseDate(deadline).getTime() - Date.now()) / 3_600_000;
  if (diffHours < 0) {
    const days = Math.floor(-diffHours / 24);
    return days >= 1 ? `Trễ ${days} ngày` : "Trễ hạn";
  }
  if (diffHours < 24) return `Còn ${Math.max(1, Math.ceil(diffHours))} giờ`;
  return `Còn ${Math.ceil(diffHours / 24)} ngày`;
}

export function firstName(fullName: string): string {
  return fullName.trim().split(/\s+/).pop() ?? fullName;
}

/** Chữ đầu của từ đầu và từ cuối: "Nguyễn Văn An" -> "NA", "Đồ án Kanban" -> "ĐK". */
export function initials(name: string): string {
  const words = name.split(/\s+/).filter(Boolean);
  if (words.length === 0) return "?";
  const first = words[0][0] ?? "";
  const last = words.length > 1 ? words[words.length - 1][0] ?? "" : "";
  return (first + last).toUpperCase();
}
