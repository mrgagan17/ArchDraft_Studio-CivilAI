import React, { useState } from "react";
import { AlertCircle, Compass, Loader2, Lock, LogIn, Mail, User, UserPlus } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { AppRoute } from "../types";

interface AuthPageProps {
  mode: "login" | "signup";
  notice?: string | null;
  onNavigate: (route: AppRoute) => void;
}

export const AuthPage: React.FC<AuthPageProps> = ({ mode, notice, onNavigate }) => {
  const { login, signup } = useAuth();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      if (mode === "signup") {
        await signup(fullName, email, password);
      } else {
        await login(email, password);
      }
      onNavigate("/studio");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex-1 flex items-center justify-center px-4 py-12">
      <div className="w-full max-w-md rounded-2xl border border-stone-300 bg-white p-6 sm:p-8 shadow-lg space-y-6">
        <div className="text-center space-y-2">
          <div className="w-11 h-11 rounded-xl bg-[#0F4C5C] flex items-center justify-center mx-auto shadow-sm">
            <Compass className="w-6 h-6 text-[#F5F4F0]" />
          </div>
          <h1 className="text-xl font-extrabold text-zinc-900">
            {mode === "signup" ? "Create Architect Account" : "Sign In to ArchDraft Studio"}
          </h1>
          <p className="text-xs text-zinc-500">
            {mode === "signup"
              ? "Sign up to unlock the 4-Step Residential CAD Designing Studio & Exports."
              : "Log in with your account to access your private CAD Designing Studio."}
          </p>
        </div>

        <div className="grid grid-cols-2 gap-1 bg-stone-100 p-1 rounded-xl border border-stone-200">
          <button
            type="button"
            onClick={() => {
              setError(null);
              onNavigate("/login");
            }}
            className={`py-2 rounded-lg text-xs font-bold transition flex items-center justify-center gap-1.5 ${
              mode === "login"
                ? "bg-[#18181B] text-white shadow-sm"
                : "text-zinc-600 hover:text-zinc-900"
            }`}
          >
            <LogIn className="w-3.5 h-3.5" />
            Login
          </button>
          <button
            type="button"
            onClick={() => {
              setError(null);
              onNavigate("/signup");
            }}
            className={`py-2 rounded-lg text-xs font-bold transition flex items-center justify-center gap-1.5 ${
              mode === "signup"
                ? "bg-[#18181B] text-white shadow-sm"
                : "text-zinc-600 hover:text-zinc-900"
            }`}
          >
            <UserPlus className="w-3.5 h-3.5" />
            Sign Up
          </button>
        </div>

        {notice && (
          <div className="flex items-start gap-2 p-3 rounded-lg bg-amber-50 border border-amber-300 text-amber-900 text-xs">
            <Lock className="w-4 h-4 shrink-0 mt-0.5 text-[#B45309]" />
            <span>{notice}</span>
          </div>
        )}

        {error && (
          <div className="flex items-start gap-2 p-3 rounded-lg bg-red-50 border border-red-300 text-red-800 text-xs">
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5 text-red-600" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4">
          {mode === "signup" && (
            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-zinc-700">Full Name / Firm Name</label>
              <div className="relative">
                <User className="w-4 h-4 text-zinc-400 absolute left-3 top-2.5" />
                <input
                  type="text"
                  required
                  minLength={2}
                  placeholder="Er. Aarav Verma"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  className="w-full pl-9 pr-3 py-2 rounded-lg bg-stone-50 border border-stone-300 text-xs text-zinc-900 focus:outline-none focus:border-[#0F4C5C]"
                />
              </div>
            </div>
          )}

          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-zinc-700">Email Address</label>
            <div className="relative">
              <Mail className="w-4 h-4 text-zinc-400 absolute left-3 top-2.5" />
              <input
                type="email"
                required
                placeholder="engineer@example.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full pl-9 pr-3 py-2 rounded-lg bg-stone-50 border border-stone-300 text-xs text-zinc-900 focus:outline-none focus:border-[#0F4C5C]"
              />
            </div>
          </div>

          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-zinc-700">
              Password {mode === "signup" && <span className="text-zinc-400">(min 6 characters)</span>}
            </label>
            <div className="relative">
              <Lock className="w-4 h-4 text-zinc-400 absolute left-3 top-2.5" />
              <input
                type="password"
                required
                minLength={mode === "signup" ? 6 : 1}
                placeholder="••••••••"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full pl-9 pr-3 py-2 rounded-lg bg-stone-50 border border-stone-300 text-xs text-zinc-900 focus:outline-none focus:border-[#0F4C5C]"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full py-2.5 px-4 rounded-xl bg-[#0F4C5C] hover:bg-[#0A3642] text-white text-xs font-bold shadow-sm flex items-center justify-center gap-2 transition disabled:opacity-60"
          >
            {submitting ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : mode === "signup" ? (
              <UserPlus className="w-4 h-4" />
            ) : (
              <LogIn className="w-4 h-4" />
            )}
            {mode === "signup" ? "Create Account & Enter Studio" : "Login to Designing Studio"}
          </button>
        </form>
      </div>
    </div>
  );
};
