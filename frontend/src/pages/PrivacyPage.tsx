import React from "react";
import { Lock, ShieldCheck } from "lucide-react";

export const PrivacyPage: React.FC = () => {
  return (
    <div className="flex-1 max-w-4xl mx-auto w-full px-4 lg:px-8 py-12 space-y-6">
      <div className="space-y-3 border-b border-stone-300 pb-6">
        <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-stone-100 border border-stone-300 text-[#0F4C5C] text-xs font-mono font-semibold">
          <ShieldCheck className="w-3.5 h-3.5" />
          PRIVACY POLICY
        </div>
        <h1 className="text-3xl font-extrabold text-zinc-900">Privacy &amp; Data Protection</h1>
        <p className="text-xs font-mono text-zinc-500">Effective Date: December 2026 • ArchDraft Studio</p>
      </div>

      <div className="space-y-5 text-sm text-zinc-700 leading-relaxed">
        <section className="rounded-xl border border-stone-300 bg-white p-5 space-y-2 shadow-sm">
          <h2 className="text-base font-bold text-zinc-900 flex items-center gap-2">
            <Lock className="w-4 h-4 text-[#0F4C5C]" />
            1. Account &amp; Authentication Information
          </h2>
          <p className="text-xs text-zinc-600 leading-relaxed">
            When you create an account or sign in to ArchDraft Studio, we store only your full name, email
            address, and a salted PBKDF2-HMAC-SHA256 cryptographic password hash. Plain-text passwords are
            never stored. Access to the CAD Designing Studio and export endpoints is strictly restricted to
            authenticated session holders.
          </p>
        </section>

        <section className="rounded-xl border border-stone-300 bg-white p-5 space-y-2 shadow-sm">
          <h2 className="text-base font-bold text-zinc-900">2. Project Floor Plan &amp; Client Data</h2>
          <p className="text-xs text-zinc-600 leading-relaxed">
            All floor plan dimensions, architect/client names on title blocks, furniture selections, and
            electrical schedules are processed strictly on-demand to render your SVG drawings, PDFs, and
            4K PNG posters. Your residential designs are never sold, shared, or published to third parties.
          </p>
        </section>

        <section className="rounded-xl border border-stone-300 bg-white p-5 space-y-2 shadow-sm">
          <h2 className="text-base font-bold text-zinc-900">3. Local Session Storage &amp; Zero Trackers</h2>
          <p className="text-xs text-zinc-600 leading-relaxed">
            We store only your active session token in browser <code>localStorage</code> so you remain
            signed in across page refreshes. Clicking <strong>Logout</strong> immediately clears your token
            from both the browser and the server session store. No third-party ad pixels or behavioral
            trackers are used.
          </p>
        </section>

        <section className="rounded-xl border border-stone-300 bg-white p-5 space-y-2 shadow-sm">
          <h2 className="text-base font-bold text-zinc-900">4. Public vs. Protected Access</h2>
          <p className="text-xs text-zinc-600 leading-relaxed">
            Our Home, About Us, and Privacy Policy pages are publicly accessible to all visitors. The
            interactive Designing Studio (<code>/studio</code>) and CAD generation/export endpoints require
            user authentication so every project workspace remains private to its signed-in owner.
          </p>
        </section>
      </div>
    </div>
  );
};
