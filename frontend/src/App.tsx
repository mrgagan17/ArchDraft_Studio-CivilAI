import React, { useEffect, useState } from "react";
import { Loader2 } from "lucide-react";
import { Navbar } from "./components/Navbar";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { AboutPage } from "./pages/AboutPage";
import { AuthPage } from "./pages/AuthPage";
import { HomePage } from "./pages/HomePage";
import { PrivacyPage } from "./pages/PrivacyPage";
import { StudioPage } from "./pages/StudioPage";
import { AppRoute } from "./types";

function parsePathname(path: string): AppRoute {
  if (path === "/about") return "/about";
  if (path === "/privacy") return "/privacy";
  if (path === "/login") return "/login";
  if (path === "/signup") return "/signup";
  if (path === "/studio") return "/studio";
  return "/";
}

const AppShell: React.FC = () => {
  const { user, authLoading } = useAuth();
  const [route, setRoute] = useState<AppRoute>(() => parsePathname(window.location.pathname));
  const [authNotice, setAuthNotice] = useState<string | null>(null);

  const navigate = (next: AppRoute) => {
    if (next === "/studio" && !user && !authLoading) {
      setAuthNotice("Please log in or sign up to access the ArchDraft Designing Studio.");
      window.history.pushState({}, "", "/login");
      setRoute("/login");
      return;
    }
    setAuthNotice(null);
    if (window.location.pathname !== next) {
      window.history.pushState({}, "", next);
    }
    setRoute(next);
  };

  useEffect(() => {
    const onPop = () => setRoute(parsePathname(window.location.pathname));
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  useEffect(() => {
    if (!authLoading && route === "/studio" && !user) {
      setAuthNotice("Please log in or sign up to access the ArchDraft Designing Studio.");
      window.history.replaceState({}, "", "/login");
      setRoute("/login");
    } else if (!authLoading && (route === "/login" || route === "/signup") && user) {
      window.history.replaceState({}, "", "/studio");
      setRoute("/studio");
    }
  }, [authLoading, route, user]);

  return (
    <div className="min-h-screen flex flex-col bg-[#F5F4F0] text-zinc-900">
      <Navbar currentRoute={route} onNavigate={navigate} />

      {authLoading ? (
        <div className="flex-1 flex items-center justify-center gap-2 text-xs text-zinc-500">
          <Loader2 className="w-5 h-5 animate-spin text-[#0F4C5C]" />
          Loading studio session...
        </div>
      ) : (
        <>
          {route === "/" && <HomePage onNavigate={navigate} />}
          {route === "/about" && <AboutPage onNavigate={navigate} />}
          {route === "/privacy" && <PrivacyPage />}
          {route === "/login" && <AuthPage mode="login" notice={authNotice} onNavigate={navigate} />}
          {route === "/signup" && <AuthPage mode="signup" notice={authNotice} onNavigate={navigate} />}
          {route === "/studio" && user && <StudioPage />}
        </>
      )}

      <footer className="border-t border-stone-300 bg-white py-4 px-4 lg:px-6 text-xs text-zinc-500">
        <div className="max-w-[1920px] mx-auto flex flex-wrap items-center justify-between gap-3">
          <span>
            © {new Date().getFullYear()} ArchDraft Studio • Residential Civil &amp; CAD Workbench
          </span>
          <div className="flex items-center gap-4">
            <button type="button" onClick={() => navigate("/")} className="hover:text-zinc-900">
              Home
            </button>
            <button type="button" onClick={() => navigate("/about")} className="hover:text-zinc-900">
              About Us
            </button>
            <button type="button" onClick={() => navigate("/privacy")} className="hover:text-zinc-900">
              Privacy Policy
            </button>
          </div>
        </div>
      </footer>
    </div>
  );
};

export function App() {
  return (
    <AuthProvider>
      <AppShell />
    </AuthProvider>
  );
}

export default App;
