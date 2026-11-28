import { ArrowUpRight, CalendarDays, Crown, FolderKanban, FolderPlus, Plus, Search, ShieldCheck, type LucideIcon } from "lucide-react";
import { useMemo, useState, type FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";

import { errorMessage } from "../api/client";
import { projectApi } from "../api/endpoints";
import { useAuth } from "../auth/AuthContext";
import { EmptyProjectsIllustration } from "../components/illustrations";
import { useToast } from "../components/ToastProvider";
import { Button, ErrorBox, Field, IconInput, Modal, ProjectAvatar, RoleBadge, Spinner, inputClass, EmptyState } from "../components/ui";
import { firstName, formatFullDate } from "../lib/format";
import { useProjects } from "../projects/ProjectsContext";

function StatCard({ icon: Icon, label, value, tone }: { icon: LucideIcon; label: string; value: number; tone: string }) {
  return (
    <div className="flex items-center gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-card">
      <span className={`flex h-11 w-11 items-center justify-center rounded-xl ${tone}`}>
        <Icon aria-hidden className="h-5 w-5" />
      </span>
      <div>
        <p className="text-2xl font-bold tabular-nums text-slate-900">{value}</p>
        <p className="text-sm text-slate-500">{label}</p>
      </div>
    </div>
  );
}

export function ProjectsPage() {
  const { user } = useAuth();
  const { projects, error, reload } = useProjects();
  const [searchParams, setSearchParams] = useSearchParams();
  const [query, setQuery] = useState("");
  const creating = searchParams.get("new") === "1";

  const setCreating = (open: boolean) => {
    const next = new URLSearchParams(searchParams);
    if (open) next.set("new", "1");
    else next.delete("new");
    setSearchParams(next, { replace: true });
  };

  const filtered = useMemo(
    () => (projects ?? []).filter((p) => p.name.toLowerCase().includes(query.trim().toLowerCase())),
    [projects, query],
  );
  const owned = projects?.filter((p) => p.my_role === "owner").length ?? 0;
  const managed = projects?.filter((p) => p.my_role === "manager").length ?? 0;

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-sm font-medium text-indigo-600">Xin chào, {user ? firstName(user.full_name) : ""}</p>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-slate-900">Dự án của tôi</h1>
          <p className="mt-1 text-sm text-slate-500">Chọn một dự án để mở bảng Kanban, hoặc tạo dự án mới cho nhóm.</p>
        </div>
        <Button icon={Plus} onClick={() => setCreating(true)}>
          Dự án mới
        </Button>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard icon={FolderKanban} label="Dự án đang tham gia" value={projects?.length ?? 0} tone="bg-indigo-50 text-indigo-600" />
        <StatCard icon={Crown} label="Bạn là chủ dự án" value={owned} tone="bg-amber-50 text-amber-600" />
        <StatCard icon={ShieldCheck} label="Bạn là quản lý" value={managed} tone="bg-emerald-50 text-emerald-600" />
      </div>

      {error && <ErrorBox message={error} onRetry={reload} />}
      {!projects && !error && <Spinner />}

      {projects && projects.length === 0 && (
        <EmptyState
          illustration={<EmptyProjectsIllustration />}
          title="Chưa có dự án nào"
          description="Tạo dự án đầu tiên — bảng Kanban với 4 cột To Do, In Progress, Review, Done sẽ được dựng sẵn."
          action={
            <Button icon={Plus} onClick={() => setCreating(true)}>
              Tạo dự án đầu tiên
            </Button>
          }
        />
      )}

      {projects && projects.length > 0 && (
        <section className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-base font-semibold text-slate-900">
              Tất cả dự án <span className="font-normal text-slate-400">({filtered.length})</span>
            </h2>
            <IconInput icon={Search} className="w-full sm:w-72" placeholder="Tìm dự án..." value={query} onChange={(e) => setQuery(e.target.value)} aria-label="Tìm dự án" />
          </div>
          <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">
            {filtered.map((project) => (
              <Link
                key={project.id}
                to={`/projects/${project.id}`}
                className="group flex flex-col rounded-2xl border border-slate-200 bg-white p-5 shadow-card transition hover:-translate-y-0.5 hover:border-indigo-200 hover:shadow-lift"
              >
                <div className="flex items-start gap-3">
                  <ProjectAvatar id={project.id} name={project.name} />
                  <div className="min-w-0 flex-1">
                    <h3 className="truncate font-semibold text-slate-900 group-hover:text-indigo-700">{project.name}</h3>
                    <RoleBadge role={project.my_role} />
                  </div>
                  <ArrowUpRight aria-hidden className="h-5 w-5 text-slate-300 transition group-hover:text-indigo-500" />
                </div>
                <p className="mt-4 line-clamp-2 min-h-[2.5rem] text-sm text-slate-500">{project.description || "Chưa có mô tả cho dự án này."}</p>
                <div className="mt-4 flex items-center gap-1.5 border-t border-slate-100 pt-3 text-xs text-slate-400">
                  <CalendarDays aria-hidden className="h-3.5 w-3.5" />
                  Tạo ngày {formatFullDate(project.created_at)}
                </div>
              </Link>
            ))}
            <button
              type="button"
              onClick={() => setCreating(true)}
              className="flex min-h-[176px] flex-col items-center justify-center gap-2 rounded-2xl border-2 border-dashed border-slate-300 text-sm font-medium text-slate-500 transition hover:border-indigo-300 hover:bg-indigo-50/40 hover:text-indigo-600"
            >
              <FolderPlus aria-hidden className="h-6 w-6" />
              Tạo dự án mới
            </button>
          </div>
        </section>
      )}

      {creating && <CreateProjectModal onClose={() => setCreating(false)} onCreated={reload} />}
    </div>
  );
}

