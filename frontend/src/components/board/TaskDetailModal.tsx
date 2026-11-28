import {
  AlignLeft,
  Flag,
  CalendarClock,
  CircleCheck,
  Clock,
  CornerLeftUp,
  ListTree,
  MessageSquare,
  RefreshCw,
  RotateCcw,
  Save,
  Scale,
  Send,
  Trash2,
  UserRound,
  Wand2,
  type LucideIcon,
} from "lucide-react";
import { useEffect, useState, type FormEvent, type ReactNode } from "react";

import { errorMessage } from "../../api/client";
import { taskApi } from "../../api/endpoints";
import type {
  MemberRead,
  ProjectRole,
  TaskDetail,
  TaskNode,
  TaskPriority,
  TaskType,
  TaskUpdatePayload,
} from "../../api/types";
import {
  PRIORITY_LABEL,
  STATUS_COLOR,
  STATUS_LABEL,
  TYPE_LABEL,
  deadlineHint,
  formatDateTime,
  fromLocalInput,
  isOverdue,
  timeAgo,
  toLocalInput,
} from "../../lib/format";
import { STATUS_ICON } from "../../lib/icons";
import { useAsync } from "../../lib/useAsync";
import { useToast } from "../ToastProvider";
import {
  Avatar,
  Button,
  ErrorBox,
  Modal,
  ProgressBar,
  SectionTitle,
  Spinner,
  StatusBadge,
  TypeBadge,
  inputClass,
} from "../ui";

const CHILD_TYPES: Record<TaskType, TaskType[]> = {
  story: ["feature", "bug"],
  feature: ["feature", "bug"],
  bug: [],
};

interface FormState {
  title: string;
  description: string;
  priority: TaskPriority;
  deadline: string;
  assigneeId: string;
}

function toForm(task: TaskDetail): FormState {
  return {
    title: task.title,
    description: task.description ?? "",
    priority: task.priority,
    deadline: toLocalInput(task.deadline),
    assigneeId: task.assignee ? String(task.assignee.id) : "",
  };
}

function diff(task: TaskDetail, form: FormState): TaskUpdatePayload {
  const original = toForm(task);
  const changes: TaskUpdatePayload = {};
  if (form.title.trim() !== original.title) changes.title = form.title.trim();
  if (form.description !== original.description) changes.description = form.description || null;
  if (form.priority !== original.priority) changes.priority = form.priority;
  if (form.deadline !== original.deadline) changes.deadline = fromLocalInput(form.deadline);
  if (form.assigneeId !== original.assigneeId) changes.assignee_id = form.assigneeId ? Number(form.assigneeId) : null;
  return changes;
}

function SubtaskTree({ nodes, onOpen }: { nodes: TaskNode[]; onOpen: (id: number) => void }) {
  return (
    <ul className="space-y-0.5">
      {nodes.map((node) => (
        <li key={node.id}>
          <button
            type="button"
            onClick={() => onOpen(node.id)}
            className="flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-left hover:bg-slate-50"
          >
            <TypeBadge type={node.task_type} compact />
            <span className={`min-w-0 flex-1 truncate text-sm ${node.status === "done" ? "text-slate-400 line-through" : "text-slate-800"}`}>
              {node.title}
            </span>
            {node.subtasks.length > 0 && <span className="text-xs tabular-nums text-slate-500">{node.progress}%</span>}
            <StatusBadge status={node.status} />
          </button>
          {node.subtasks.length > 0 && (
            <div className="ml-4 border-l border-slate-200 pl-2">
              <SubtaskTree nodes={node.subtasks} onOpen={onOpen} />
            </div>
          )}
        </li>
      ))}
    </ul>
  );
}

/** Một dòng thuộc tính ở cột phải (kiểu Jira / Linear). */
function PropertyRow({ icon: Icon, label, children, htmlFor }: { icon: LucideIcon; label: string; children: ReactNode; htmlFor?: string }) {
  return (
    <div className="grid grid-cols-[124px_1fr] items-center gap-2">
      <label htmlFor={htmlFor} className="flex items-center gap-1.5 whitespace-nowrap text-xs font-medium text-slate-500">
        <Icon aria-hidden className="h-3.5 w-3.5" />
        {label}
      </label>
      <div className="min-w-0">{children}</div>
    </div>
  );
}

