// Danh sách "dự án của tôi" dùng chung cho sidebar và trang Dự án (tạo/xóa ở đâu cũng cập nhật cả hai).
import { createContext, useContext, useMemo, type ReactNode } from "react";

import { projectApi } from "../api/endpoints";
import type { ProjectSummary } from "../api/types";
import { useAsync } from "../lib/useAsync";

interface ProjectsState {
  projects: ProjectSummary[] | null;
  loading: boolean;
  error: string | null;
  reload: () => Promise<void>;
}

const ProjectsContext = createContext<ProjectsState | null>(null);

export function ProjectsProvider({ children }: { children: ReactNode }) {
  const list = useAsync(() => projectApi.list(), []);
  const value = useMemo(
    () => ({ projects: list.data, loading: list.loading, error: list.error, reload: list.reload }),
    [list.data, list.loading, list.error, list.reload],
  );
  return <ProjectsContext.Provider value={value}>{children}</ProjectsContext.Provider>;
}

export function useProjects(): ProjectsState {
  const context = useContext(ProjectsContext);
  if (!context) throw new Error("useProjects phải nằm trong <ProjectsProvider>");
  return context;
}
