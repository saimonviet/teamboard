import { Suspense, lazy } from "react";
import { Navigate, Route, Routes } from "react-router-dom";

import { AppLayout } from "./components/AppLayout";
import { Spinner } from "./components/ui";
import { ActivityPage } from "./pages/ActivityPage";
import { BoardPage } from "./pages/BoardPage";
import { LoginPage } from "./pages/LoginPage";
import { MembersPage } from "./pages/MembersPage";
import { ProjectLayout } from "./pages/ProjectLayout";
import { ProjectsPage } from "./pages/ProjectsPage";

// Recharts khá nặng -> tách trang thống kê thành chunk riêng, chỉ tải khi mở tab
const StatisticsPage = lazy(() =>
  import("./pages/StatisticsPage").then((module) => ({ default: module.StatisticsPage })),
);

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route element={<AppLayout />}>
        <Route index element={<ProjectsPage />} />
        <Route path="projects/:projectId" element={<ProjectLayout />}>
          <Route index element={<BoardPage />} />
          <Route path="members" element={<MembersPage />} />
          <Route path="activity" element={<ActivityPage />} />
          <Route
            path="statistics"
            element={
              <Suspense fallback={<Spinner />}>
                <StatisticsPage />
              </Suspense>
            }
          />
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
