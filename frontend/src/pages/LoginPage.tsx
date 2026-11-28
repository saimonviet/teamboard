import {
  ArrowRight,
  BarChart3,
  BellRing,
  Eye,
  EyeOff,
  Lock,
  Mail,
  MousePointerClick,
  Undo2,
  User,
  type LucideIcon,
} from "lucide-react";
import { useState, type FormEvent } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";

import { errorMessage } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { BoardIllustration, Logo } from "../components/illustrations";
import { Button, Field, inputClass } from "../components/ui";

type Mode = "login" | "register";

const FEATURES: { icon: LucideIcon; title: string; text: string }[] = [
  { icon: MousePointerClick, title: "Kéo thả trực quan", text: "Di chuyển task giữa các cột, vòng đời được kiểm soát chặt." },
  { icon: Undo2, title: "Hoàn tác tức thì", text: "Lỡ tay? Nhấn Ctrl+Z để đưa task về chỗ cũ." },
  { icon: BellRing, title: "Thông báo realtime", text: "Biết ngay khi được giao việc, có bình luận hay sắp đến hạn." },
  { icon: BarChart3, title: "Thống kê rõ ràng", text: "Tiến độ, khối lượng từng người và task trễ hạn." },
];

const DEMO_ACCOUNTS = [
  { email: "an@example.com", name: "Nguyễn An", role: "Owner" },
  { email: "binh@example.com", name: "Trần Bình", role: "Manager" },
  { email: "chi@example.com", name: "Lê Chi", role: "Member" },
];

