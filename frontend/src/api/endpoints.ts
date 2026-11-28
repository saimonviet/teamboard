// Mỗi hàm tương ứng một endpoint backend. Component chỉ gọi các hàm này, không tự dựng URL.
import { request } from "./client";
import type {
  ActivityRead,
  AssignmentSuggestion,
  AutoAssignResult,
  BoardView,
  ChartData,
  CommandHistory,
  CommandResponse,
  CommentRead,
  MemberRead,
  NotificationList,
  NotificationRead,
  ProjectDetail,
  ProjectRead,
  ProjectRole,
  ProjectSummary,
  StatisticsDashboard,
  TaskCreatePayload,
  TaskDetail,
  TaskMoveResult,
  TaskStatus,
  TaskUpdatePayload,
  TokenResponse,
  UserRead,
} from "./types";

export const authApi = {
  register: (email: string, password: string, full_name: string) =>
    request<UserRead>("/auth/register", { method: "POST", body: { email, password, full_name } }),
  login: (email: string, password: string) =>
    request<TokenResponse>("/auth/login", { method: "POST", body: { email, password } }),
  me: () => request<UserRead>("/auth/me"),
};

export const projectApi = {
  list: () => request<ProjectSummary[]>("/projects"),
  get: (id: number) => request<ProjectDetail>(`/projects/${id}`),
  create: (name: string, description: string | null) =>
    request<ProjectDetail>("/projects", { method: "POST", body: { name, description } }),
  update: (id: number, data: { name?: string; description?: string | null }) =>
    request<ProjectRead>(`/projects/${id}`, { method: "PATCH", body: data }),
  remove: (id: number) => request<void>(`/projects/${id}`, { method: "DELETE" }),
  addMember: (id: number, email: string, role: ProjectRole) =>
    request<MemberRead>(`/projects/${id}/members`, { method: "POST", body: { email, role } }),
  changeRole: (id: number, userId: number, role: ProjectRole) =>
    request<MemberRead>(`/projects/${id}/members/${userId}`, { method: "PATCH", body: { role } }),
  removeMember: (id: number, userId: number) =>
    request<void>(`/projects/${id}/members/${userId}`, { method: "DELETE" }),
  activity: (id: number, limit = 100) =>
    request<ActivityRead[]>(`/projects/${id}/activity`, { query: { limit } }),
};

export const taskApi = {
  board: (projectId: number) => request<BoardView>(`/projects/${projectId}/board`),
  create: (projectId: number, data: TaskCreatePayload) =>
    request<TaskDetail>(`/projects/${projectId}/tasks`, { method: "POST", body: data }),
  get: (id: number) => request<TaskDetail>(`/tasks/${id}`),
  update: (id: number, data: TaskUpdatePayload) =>
    request<TaskDetail>(`/tasks/${id}`, { method: "PATCH", body: data }),
  remove: (id: number) => request<void>(`/tasks/${id}`, { method: "DELETE" }),
  move: (id: number, columnId: number, position: number) =>
    request<TaskMoveResult>(`/tasks/${id}/move`, {
      method: "POST",
      body: { column_id: columnId, position },
    }),
  changeStatus: (id: number, status: TaskStatus) =>
    request<TaskMoveResult>(`/tasks/${id}/status`, { method: "POST", body: { status } }),
  comments: (id: number) => request<CommentRead[]>(`/tasks/${id}/comments`),
  addComment: (id: number, content: string) =>
    request<CommentRead>(`/tasks/${id}/comments`, { method: "POST", body: { content } }),
  autoAssign: (id: number, strategy: string) =>
    request<AutoAssignResult>(`/tasks/${id}/auto-assign`, { method: "POST", body: { strategy } }),
};

export const commandApi = {
  undo: () => request<CommandResponse>("/commands/undo", { method: "POST" }),
  redo: () => request<CommandResponse>("/commands/redo", { method: "POST" }),
  history: () => request<CommandHistory>("/commands/history"),
};

export const notificationApi = {
  list: (limit = 30) => request<NotificationList>("/notifications", { query: { limit } }),
  markRead: (id: number) =>
    request<NotificationRead>(`/notifications/${id}/read`, { method: "POST" }),
  markAllRead: () => request<{ updated: number }>("/notifications/read-all", { method: "POST" }),
};

export const statisticsApi = {
  dashboard: (projectId: number, days: number) =>
    request<StatisticsDashboard>(`/projects/${projectId}/statistics`, { query: { days } }),
  one: (projectId: number, key: string, days: number) =>
    request<ChartData>(`/projects/${projectId}/statistics/${key}`, { query: { days } }),
  suggest: (projectId: number, strategy: string) =>
    request<AssignmentSuggestion>(`/projects/${projectId}/assignment-suggestion`, {
      query: { strategy },
    }),
};
