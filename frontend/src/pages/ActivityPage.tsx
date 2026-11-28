import { Activity, RefreshCw } from "lucide-react";

import { projectApi } from "../api/endpoints";
import type { ActivityRead, ProjectRole, TaskStatus } from "../api/types";
import { EmptyActivityIllustration } from "../components/illustrations";
import { Avatar, Button, Card, EmptyState, ErrorBox, Spinner } from "../components/ui";
import { ROLE_LABEL, STATUS_LABEL, dayLabel, formatDateTime, timeAgo } from "../lib/format";
import { ACTION_ICON } from "../lib/icons";
import { useAsync } from "../lib/useAsync";
import { useProject } from "./ProjectLayout";

/** Chuyển một bản ghi nhật ký (do ActivityLogHandler ghi) thành câu tiếng Việt. */
function describe(entry: ActivityRead, nameOf: (id: unknown) => string): string {
  const d = entry.details ?? {};
  const title = `"${String(d.title ?? d.task_title ?? "")}"`;
  switch (entry.action) {
    case "project.created":
      return `đã tạo dự án "${String(d.project_name)}"`;
    case "member.added":
      return `đã thêm ${nameOf(d.user_id)} vào dự án với vai trò ${ROLE_LABEL[d.role as ProjectRole] ?? d.role}`;
    case "task.created":
      return `đã tạo task ${title}`;
    case "task.assigned":
      return `đã giao task ${title} cho ${nameOf(d.assignee_id)}`;
    case "task.status_changed":
      return `đã chuyển ${title} từ ${STATUS_LABEL[d.from_status as TaskStatus]} sang ${STATUS_LABEL[d.to_status as TaskStatus]}`;
    case "task.deleted":
      return `đã xóa task ${title}`;
    case "comment.added":
      return `đã bình luận trong ${title}: “${String(d.preview ?? "")}”`;
    case "task.deadline_soon":
      return `đã nhắc ${nameOf(d.assignee_id)}: task ${title} còn khoảng ${String(d.hours_left)} giờ đến hạn (${formatDateTime(String(d.deadline))})`;
    default:
      return entry.action;
  }
}

export function ActivityPage() {
  const { project } = useProject();
  const activity = useAsync(() => projectApi.activity(project.id, 100), [project.id]);

  const names = new Map(project.members.map((m) => [m.user.id, m.user.full_name]));
  const nameOf = (id: unknown) => (typeof id === "number" ? names.get(id) ?? `người dùng #${id}` : "?");

  if (activity.error) return <ErrorBox message={activity.error} onRetry={activity.reload} />;
  if (!activity.data) return <Spinner />;

  // Nhóm theo ngày (dữ liệu đã sắp mới nhất trước)
  const groups: { day: string; entries: ActivityRead[] }[] = [];
  for (const entry of activity.data) {
    const day = dayLabel(entry.created_at);
    const last = groups[groups.length - 1];
    if (last?.day === day) last.entries.push(entry);
    else groups.push({ day, entries: [entry] });
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600">
            <Activity aria-hidden className="h-5 w-5" />
          </span>
          <div>
            <h2 className="font-semibold text-slate-900">Hoạt động gần đây</h2>
            <p className="text-sm text-slate-500">100 hoạt động mới nhất — ai làm gì, lúc nào.</p>
          </div>
        </div>
        <Button variant="secondary" icon={RefreshCw} onClick={() => void activity.reload()} loading={activity.loading}>
          Tải lại
        </Button>
      </div>

      {activity.data.length === 0 && (
        <EmptyState illustration={<EmptyActivityIllustration />} title="Chưa có hoạt động" description="Tạo task, giao việc hay bình luận — mọi thao tác sẽ được ghi lại ở đây." />
      )}

      {groups.map((group) => (
        <section key={group.day}>
          <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-slate-400">{group.day}</h3>
          <Card className="px-5 py-2">
            <ol className="relative">
              {group.entries.map((entry, index) => {
                const meta = ACTION_ICON[entry.action] ?? { icon: Activity, tone: "bg-slate-50 text-slate-500 ring-slate-100" };
                const Icon = meta.icon;
                return (
                  <li key={entry.id} className="relative flex gap-4 py-3">
                    {index < group.entries.length - 1 && (
                      <span aria-hidden className="absolute left-[17px] top-12 h-[calc(100%-2.5rem)] w-px bg-slate-200" />
                    )}
                    <span className={`relative z-10 flex h-9 w-9 shrink-0 items-center justify-center rounded-full ring-4 ring-white ${meta.tone}`}>
                      <Icon aria-hidden className="h-4 w-4" />
                    </span>
                    <div className="min-w-0 flex-1 pt-1.5">
                      <p className="text-sm text-slate-700">
                        <span className="inline-flex items-center gap-1.5 align-middle">
                          {entry.actor && <Avatar user={entry.actor} size="xs" />}
                          <span className="font-semibold text-slate-900">{entry.actor?.full_name ?? "Hệ thống"}</span>
                        </span>{" "}
                        {describe(entry, nameOf)}
                      </p>
                      <p className="mt-0.5 text-xs text-slate-400" title={formatDateTime(entry.created_at)}>
                        {timeAgo(entry.created_at)}
                      </p>
                    </div>
                  </li>
                );
              })}
            </ol>
          </Card>
        </section>
      ))}
    </div>
  );
}
