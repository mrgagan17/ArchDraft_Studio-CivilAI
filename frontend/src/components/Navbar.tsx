import React from "react";
import { Compass, Lock, LogIn, LogOut, User, UserPlus } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { AppRoute } from "../types";

interface NavbarProps {
  currentRoute: AppRoute;
  onNavigate: (route: AppRoute) => void;
}

export const Navbar: React.FC<NavbarProps> = ({ currentRoute, onNavigate }) => {
  const { user, logout } = useAuth();

  const navItems: Array<{ route: AppRoute; label: string; protected?: boolean }> = [
    { route: "/", label: "Home" },
    { route: "/studio", label: "Designing Studio", protected: true },
    { route: "/about", label: "About Us" },
    { route: "/privacy", label: "Privacy Policy" },
  ];

  const handleLogout = async () => {
    await logout();
    onNavigate("/");
  };

  return (
    <header className="sticky top-0 z-40 border-b border-stone-300 bg-white/95 backdrop-blur px-4 lg:px-6 py-3">
      <div className="max-w-[1920px] mx-auto flex flex-wrap items-center justify-between gap-4">
        <button
          type="button"
          onClick={() => onNavigate("/")}
          className="flex items-center gap-3 text-left group"
        >
          <div className="w-9 h-9 rounded-lg bg-[#0F4C5C] flex items-center justify-center shadow-sm group-hover:bg-[#0A3642] transition">
            <Compass className="w-5 h-5 text-[#F5F4F0]" />
          </div>
          <div>
            <div className="text-base font-bold tracking-tight text-zinc-900 flex items-center gap-2">
              {user ? `${user.full_name} Studio` : "ArchDraft Studio"}
              <span className="text-[10px] font-mono font-semibold px-2 py-0.5 rounded bg-stone-100 text-[#0F4C5C] border border-stone-300 hidden sm:inline-block">
                CIVIL &amp; CAD WORKBENCH
              </span>
            </div>
            <div className="text-[11px] text-zinc-500">
              Residential Floor Plans, Furniture &amp; Electrical Drafting
            </div>
          </div>
        </button>

        <nav className="flex flex-wrap items-center gap-1.5">
          {navItems.map((item) => {
            const active = currentRoute === item.route;
            return (
              <button
                key={item.route}
                type="button"
                onClick={() => onNavigate(item.route)}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold transition border ${
                  active
                    ? "bg-[#18181B] border-[#18181B] text-white"
                    : "bg-white border-stone-300 text-zinc-700 hover:bg-stone-100 hover:text-zinc-900"
                }`}
              >
                {item.protected && !user && <Lock className="w-3 h-3 text-[#B45309]" />}
                {item.label}
              </button>
            );
          })}
        </nav>

        <div className="flex items-center gap-2">
          {user ? (
            <>
              <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-lg bg-stone-100 border border-stone-300 text-xs">
                <User className="w-3.5 h-3.5 text-[#0F4C5C]" />
                <span className="font-semibold text-zinc-900">{user.full_name}</span>
              </div>
              <button
                type="button"
                onClick={() => void handleLogout()}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white hover:bg-red-50 hover:border-red-300 hover:text-red-700 border border-stone-300 text-xs font-semibold text-zinc-700 transition"
              >
                <LogOut className="w-3.5 h-3.5" />
                Logout
              </button>
            </>
          ) : (
            <>
              <button
                type="button"
                onClick={() => onNavigate("/login")}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border text-xs font-semibold transition ${
                  currentRoute === "/login"
                    ? "bg-[#18181B] border-[#18181B] text-white"
                    : "bg-white hover:bg-stone-100 border-stone-300 text-zinc-800"
                }`}
              >
                <LogIn className="w-3.5 h-3.5" />
                Login
              </button>
              <button
                type="button"
                onClick={() => onNavigate("/signup")}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border text-xs font-bold transition ${
                  currentRoute === "/signup"
                    ? "bg-[#0F4C5C] border-[#0F4C5C] text-white"
                    : "bg-[#0F4C5C] hover:bg-[#0A3642] border-[#0F4C5C] text-white"
                }`}
              >
                <UserPlus className="w-3.5 h-3.5" />
                Sign Up
              </button>
            </>
          )}
        </div>
      </div>
    </header>
  );
};