function CreateProjectModal({ onClose, onCreated }: { onClose: () => void; onCreated: () => Promise<void> }) {
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [saving, setSaving] = useState(false);
  const navigate = useNavigate();
  const toast = useToast();

  const create = async (event: FormEvent) => {
    event.preventDefault();
    setSaving(true);
    try {
      const project = await projectApi.create(name.trim(), description.trim() || null);
      await onCreated();
      toast.show("success", "Đã tạo dự án", "Board và 4 cột mặc định đã sẵn sàng");
      navigate(`/projects/${project.id}`);
    } catch (error) {
      toast.show("error", "Không tạo được dự án", errorMessage(error));
      setSaving(false);
    }
  };

  return (
    <Modal title="Tạo dự án mới" icon={FolderPlus} onClose={onClose}>
      <form onSubmit={create} className="space-y-4">
        <Field label="Tên dự án">
          <input className={inputClass} value={name} onChange={(e) => setName(e.target.value)} required maxLength={150} autoFocus placeholder="Ví dụ: Đồ án Kiến trúc phần mềm" />
        </Field>
        <Field label="Mô tả" hint="Không bắt buộc — giúp thành viên hiểu mục tiêu dự án.">
          <textarea className={`${inputClass} min-h-[90px]`} value={description} onChange={(e) => setDescription(e.target.value)} maxLength={5000} />
        </Field>
        <div className="rounded-xl bg-indigo-50/60 p-3 text-xs text-indigo-800">
          Bạn sẽ là <b>Chủ dự án</b>. Bảng Kanban gồm 4 cột <b>To Do · In Progress · Review · Done</b> được tạo sẵn.
        </div>
        <div className="flex justify-end gap-2 pt-1">
          <Button variant="secondary" onClick={onClose}>
            Hủy
          </Button>
          <Button type="submit" loading={saving} disabled={!name.trim()}>
            Tạo dự án
          </Button>
        </div>
      </form>
    </Modal>
  );
}
