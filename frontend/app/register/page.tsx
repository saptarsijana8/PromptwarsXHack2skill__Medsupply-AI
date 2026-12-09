"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Activity, ArrowRight } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { useToast } from "@/components/ui/ToastProvider";
import { apiFetch } from "@/lib/api";
import { Facility } from "@/types";

export default function RegisterPage() {
  const { register } = useAuth();
  const { toast } = useToast();
  const router = useRouter();
  const [facilities, setFacilities] = useState<Facility[]>([]);
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [facilityId, setFacilityId] = useState<string>("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    apiFetch<Facility[]>("/inventory/facilities")
      .then((data) => {
        setFacilities(data);
        if (data.length > 0) setFacilityId(String(data[0].id));
      })
      .catch(() => {});
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      await register({
        full_name: fullName,
        email,
        password,
        facility_id: facilityId ? Number(facilityId) : null,
      });
      toast({
        title: "Account created",
        description: "Welcome to MedSupply AI",
        variant: "success",
      });
      router.push("/dashboard");
    } catch (err) {
      toast({
        title: "Registration failed",
        description: err instanceof Error ? err.message : "Could not register",
        variant: "error",
      });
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
        <h1 className="text-2xl font-bold text-[#F5F8FF]">Create account</h1>
        <p className="text-sm text-[#A8B8D0] mt-1">
          Public sign-up creates a Facility Staff account. Elevated roles are granted by an administrator.
        </p>

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div>
            <label className="block text-xs font-medium text-[#A8B8D0] mb-1">
              Full Name
            </label>
            <input
              type="text"
              required
              minLength={2}
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              placeholder="Dr. Jordan Lee"
              className="w-full px-3.5 py-2.5 rounded-xl bg-[#142E52] border border-white/10 text-sm text-[#F5F8FF] focus:outline-none focus:border-[#3289F6]"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-[#A8B8D0] mb-1">
              Email Address
            </label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="jordan@hospital.org"
              className="w-full px-3.5 py-2.5 rounded-xl bg-[#142E52] border border-white/10 text-sm text-[#F5F8FF] focus:outline-none focus:border-[#3289F6]"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-[#A8B8D0] mb-1">
              Password (min 6 chars)
            </label>
            <input
              type="password"
              required
              minLength={6}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="w-full px-3.5 py-2.5 rounded-xl bg-[#142E52] border border-white/10 text-sm text-[#F5F8FF] focus:outline-none focus:border-[#3289F6]"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-[#A8B8D0] mb-1">
                Role
              </label>
              <div className="w-full px-3 py-2.5 rounded-xl bg-[#142E52]/60 border border-white/10 text-sm text-[#A8B8D0]">
                Facility Staff
              </div>
            </div>
            <div>
              <label className="block text-xs font-medium text-[#A8B8D0] mb-1">
                Facility
              </label>
              <select
                value={facilityId}
                onChange={(e) => setFacilityId(e.target.value)}
                className="w-full px-3 py-2.5 rounded-xl bg-[#142E52] border border-white/10 text-sm text-[#F5F8FF] focus:outline-none focus:border-[#3289F6]"
              >
                {facilities.map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.code}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full py-2.5 rounded-xl bg-[#3289F6] hover:bg-[#2574db] text-white font-semibold text-sm flex items-center justify-center gap-2 transition disabled:opacity-50"
          >
            {submitting ? "Creating account..." : "Create Account"}
            <ArrowRight className="h-4 w-4" />
          </button>
        </form>

        <p className="mt-6 text-center text-xs text-[#A8B8D0]">
          Already registered?{" "}
          <Link href="/login" className="text-[#39C9E8] hover:underline font-medium">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  );
}
