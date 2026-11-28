import { useSortable } from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import { CalendarClock, CornerDownRight, ListChecks } from "lucide-react";

import type { TaskCard } from "../../api/types";
import { deadlineHint, formatDate, isOverdue, parseDate } from "../../lib/format";
import { Avatar, PriorityBadge, ProgressBar, TypeBadge } from "../ui";

export const taskDndId = (id: number) => `t-${id}`;

function DeadlineChip({ deadline, done }: { deadline: string; done: boolean }) {
  const overdue = !done && isOverdue(deadline, "todo");
  const soon = !done && !overdue && parseDate(deadline).getTime() - Date.now() < 24 * 3_600_000;
  const tone = overdue
    ? "bg-red-50 text-red-700 ring-red-200"
    : soon
      ? "bg-amber-50 text-amber-800 ring-amber-200"
      : "bg-slate-50 text-slate-600 ring-slate-200";
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-[11px] font-medium ring-1 ring-inset ${tone}`}
      title={`Hạn chót ${formatDate(deadline)}`}
    >
      <CalendarClock aria-hidden className="h-3 w-3" />
      {done ? formatDate(deadline) : overdue ? `Trễ hạn · ${formatDate(deadline)}` : `${formatDate(deadline)} · ${deadlineHint(deadline)}`}
    </span>
  );
}

export function TaskCardView({
  task,
  parentTitle,
  dragging = false,
  onOpen,
}: {
  task: TaskCard;
  parentTitle?: string;
  dragging?: boolean;
  onOpen?: () => void;
}) {
  const done = task.status === "done";
  return (
    <div
      onClick={onOpen}
      className={`group cursor-grab rounded-xl border bg-white p-3 text-left shadow-card transition active:cursor-grabbing ${
        dragging ? "rotate-2 border-indigo-300 shadow-lift" : "border-slate-200 hover:border-indigo-200 hover:shadow-md"
      }`}
    >
      {parentTitle && (
        <p className="mb-1.5 flex items-center gap-1 truncate text-[11px] text-slate-400">
          <CornerDownRight aria-hidden className="h-3 w-3 shrink-0" />
          <span className="truncate">{parentTitle}</span>
        </p>
      )}
      <div className="mb-2 flex items-center gap-2">
        <TypeBadge type={task.task_type} />
        <PriorityBadge priority={task.priority} showLabel={false} />
        <span className="ml-auto text-[11px] font-medium text-slate-400">#{task.id}</span>
      </div>
      <p className={`text-sm font-medium leading-snug ${done ? "text-slate-500 line-through decoration-slate-300" : "text-slate-900"}`}>
        {task.title}
      </p>

      {task.subtask_count > 0 && (
        <div className="mt-3">
          <ProgressBar value={task.progress} />
        </div>
      )}

      <div className="mt-3 flex items-center gap-1.5">
        {task.subtask_count > 0 && (
          <span
            className="inline-flex items-center gap-1 rounded-md bg-slate-50 px-1.5 py-0.5 text-[11px] font-medium text-slate-600 ring-1 ring-inset ring-slate-200"
            aria-label={`Task con ${task.completed_subtask_count}/${task.subtask_count}`}
            title={`Task con đã xong ${task.completed_subtask_count}/${task.subtask_count} · ${task.progress}%`}
          >
            <ListChecks aria-hidden className="h-3 w-3" />
            {task.completed_subtask_count}/{task.subtask_count}
          </span>
        )}
        {task.deadline && <DeadlineChip deadline={task.deadline} done={done} />}
        <span className="ml-auto">
          <Avatar user={task.assignee} size="xs" />
        </span>
      </div>
    </div>
  );
}

/** Thẻ task kéo thả được (dnd-kit sortable). */
export function SortableTaskCard({
  task,
  parentTitle,
  disabled = false,
  onOpen,
}: {
  task: TaskCard;
  parentTitle?: string;
  disabled?: boolean;
  onOpen: () => void;
}) {
  // disabled khi lần di chuyển trước chưa lưu xong: tránh hai lệnh move chồng nhau trong lịch sử undo
  const { attributes, listeners, setNodeRef, transform, transition, isDragging } = useSortable({
    id: taskDndId(task.id),
    disabled,
  });
  return (
    <div
      ref={setNodeRef}
      style={{ transform: CSS.Transform.toString(transform), transition }}
      className={isDragging ? "opacity-40" : ""}
      {...attributes}
      {...listeners}
    >
      <TaskCardView task={task} parentTitle={parentTitle} onOpen={onOpen} />
    </div>
  );
}
