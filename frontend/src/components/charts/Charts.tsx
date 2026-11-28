// Một component cho mỗi dạng biểu đồ mà backend trả về (ChartData.chart_type).
import { AlarmClock, PartyPopper } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  LabelList,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import type { ChartData, TaskStatus } from "../../api/types";
import { PRIORITY_LABEL, STATUS_COLOR, formatDate } from "../../lib/format";
import { ChartCard, ChartTooltip, Legend } from "./ChartParts";

// Thứ tự slot categorical cố định cho các biểu đồ nhiều chuỗi không gắn với trạng thái
const SERIES_SLOTS = ["#257de0", "#f47230", "#00b894", "#f2a600"];
const AXIS_TICK = { fill: "#475569", fontSize: 12 };
const GRID_STROKE = "#e2e8f0";

/** Task theo trạng thái — một thanh chia đoạn (phần-của-tổng), giá trị ghi trực tiếp. */
export function StatusSegmentedBar({ chart }: { chart: ChartData }) {
  const total = Number(chart.summary.total ?? 0);
  const rows = chart.data.map((row) => ({
    status: row.status as TaskStatus,
    label: String(row.label),
    count: Number(row.count),
    percent: Number(row.percent),
  }));
  return (
    <ChartCard chart={chart}>
      {total === 0 ? (
        <p className="py-6 text-center text-sm text-slate-500">Chưa có task.</p>
      ) : (
        <div className="space-y-3">
          <div className="flex h-8 w-full gap-[2px] overflow-hidden rounded" role="img" aria-label="Tỉ lệ task theo trạng thái">
            {rows
              .filter((r) => r.count > 0)
              .map((r) => (
                <div
                  key={r.status}
                  title={`${r.label}: ${r.count} task (${r.percent}%)`}
                  className="h-full first:rounded-l last:rounded-r"
                  style={{ width: `${(r.count / total) * 100}%`, backgroundColor: STATUS_COLOR[r.status] }}
                />
              ))}
          </div>
          <Legend
            items={rows.map((r) => ({ label: r.label, color: STATUS_COLOR[r.status], value: `${r.count} · ${r.percent}%` }))}
          />
          <p className="text-xs text-slate-500">Tổng {total} task</p>
        </div>
      )}
    </ChartCard>
  );
}

/** Task theo thành viên — cột chồng nằm ngang, mỗi đoạn một trạng thái. */
export function MemberStackedBar({ chart }: { chart: ChartData }) {
  const statuses = chart.series.map((s) => s.key as TaskStatus);
  const height = Math.max(160, chart.data.length * 40 + 40);
  return (
    <ChartCard chart={chart}>
      <div className="mb-2">
        <Legend items={chart.series.map((s) => ({ label: s.label, color: STATUS_COLOR[s.key as TaskStatus] }))} />
      </div>
      <ResponsiveContainer width="100%" height={height}>
        <BarChart data={chart.data} layout="vertical" margin={{ top: 4, right: 32, bottom: 4, left: 8 }} barCategoryGap={10}>
          <CartesianGrid horizontal={false} stroke={GRID_STROKE} />
          <XAxis type="number" allowDecimals={false} tick={AXIS_TICK} axisLine={false} tickLine={false} />
          <YAxis type="category" dataKey={chart.x_key} width={110} tick={AXIS_TICK} axisLine={false} tickLine={false} />
          <Tooltip content={<ChartTooltip />} cursor={{ fill: "#f1f5f9" }} />
          {chart.series.map((series, index) => (
            <Bar
              key={series.key}
              dataKey={series.key}
              name={series.label}
              stackId="status"
              fill={STATUS_COLOR[statuses[index]]}
              stroke="#ffffff"
              strokeWidth={2}
              radius={index === chart.series.length - 1 ? [0, 4, 4, 0] : 0}
              maxBarSize={22}
            >
              {index === chart.series.length - 1 && (
                <LabelList dataKey="total" position="right" fill="#334155" fontSize={12} />
              )}
            </Bar>
          ))}
        </BarChart>
      </ResponsiveContainer>
    </ChartCard>
  );
}

/** Tỉ lệ hoàn thành theo loại — meter list: tên, thanh, con số trên mỗi hàng. */
export function CompletionMeterList({ chart }: { chart: ChartData }) {
  return (
    <ChartCard chart={chart}>
      <ul className="space-y-3">
        {chart.data.map((row) => {
          const rate = Number(row.rate);
          return (
            <li key={String(row.task_type)} className="grid grid-cols-[72px_1fr_auto] items-center gap-3 text-sm">
              <span className="text-slate-700">{row.label}</span>
              <div className="h-2.5 overflow-hidden rounded-full bg-slate-200" role="meter" aria-valuenow={rate} aria-valuemin={0} aria-valuemax={100} aria-label={`${row.label} hoàn thành`}>
                <div className="h-full rounded-full" style={{ width: `${rate}%`, backgroundColor: "#257de0" }} />
              </div>
              <span className="w-28 text-right tabular-nums text-slate-700">
                {row.done}/{row.total} · <b className="text-slate-900">{rate}%</b>
              </span>
            </li>
          );
        })}
      </ul>
    </ChartCard>
  );
}

