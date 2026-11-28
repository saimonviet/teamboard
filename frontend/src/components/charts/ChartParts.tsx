// Phần dùng chung cho các biểu đồ thống kê.
import { AlarmClock, BarChart3, PieChart, Table2, Target, TrendingUp, Users, type LucideIcon } from "lucide-react";
import { useState, type ReactNode } from "react";

import type { ChartData, ChartRow } from "../../api/types";

/** Thẻ chứa biểu đồ + nút chuyển sang dạng bảng (bảng là lối đọc dữ liệu không phụ thuộc màu). */
const CHART_ICON: Record<string, LucideIcon> = {
  by_status: PieChart,
  by_member: Users,
  completion: Target,
  overdue: AlarmClock,
  timeline: TrendingUp,
};

export function ChartCard({
  chart,
  children,
  hideTableToggle = false,
}: {
  chart: ChartData;
  children: ReactNode;
  hideTableToggle?: boolean;
}) {
  const [showTable, setShowTable] = useState(false);
  const Icon = CHART_ICON[chart.key] ?? BarChart3;
  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-card">
      <div className="mb-4 flex items-start justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-slate-100 text-slate-600">
            <Icon aria-hidden className="h-4 w-4" />
          </span>
          <h2 className="font-semibold text-slate-900">{chart.title}</h2>
        </div>
        {!hideTableToggle && (
          <button
            type="button"
            className="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-medium text-slate-600 ring-1 ring-inset ring-slate-300 hover:bg-slate-50"
            onClick={() => setShowTable((value) => !value)}
            aria-pressed={showTable}
          >
            {showTable ? <BarChart3 aria-hidden className="h-3.5 w-3.5" /> : <Table2 aria-hidden className="h-3.5 w-3.5" />}
            {showTable ? "Xem biểu đồ" : "Xem dạng bảng"}
          </button>
        )}
      </div>
      {showTable ? <DataTable chart={chart} /> : children}
    </section>
  );
}

export function DataTable({ chart }: { chart: ChartData }) {
  const columns = [chart.x_key, ...chart.series.map((s) => s.key)];
  const headers = ["", ...chart.series.map((s) => s.label)];
  return (
    <div className="max-h-80 overflow-auto">
      <table className="w-full text-sm">
        <thead className="sticky top-0 bg-slate-50 text-left text-xs text-slate-500">
          <tr>
            {headers.map((header, index) => (
              <th key={index} className={`px-3 py-1.5 font-medium ${index ? "text-right" : ""}`}>
                {header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {chart.data.map((row: ChartRow, rowIndex) => (
            <tr key={rowIndex}>
              {columns.map((key, index) => (
                <td key={key} className={`px-3 py-1.5 ${index ? "text-right tabular-nums" : "text-slate-700"}`}>
                  {String(row[key] ?? "—")}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export interface LegendItem {
  label: string;
  color: string;
  value?: string;
}

/** Legend HTML: ô màu mang danh tính, chữ dùng màu chữ thường (không tô màu series lên chữ). */
export function Legend({ items }: { items: LegendItem[] }) {
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-700">
      {items.map((item) => (
        <li key={item.label} className="flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-sm" style={{ backgroundColor: item.color }} />
          <span>{item.label}</span>
          {item.value && <span className="tabular-nums text-slate-500">{item.value}</span>}
        </li>
      ))}
    </ul>
  );
}

interface TooltipEntry {
  name?: string | number;
  value?: string | number | (string | number)[];
  color?: string;
  dataKey?: string | number;
}

/** Tooltip cho Recharts: ô màu + chữ màu trung tính, giá trị căn phải. */
export function ChartTooltip({
  active,
  payload,
  label,
}: {
  active?: boolean;
  payload?: TooltipEntry[];
  label?: string | number;
}) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-md bg-white px-3 py-2 text-xs shadow-lg ring-1 ring-slate-200">
      <p className="mb-1 font-semibold text-slate-900">{label}</p>
      {payload.map((entry) => (
        <p key={String(entry.dataKey)} className="flex items-center gap-2 text-slate-700">
          <span className="h-2 w-2 rounded-sm" style={{ backgroundColor: entry.color }} />
          <span className="flex-1">{entry.name}</span>
          <span className="tabular-nums font-medium text-slate-900">{String(entry.value)}</span>
        </p>
      ))}
    </div>
  );
}

export function StatTile({
  label,
  value,
  hint,
  icon: Icon,
  tone = "bg-indigo-50 text-indigo-600",
}: {
  label: string;
  value: string;
  hint?: string;
  icon?: LucideIcon;
  tone?: string;
}) {
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-card">
      <div className="flex items-start justify-between gap-2">
        <p className="text-sm font-medium text-slate-500">{label}</p>
        {Icon && (
          <span className={`flex h-9 w-9 items-center justify-center rounded-xl ${tone}`}>
            <Icon aria-hidden className="h-[18px] w-[18px]" />
          </span>
        )}
      </div>
      <p className="mt-1 text-3xl font-bold tabular-nums tracking-tight text-slate-900">{value}</p>
      {hint && <p className="mt-1 text-xs text-slate-500">{hint}</p>}
    </div>
  );
}
