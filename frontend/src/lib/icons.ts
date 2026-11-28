// Ánh xạ khái niệm nghiệp vụ -> icon (lucide-react). Một chỗ duy nhất để giao diện nhất quán.
import {
  AlarmClock,
  ArrowDown,
  ArrowRightLeft,
  ArrowUp,
  BookOpen,
  Bug,
  CircleCheck,
  CircleDashed,
  ClipboardCheck,
  Crown,
  Eye,
  Flame,
  FolderPlus,
  MessageSquare,
  Minus,
  PlusCircle,
  ShieldCheck,
  Sparkles,
  Timer,
  Trash2,
  User,
  UserCheck,
  UserPlus,
  Users,
  type LucideIcon,
} from "lucide-react";

import type { NotificationType, ProjectRole, TaskPriority, TaskStatus, TaskType } from "../api/types";

export const TYPE_ICON: Record<TaskType, LucideIcon> = {
  feature: Sparkles,
  bug: Bug,
  story: BookOpen,
};

export const PRIORITY_ICON: Record<TaskPriority, LucideIcon> = {
  low: ArrowDown,
  medium: Minus,
  high: ArrowUp,
  urgent: Flame,
};

export const STATUS_ICON: Record<TaskStatus, LucideIcon> = {
  todo: CircleDashed,
  in_progress: Timer,
  review: Eye,
  done: CircleCheck,
};

export const ROLE_ICON: Record<ProjectRole, LucideIcon> = {
  owner: Crown,
  manager: ShieldCheck,
  member: User,
};

export const NOTIFICATION_ICON: Record<NotificationType, LucideIcon> = {
  task_assigned: ClipboardCheck,
  status_changed: ArrowRightLeft,
  comment_added: MessageSquare,
  deadline_soon: AlarmClock,
  member_added: Users,
};

export const NOTIFICATION_TONE: Record<NotificationType, string> = {
  task_assigned: "bg-indigo-50 text-indigo-600",
  status_changed: "bg-sky-50 text-sky-600",
  comment_added: "bg-emerald-50 text-emerald-600",
  deadline_soon: "bg-amber-50 text-amber-600",
  member_added: "bg-violet-50 text-violet-600",
};

export const ACTION_ICON: Record<string, { icon: LucideIcon; tone: string }> = {
  "project.created": { icon: FolderPlus, tone: "bg-violet-50 text-violet-600 ring-violet-100" },
  "member.added": { icon: UserPlus, tone: "bg-sky-50 text-sky-600 ring-sky-100" },
  "task.created": { icon: PlusCircle, tone: "bg-indigo-50 text-indigo-600 ring-indigo-100" },
  "task.assigned": { icon: UserCheck, tone: "bg-emerald-50 text-emerald-600 ring-emerald-100" },
  "task.status_changed": { icon: ArrowRightLeft, tone: "bg-orange-50 text-orange-600 ring-orange-100" },
  "task.deleted": { icon: Trash2, tone: "bg-rose-50 text-rose-600 ring-rose-100" },
  "comment.added": { icon: MessageSquare, tone: "bg-teal-50 text-teal-600 ring-teal-100" },
  "task.deadline_soon": { icon: AlarmClock, tone: "bg-amber-50 text-amber-600 ring-amber-100" },
};
