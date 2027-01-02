import React, { useState } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { ThemeProvider } from "./context/ThemeContext";
import { MCDMProvider } from "./context/MCDMContext";
import { Sidebar, NavTab } from "./components/Sidebar";
import { Navbar } from "./components/Navbar";
import { CriteriaPage } from "./pages/CriteriaPage";
import { GeneratorPage } from "./pages/GeneratorPage";
import { WeightsPage } from "./pages/WeightsPage";
import { RankingPage } from "./pages/RankingPage";
import { DematelPage } from "./pages/DematelPage";
import { ComparePage } from "./pages/ComparePage";
import { MatchingPage } from "./pages/MatchingPage";
import { GurobiMatchingPage } from "./pages/GurobiMatchingPage";

const queryClient = new QueryClient();

export const AppContent: React.FC = () => {
  const [activeTab, setActiveTab] = useState<NavTab>("criteria");
  const [sidebarOpen, setSidebarOpen] = useState(false);

  return (
    <div className="flex min-h-screen bg-slate-50 dark:bg-slate-950">
      <Sidebar
        activeTab={activeTab}
        setActiveTab={setActiveTab}
        isOpen={sidebarOpen}
        setIsOpen={setSidebarOpen}
      />

      <div className="flex flex-col flex-1 min-w-0">
        <Navbar onToggleSidebar={() => setSidebarOpen((prev) => !prev)} />
        <main className="flex-1 p-4 md:p-8 overflow-y-auto">
          {activeTab === "criteria" && <CriteriaPage />}
          {activeTab === "generator" && <GeneratorPage onNavigateTab={setActiveTab} />}
          {activeTab === "weights" && <WeightsPage />}
          {activeTab === "dematel" && <DematelPage />}
          {activeTab === "ranking" && <RankingPage />}
          {activeTab === "compare" && <ComparePage />}
          {activeTab === "matching" && <MatchingPage onNavigateTab={setActiveTab} />}
          {activeTab === "gurobi" && <GurobiMatchingPage onNavigateTab={setActiveTab} />}
        </main>
      </div>
    </div>
  );
};

export const App: React.FC = () => {
  return (
    <QueryClientProvider client={queryClient}>
      <ThemeProvider>
        <MCDMProvider>
          <AppContent />
        </MCDMProvider>
      </ThemeProvider>
    </QueryClientProvider>
  );
};

export default App;
