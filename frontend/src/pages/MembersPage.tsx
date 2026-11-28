import { Crown, DoorOpen, Mail, ShieldCheck, Trash2, User, UserMinus, UserPlus, type LucideIcon } from "lucide-react";
import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";

import { errorMessage } from "../api/client";
import { projectApi } from "../api/endpoints";
import type { MemberRead, ProjectRole } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { useToast } from "../components/ToastProvider";
import { Avatar, Button, Card, Field, IconButton, RoleBadge, inputClass } from "../components/ui";
import { ROLE_LABEL, formatFullDate } from "../lib/format";
import { useProjects } from "../projects/ProjectsContext";
import { useProject } from "./ProjectLayout";

const PERMISSIONS: { role: ProjectRole; icon: LucideIcon; tone: string; text: string }[] = [
  { role: "owner", icon: Crown, tone: "bg-amber-50 text-amber-600", text: "Toàn quyền: đổi vai trò, mời Quản lý, xóa dự án." },
  { role: "manager", icon: ShieldCheck, tone: "bg-indigo-50 text-indigo-600", text: "Sửa dự án, mời / xóa thành viên thường, xóa task." },
  { role: "member", icon: User, tone: "bg-slate-100 text-slate-600", text: "Tạo, sửa, kéo thả và bình luận task." },
];

