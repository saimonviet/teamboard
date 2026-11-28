import { Keyboard, LayoutGrid, LogOut, Menu, Plus, X } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, Navigate, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";

import { useAuth } from "../auth/AuthContext";
import { NotificationProvider } from "../notifications/NotificationContext";
import { ProjectsProvider, useProjects } from "../projects/ProjectsContext";
import { Logo } from "./illustrations";
import { NotificationBell } from "./NotificationBell";
import { Avatar, IconButton, Kbd, ProjectAvatar, Spinner } from "./ui";

/** Khung cho mọi trang cần đăng nhập: sidebar + thanh trên + nội dung. */
export function AppLayout() {
  const { user, token, loading } = useAuth();
  const location = useLocation();

  if (!token) return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  if (loading || !user) return <Spinner label="Đang xác thực..." />;

  return (
    <NotificationProvider>
      <ProjectsProvider>
        <Shell />
      </ProjectsProvider>
    </NotificationProvider>
  );
}

function Shell() {
  const { user } = useAuth();
  const [drawerOpen, setDrawerOpen] = useState(false);
  const location = useLocation();

  useEffect(() => setDrawerOpen(false), [location.pathname]); // đổi trang thì đóng ngăn kéo (mobile)

  return (
    <div className="min-h-screen lg:pl-64">
      {/* Sidebar cố định (desktop) */}
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 border-r border-slate-200 bg-white lg:block">
        <Sidebar />
      </aside>

      {/* Ngăn kéo (mobile) */}
      {drawerOpen && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div className="absolute inset-0 animate-fade-in bg-slate-900/40" onClick={() => setDrawerOpen(false)} />
          <aside className="relative h-full w-72 animate-slide-in-right bg-white shadow-xl">
            <IconButton icon={X} label="Đóng menu" className="absolute right-3 top-4" onClick={() => setDrawerOpen(false)} />
            <Sidebar />
          </aside>
        </div>
      )}

      <header className="sticky top-0 z-20 flex h-16 items-center gap-3 border-b border-slate-200 bg-white/80 px-4 backdrop-blur sm:px-6">
        <IconButton icon={Menu} label="Mở menu" className="lg:hidden" onClick={() => setDrawerOpen(true)} />
        <Link to="/" className="lg:hidden">
          <Logo />
        </Link>
        <div className="flex-1" />
        <NotificationBell />
        <div className="hidden items-center gap-2.5 border-l border-slate-200 pl-3 sm:flex">
          <Avatar user={user} size="md" />
          <div className="leading-tight">
            <p className="text-sm font-semibold text-slate-900">{user?.full_name}</p>
            <p className="text-xs text-slate-500">{user?.email}</p>
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-[1480px] px-4 py-6 sm:px-6 lg:px-8">
        <Outlet />
      </main>
    </div>
  );
}

function Sidebar() {
  const { user, logout } = useAuth();
  const { projects } = useProjects();
  const navigate = useNavigate();
  const location = useLocation();

  const navClass = (active: boolean) =>
    `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
      active ? "bg-indigo-50 text-indigo-700" : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
    }`;

  return (
    <div className="flex h-full flex-col">
      <div className="flex h-16 items-center px-5">
        <Link to="/">
          <Logo />
        </Link>
      </div>

      <nav className="flex-1 space-y-6 overflow-y-auto px-3 py-4 scrollbar-thin" aria-label="Điều hướng chính">
        <div className="space-y-1">
          <NavLink to="/" end className={({ isActive }) => navClass(isActive)}>
            <LayoutGrid aria-hidden className="h-[18px] w-[18px]" />
            Tất cả dự án
          </NavLink>
        </div>

        <div>
          <div className="mb-2 flex items-center justify-between px-3">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">Dự án của bạn</span>
            <IconButton icon={Plus} label="Tạo dự án" className="h-6 w-6" onClick={() => navigate("/?new=1")} />
          </div>
          <div className="space-y-0.5">
            {projects?.length === 0 && <p className="px-3 text-xs text-slate-400">Chưa có dự án</p>}
            {projects?.map((project) => {
              const active = location.pathname.startsWith(`/projects/${project.id}`);
              return (
                <Link key={project.id} to={`/projects/${project.id}`} className={navClass(active)} title={project.name}>
                  <ProjectAvatar id={project.id} name={project.name} size="sm" />
                  <span className="truncate">{project.name}</span>
                </Link>
              );
            })}
          </div>
        </div>
      </nav>

      <div className="space-y-3 border-t border-slate-200 p-3">
        <div className="hidden items-center gap-2 rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-500 lg:flex">
          <Keyboard aria-hidden className="h-4 w-4 shrink-0" />
          <span>
            <Kbd>Ctrl</Kbd>+<Kbd>Z</Kbd> hoàn tác trên board
          </span>
        </div>
        <div className="flex items-center gap-3 rounded-lg px-2 py-1.5">
          <Avatar user={user} size="md" />
          <div className="min-w-0 flex-1 leading-tight">
            <p className="truncate text-sm font-semibold text-slate-900">{user?.full_name}</p>
            <p className="truncate text-xs text-slate-500">{user?.email}</p>
          </div>
          <IconButton icon={LogOut} label="Đăng xuất" onClick={logout} />
        </div>
      </div>
    </div>
  );
}
