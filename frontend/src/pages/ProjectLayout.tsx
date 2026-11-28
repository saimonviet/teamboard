import { BarChart3, ChevronRight, History, KanbanSquare, Users, type LucideIcon } from "lucide-react";
import { createContext, useContext, useMemo } from "react";
import { Link, NavLink, Outlet, useParams } from "react-router-dom";

import { projectApi } from "../api/endpoints";
import type { ProjectDetail, ProjectRole } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { AvatarStack, ErrorBox, ProjectAvatar, RoleBadge, Spinner } from "../components/ui";
import { useAsync } from "../lib/useAsync";

interface ProjectContextValue {
  project: ProjectDetail;
  myRole: ProjectRole;
  reloadProject: () => Promise<void>;
}

const ProjectContext = createContext<ProjectContextValue | null>(null);

export function useProject(): ProjectContextValue {
  const context = useContext(ProjectContext);
  if (!context) throw new Error("useProject phải nằm trong <ProjectLayout>");
  return context;
}

const TABS: { to: string; label: string; icon: LucideIcon; end: boolean }[] = [
  { to: "", label: "Bảng Kanban", icon: KanbanSquare, end: true },
  { to: "members", label: "Thành viên", icon: Users, end: false },
  { to: "activity", label: "Nhật ký", icon: History, end: false },
  { to: "statistics", label: "Thống kê", icon: BarChart3, end: false },
];

export function ProjectLayout() {
  const projectId = Number(useParams().projectId);
  const { user } = useAuth();
  const project = useAsync(() => projectApi.get(projectId), [projectId]);

  const value = useMemo<ProjectContextValue | null>(() => {
    if (!project.data || !user) return null;
    const me = project.data.members.find((m) => m.user.id === user.id);
    return { project: project.data, myRole: me?.role ?? "member", reloadProject: project.reload };
  }, [project.data, project.reload, user]);

  if (project.error) return <ErrorBox message={project.error} onRetry={project.reload} />;
  if (!value) return <Spinner />;
  const { project: data } = value;

  return (
    <ProjectContext.Provider value={value}>
      <nav className="mb-3 flex items-center gap-1 text-xs text-slate-500" aria-label="Breadcrumb">
        <Link to="/" className="hover:text-slate-800">
          Dự án
        </Link>
        <ChevronRight aria-hidden className="h-3.5 w-3.5" />
        <span className="truncate font-medium text-slate-700">{data.name}</span>
      </nav>

      <div className="mb-6 flex flex-wrap items-center gap-4">
        <ProjectAvatar id={data.id} name={data.name} size="lg" />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="truncate text-2xl font-bold tracking-tight text-slate-900">{data.name}</h1>
            <RoleBadge role={value.myRole} />
          </div>
          <p className="mt-0.5 line-clamp-1 text-sm text-slate-500">{data.description || "Chưa có mô tả"}</p>
        </div>
        <Link to="members" className="flex items-center gap-2 rounded-xl px-2 py-1 hover:bg-slate-100" title="Xem thành viên">
          <AvatarStack users={data.members.map((m) => m.user)} />
          <span className="text-xs text-slate-500">{data.members.length} thành viên</span>
        </Link>
      </div>

      <nav className="mb-6 flex gap-1 overflow-x-auto border-b border-slate-200" aria-label="Các mục của dự án">
        {TABS.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={label}
            to={to}
            end={end}
            className={({ isActive }) =>
              `-mb-px flex items-center gap-2 whitespace-nowrap border-b-2 px-3 pb-3 pt-1 text-sm font-medium transition-colors ${
                isActive ? "border-indigo-600 text-indigo-700" : "border-transparent text-slate-500 hover:border-slate-300 hover:text-slate-800"
              }`
            }
          >
            <Icon aria-hidden className="h-4 w-4" />
            {label}
          </NavLink>
        ))}
      </nav>
      <Outlet />
    </ProjectContext.Provider>
  );
}
