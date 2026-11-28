// Bộ thành phần giao diện dùng chung.
import { Loader2, TriangleAlert, X, type LucideIcon } from "lucide-react";
import {
  cloneElement,
  useEffect,
  useId,
  useRef,
  type ButtonHTMLAttributes,
  type ReactElement,
  type ReactNode,
} from "react";

import type { ProjectRole, TaskPriority, TaskStatus, TaskType, UserPublic } from "../api/types";
import {
  PRIORITY_LABEL,
  ROLE_LABEL,
  STATUS_COLOR,
  STATUS_LABEL,
  TYPE_LABEL,
  TYPE_STYLE,
  initials,
} from "../lib/format";
import { PRIORITY_ICON, ROLE_ICON, STATUS_ICON, TYPE_ICON } from "../lib/icons";

// ---------------- Nút ----------------
type Variant = "primary" | "secondary" | "danger" | "ghost" | "subtle";
type Size = "sm" | "md";

const VARIANT_STYLE: Record<Variant, string> = {
  primary:
    "bg-indigo-600 text-white shadow-sm hover:bg-indigo-500 focus-visible:outline-indigo-600 disabled:bg-indigo-300 disabled:shadow-none",
  secondary:
    "bg-white text-slate-700 shadow-sm ring-1 ring-inset ring-slate-300 hover:bg-slate-50 disabled:text-slate-400 disabled:hover:bg-white",
  danger:
    "bg-white text-red-600 shadow-sm ring-1 ring-inset ring-red-200 hover:bg-red-50 disabled:text-red-300",
  ghost: "text-slate-600 hover:bg-slate-100 hover:text-slate-900 disabled:text-slate-300 disabled:hover:bg-transparent",
  subtle: "bg-indigo-50 text-indigo-700 hover:bg-indigo-100 disabled:bg-slate-100 disabled:text-slate-400",
};

const SIZE_STYLE: Record<Size, string> = {
  sm: "h-8 px-2.5 text-xs gap-1.5",
  md: "h-9 px-3.5 text-sm gap-2",
};

export function Button({
  variant = "primary",
  size = "md",
  icon: Icon,
  loading = false,
  className = "",
  children,
  disabled,
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: Variant;
  size?: Size;
  icon?: LucideIcon;
  loading?: boolean;
}) {
  return (
    <button
      type="button"
      {...props}
      disabled={disabled || loading}
      className={`inline-flex shrink-0 items-center justify-center rounded-lg font-medium transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 disabled:cursor-not-allowed ${VARIANT_STYLE[variant]} ${SIZE_STYLE[size]} ${className}`}
    >
      {loading ? (
        <Loader2 aria-hidden className="h-4 w-4 animate-spin" />
      ) : (
        Icon && <Icon aria-hidden className={size === "sm" ? "h-3.5 w-3.5" : "h-4 w-4"} />
      )}
      {children}
    </button>
  );
}

export function IconButton({
  icon: Icon,
  label,
  className = "",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { icon: LucideIcon; label: string }) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      {...props}
      className={`inline-flex h-8 w-8 items-center justify-center rounded-lg text-slate-500 transition-colors hover:bg-slate-100 hover:text-slate-900 disabled:opacity-40 ${className}`}
    >
      <Icon aria-hidden className="h-4 w-4" />
    </button>
  );
}

// ---------------- Form ----------------
export const inputClass =
  "block w-full rounded-lg border-0 bg-white px-3 py-2 text-sm text-slate-900 shadow-sm ring-1 ring-inset ring-slate-300 placeholder:text-slate-400 focus:ring-2 focus:ring-inset focus:ring-indigo-500 disabled:bg-slate-50 disabled:text-slate-500";

/** Nhãn gắn tường minh bằng htmlFor/id (không bọc control trong <label>) để tên truy cập
 * của <select> không bị lẫn nội dung các <option>. */
export function Field({
  label,
  hint,
  children,
}: {
  label: string;
  hint?: string;
  children: ReactElement<{ id?: string }>;
}) {
  const generatedId = useId();
  const id = children.props.id ?? generatedId;
  return (
    <div>
      <label htmlFor={id} className="mb-1.5 block text-sm font-medium text-slate-700">
        {label}
      </label>
      {cloneElement(children, { id })}
      {hint && <p className="mt-1 text-xs text-slate-500">{hint}</p>}
    </div>
  );
}

/** Input có icon ở đầu. */
export function IconInput({
  icon: Icon,
  className = "",
  ...props
}: React.InputHTMLAttributes<HTMLInputElement> & { icon: LucideIcon }) {
  return (
    <div className={`relative ${className}`}>
      <Icon aria-hidden className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
      <input {...props} className={`${inputClass} pl-9`} />
    </div>
  );
}