export function LoginPage() {
  const { token, login, register } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const from = (location.state as { from?: string } | null)?.from ?? "/";

  const [mode, setMode] = useState<Mode>("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  if (token) return <Navigate to={from} replace />;

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      if (mode === "login") await login(email, password);
      else await register(email, password, fullName);
      navigate(from, { replace: true });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  const fillDemo = (demoEmail: string) => {
    setMode("login");
    setEmail(demoEmail);
    setPassword("demo1234");
    setError(null);
  };

  return (
    <div className="flex min-h-screen bg-white">
      {/* Cột giới thiệu */}
      <section className="relative hidden w-[52%] overflow-hidden bg-gradient-to-br from-indigo-600 via-indigo-700 to-violet-700 p-12 text-white lg:flex lg:flex-col">
        <div className="pointer-events-none absolute -right-24 -top-24 h-96 w-96 rounded-full bg-white/10 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-32 -left-20 h-96 w-96 rounded-full bg-violet-400/20 blur-3xl" />
        <Logo inverted />
        <div className="relative mt-16 max-w-xl">
          <h2 className="text-4xl font-bold leading-tight tracking-tight">
            Quản lý dự án nhóm
            <br />
            gọn gàng như một bảng Kanban
          </h2>
          <p className="mt-4 text-lg text-indigo-100">Chia việc, giao người, theo dõi tiến độ và nhận thông báo — tất cả ở một nơi.</p>
        </div>
        <BoardIllustration className="relative mt-10 w-full max-w-lg" />
        <ul className="relative mt-auto grid grid-cols-2 gap-x-8 gap-y-5 pt-10">
          {FEATURES.map(({ icon: Icon, title, text }) => (
            <li key={title} className="flex gap-3">
              <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-white/15">
                <Icon aria-hidden className="h-5 w-5" />
              </span>
              <span>
                <span className="block text-sm font-semibold">{title}</span>
                <span className="block text-sm text-indigo-100">{text}</span>
              </span>
            </li>
          ))}
        </ul>
      </section>

      {/* Cột biểu mẫu */}
      <section className="flex flex-1 items-center justify-center px-6 py-12">
        <div className="w-full max-w-sm">
          <div className="mb-8 lg:hidden">
            <Logo />
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            {mode === "login" ? "Chào mừng trở lại" : "Tạo tài khoản mới"}
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            {mode === "login" ? "Đăng nhập để tiếp tục làm việc cùng nhóm." : "Chỉ mất chưa đến một phút."}
          </p>

          <div className="mt-6 grid grid-cols-2 rounded-xl bg-slate-100 p-1 text-sm" role="tablist">
            {(["login", "register"] as Mode[]).map((value) => (
              <button
                key={value}
                type="button"
                role="tab"
                aria-selected={mode === value}
                onClick={() => {
                  setMode(value);
                  setError(null);
                }}
                className={`rounded-lg py-2 font-medium transition ${mode === value ? "bg-white text-slate-900 shadow-sm" : "text-slate-500 hover:text-slate-700"}`}
              >
                {value === "login" ? "Đăng nhập" : "Đăng ký"}
              </button>
            ))}
          </div>

          <form onSubmit={submit} className="mt-6 space-y-4">
            {mode === "register" && (
              <Field label="Họ tên">
                <InputWithIcon icon={User}>
                  {(id) => (
                    <input id={id} className={`${inputClass} pl-9`} value={fullName} onChange={(e) => setFullName(e.target.value)} required maxLength={120} placeholder="Nguyễn Văn A" />
                  )}
                </InputWithIcon>
              </Field>
            )}
            <Field label="Email">
              <InputWithIcon icon={Mail}>
                {(id) => (
                  <input id={id} className={`${inputClass} pl-9`} type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="email" placeholder="ban@congty.com" />
                )}
              </InputWithIcon>
            </Field>
            <Field label="Mật khẩu" hint={mode === "register" ? "Tối thiểu 8 ký tự." : undefined}>
              <InputWithIcon icon={Lock}>
                {(id) => (
                  <>
                    <input
                      id={id}
                      className={`${inputClass} pl-9 pr-10`}
                      type={showPassword ? "text" : "password"}
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      required
                      minLength={mode === "register" ? 8 : 1}
                      maxLength={72}
                      autoComplete={mode === "login" ? "current-password" : "new-password"}
                      placeholder="••••••••"
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword((v) => !v)}
                      className="absolute right-2 top-1/2 -translate-y-1/2 rounded-md p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
                      aria-label={showPassword ? "Ẩn ký tự" : "Hiện ký tự"}
                    >
                      {showPassword ? <EyeOff aria-hidden className="h-4 w-4" /> : <Eye aria-hidden className="h-4 w-4" />}
                    </button>
                  </>
                )}
              </InputWithIcon>
            </Field>

            {error && (
              <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 ring-1 ring-inset ring-red-200" role="alert">
                {error}
              </p>
            )}

            <Button type="submit" className="w-full" loading={submitting}>
              {mode === "login" ? "Đăng nhập" : "Tạo tài khoản"}
              {!submitting && <ArrowRight aria-hidden className="h-4 w-4" />}
            </Button>
          </form>

          {mode === "login" && (
            <div className="mt-8 rounded-xl border border-slate-200 bg-slate-50/70 p-4">
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Dùng thử nhanh</p>
              <p className="mt-0.5 text-xs text-slate-500">Bấm để điền sẵn tài khoản demo (mật khẩu demo1234).</p>
              <div className="mt-3 grid gap-2">
                {DEMO_ACCOUNTS.map((account) => (
                  <button
                    key={account.email}
                    type="button"
                    onClick={() => fillDemo(account.email)}
                    className="flex items-center justify-between rounded-lg bg-white px-3 py-2 text-left text-sm ring-1 ring-slate-200 transition hover:ring-indigo-300"
                  >
                    <span>
                      <span className="font-medium text-slate-800">{account.name}</span>
                      <span className="ml-2 text-xs text-slate-500">{account.email}</span>
                    </span>
                    <span className="rounded-full bg-indigo-50 px-2 py-0.5 text-[11px] font-medium text-indigo-700">{account.role}</span>
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      </section>
    </div>
  );
}

/** Bọc input để đặt icon bên trái; nhận id từ <Field> qua cloneElement. */
function InputWithIcon({
  icon: Icon,
  id,
  children,
}: {
  icon: LucideIcon;
  id?: string;
  children: (id: string | undefined) => React.ReactNode;
}) {
  return (
    <div className="relative">
      <Icon aria-hidden className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
      {children(id)}
    </div>
  );
}
