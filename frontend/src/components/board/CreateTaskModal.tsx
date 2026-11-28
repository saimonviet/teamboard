import { ClipboardPlus } from "lucide-react";
import { useState, type FormEvent } from "react";

import { errorMessage } from "../../api/client";
import { taskApi } from "../../api/endpoints";
import type { MemberRead, TaskCard, TaskPriority, TaskType } from "../../api/types";
import { PRIORITY_LABEL, TYPE_DESCRIPTION, TYPE_LABEL, fromLocalInput } from "../../lib/format";
import { TYPE_ICON } from "../../lib/icons";
import { useToast } from "../ToastProvider";
import { Button, Field, Modal, inputClass } from "../ui";

// Quy tắc của TaskFactory ở backend: loại task được làm con của loại nào
const ALLOWED_PARENT: Record<TaskType, TaskType[]> = {
  story: [],
  feature: ["story", "feature"],
  bug: ["story", "feature"],
};

const TYPE_TONE: Record<TaskType, string> = {
  feature: "text-sky-600 bg-sky-50",
  bug: "text-rose-600 bg-rose-50",
  story: "text-violet-600 bg-violet-50",
};

/** Chọn loại task bằng thẻ có icon (radio group) — dễ hiểu hơn danh sách thả xuống. */
function TypePicker({ value, onChange }: { value: TaskType; onChange: (type: TaskType) => void }) {
  return (
    <fieldset>
      <legend className="mb-1.5 block text-sm font-medium text-slate-700">Loại</legend>
      <div className="grid grid-cols-3 gap-2">
        {(Object.keys(TYPE_LABEL) as TaskType[]).map((type) => {
          const Icon = TYPE_ICON[type];
          const checked = value === type;
          return (
            <label
              key={type}
              className={`flex cursor-pointer flex-col items-center gap-1.5 rounded-xl border p-3 text-center transition ${
                checked ? "border-indigo-500 bg-indigo-50/50 ring-1 ring-indigo-500" : "border-slate-200 hover:border-slate-300"
              }`}
            >
              <input type="radio" name="task-type" value={type} checked={checked} onChange={() => onChange(type)} className="sr-only" aria-label={TYPE_LABEL[type]} />
              <span className={`flex h-8 w-8 items-center justify-center rounded-lg ${TYPE_TONE[type]}`}>
                <Icon aria-hidden className="h-4 w-4" />
              </span>
              <span className="text-sm font-semibold text-slate-800">{TYPE_LABEL[type]}</span>
              <span className="text-[11px] leading-tight text-slate-500">{TYPE_DESCRIPTION[type]}</span>
            </label>
          );
        })}
      </div>
    </fieldset>
  );
}

export function CreateTaskModal({
  projectId,
  members,
  tasks,
  defaultParentId = null,
  onClose,
  onCreated,
}: {
  projectId: number;
  members: MemberRead[];
  tasks: TaskCard[];
  defaultParentId?: number | null;
  onClose: () => void;
  onCreated: () => void;
}) {
  const toast = useToast();
  const [title, setTitle] = useState("");
  const [taskType, setTaskType] = useState<TaskType>("feature");
  const [priority, setPriority] = useState<TaskPriority | "">("");
  const [description, setDescription] = useState("");
  const [assigneeId, setAssigneeId] = useState("");
  const [deadline, setDeadline] = useState("");
  const [parentId, setParentId] = useState(defaultParentId ? String(defaultParentId) : "");
  const [saving, setSaving] = useState(false);

  const parentCandidates = tasks.filter(
    (t) => t.status !== "done" && ALLOWED_PARENT[taskType].includes(t.task_type),
  );

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setSaving(true);
    try {
      await taskApi.create(projectId, {
        title: title.trim(),
        task_type: taskType,
        priority: priority || null,
        description: description.trim() || null,
        assignee_id: assigneeId ? Number(assigneeId) : null,
        deadline: fromLocalInput(deadline),
        parent_id: parentId ? Number(parentId) : null,
      });
      toast.show("success", "Đã tạo task", title.trim());
      onCreated();
      onClose();
    } catch (error) {
      toast.show("error", "Không tạo được task", errorMessage(error));
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal title="Tạo task mới" icon={ClipboardPlus} onClose={onClose}>
      <form onSubmit={submit} className="space-y-4">
        <Field label="Tiêu đề">
          <input className={inputClass} value={title} onChange={(e) => setTitle(e.target.value)} required maxLength={200} autoFocus placeholder="Việc cần làm là gì?" />
        </Field>
        <TypePicker
          value={taskType}
          onChange={(type) => {
            setTaskType(type);
            setParentId("");
          }}
        />
        <Field label={taskType === "bug" ? "Mô tả (bắt buộc: các bước tái hiện lỗi)" : "Mô tả"}>
          <textarea
            className={`${inputClass} min-h-[80px]`}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            required={taskType === "bug"}
            placeholder={taskType === "story" ? "Để trống sẽ dùng mẫu: Là <vai trò>, tôi muốn <mục tiêu> để <lợi ích>." : "Thêm chi tiết (không bắt buộc)"}
          />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Người phụ trách">
            <select className={inputClass} value={assigneeId} onChange={(e) => setAssigneeId(e.target.value)}>
              <option value="">Chưa giao</option>
              {members.map((m) => (
                <option key={m.user.id} value={m.user.id}>
                  {m.user.full_name}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Độ ưu tiên">
            <select className={inputClass} value={priority} onChange={(e) => setPriority(e.target.value as TaskPriority | "")}>
              <option value="">Mặc định theo loại</option>
              {(Object.keys(PRIORITY_LABEL) as TaskPriority[]).map((p) => (
                <option key={p} value={p}>
                  {PRIORITY_LABEL[p]}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Deadline">
            <input className={inputClass} type="datetime-local" value={deadline} onChange={(e) => setDeadline(e.target.value)} />
          </Field>
          <Field label="Task cha">
            <select className={inputClass} value={parentId} onChange={(e) => setParentId(e.target.value)} disabled={taskType === "story"}>
              <option value="">{taskType === "story" ? "Story luôn là task gốc" : "Không có"}</option>
              {parentCandidates.map((t) => (
                <option key={t.id} value={t.id}>
                  #{t.id} [{TYPE_LABEL[t.task_type]}] {t.title}
                </option>
              ))}
            </select>
          </Field>
        </div>
        <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
          <Button variant="secondary" onClick={onClose}>
            Hủy
          </Button>
          <Button type="submit" loading={saving} disabled={!title.trim()}>
            Tạo task
          </Button>
        </div>
      </form>
    </Modal>
  );
}