export function TaskDetailModal({
  taskId,
  projectId,
  members,
  myRole,
  onClose,
  onChanged,
  onOpenTask,
}: {
  taskId: number;
  projectId: number;
  members: MemberRead[];
  myRole: ProjectRole;
  onClose: () => void;
  onChanged: () => void;
  onOpenTask: (id: number) => void;
}) {
  const toast = useToast();
  const task = useAsync(() => taskApi.get(taskId), [taskId]);
  const comments = useAsync(() => taskApi.comments(taskId), [taskId]);
  const [form, setForm] = useState<FormState | null>(null);
  const [busy, setBusy] = useState(false);
  const [comment, setComment] = useState("");
  const [childTitle, setChildTitle] = useState("");
  const [childType, setChildType] = useState<TaskType>("feature");
  const [childDescription, setChildDescription] = useState("");

  useEffect(() => {
    if (task.data) {
      setForm(toForm(task.data));
      setChildType(CHILD_TYPES[task.data.task_type][0] ?? "feature");
    }
  }, [task.data]);

  /** Chạy một thao tác, báo lỗi bằng toast, tải lại task + board khi thành công. */
  const act = async (action: () => Promise<unknown>, success?: string) => {
    setBusy(true);
    try {
      await action();
      if (success) toast.show("success", success);
      await task.reload();
      onChanged();
      return true;
    } catch (error) {
      toast.show("error", "Thao tác thất bại", errorMessage(error));
      return false;
    } finally {
      setBusy(false);
    }
  };

  if (task.error) {
    return (
      <Modal title="Chi tiết task" onClose={onClose}>
        <ErrorBox message={task.error} />
      </Modal>
    );
  }
  if (!task.data || !form) {
    return (
      <Modal title="Chi tiết task" onClose={onClose}>
        <Spinner />
      </Modal>
    );
  }

  const data = task.data;
  const changes = diff(data, form);
  const dirty = Object.keys(changes).length > 0;
  const canDelete = myRole === "owner" || myRole === "manager";
  const childTypes = CHILD_TYPES[data.task_type];
  const overdue = isOverdue(data.deadline, data.status);

  const save = (event: FormEvent) => {
    event.preventDefault();
    void act(() => taskApi.update(taskId, changes), "Đã lưu thay đổi");
  };

  const autoAssign = (strategy: string) =>
    act(async () => {
      const result = await taskApi.autoAssign(taskId, strategy);
      toast.show("info", `Đã giao cho ${result.suggestion.suggested.full_name}`, result.suggestion.reason);
    });

  const remove = async () => {
    const extra = data.subtasks.length ? ` và ${data.subtasks.length} task con` : "";
    if (!window.confirm(`Xóa task "${data.title}"${extra}?`)) return;
    if (await act(() => taskApi.remove(taskId), "Đã xóa task")) onClose();
  };

  const addComment = async (event: FormEvent) => {
    event.preventDefault();
    const content = comment.trim();
    if (!content) return;
    try {
      await taskApi.addComment(taskId, content);
      setComment("");
      await comments.reload();
    } catch (error) {
      toast.show("error", "Không gửi được bình luận", errorMessage(error));
    }
  };

  const addChild = async (event: FormEvent) => {
    event.preventDefault();
    const ok = await act(
      () =>
        taskApi.create(projectId, {
          title: childTitle.trim(),
          task_type: childType,
          parent_id: taskId,
          description: childType === "bug" ? childDescription.trim() : null,
        }),
      "Đã thêm task con",
    );
    if (ok) {
      setChildTitle("");
      setChildDescription("");
    }
  };

  return (
    <Modal
      wide
      onClose={onClose}
      title={
        <div className="flex flex-wrap items-center gap-2">
          <TypeBadge type={data.task_type} />
          <span className="text-sm font-medium text-slate-400">#{data.id}</span>
          <StatusBadge status={data.status} />
          {data.parent_id && (
            <button
              type="button"
              className="inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-xs font-medium text-indigo-600 hover:bg-indigo-50"
              onClick={() => onOpenTask(data.parent_id!)}
            >
              <CornerLeftUp aria-hidden className="h-3.5 w-3.5" />
              Task cha #{data.parent_id}
            </button>
          )}
        </div>
      }
    >
      <form onSubmit={save}>
        <div className="grid gap-8 lg:grid-cols-[1fr_330px]">
          {/* ---------- Cột trái: nội dung ---------- */}
          <div className="min-w-0 space-y-7">
            <input
              className="w-full rounded-lg border-0 px-2 py-1 text-xl font-semibold text-slate-900 ring-1 ring-transparent placeholder:text-slate-300 hover:ring-slate-200 focus:ring-2 focus:ring-indigo-500"
              value={form.title}
              onChange={(e) => setForm({ ...form, title: e.target.value })}
              maxLength={200}
              aria-label="Tiêu đề"
            />

            <section>
              <SectionTitle icon={AlignLeft}>Mô tả</SectionTitle>
              <textarea
                className={`${inputClass} min-h-[120px]`}
                value={form.description}
                onChange={(e) => setForm({ ...form, description: e.target.value })}
                placeholder="Thêm mô tả chi tiết..."
                aria-label="Mô tả"
              />
            </section>

            {/* Task con (Composite) */}
            <section>
              <SectionTitle
                icon={ListTree}
                action={data.subtasks.length > 0 && <span className="text-xs font-medium tabular-nums text-slate-500">{data.progress}% hoàn thành</span>}
              >
                Task con
              </SectionTitle>
              {data.subtasks.length > 0 && (
                <div className="mb-3 space-y-2 rounded-xl border border-slate-200 p-2">
                  <div className="px-2 pt-1">
                    <ProgressBar value={data.progress} />
                  </div>
                  <SubtaskTree nodes={data.subtasks} onOpen={onOpenTask} />
                </div>
              )}
              {childTypes.length === 0 ? (
                <p className="text-xs text-slate-500">Bug không thể có task con.</p>
              ) : data.status === "done" ? (
                <p className="text-xs text-slate-500">Task đã Done — mở lại trước khi thêm task con.</p>
              ) : (
                <div className="space-y-2">
                  <div className="flex gap-2">
                    <div className="w-32 shrink-0">
                      <select className={inputClass} value={childType} onChange={(e) => setChildType(e.target.value as TaskType)} aria-label="Loại task con">
                        {childTypes.map((type) => (
                          <option key={type} value={type}>
                            {TYPE_LABEL[type]}
                          </option>
                        ))}
                      </select>
                    </div>
                    <input
                      className={inputClass}
                      placeholder="Tiêu đề task con"
                      value={childTitle}
                      onChange={(e) => setChildTitle(e.target.value)}
                      maxLength={200}
                      onKeyDown={(e) => {
                        if (e.key === "Enter") {
                          e.preventDefault();
                          if (childTitle.trim() && !(childType === "bug" && !childDescription.trim())) void addChild(e);
                        }
                      }}
                    />
                    <Button
                      variant="secondary"
                      disabled={busy || !childTitle.trim() || (childType === "bug" && !childDescription.trim())}
                      onClick={(e) => void addChild(e)}
                    >
                      Thêm
                    </Button>
                  </div>
                  {childType === "bug" && (
                    <textarea
                      className={`${inputClass} min-h-[60px]`}
                      placeholder="Bug bắt buộc có mô tả: các bước tái hiện lỗi"
                      value={childDescription}
                      onChange={(e) => setChildDescription(e.target.value)}
                    />
                  )}
                </div>
              )}
            </section>

            {/* Bình luận */}
            <section>
              <SectionTitle icon={MessageSquare}>
                Bình luận {comments.data && comments.data.length > 0 && <span className="font-normal text-slate-400">({comments.data.length})</span>}
              </SectionTitle>
              {comments.data?.length === 0 && <p className="mb-3 text-xs text-slate-500">Chưa có bình luận.</p>}
              <ul className="mb-4 space-y-4">
                {comments.data?.map((c) => (
                  <li key={c.id} className="flex gap-3">
                    <Avatar user={c.author} size="md" />
                    <div className="min-w-0 flex-1">
                      <p className="text-xs text-slate-500">
                        <span className="font-semibold text-slate-800">{c.author?.full_name ?? "Người dùng đã xóa"}</span>
                        <span className="mx-1.5">·</span>
                        {timeAgo(c.created_at)}
                      </p>
                      <p className="mt-1 whitespace-pre-wrap rounded-xl rounded-tl-sm bg-slate-50 px-3 py-2 text-sm text-slate-700 ring-1 ring-slate-100">
                        {c.content}
                      </p>
                    </div>
                  </li>
                ))}
              </ul>
              <div className="flex items-end gap-2">
                <textarea
                  className={`${inputClass} min-h-[44px]`}
                  placeholder="Viết bình luận..."
                  value={comment}
                  onChange={(e) => setComment(e.target.value)}
                  maxLength={5000}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) void addComment(e);
                  }}
                />
                <Button icon={Send} disabled={!comment.trim()} onClick={(e) => void addComment(e)}>
                  Gửi
                </Button>
              </div>
              <p className="mt-1 text-[11px] text-slate-400">Ctrl + Enter để gửi nhanh</p>
            </section>
          </div>

          {/* ---------- Cột phải: thuộc tính & thao tác ---------- */}
          <aside className="space-y-5 lg:border-l lg:border-slate-100 lg:pl-6">
            <section className="space-y-3">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">Thuộc tính</h3>
              <PropertyRow icon={STATUS_ICON[data.status]} label="Trạng thái">
                <StatusBadge status={data.status} />
              </PropertyRow>
              <PropertyRow icon={UserRound} label="Người phụ trách" htmlFor={`assignee-${taskId}`}>
                <select
                  id={`assignee-${taskId}`}
                  className={`${inputClass} py-1.5`}
                  value={form.assigneeId}
                  onChange={(e) => setForm({ ...form, assigneeId: e.target.value })}
                >
                  <option value="">Chưa giao</option>
                  {members.map((m) => (
                    <option key={m.user.id} value={m.user.id}>
                      {m.user.full_name}
                    </option>
                  ))}
                </select>
              </PropertyRow>
              <PropertyRow icon={Flag} label="Độ ưu tiên" htmlFor={`priority-${taskId}`}>
                <select
                  id={`priority-${taskId}`}
                  className={`${inputClass} py-1.5`}
                  value={form.priority}
                  onChange={(e) => setForm({ ...form, priority: e.target.value as TaskPriority })}
                >
                  {(Object.keys(PRIORITY_LABEL) as TaskPriority[]).map((p) => (
                    <option key={p} value={p}>
                      {PRIORITY_LABEL[p]}
                    </option>
                  ))}
                </select>
              </PropertyRow>
              <PropertyRow icon={CalendarClock} label="Deadline" htmlFor={`deadline-${taskId}`}>
                <input
                  id={`deadline-${taskId}`}
                  className={`${inputClass} py-1.5`}
                  type="datetime-local"
                  value={form.deadline}
                  onChange={(e) => setForm({ ...form, deadline: e.target.value })}
                />
              </PropertyRow>
              {data.deadline && (
                <p className={`text-right text-xs font-medium ${overdue ? "text-red-600" : "text-slate-500"}`}>
                  {data.status === "done" ? "Đã hoàn thành" : deadlineHint(data.deadline)}
                </p>
              )}
              <div className="flex gap-2 pt-1">
                <Button variant="secondary" size="sm" icon={RotateCcw} disabled={!dirty || busy} onClick={() => setForm(toForm(data))}>
                  Hủy
                </Button>
                <Button type="submit" size="sm" icon={Save} className="flex-1" disabled={!dirty || busy || !form.title.trim()}>
                  Lưu thay đổi
                </Button>
              </div>
            </section>

            <section className="space-y-2 border-t border-slate-100 pt-5">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">Chuyển trạng thái</h3>
              <div className="flex flex-col gap-2">
                {data.allowed_statuses.map((status) => {
                  const Icon = STATUS_ICON[status];
                  return (
                    <Button
                      key={status}
                      variant="secondary"
                      className="justify-start"
                      disabled={busy}
                      onClick={() => void act(() => taskApi.changeStatus(taskId, status), `Đã chuyển sang ${STATUS_LABEL[status]}`)}
                    >
                      <Icon aria-hidden className="h-4 w-4" style={{ color: STATUS_COLOR[status] }} />
                      Chuyển sang {STATUS_LABEL[status]}
                    </Button>
                  );
                })}
              </div>
              <p className="text-[11px] leading-relaxed text-slate-500">Chỉ hiện bước hợp lệ theo vòng đời task. Có thể hoàn tác trên board.</p>
            </section>

            <section className="space-y-2 border-t border-slate-100 pt-5">
              <h3 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-400">
                <Wand2 aria-hidden className="h-3.5 w-3.5" /> Gợi ý phân công
              </h3>
              <div className="grid grid-cols-2 gap-2">
                <Button variant="subtle" size="sm" icon={Scale} disabled={busy} onClick={() => void autoAssign("least_busy")}>
                  Ít việc nhất
                </Button>
                <Button variant="subtle" size="sm" icon={RefreshCw} disabled={busy} onClick={() => void autoAssign("round_robin")}>
                  Xoay vòng
                </Button>
              </div>
            </section>

            <dl className="space-y-2 border-t border-slate-100 pt-5 text-xs">
              <div className="flex items-center justify-between text-slate-500">
                <dt className="flex items-center gap-1.5">
                  <Clock aria-hidden className="h-3.5 w-3.5" /> Tạo lúc
                </dt>
                <dd className="text-slate-700">{formatDateTime(data.created_at)}</dd>
              </div>
              <div className="flex items-center justify-between text-slate-500">
                <dt className="flex items-center gap-1.5">
                  <CircleCheck aria-hidden className="h-3.5 w-3.5" /> Hoàn thành
                </dt>
                <dd className="text-slate-700">{formatDateTime(data.completed_at)}</dd>
              </div>
            </dl>

            {canDelete && (
              <Button variant="danger" icon={Trash2} className="w-full" disabled={busy} onClick={() => void remove()}>
                Xóa task
              </Button>
            )}
          </aside>
        </div>
      </form>
    </Modal>
  );
}