export function MembersPage() {
  const { project, myRole, reloadProject } = useProject();
  const { reload: reloadProjects } = useProjects();
  const { user } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<ProjectRole>("member");
  const [busy, setBusy] = useState(false);

  const canManage = myRole === "owner" || myRole === "manager";
  const isOwner = myRole === "owner";

  const run = async (action: () => Promise<unknown>, success: string) => {
    setBusy(true);
    try {
      await action();
      toast.show("success", success);
      await reloadProject();
      return true;
    } catch (error) {
      toast.show("error", "Thao tác thất bại", errorMessage(error));
      return false;
    } finally {
      setBusy(false);
    }
  };

  const invite = async (event: FormEvent) => {
    event.preventDefault();
    if (await run(() => projectApi.addMember(project.id, email.trim(), role), `Đã thêm ${email.trim()}`)) {
      setEmail("");
      setRole("member");
    }
  };

  const remove = (member: MemberRead) => {
    if (!window.confirm(`Xóa ${member.user.full_name} khỏi dự án?`)) return;
    void run(() => projectApi.removeMember(project.id, member.user.id), "Đã xóa thành viên");
  };

  const leave = async () => {
    if (!user || !window.confirm("Rời khỏi dự án này?")) return;
    try {
      await projectApi.removeMember(project.id, user.id);
      await reloadProjects();
      toast.show("success", "Bạn đã rời dự án");
      navigate("/");
    } catch (error) {
      toast.show("error", "Không rời được dự án", errorMessage(error));
    }
  };

  const deleteProject = async () => {
    if (!window.confirm(`Xóa vĩnh viễn dự án "${project.name}" và toàn bộ task?`)) return;
    try {
      await projectApi.remove(project.id);
      await reloadProjects();
      toast.show("success", "Đã xóa dự án");
      navigate("/");
    } catch (error) {
      toast.show("error", "Không xóa được dự án", errorMessage(error));
    }
  };

  // Manager chỉ được xóa người có vai trò Member (khớp quy tắc ProjectAccessProxy)
  const canRemove = (member: MemberRead) =>
    member.role !== "owner" && member.user.id !== user?.id && (isOwner || (myRole === "manager" && member.role === "member"));

  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_340px]">
      <Card className="overflow-hidden">
        <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
          <div>
            <h2 className="font-semibold text-slate-900">Thành viên dự án</h2>
            <p className="text-sm text-slate-500">{project.members.length} người đang tham gia</p>
          </div>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 text-left text-xs font-medium uppercase tracking-wider text-slate-500">
              <tr>
                <th className="px-5 py-2.5">Thành viên</th>
                <th className="px-5 py-2.5">Vai trò</th>
                <th className="px-5 py-2.5">Tham gia</th>
                <th className="px-5 py-2.5">
                  <span className="sr-only">Thao tác</span>
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {project.members.map((member) => (
                <tr key={member.user.id} className="hover:bg-slate-50/60">
                  <td className="px-5 py-3">
                    <div className="flex items-center gap-3">
                      <Avatar user={member.user} size="md" />
                      <div className="min-w-0">
                        <p className="font-medium text-slate-900">
                          {member.user.full_name}
                          {member.user.id === user?.id && (
                            <span className="ml-1.5 rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-500">Bạn</span>
                          )}
                        </p>
                        <p className="truncate text-xs text-slate-500">{member.user.email}</p>
                      </div>
                    </div>
                  </td>
                  <td className="px-5 py-3">
                    {isOwner && member.role !== "owner" ? (
                      <select
                        className={`${inputClass} !w-36 py-1.5`}
                        value={member.role}
                        disabled={busy}
                        aria-label={`Vai trò của ${member.user.full_name}`}
                        onChange={(e) =>
                          void run(() => projectApi.changeRole(project.id, member.user.id, e.target.value as ProjectRole), "Đã đổi vai trò")
                        }
                      >
                        <option value="manager">{ROLE_LABEL.manager}</option>
                        <option value="member">{ROLE_LABEL.member}</option>
                      </select>
                    ) : (
                      <RoleBadge role={member.role} />
                    )}
                  </td>
                  <td className="whitespace-nowrap px-5 py-3 text-xs text-slate-500">{formatFullDate(member.joined_at)}</td>
                  <td className="px-5 py-3 text-right">
                    {canRemove(member) && (
                      <IconButton
                        icon={UserMinus}
                        label={`Xóa ${member.user.full_name}`}
                        className="hover:bg-red-50 hover:text-red-600"
                        disabled={busy}
                        onClick={() => remove(member)}
                      />
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <div className="space-y-5">
        {canManage && (
          <Card className="p-5">
            <form onSubmit={invite} className="space-y-4">
              <div className="flex items-center gap-3">
                <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600">
                  <UserPlus aria-hidden className="h-5 w-5" />
                </span>
                <div>
                  <h2 className="font-semibold text-slate-900">Mời thành viên</h2>
                  <p className="text-xs text-slate-500">Người được mời cần có tài khoản sẵn.</p>
                </div>
              </div>
              <Field label="Email người dùng đã đăng ký">
                <input className={inputClass} type="email" value={email} onChange={(e) => setEmail(e.target.value)} required placeholder="ten@example.com" />
              </Field>
              <Field label="Vai trò">
                <select className={inputClass} value={role} onChange={(e) => setRole(e.target.value as ProjectRole)}>
                  <option value="member">{ROLE_LABEL.member}</option>
                  {isOwner && <option value="manager">{ROLE_LABEL.manager}</option>}
                </select>
              </Field>
              <Button type="submit" icon={Mail} className="w-full" loading={busy} disabled={!email.trim()}>
                Thêm vào dự án
              </Button>
            </form>
          </Card>
        )}

        <Card className="p-5">
          <h2 className="mb-3 font-semibold text-slate-900">Quyền theo vai trò</h2>
          <ul className="space-y-3">
            {PERMISSIONS.map(({ role: r, icon: Icon, tone, text }) => (
              <li key={r} className="flex gap-3">
                <span className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${tone}`}>
                  <Icon aria-hidden className="h-4 w-4" />
                </span>
                <div>
                  <p className="text-sm font-medium text-slate-800">{ROLE_LABEL[r]}</p>
                  <p className="text-xs text-slate-500">{text}</p>
                </div>
              </li>
            ))}
          </ul>
        </Card>

        <Card className="border-red-100 p-5">
          <h2 className="font-semibold text-slate-900">Vùng nguy hiểm</h2>
          <p className="mb-3 mt-0.5 text-xs text-slate-500">
            {isOwner ? "Xóa dự án sẽ xóa vĩnh viễn toàn bộ board, task và bình luận." : "Bạn sẽ mất quyền truy cập dự án này."}
          </p>
          {isOwner ? (
            <Button variant="danger" icon={Trash2} className="w-full" onClick={() => void deleteProject()}>
              Xóa dự án
            </Button>
          ) : (
            <Button variant="danger" icon={DoorOpen} className="w-full" onClick={() => void leave()}>
              Rời dự án
            </Button>
          )}
        </Card>
      </div>
    </div>
  );
}
