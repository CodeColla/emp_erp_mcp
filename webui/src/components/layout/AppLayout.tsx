import { Outlet, useLocation } from "react-router-dom";
import TopBar from "./TopBar";
import Sidebar from "./Sidebar";
import { workspaceForPath } from "../../lib/workspaces";

export default function AppLayout() {
  const { pathname } = useLocation();
  const activeWorkspace = workspaceForPath(pathname);

  return (
    <div className="h-screen flex flex-col bg-page">
      <TopBar activeWorkspace={activeWorkspace} />
      <div className="flex-1 flex min-h-0">
        <Sidebar activeWorkspace={activeWorkspace} />
        <main className="flex-1 overflow-auto su-sc">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
