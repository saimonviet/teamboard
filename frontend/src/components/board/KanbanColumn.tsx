import { useDroppable } from "@dnd-kit/core";
import { SortableContext, verticalListSortingStrategy } from "@dnd-kit/sortable";
import { Ban, Inbox, Plus } from "lucide-react";

import type { BoardColumnView, TaskCard } from "../../api/types";
import { STATUS_COLOR } from "../../lib/format";
import { STATUS_ICON } from "../../lib/icons";
import { IconButton } from "../ui";
import { SortableTaskCard, taskDndId } from "./TaskCardView";

export const columnDndId = (id: number) => `c-${id}`;

/** Trạng thái thả: neutral (không kéo), allowed (State cho phép), blocked (State từ chối). */
export type DropState = "neutral" | "allowed" | "blocked";

export function KanbanColumn({
  column,
  tasks,
  dropState,
  dragDisabled,
  parentTitles,
  onOpenTask,
  onAddTask,
}: {
  column: BoardColumnView;
  tasks: TaskCard[];
  dropState: DropState;
  dragDisabled: boolean;
  parentTitles: Map<number, string>;
  onOpenTask: (id: number) => void;
  onAddTask?: () => void;
}) {
  const { setNodeRef, isOver } = useDroppable({ id: columnDndId(column.id) });
  const Icon = STATUS_ICON[column.status];
  const color = STATUS_COLOR[column.status];

  const frame =
    dropState === "blocked"
      ? "bg-slate-100 opacity-50"
      : isOver && dropState === "allowed"
        ? "bg-indigo-50 ring-2 ring-indigo-300"
        : dropState === "allowed"
          ? "bg-indigo-50/40 ring-1 ring-indigo-200"
          : "bg-slate-100/80";

  return (
    <section
      className={`flex min-w-[264px] max-w-[380px] flex-1 basis-0 flex-col rounded-2xl p-2.5 transition ${frame}`}
      aria-label={column.name}
    >
      <header className="mb-2.5 flex h-8 items-center gap-2 px-1.5 pt-1">
        <Icon aria-hidden className="h-4 w-4" style={{ color }} />
        <h2 className="text-sm font-semibold text-slate-800">{column.name}</h2>
        <span className="rounded-full bg-white px-2 py-0.5 text-xs font-medium text-slate-500 ring-1 ring-slate-200">{tasks.length}</span>
        <span className="ml-auto flex items-center">
          {dropState === "blocked" ? (
            <span className="flex items-center gap-1 text-[11px] font-medium text-slate-500">
              <Ban aria-hidden className="h-3.5 w-3.5" /> Không cho phép
            </span>
          ) : (
            onAddTask && <IconButton icon={Plus} label={`Thêm task vào ${column.name}`} className="h-7 w-7" onClick={onAddTask} />
          )}
        </span>
      </header>
      <div className="mx-1.5 mb-2.5 h-0.5 rounded-full" style={{ backgroundColor: color, opacity: 0.5 }} />
      <SortableContext items={tasks.map((t) => taskDndId(t.id))} strategy={verticalListSortingStrategy}>
        <div ref={setNodeRef} className="flex min-h-[140px] flex-1 flex-col gap-2.5">
          {tasks.map((task) => (
            <SortableTaskCard
              key={task.id}
              task={task}
              disabled={dragDisabled}
              parentTitle={task.parent_id ? parentTitles.get(task.parent_id) : undefined}
              onOpen={() => onOpenTask(task.id)}
            />
          ))}
          {tasks.length === 0 && (
            <div className="flex flex-1 flex-col items-center justify-center gap-1.5 rounded-xl border-2 border-dashed border-slate-200 p-6 text-center text-xs text-slate-400">
              <Inbox aria-hidden className="h-5 w-5" />
              Thả task vào đây
            </div>
          )}
        </div>
      </SortableContext>
    </section>
  );
}
