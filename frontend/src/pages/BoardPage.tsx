import {
  DndContext,
  DragOverlay,
  KeyboardSensor,
  PointerSensor,
  closestCorners,
  useSensor,
  useSensors,
  type DragEndEvent,
  type DragStartEvent,
} from "@dnd-kit/core";
import { arrayMove, sortableKeyboardCoordinates } from "@dnd-kit/sortable";
import { Filter, Loader2, Plus, Redo2, Search, Undo2, UserCheck } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";

import { errorMessage } from "../api/client";
import { commandApi, taskApi } from "../api/endpoints";
import type { BoardColumnView, CommandHistory, TaskCard } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { CreateTaskModal } from "../components/board/CreateTaskModal";
import { KanbanColumn, type DropState } from "../components/board/KanbanColumn";
import { TaskCardView } from "../components/board/TaskCardView";
import { TaskDetailModal } from "../components/board/TaskDetailModal";
import { useToast } from "../components/ToastProvider";
import { Button, ErrorBox, IconInput, Spinner } from "../components/ui";
import { STATUS_LABEL } from "../lib/format";
import { useAsync } from "../lib/useAsync";
import { useNotifications } from "../notifications/NotificationContext";
import { useProject } from "./ProjectLayout";

type Location = { columnIndex: number; index: number };

function parseDndId(id: string | number): { kind: "task" | "column"; id: number } {
  const [prefix, value] = String(id).split("-");
  return { kind: prefix === "c" ? "column" : "task", id: Number(value) };
}

function locateTask(columns: BoardColumnView[], taskId: number): Location | null {
  for (let columnIndex = 0; columnIndex < columns.length; columnIndex++) {
    const index = columns[columnIndex].tasks.findIndex((t) => t.id === taskId);
    if (index >= 0) return { columnIndex, index };
  }
  return null;
}

function isTypingTarget(target: EventTarget | null): boolean {
  const element = target as HTMLElement | null;
  return !!element && (element.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(element.tagName));
}

