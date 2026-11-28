import { AlarmClock, CalendarRange, ListTodo, RefreshCw, Target, TrendingUp } from "lucide-react";
import { useState } from "react";

import { statisticsApi } from "../api/endpoints";
import type { ChartData } from "../api/types";
import { StatTile } from "../components/charts/ChartParts";
import {
  CompletionMeterList,
  MemberStackedBar,
  OverdueTable,
  StatusSegmentedBar,
  TimelineLineChart,
} from "../components/charts/Charts";
import { ErrorBox, Spinner } from "../components/ui";
import { formatDateTime } from "../lib/format";
import { useAsync } from "../lib/useAsync";
import { useProject } from "./ProjectLayout";

const RANGES = [7, 14, 30];

/** Chọn component theo chart_type do Strategy ở backend khai báo. */
function ChartView({ chart }: { chart: ChartData }) {
  switch (chart.chart_type) {
    case "segmented_bar":
      return <StatusSegmentedBar chart={chart} />;
    case "stacked_bar":
      return <MemberStackedBar chart={chart} />;
    case "meter_list":
      return <CompletionMeterList chart={chart} />;
    case "table":
      return <OverdueTable chart={chart} />;
    case "line":
      return <TimelineLineChart chart={chart} />;
  }
}

export function StatisticsPage() {
  const { project } = useProject();
  const [days, setDays] = useState(14);
  const dashboard = useAsync(() => statisticsApi.dashboard(project.id, days), [project.id, days]);

  if (dashboard.error) return <ErrorBox message={dashboard.error} onRetry={dashboard.reload} />;
  if (!dashboard.data) return <Spinner />;

  const charts = Object.fromEntries(dashboard.data.charts.map((c) => [c.key, c]));
  const completion = charts.completion?.summary ?? {};
  const overdue = charts.overdue?.summary ?? {};
  const timeline = charts.timeline?.summary ?? {};

  return (
    <div className="space-y-5">
      {/* Bộ lọc thời gian: một hàng phía trên toàn bộ biểu đồ */}
      <div className="flex flex-wrap items-center gap-3">
        <span className="flex items-center gap-1.5 text-sm font-medium text-slate-600">
          <CalendarRange aria-hidden className="h-4 w-4 text-slate-400" />
          Khoảng thời gian
        </span>
        <div className="inline-flex rounded-lg bg-slate-100 p-1 ring-1 ring-inset ring-slate-200" role="group" aria-label="Khoảng thời gian">
          {RANGES.map((range) => (
            <button
              key={range}
              type="button"
              aria-pressed={days === range}
              onClick={() => setDays(range)}
              className={`rounded-md px-3 py-1 text-sm font-medium transition ${days === range ? "bg-white text-slate-900 shadow-sm" : "text-slate-500 hover:text-slate-800"}`}
            >
              {range} ngày
            </button>
          ))}
        </div>
        <span className="ml-auto flex items-center gap-1.5 text-xs text-slate-500">
          <RefreshCw aria-hidden className={`h-3.5 w-3.5 ${dashboard.loading ? "animate-spin" : ""}`} />
          {dashboard.loading ? "Đang cập nhật..." : `Cập nhật ${formatDateTime(dashboard.data.generated_at)}`}
        </span>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatTile icon={ListTodo} label="Tổng số task" value={String(completion.total ?? 0)} hint={`${String(completion.done ?? 0)} đã hoàn thành`} />
        <StatTile icon={Target} tone="bg-emerald-50 text-emerald-600" label="Tỉ lệ hoàn thành" value={`${String(completion.completion_rate ?? 0)}%`} hint="Task ở cột Done" />
        <StatTile
          icon={AlarmClock}
          tone="bg-red-50 text-red-600"
          label="Đang trễ hạn"
          value={String(overdue.overdue_count ?? 0)}
          hint={`${String(overdue.completed_late ?? 0)} task xong trễ`}
        />
        <StatTile
          icon={TrendingUp}
          tone="bg-sky-50 text-sky-600"
          label={`Hoàn thành trong ${days} ngày`}
          value={String(timeline.completed_in_period ?? 0)}
          hint={`${String(timeline.created_in_period ?? 0)} task mới được tạo`}
        />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        {charts.by_status && <ChartView chart={charts.by_status} />}
        {charts.completion && <ChartView chart={charts.completion} />}
      </div>
      {charts.timeline && <ChartView chart={charts.timeline} />}
      <div className="grid gap-4 lg:grid-cols-2">
        {charts.by_member && <ChartView chart={charts.by_member} />}
        {charts.overdue && <ChartView chart={charts.overdue} />}
      </div>
    </div>
  );
}
