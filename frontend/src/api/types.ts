// Kiểu dữ liệu khớp với Pydantic schema của backend (app/schemas/*).

export type ProjectRole = "owner" | "manager" | "member";
export type TaskType = "feature" | "bug" | "story";
export type TaskPriority = "low" | "medium" | "high" | "urgent";
export type TaskStatus = "todo" | "in_progress" | "review" | "done";
export type NotificationType =
  | "task_assigned"
  | "status_changed"
  | "comment_added"
  | "deadline_soon"
  | "member_added";

export interface UserPublic {
  id: number;
  email: string;
  full_name: string;
}

export interface UserRead extends UserPublic {
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: "bearer";
  expires_in: number;
}

// ---------- Project ----------
export interface ColumnRead {
  id: number;
  name: string;
  position: number;
  status: TaskStatus;
}

export interface MemberRead {
  user: UserPublic;
  role: ProjectRole;
  joined_at: string;
}

export interface ProjectRead {
  id: number;
  name: string;
  description: string | null;
  owner_id: number;
  created_at: string;
  updated_at: string;
}

export interface ProjectSummary extends ProjectRead {
  my_role: ProjectRole;
}

export interface ProjectDetail extends ProjectRead {
  board: { id: number; name: string; columns: ColumnRead[] } | null;
  members: MemberRead[];
}

// ---------- Task / Board ----------
export interface TaskCard {
  id: number;
  title: string;
  task_type: TaskType;
  priority: TaskPriority;
  status: TaskStatus;
  position: number;
  parent_id: number | null;
  deadline: string | null;
  assignee: UserPublic | null;
  subtask_count: number;
  completed_subtask_count: number;
  progress: number;
  allowed_statuses: TaskStatus[];
}

export interface BoardColumnView {
  id: number;
  name: string;
  position: number;
  status: TaskStatus;
  tasks: TaskCard[];
}

export interface BoardView {
  id: number;
  project_id: number;
  name: string;
  columns: BoardColumnView[];
}

export interface TaskNode {
  id: number;
  title: string;
  task_type: TaskType;
  status: TaskStatus;
  progress: number;
  subtasks: TaskNode[];
}

export interface TaskDetail {
  id: number;
  project_id: number;
  column_id: number | null;
  parent_id: number | null;
  title: string;
  description: string | null;
  task_type: TaskType;
  priority: TaskPriority;
  status: TaskStatus;
  position: number;
  deadline: string | null;
  completed_at: string | null;
  creator_id: number | null;
  assignee: UserPublic | null;
  created_at: string;
  updated_at: string;
  progress: number;
  allowed_statuses: TaskStatus[];
  subtasks: TaskNode[];
}

export interface TaskCreatePayload {
  title: string;
  description?: string | null;
  task_type?: TaskType;
  priority?: TaskPriority | null;
  deadline?: string | null;
  assignee_id?: number | null;
  parent_id?: number | null;
}

export type TaskUpdatePayload = Partial<
  Pick<TaskDetail, "title" | "description" | "priority" | "deadline"> & { assignee_id: number | null }
>;

export interface TaskMoveResult {
  task_id: number;
  from_column_id: number | null;
  from_position: number;
  from_status: TaskStatus;
  to_column_id: number;
  to_position: number;
  to_status: TaskStatus;
}

export interface CommentRead {
  id: number;
  task_id: number;
  author: UserPublic | null;
  content: string;
  created_at: string;
}

// ---------- Command ----------
export interface CommandResponse {
  action: "undo" | "redo";
  description: string;
  result: TaskMoveResult;
  can_undo: boolean;
  can_redo: boolean;
}

export interface CommandHistory {
  can_undo: boolean;
  can_redo: boolean;
  undo_stack: string[];
  redo_stack: string[];
}

// ---------- Notification / Activity ----------
export interface NotificationRead {
  id: number;
  type: NotificationType;
  title: string;
  message: string;
  project_id: number | null;
  task_id: number | null;
  is_read: boolean;
  created_at: string;
}

export interface NotificationList {
  items: NotificationRead[];
  unread_count: number;
}

export interface ActivityRead {
  id: number;
  project_id: number;
  actor: UserPublic | null;
  action: string;
  entity_type: string;
  entity_id: number | null;
  details: Record<string, unknown> | null;
  created_at: string;
}

// ---------- Statistics / Assignment ----------
export type ChartType = "segmented_bar" | "meter_list" | "stacked_bar" | "line" | "table";

export interface SeriesDef {
  key: string;
  label: string;
}

export type ChartRow = Record<string, string | number | null>;

export interface ChartData {
  key: string;
  title: string;
  chart_type: ChartType;
  x_key: string;
  series: SeriesDef[];
  data: ChartRow[];
  summary: Record<string, unknown>;
}

export interface StatisticsDashboard {
  project_id: number;
  generated_at: string;
  charts: ChartData[];
}

export interface AssignmentSuggestion {
  strategy: string;
  suggested: UserPublic;
  reason: string;
  ranking: { user: UserPublic; open_tasks: number }[];
}

export interface AutoAssignResult {
  suggestion: AssignmentSuggestion;
  task: TaskDetail;
}