export function BoardPage() {
  const { project, myRole } = useProject();
  const { user } = useAuth();
  const toast = useToast();
  const { subscribe } = useNotifications();
  const [searchParams, setSearchParams] = useSearchParams();

  const board = useAsync(() => taskApi.board(project.id), [project.id]);
  const [history, setHistory] = useState<CommandHistory | null>(null);
  const [activeTask, setActiveTask] = useState<TaskCard | null>(null);
  const [creating, setCreating] = useState(false);
  const [search, setSearch] = useState("");
  const [onlyMine, setOnlyMine] = useState(false);
  const [moving, setMoving] = useState(false);

  const openTaskId = searchParams.get("task") ? Number(searchParams.get("task")) : null;
  const openTask = useCallback(
    (id: number | null) => {
      const next = new URLSearchParams(searchParams);
      if (id === null) next.delete("task");
      else next.set("task", String(id));
      setSearchParams(next, { replace: id === null });
    },
    [searchParams, setSearchParams],
  );

  const refreshHistory = useCallback(() => {
    commandApi.history().then(setHistory).catch(() => setHistory(null));
  }, []);
  useEffect(refreshHistory, [refreshHistory]);

  // Người khác thay đổi task của dự án -> thông báo realtime -> tải lại board (gộp nhiều sự kiện liền nhau).
  // Đang kéo thì hoãn lại tới khi thả, để không thay dữ liệu dưới tay người dùng.
  const reloadTimer = useRef<number>();
  const dragging = useRef(false);
  const pendingReload = useRef(false);
  useEffect(
    () =>
      subscribe((notification) => {
        if (notification.project_id !== project.id) return;
        if (dragging.current) {
          pendingReload.current = true;
          return;
        }
        window.clearTimeout(reloadTimer.current);
        reloadTimer.current = window.setTimeout(() => void board.reload(), 300);
      }),
    [subscribe, project.id, board.reload],
  );

  const finishDrag = () => {
    dragging.current = false;
    setActiveTask(null);
    if (pendingReload.current) {
      pendingReload.current = false;
      void board.reload();
    }
  };

  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 6 } }), // click ngắn = mở chi tiết
    useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates }),
  );

  const allTasks = useMemo(() => board.data?.columns.flatMap((c) => c.tasks) ?? [], [board.data]);
  const parentTitles = useMemo(() => new Map(allTasks.map((t) => [t.id, t.title])), [allTasks]);

  const visible = (task: TaskCard) =>
    (!search || task.title.toLowerCase().includes(search.toLowerCase())) &&
    (!onlyMine || task.assignee?.id === user?.id);
  const filtering = !!search || onlyMine;

  const dropStateFor = (column: BoardColumnView): DropState => {
    if (!activeTask) return "neutral";
    return column.status === activeTask.status || activeTask.allowed_statuses.includes(column.status)
      ? "allowed"
      : "blocked";
  };

  const afterCommand = async () => {
    await board.reload();
    refreshHistory();
  };

  const runHistory = useCallback(
    async (action: "undo" | "redo") => {
      try {
        const result = action === "undo" ? await commandApi.undo() : await commandApi.redo();
        toast.show("success", action === "undo" ? "Đã hoàn tác" : "Đã làm lại", result.description);
      } catch (error) {
        toast.show("error", action === "undo" ? "Không hoàn tác được" : "Không làm lại được", errorMessage(error));
      }
      await board.reload();
      refreshHistory();
    },
    [board, refreshHistory, toast],
  );

  // Phím tắt: Ctrl+Z hoàn tác, Ctrl+Y / Ctrl+Shift+Z làm lại
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (!(event.ctrlKey || event.metaKey) || isTypingTarget(event.target) || openTaskId) return;
      const key = event.key.toLowerCase();
      if (key === "z" && !event.shiftKey) {
        event.preventDefault();
        void runHistory("undo");
      } else if (key === "y" || (key === "z" && event.shiftKey)) {
        event.preventDefault();
        void runHistory("redo");
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [runHistory, openTaskId]);

  const onDragStart = (event: DragStartEvent) => {
    const { id } = parseDndId(event.active.id);
    dragging.current = true;
    setActiveTask(allTasks.find((t) => t.id === id) ?? null);
  };

  const onDragEnd = async (event: DragEndEvent) => {
    const dragged = activeTask;
    finishDrag();
    if (!dragged || !event.over || !board.data) return;

    const columns = board.data.columns;
    const source = locateTask(columns, dragged.id);
    if (!source) return;

    // Xác định cột đích + vị trí đích
    const over = parseDndId(event.over.id);
    let target: Location;
    if (over.kind === "column") {
      const columnIndex = columns.findIndex((c) => c.id === over.id);
      const others = columns[columnIndex].tasks.filter((t) => t.id !== dragged.id);
      target = { columnIndex, index: others.length };
    } else {
      const overLocation = locateTask(columns, over.id);
      if (!overLocation) return;
      target = overLocation;
    }
    if (target.columnIndex === source.columnIndex && target.index === source.index) return;

    const targetColumn = columns[target.columnIndex];
    // Kiểm tra sớm bằng allowed_statuses (do State ở backend tính) — backend vẫn là nơi quyết định cuối
    if (targetColumn.status !== dragged.status && !dragged.allowed_statuses.includes(targetColumn.status)) {
      const allowed = dragged.allowed_statuses.map((s) => STATUS_LABEL[s]).join(", ");
      toast.show(
        "error",
        `Không thể chuyển từ ${STATUS_LABEL[dragged.status]} sang ${STATUS_LABEL[targetColumn.status]}`,
        `Bước hợp lệ: ${allowed}`,
      );
      return;
    }

    // Cập nhật lạc quan để giao diện phản hồi ngay
    board.setData((current) => {
      const next = structuredClone(current!);
      if (target.columnIndex === source.columnIndex) {
        const column = next.columns[source.columnIndex];
        column.tasks = arrayMove(column.tasks, source.index, target.index);
      } else {
        const [moved] = next.columns[source.columnIndex].tasks.splice(source.index, 1);
        next.columns[target.columnIndex].tasks.splice(target.index, 0, { ...moved, status: targetColumn.status });
      }
      return next;
    });

    setMoving(true);
    try {
      await taskApi.move(dragged.id, targetColumn.id, target.index);
    } catch (error) {
      toast.show("error", "Không di chuyển được task", errorMessage(error));
    } finally {
      setMoving(false);
      await afterCommand();
    }
  };

  if (board.error && !board.data) return <ErrorBox message={board.error} onRetry={board.reload} />;
  if (!board.data) return <Spinner />;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <Button icon={Plus} onClick={() => setCreating(true)}>
          Tạo task
        </Button>
        <IconInput icon={Search} className="w-60" placeholder="Tìm theo tiêu đề..." value={search} onChange={(e) => setSearch(e.target.value)} aria-label="Tìm task" />
        <button
          type="button"
          aria-pressed={onlyMine}
          onClick={() => setOnlyMine((value) => !value)}
          className={`inline-flex h-9 items-center gap-2 rounded-lg px-3 text-sm font-medium ring-1 ring-inset transition ${
            onlyMine ? "bg-indigo-50 text-indigo-700 ring-indigo-200" : "bg-white text-slate-600 ring-slate-300 hover:bg-slate-50"
          }`}
        >
          <UserCheck aria-hidden className="h-4 w-4" />
          Chỉ task của tôi
        </button>
        <div className="ml-auto flex items-center gap-2">
          {moving && (
            <span className="inline-flex items-center gap-1.5 text-xs text-slate-500">
              <Loader2 aria-hidden className="h-3.5 w-3.5 animate-spin" />
              Đang lưu...
            </span>
          )}
          <div className="inline-flex rounded-lg shadow-sm">
            <Button
              variant="secondary"
              icon={Undo2}
              className="rounded-r-none"
              disabled={!history?.can_undo}
              onClick={() => void runHistory("undo")}
              title={history?.undo_stack[0] ?? "Không có thao tác để hoàn tác"}
            >
              Hoàn tác
            </Button>
            <Button
              variant="secondary"
              icon={Redo2}
              className="-ml-px rounded-l-none"
              disabled={!history?.can_redo}
              onClick={() => void runHistory("redo")}
              title={history?.redo_stack[0] ?? "Không có thao tác để làm lại"}
            >
              Làm lại
            </Button>
          </div>
        </div>
      </div>
      {filtering && (
        <p className="flex items-center gap-1.5 text-xs text-amber-700">
          <Filter aria-hidden className="h-3.5 w-3.5" />
          Đang lọc task — tắt bộ lọc để kéo thả chính xác vị trí.
        </p>
      )}

      <DndContext sensors={sensors} collisionDetection={closestCorners} onDragStart={onDragStart} onDragEnd={(e) => void onDragEnd(e)} onDragCancel={finishDrag}>
        <div className="-mx-1 flex gap-4 overflow-x-auto px-1 pb-4 scrollbar-thin">
          {board.data.columns.map((column) => (
            <KanbanColumn
              key={column.id}
              column={column}
              tasks={filtering ? column.tasks.filter(visible) : column.tasks}
              dropState={dropStateFor(column)}
              dragDisabled={moving}
              parentTitles={parentTitles}
              onOpenTask={openTask}
              onAddTask={column.status === "todo" ? () => setCreating(true) : undefined}
            />
          ))}
        </div>
        <DragOverlay>{activeTask && <TaskCardView task={activeTask} dragging />}</DragOverlay>
      </DndContext>

      {creating && (
        <CreateTaskModal
          projectId={project.id}
          members={project.members}
          tasks={allTasks}
          onClose={() => setCreating(false)}
          onCreated={() => void board.reload()}
        />
      )}
      {openTaskId !== null && (
        <TaskDetailModal
          key={openTaskId}
          taskId={openTaskId}
          projectId={project.id}
          members={project.members}
          myRole={myRole}
          onClose={() => openTask(null)}
          onChanged={() => void afterCommand()}
          onOpenTask={openTask}
        />
      )}
    </div>
  );
}
