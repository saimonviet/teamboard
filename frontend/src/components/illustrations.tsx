// Logo và hình minh họa SVG tự vẽ (không phụ thuộc ảnh bên ngoài, sắc nét ở mọi kích thước).
import { useId } from "react";

export function LogoMark({ className = "h-8 w-8" }: { className?: string }) {
  const id = useId();
  return (
    <svg viewBox="0 0 64 64" className={className} aria-hidden>
      <defs>
        <linearGradient id={id} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#6366f1" />
          <stop offset="1" stopColor="#8b5cf6" />
        </linearGradient>
      </defs>
      <rect width="64" height="64" rx="16" fill={`url(#${id})`} />
      <rect x="14" y="16" width="9" height="32" rx="3" fill="#fff" />
      <rect x="27.5" y="16" width="9" height="22" rx="3" fill="#fff" opacity=".85" />
      <rect x="41" y="16" width="9" height="14" rx="3" fill="#fff" opacity=".7" />
    </svg>
  );
}

export function Logo({ inverted = false }: { inverted?: boolean }) {
  return (
    <span className="flex items-center gap-2.5">
      <LogoMark />
      <span className={`text-lg font-bold tracking-tight ${inverted ? "text-white" : "text-slate-900"}`}>
        Kanban<span className={inverted ? "text-indigo-200" : "text-indigo-600"}>Team</span>
      </span>
    </span>
  );
}

/** Minh họa một bảng Kanban thu nhỏ: 3 cột, các thẻ, avatar — dùng ở trang đăng nhập. */
export function BoardIllustration({ className = "" }: { className?: string }) {
  const card = (x: number, y: number, w: number, accent: string, avatar: string, bars = 2) => (
    <g transform={`translate(${x} ${y})`}>
      <rect width={w} height={bars === 2 ? 58 : 46} rx="10" fill="#fff" />
      <rect x="12" y="12" width="26" height="7" rx="3.5" fill={accent} opacity=".9" />
      <rect x="12" y="26" width={w - 40} height="6" rx="3" fill="#cbd5e1" />
      {bars === 2 && <rect x="12" y="38" width={w - 64} height="6" rx="3" fill="#e2e8f0" />}
      <circle cx={w - 18} cy={bars === 2 ? 40 : 30} r="8" fill={avatar} />
    </g>
  );
  return (
    <svg viewBox="0 0 440 300" className={className} role="img" aria-label="Minh họa bảng Kanban">
      <rect x="0" y="0" width="440" height="300" rx="24" fill="#ffffff" opacity=".12" />
      {[
        { x: 20, title: "#93c5fd" },
        { x: 160, title: "#fdba74" },
        { x: 300, title: "#6ee7b7" },
      ].map((col) => (
        <g key={col.x}>
          <rect x={col.x} y="20" width="120" height="260" rx="16" fill="#ffffff" opacity=".14" />
          <circle cx={col.x + 16} cy="40" r="5" fill={col.title} />
          <rect x={col.x + 28} y="36" width="50" height="8" rx="4" fill="#ffffff" opacity=".7" />
        </g>
      ))}
      {card(30, 60, 100, "#60a5fa", "#c7d2fe")}
      {card(30, 128, 100, "#a78bfa", "#fbcfe8", 1)}
      {card(30, 184, 100, "#60a5fa", "#bbf7d0")}
      {card(170, 60, 100, "#fb923c", "#fde68a")}
      {/* thẻ đang được kéo, hơi nghiêng */}
      <g transform="rotate(-6 250 170)">
        <rect x="186" y="136" width="108" height="62" rx="10" fill="#000" opacity=".12" transform="translate(4 6)" />
        {card(186, 136, 108, "#f472b6", "#a5f3fc")}
      </g>
      {card(310, 60, 100, "#34d399", "#c7d2fe", 1)}
      {card(310, 116, 100, "#34d399", "#fecaca")}
      <g transform="translate(352 196)">
        <circle r="18" fill="#fff" />
        <path d="M-7 0 L-2 5 L8 -6" stroke="#10b981" strokeWidth="4" fill="none" strokeLinecap="round" strokeLinejoin="round" />
      </g>
      {/* con trỏ chuột */}
      <path d="M270 196 l0 26 l7 -6 l5 11 l5 -2 l-5 -11 l9 0 z" fill="#fff" stroke="#1e293b" strokeWidth="2" strokeLinejoin="round" />
    </svg>
  );
}

/** Minh họa trống: thư mục dự án. */
export function EmptyProjectsIllustration({ className = "h-36" }: { className?: string }) {
  return (
    <svg viewBox="0 0 200 150" className={className} aria-hidden>
      <ellipse cx="100" cy="132" rx="70" ry="8" fill="#e2e8f0" />
      <path d="M40 40 h40 l10 12 h70 a8 8 0 0 1 8 8 v58 a8 8 0 0 1 -8 8 h-120 a8 8 0 0 1 -8 -8 v-70 a8 8 0 0 1 8 -8z" fill="#c7d2fe" />
      <path d="M32 62 h136 a8 8 0 0 1 8 8 l-6 48 a8 8 0 0 1 -8 7 h-124 a8 8 0 0 1 -8 -7 l-6 -48 a8 8 0 0 1 8 -8z" fill="#818cf8" />
      <rect x="70" y="80" width="60" height="8" rx="4" fill="#e0e7ff" />
      <rect x="80" y="95" width="40" height="8" rx="4" fill="#c7d2fe" />
      <path d="M156 22 l3 8 l8 3 l-8 3 l-3 8 l-3 -8 l-8 -3 l8 -3z" fill="#fbbf24" />
      <path d="M30 20 l2 5 l5 2 l-5 2 l-2 5 l-2 -5 l-5 -2 l5 -2z" fill="#a78bfa" />
    </svg>
  );
}

/** Minh họa trống: hộp thư thông báo. */
export function EmptyInboxIllustration({ className = "h-24" }: { className?: string }) {
  return (
    <svg viewBox="0 0 160 110" className={className} aria-hidden>
      <ellipse cx="80" cy="100" rx="50" ry="6" fill="#e2e8f0" />
      <path d="M30 50 l15 -30 h70 l15 30 v38 a6 6 0 0 1 -6 6 h-88 a6 6 0 0 1 -6 -6z" fill="#e0e7ff" />
      <path d="M30 50 h30 a20 12 0 0 0 40 0 h30 v38 a6 6 0 0 1 -6 6 h-88 a6 6 0 0 1 -6 -6z" fill="#a5b4fc" />
      <path d="M118 12 l2 6 l6 2 l-6 2 l-2 6 l-2 -6 l-6 -2 l6 -2z" fill="#fbbf24" />
    </svg>
  );
}

/** Minh họa trống: danh sách hoạt động / dữ liệu. */
export function EmptyActivityIllustration({ className = "h-28" }: { className?: string }) {
  return (
    <svg viewBox="0 0 180 120" className={className} aria-hidden>
      <ellipse cx="90" cy="110" rx="60" ry="6" fill="#e2e8f0" />
      <rect x="45" y="14" width="90" height="88" rx="10" fill="#fff" stroke="#c7d2fe" strokeWidth="3" />
      {[34, 56, 78].map((y, i) => (
        <g key={y}>
          <circle cx="64" cy={y} r="6" fill={["#818cf8", "#34d399", "#fb923c"][i]} />
          <rect x="76" y={y - 4} width="44" height="8" rx="4" fill="#e2e8f0" />
        </g>
      ))}
    </svg>
  );
}
