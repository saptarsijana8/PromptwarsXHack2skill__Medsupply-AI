"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Activity, ArrowRight, Lock, Mail, ShieldCheck } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { useToast } from "@/components/ui/ToastProvider";

const DEMO_ACCOUNTS = [
  { label: "Admin", email: "admin@medsupply.ai", pass: "Admin@2026" },
  { label: "Inventory Manager", email: "manager@medsupply.ai", pass: "Manager@2026" },
  { label: "Facility Staff", email: "staff@medsupply.ai", pass: "Staff@2026" },
];

export default function LoginPage() {
  const { login } = useAuth();
  const { toast } = useToast();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await login(email, password);
      toast({
        title: "Signed in successfully",
        description: "Welcome to MedSupply AI",
        variant: "success",
      });
      router.push("/dashboard");
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Invalid credentials";
      setError(msg);
      toast({ title: "Login failed", description: msg, variant: "error" });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#07152F] flex flex-col justify-center items-center p-4">
      <Link href="/" className="flex items-center gap-2.5 mb-8">
        <div className="h-10 w-10 rounded-xl bg-[#3289F6]/20 border border-[#3289F6]/40 flex items-center justify-center">
          <Activity className="h-5 w-5 text-[#39C9E8]" />
        </div>
        <span className="font-bold text-xl tracking-tight text-[#F5F8FF]">
          MedSupply <span className="text-[#39C9E8]">AI</span>
        </span>
      </Link>

      <div className="w-full max-w-md rounded-2xl bg-[#10284A] border border-white/10 p-6 sm:p-8 shadow-2xl">
        <h1 className="text-2xl font-bold text-[#F5F8FF]">Welcome back</h1>
        <p className="text-sm text-[#A8B8D0] mt-1">
          Sign in to access the healthcare supply intelligence dashboard.
        </p>

        {error && (
          <div className="mt-4 p-3 rounded-xl bg-[#F05A72]/15 border border-[#F05A72]/35 text-xs text-[#F05A72]">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div>
            <label className="block text-xs font-medium text-[#A8B8D0] mb-1.5">
              Email Address
            </label>
            <div className="relative">
              <Mail className="h-4 w-4 text-[#A8B8D0] absolute left-3.5 top-3" />
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="manager@medsupply.ai"
                className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-[#142E52] border border-white/10 text-sm text-[#F5F8FF] placeholder-[#A8B8D0]/50 focus:outline-none focus:border-[#3289F6]"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-[#A8B8D0] mb-1.5">
              Password
            </label>
            <div className="relative">
              <Lock className="h-4 w-4 text-[#A8B8D0] absolute left-3.5 top-3" />
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-[#142E52] border border-white/10 text-sm text-[#F5F8FF] placeholder-[#A8B8D0]/50 focus:outline-none focus:border-[#3289F6]"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full py-2.5 rounded-xl bg-[#3289F6] hover:bg-[#2574db] text-white font-semibold text-sm flex items-center justify-center gap-2 transition disabled:opacity-50"
          >
            {submitting ? "Signing in..." : "Sign In"}
            <ArrowRight className="h-4 w-4" />
          </button>
        </form>

        {/* Demo Quick Fill */}
        <div className="mt-6 pt-5 border-t border-white/10">
          <p className="text-xs font-medium text-[#A8B8D0] flex items-center gap-1.5 mb-2.5">
            <ShieldCheck className="h-3.5 w-3.5 text-[#39C9E8]" />
            Quick-fill Demo Accounts
          </p>
          <div className="grid grid-cols-3 gap-2">
            {DEMO_ACCOUNTS.map((acc) => (
              <button
                key={acc.email}
                type="button"
                onClick={() => {
                  setEmail(acc.email);
                  setPassword(acc.pass);
                }}
                className="px-2.5 py-2 rounded-xl bg-[#142E52] hover:bg-[#1a3a66] border border-white/10 text-[11px] font-medium text-[#F5F8FF] transition"
              >
                {acc.label}
              </button>
            ))}
          </div>
        </div>

        <p className="mt-6 text-center text-xs text-[#A8B8D0]">
          Need a new account?{" "}
          <Link href="/register" className="text-[#39C9E8] hover:underline font-medium">
            Register here
          </Link>
        </p>
      </div>
    </div>
  );
}
