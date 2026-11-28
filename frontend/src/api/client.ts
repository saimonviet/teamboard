// Fetch wrapper: gắn JWT, chuẩn hóa lỗi về ApiError (khớp định dạng {"error": {...}} của backend).

const TOKEN_KEY = "kanban.token";

export const tokenStore = {
  get(): string | null {
    try {
      return localStorage.getItem(TOKEN_KEY);
    } catch {
      return null;
    }
  },
  set(token: string | null): void {
    try {
      if (token) localStorage.setItem(TOKEN_KEY, token);
      else localStorage.removeItem(TOKEN_KEY);
    } catch {
      /* trình duyệt chặn storage: chỉ mất khả năng nhớ đăng nhập */
    }
  },
};

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    public readonly code: string,
    message: string,
    public readonly details: Record<string, unknown> = {},
  ) {
    super(message);
  }
}

type Unauthorized = () => void;
let onUnauthorized: Unauthorized | null = null;

/** AuthContext đăng ký hàm này để tự đăng xuất khi token hết hạn. */
export function setUnauthorizedHandler(handler: Unauthorized | null): void {
  onUnauthorized = handler;
}

interface RequestOptions {
  method?: "GET" | "POST" | "PATCH" | "DELETE";
  body?: unknown;
  form?: URLSearchParams;
  query?: Record<string, string | number | boolean | undefined>;
}

async function parseError(response: Response): Promise<ApiError> {
  let payload: unknown = null;
  try {
    payload = await response.json();
  } catch {
    /* body rỗng */
  }
  const body = payload as {
    error?: { code: string; message: string; details?: Record<string, unknown> };
    detail?: { msg: string; loc: (string | number)[] }[] | string;
  } | null;

  if (body?.error) {
    return new ApiError(response.status, body.error.code, body.error.message, body.error.details ?? {});
  }
  if (Array.isArray(body?.detail)) {
    // Lỗi validate 422 mặc định của FastAPI
    const first = body.detail[0];
    const field = first?.loc?.slice(1).join(".");
    return new ApiError(response.status, "validation_error", field ? `${field}: ${first.msg}` : first?.msg ?? "Dữ liệu không hợp lệ");
  }
  return new ApiError(response.status, "http_error", typeof body?.detail === "string" ? body.detail : `Lỗi ${response.status}`);
}

export async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const headers: Record<string, string> = {};
  const token = tokenStore.get();
  if (token) headers.Authorization = `Bearer ${token}`;

  let body: BodyInit | undefined;
  if (options.form) {
    body = options.form;
  } else if (options.body !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(options.body);
  }

  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(options.query ?? {})) {
    if (value !== undefined) params.set(key, String(value));
  }
  const queryString = params.toString();
  const url = `/api${path}${queryString ? `?${queryString}` : ""}`;

  let response: Response;
  try {
    response = await fetch(url, { method: options.method ?? "GET", headers, body });
  } catch {
    throw new ApiError(0, "network_error", "Không kết nối được tới máy chủ");
  }

  if (!response.ok) {
    const error = await parseError(response);
    if (response.status === 401 && token) onUnauthorized?.();
    throw error;
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  if (error instanceof Error) return error.message;
  return "Đã có lỗi xảy ra";
}