/** Task trễ hạn — bảng (danh sách cần hành động, không phải biểu đồ). */
export function OverdueTable({ chart }: { chart: ChartData }) {
  return (
    <ChartCard chart={chart} hideTableToggle>
      {chart.data.length === 0 ? (
        <div className="flex flex-col items-center gap-2 py-8 text-center">
          <span className="flex h-10 w-10 items-center justify-center rounded-full bg-emerald-50 text-emerald-600">
            <PartyPopper aria-hidden className="h-5 w-5" />
          </span>
          <p className="text-sm font-medium text-slate-700">Không có task trễ hạn</p>
          <p className="text-xs text-slate-500">Cả nhóm đang đúng tiến độ.</p>
        </div>
      ) : (
        <div className="max-h-80 overflow-auto">
          <table className="w-full text-sm">
            <thead className="sticky top-0 bg-slate-50 text-left text-xs text-slate-500">
              <tr>
                <th className="px-3 py-1.5 font-medium">Task</th>
                <th className="px-3 py-1.5 font-medium">Phụ trách</th>
                <th className="px-3 py-1.5 font-medium">Ưu tiên</th>
                <th className="px-3 py-1.5 text-right font-medium">Hạn</th>
                <th className="px-3 py-1.5 text-right font-medium">Trễ</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {chart.data.map((row) => (
                <tr key={String(row.task_id)}>
                  <td className="px-3 py-1.5">
                    <span className="text-slate-400">#{row.task_id}</span> {row.title}
                  </td>
                  <td className="px-3 py-1.5 text-slate-700">{row.assignee}</td>
                  <td className="px-3 py-1.5 text-slate-700">{PRIORITY_LABEL[row.priority as keyof typeof PRIORITY_LABEL]}</td>
                  <td className="px-3 py-1.5 text-right tabular-nums text-slate-700">{formatDate(String(row.deadline))}</td>
                  <td className="px-3 py-1.5 text-right">
                    <span className="inline-flex items-center gap-1 rounded-md bg-red-50 px-1.5 py-0.5 text-xs font-semibold tabular-nums text-red-700 ring-1 ring-inset ring-red-200">
                      <AlarmClock aria-hidden className="h-3 w-3" />
                      {Number(row.days_overdue) > 0 ? `${row.days_overdue} ngày` : `${row.hours_overdue} giờ`}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="mt-2 text-xs text-slate-500">Đã xong nhưng trễ hạn: {String(chart.summary.completed_late ?? 0)} task</p>
    </ChartCard>
  );
}

/** Tiến độ theo thời gian (burn-up) — đường 2px, crosshair + tooltip, nhãn trực tiếp ở điểm cuối. */
export function TimelineLineChart({ chart }: { chart: ChartData }) {
  const lastIndex = chart.data.length - 1;
  const endLabel = (color: string) =>
    function EndLabel(props: { x?: number | string; y?: number | string; value?: number | string; index?: number }) {
      if (props.index !== lastIndex) return null;
      return (
        <text x={Number(props.x) + 6} y={Number(props.y)} dy={4} fontSize={12} fill="#334155">
          <tspan fill={color}>●</tspan> {props.value}
        </text>
      );
    };

  return (
    <ChartCard chart={chart}>
      <div className="mb-2">
        <Legend items={chart.series.map((s, i) => ({ label: s.label, color: SERIES_SLOTS[i] }))} />
      </div>
      <ResponsiveContainer width="100%" height={260}>
        <LineChart data={chart.data} margin={{ top: 8, right: 40, bottom: 4, left: 0 }}>
          <CartesianGrid vertical={false} stroke={GRID_STROKE} />
          <XAxis
            dataKey={chart.x_key}
            tickFormatter={(value: string) => value.slice(5).split("-").reverse().join("/")}
            tick={AXIS_TICK}
            axisLine={{ stroke: "#cbd5e1" }}
            tickLine={false}
            minTickGap={16}
          />
          <YAxis allowDecimals={false} tick={AXIS_TICK} axisLine={false} tickLine={false} width={32} />
          <Tooltip content={<ChartTooltip />} cursor={{ stroke: "#94a3b8", strokeDasharray: "3 3" }} />
          {chart.series.map((series, index) => (
            <Line
              key={series.key}
              type="monotone"
              dataKey={series.key}
              name={series.label}
              stroke={SERIES_SLOTS[index]}
              strokeWidth={2}
              dot={false}
              activeDot={{ r: 5, stroke: "#ffffff", strokeWidth: 2 }}
              isAnimationActive={false}
            >
              <LabelList dataKey={series.key} content={endLabel(SERIES_SLOTS[index])} />
            </Line>
          ))}
        </LineChart>
      </ResponsiveContainer>
    </ChartCard>
  );
}
