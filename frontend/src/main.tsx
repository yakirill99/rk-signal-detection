import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { createBrowserRouter, RouterProvider } from "react-router";
import "./index.css";
import Header from "./Header";
import Overview from "./pages/Overview";
import LabPage from "./pages/LabPage";
import CurvesPage from "./pages/CurvesPage";
import ChannelsPage from "./pages/ChannelsPage";
import AbstainPage from "./pages/AbstainPage";
import ReportPage from "./pages/ReportPage";

const router = createBrowserRouter([
  {
    path: "/",
    element: (
      <>
        <Header />
        <main>
          <Overview />
        </main>
      </>
    ),
  },
  {
    path: "/lab",
    element: (
      <>
        <Header />
        <main>
          <LabPage />
        </main>
      </>
    ),
  },
  {
    path: "/curves",
    element: (
      <>
        <Header />
        <main>
          <CurvesPage />
        </main>
      </>
    ),
  },
  {
    path: "/channels",
    element: (
      <>
        <Header />
        <main>
          <ChannelsPage />
        </main>
      </>
    ),
  },
  {
    path: "/abstain",
    element: (
      <>
        <Header />
        <main>
          <AbstainPage />
        </main>
      </>
    ),
  },
  {
    path: "/report",
    element: (
      <>
        <Header />
        <main>
          <ReportPage />
        </main>
      </>
    ),
  },
]);

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <RouterProvider router={router} />
  </StrictMode>,
);