// ---------------- Trạng thái tải / lỗi / trống ----------------
export function Spinner({ label = "Đang tải..." }: { label?: string }) {
  return (
    <div className="flex items-center justify-center gap-2 p-10 text-sm text-slate-500" role="status">
      <Loader2 aria-hidden className="h-5 w-5 animate-spin text-indigo-600" />
      {label}
    </div>
  );
}

export function ErrorBox({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="flex items-start gap-3 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800" role="alert">
      <TriangleAlert aria-hidden className="mt-0.5 h-5 w-5 shrink-0 text-red-500" />
      <div className="flex-1">{message}</div>
      {onRetry && (
        <Button variant="secondary" size="sm" onClick={onRetry}>
          Thử lại
        </Button>
      )}
    </div>
  );
}

export function EmptyState({
  illustration,
  title,
  description,
  action,
}: {
  illustration?: ReactNode;
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center rounded-2xl border border-dashed border-slate-300 bg-white px-6 py-10 text-center">
      {illustration}
      <h3 className="mt-4 text-base font-semibold text-slate-900">{title}</h3>
      {description && <p className="mt-1 max-w-sm text-sm text-slate-500">{description}</p>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

export function Card({ className = "", children }: { className?: string; children: ReactNode }) {
  return <div className={`rounded-2xl border border-slate-200 bg-white shadow-card ${className}`}>{children}</div>;
}

export function SectionTitle({ icon: Icon, children, action }: { icon?: LucideIcon; children: ReactNode; action?: ReactNode }) {
  return (
    <div className="mb-3 flex items-center gap-2">
      {Icon && <Icon aria-hidden className="h-4 w-4 text-slate-400" />}
      <h3 className="text-sm font-semibold text-slate-900">{children}</h3>
      {action && <div className="ml-auto">{action}</div>}
    </div>
  );
}

// ---------------- Avatar ----------------
const AVATAR_TONES = [
  "bg-indigo-100 text-indigo-700",
  "bg-emerald-100 text-emerald-700",
  "bg-amber-100 text-amber-800",
  "bg-rose-100 text-rose-700",
  "bg-sky-100 text-sky-700",
  "bg-violet-100 text-violet-700",
  "bg-teal-100 text-teal-700",
  "bg-orange-100 text-orange-700",
];

export const avatarTone = (seed: number) => AVATAR_TONES[Math.abs(seed) % AVATAR_TONES.length];

const AVATAR_SIZE = { xs: "h-6 w-6 text-[10px]", sm: "h-7 w-7 text-[11px]", md: "h-9 w-9 text-xs", lg: "h-11 w-11 text-sm" };

export function Avatar({ user, size = "sm", ring = false }: { user: UserPublic | null; size?: keyof typeof AVATAR_SIZE; ring?: boolean }) {
  const ringClass = ring ? "ring-2 ring-white" : "";
  if (!user) {
    return (
      <span
        title="Chưa giao"
        className={`${AVATAR_SIZE[size]} ${ringClass} inline-flex shrink-0 items-center justify-center rounded-full border border-dashed border-slate-300 bg-white text-slate-400`}
      >
        ?
      </span>
    );
  }
  return (
    <span
      title={user.full_name}
      className={`${AVATAR_SIZE[size]} ${ringClass} ${avatarTone(user.id)} inline-flex shrink-0 select-none items-center justify-center rounded-full font-semibold`}
    >
      {initials(user.full_name)}
    </span>
  );
}

export function AvatarStack({ users, max = 4 }: { users: UserPublic[]; max?: number }) {
  const shown = users.slice(0, max);
  const rest = users.length - shown.length;
  return (
    <div className="flex -space-x-1.5">
      {shown.map((user) => (
        <Avatar key={user.id} user={user} size="sm" ring />
      ))}
      {rest > 0 && (
        <span className="inline-flex h-7 w-7 items-center justify-center rounded-full bg-slate-100 text-[11px] font-semibold text-slate-600 ring-2 ring-white">
          +{rest}
        </span>
      )}
    </div>
  );
}

/** Ô vuông chữ cái đầu của dự án, màu theo id. */
const PROJECT_GRADIENTS = [
  "from-indigo-500 to-violet-500",
  "from-sky-500 to-cyan-500",
  "from-emerald-500 to-teal-500",
  "from-amber-500 to-orange-500",
  "from-rose-500 to-pink-500",
  "from-fuchsia-500 to-purple-500",
];

export function ProjectAvatar({ id, name, size = "md" }: { id: number; name: string; size?: "sm" | "md" | "lg" }) {
  const dimension = { sm: "h-7 w-7 text-xs rounded-lg", md: "h-10 w-10 text-sm rounded-xl", lg: "h-14 w-14 text-lg rounded-2xl" }[size];
  return (
    <span
      aria-hidden
      className={`${dimension} inline-flex shrink-0 items-center justify-center bg-gradient-to-br font-bold text-white shadow-sm ${PROJECT_GRADIENTS[id % PROJECT_GRADIENTS.length]}`}
    >
      {initials(name)}
    </span>
  );
}

// ---------------- Huy hiệu ----------------
/** Trạng thái luôn đi kèm nhãn chữ và icon — không để màu một mình mang nghĩa. */
export function StatusBadge({ status }: { status: TaskStatus }) {
  const Icon = STATUS_ICON[status];
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700">
      <Icon aria-hidden className="h-3.5 w-3.5" style={{ color: STATUS_COLOR[status] }} />
      {STATUS_LABEL[status]}
    </span>
  );
}

export function TypeBadge({ type, compact = false }: { type: TaskType; compact?: boolean }) {
  const Icon = TYPE_ICON[type];
  return (
    <span className={`inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-[11px] font-semibold ring-1 ring-inset ${TYPE_STYLE[type]}`}>
      <Icon aria-hidden className="h-3 w-3" />
      {!compact && TYPE_LABEL[type]}
    </span>
  );
}

const PRIORITY_TONE: Record<TaskPriority, string> = {
  low: "text-slate-400",
  medium: "text-amber-500",
  high: "text-orange-600",
  urgent: "text-red-600",
};

export function PriorityBadge({ priority, showLabel = true }: { priority: TaskPriority; showLabel?: boolean }) {
  const Icon = PRIORITY_ICON[priority];
  return (
    <span className="inline-flex items-center gap-1 text-xs font-medium text-slate-600" title={`Ưu tiên: ${PRIORITY_LABEL[priority]}`}>
      <Icon aria-hidden className={`h-3.5 w-3.5 ${PRIORITY_TONE[priority]}`} />
      {showLabel ? PRIORITY_LABEL[priority] : <span className="sr-only">Ưu tiên {PRIORITY_LABEL[priority]}</span>}
    </span>
  );
}

const ROLE_TONE: Record<ProjectRole, string> = {
  owner: "bg-amber-50 text-amber-800 ring-amber-200",
  manager: "bg-indigo-50 text-indigo-700 ring-indigo-200",
  member: "bg-slate-50 text-slate-700 ring-slate-200",
};

export function RoleBadge({ role }: { role: ProjectRole }) {
  const Icon = ROLE_ICON[role];
  return (
    <span className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${ROLE_TONE[role]}`}>
      <Icon aria-hidden className="h-3 w-3" />
      {ROLE_LABEL[role]}
    </span>
  );
}

export function ProgressBar({ value, tone = "bg-indigo-500" }: { value: number; tone?: string }) {
  return (
    <div
      className="h-1.5 w-full overflow-hidden rounded-full bg-slate-200"
      role="progressbar"
      aria-valuenow={value}
      aria-valuemin={0}
      aria-valuemax={100}
    >
      <div className={`h-full rounded-full transition-all ${value >= 100 ? "bg-emerald-500" : tone}`} style={{ width: `${value}%` }} />
    </div>
  );
}

export function Kbd({ children }: { children: ReactNode }) {
  return (
    <kbd className="rounded border border-slate-200 bg-slate-50 px-1.5 py-0.5 font-sans text-[10px] font-medium text-slate-500">
      {children}
    </kbd>
  );
}

// ---------------- Modal ----------------
export function Modal({
  title,
  icon: Icon,
  onClose,
  children,
  footer,
  wide = false,
}: {
  title: ReactNode;
  icon?: LucideIcon;
  onClose: () => void;
  children: ReactNode;
  footer?: ReactNode;
  wide?: boolean;
}) {
  const panel = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    panel.current?.focus();
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      window.removeEventListener("keydown", onKey);
      document.body.style.overflow = previousOverflow;
    };
  }, [onClose]);

  return (
    <div
      className="fixed inset-0 z-40 flex animate-fade-in items-start justify-center overflow-y-auto bg-slate-900/50 p-4 backdrop-blur-[2px] sm:p-8"
      onMouseDown={(event) => event.target === event.currentTarget && onClose()}
    >
      <div
        ref={panel}
        tabIndex={-1}
        role="dialog"
        aria-modal="true"
        className={`w-full ${wide ? "max-w-5xl" : "max-w-lg"} animate-pop-in rounded-2xl bg-white shadow-2xl ring-1 ring-slate-900/5 focus:outline-none`}
      >
        <div className="flex items-start gap-3 border-b border-slate-100 px-6 py-4">
          {Icon && (
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600">
              <Icon aria-hidden className="h-5 w-5" />
            </span>
          )}
          <div className="min-w-0 flex-1 self-center text-base font-semibold text-slate-900">{title}</div>
          <IconButton icon={X} label="Đóng" onClick={onClose} />
        </div>
        <div className="px-6 py-5">{children}</div>
        {footer && <div className="flex justify-end gap-2 rounded-b-2xl border-t border-slate-100 bg-slate-50/70 px-6 py-3">{footer}</div>}
      </div>
    </div>
  );
}
