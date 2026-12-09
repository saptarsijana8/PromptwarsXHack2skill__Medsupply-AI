"use client";

import React, { useEffect, useState } from "react";
import dynamic from "next/dynamic";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowRight,
  ArrowLeftRight,
  Box,
  Building2,
  CalendarClock,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  TrendingDown,
} from "lucide-react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AppShell } from "@/components/layout/AppShell";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { useToast } from "@/components/ui/ToastProvider";
import { apiFetch } from "@/lib/api";
import { DashboardOverview } from "@/types";

const FacilityMap = dynamic(
  () => import("@/components/dashboard/FacilityMap"),
  {
    ssr: false,
    loading: () => (
      <div className="h-[300px] rounded-xl bg-[#061329] border border-white/10 flex items-center justify-center text-xs text-[#A8B8D0]">
        Loading facility map...
      </div>
    ),
  }
);

const LINE_COLORS = ["#F05A72", "#F6A43A", "#39C9E8", "#3289F6"];

export default function DashboardPage() {
  const { toast } = useToast();
  const [data, setData] = useState<DashboardOverview | null>(null);
  const [loading, setLoading] = useState(true);

  const loadDashboard = async () => {
    setLoading(true);
    try {
      const res = await apiFetch<DashboardOverview>("/dashboard/overview");
      setData(res);
    } catch (err) {
      toast({
        title: "Failed to load dashboard",
        description: err instanceof Error ? err.message : "Backend error",
        variant: "error",
      });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDashboard();
  }, []);

  return (
    <AppShell>
      <div className="space-y-6">
        {/* Header */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold tracking-tight">
              Supply Intelligence Command Center
            </h1>
            <p className="text-sm text-[#A8B8D0] mt-0.5">
              Real-time multi-facility inventory monitoring, stockout forecasts,
              and redistribution matching.
            </p>
          </div>
          <div className="flex items-center gap-3">
            <button
              onClick={loadDashboard}
              className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-[#10284A] hover:bg-[#142E52] border border-white/10 text-xs font-medium text-[#F5F8FF] transition"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
              Refresh
            </button>
            <Link
              href="/ai-insights"
              className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-[#3289F6] hover:bg-[#2574db] text-xs font-semibold text-white transition"
            >
              <Sparkles className="h-3.5 w-3.5" />
              Ask AI Insights
            </Link>
          </div>
        </div>

        {loading && !data ? (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
            {[...Array(5)].map((_, i) => (
              <div
                key={i}
                className="h-28 rounded-2xl bg-[#10284A] border border-white/10 animate-pulse"
              />
            ))}
          </div>
        ) : data ? (
          <>
            {/* 5 Top-Level KPI Cards */}
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
              <div className="rounded-2xl bg-[#10284A] border border-white/10 p-5">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-[#A8B8D0]">
                    Medicines Tracked
                  </span>
                  <Box className="h-4 w-4 text-[#39C9E8]" />
                </div>
                <p className="text-3xl font-bold mt-2">
                  {data.kpis.total_medicines_tracked}
                </p>
                <p className="text-xs text-[#A8B8D0] mt-1">
                  Across {data.kpis.total_batches_tracked} active batches
                </p>
              </div>

              <div className="rounded-2xl bg-[#10284A] border border-[#F05A72]/30 p-5">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-[#A8B8D0]">
                    At Risk of Stockout
                  </span>
                  <TrendingDown className="h-4 w-4 text-[#F05A72]" />
                </div>
                <p className="text-3xl font-bold text-[#F05A72] mt-2">
                  {data.kpis.medicines_at_risk}
                </p>
                <p className="text-xs text-[#A8B8D0] mt-1">
                  Critical &amp; High risk pairs
                </p>
              </div>

              <div className="rounded-2xl bg-[#10284A] border border-[#F6A43A]/30 p-5">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-[#A8B8D0]">
                    Expiring Soon (&le;30d)
                  </span>
                  <CalendarClock className="h-4 w-4 text-[#F6A43A]" />
                </div>
                <p className="text-3xl font-bold text-[#F6A43A] mt-2">
                  {data.kpis.medicines_expiring_soon}
                </p>
                <p className="text-xs text-[#A8B8D0] mt-1">
                  Batches needing FEFO action
                </p>
              </div>

              <div className="rounded-2xl bg-[#10284A] border border-[#3289F6]/30 p-5">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-[#A8B8D0]">
                    Pending Redistributions
                  </span>
                  <ArrowLeftRight className="h-4 w-4 text-[#3289F6]" />
                </div>
                <p className="text-3xl font-bold text-[#39C9E8] mt-2">
                  {data.kpis.pending_redistributions}
                </p>
                <p className="text-xs text-[#A8B8D0] mt-1">
                  Awaiting manager review
                </p>
              </div>

              <div className="rounded-2xl bg-[#10284A] border border-white/10 p-5">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-[#A8B8D0]">
                    Healthcare Facilities
                  </span>
                  <Building2 className="h-4 w-4 text-[#19D69A]" />
                </div>
                <p className="text-3xl font-bold text-[#19D69A] mt-2">
                  {data.kpis.total_facilities}
                </p>
                <p className="text-xs text-[#A8B8D0] mt-1">
                  Connected regional nodes
                </p>
              </div>
            </div>

            {/* Row 2: Predictive Stockout Forecast + Facility Map */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
              {/* 1. Predictive Stockout Forecast */}
              <div className="lg:col-span-7 rounded-2xl bg-[#10284A] border border-white/10 p-5">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 mb-4">
                  <div>
                    <h2 className="text-base font-semibold">
                      Predictive Stockout Forecast (14-Day Horizon)
                    </h2>
                    <p className="text-xs text-[#A8B8D0]">
                      Projected usable inventory depletion for highest-risk
                      facility-medicine pairs
                    </p>
                  </div>
                  <Link
                    href="/predictions"
                    className="text-xs text-[#39C9E8] hover:underline inline-flex items-center gap-1"
                  >
                    All Predictions <ArrowRight className="h-3 w-3" />
                  </Link>
                </div>

                <div className="h-[260px] w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={data.forecast_chart}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e3b68" />
                      <XAxis dataKey="day" stroke="#A8B8D0" fontSize={12} />
                      <YAxis stroke="#A8B8D0" fontSize={12} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#061329",
                          borderColor: "rgba(50,137,246,0.35)",
                          borderRadius: "12px",
                          fontSize: "12px",
                        }}
                      />
                      <Legend wrapperStyle={{ fontSize: "11px" }} />
                      <ReferenceLine
                        y={20}
                        stroke="#F05A72"
                        strokeDasharray="4 4"
                        label={{
                          value: "Critical Safety Floor",
                          fill: "#F05A72",
                          fontSize: 10,
                          position: "insideTopRight",
                        }}
                      />
                      {data.forecast_series_meta.map((s, idx) => (
                        <Line
                          key={s.key}
                          type="monotone"
                          dataKey={s.key}
                          name={`${s.label} (~${s.days_remaining}d)`}
                          stroke={LINE_COLORS[idx % LINE_COLORS.length]}
                          strokeWidth={2.5}
                          dot={{ r: 3 }}
                        />
                      ))}
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </div>

              {/* 2. Facility Inventory Overview Map */}
              <div className="lg:col-span-5 rounded-2xl bg-[#10284A] border border-white/10 p-5">
                <div className="flex items-center justify-between mb-3">
                  <div>
                    <h2 className="text-base font-semibold">
                      Facility Inventory Overview
                    </h2>
                    <p className="text-xs text-[#A8B8D0]">
                      Click a facility marker to inspect live stock status
                    </p>
                  </div>
                  <div className="flex items-center gap-2 text-[11px] text-[#A8B8D0]">
                    <span className="flex items-center gap-1">
                      <span className="h-2.5 w-2.5 rounded-full bg-[#19D69A]" />
                      Healthy
                    </span>
                    <span className="flex items-center gap-1">
                      <span className="h-2.5 w-2.5 rounded-full bg-[#F6A43A]" />
                      Expiring
                    </span>
                    <span className="flex items-center gap-1">
                      <span className="h-2.5 w-2.5 rounded-full bg-[#F05A72]" />
                      At-Risk
                    </span>
                  </div>
                </div>
                <FacilityMap markers={data.facility_markers} />
              </div>
            </div>

            {/* Row 3: AI Recommendations + Expected Impact */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
              {/* 3. AI Recommendations */}
              <div className="lg:col-span-8 rounded-2xl bg-[#10284A] border border-white/10 p-5">
                <div className="flex items-center justify-between mb-4">
                  <div>
                    <h2 className="text-base font-semibold">
                      AI Decision Recommendations
                    </h2>
                    <p className="text-xs text-[#A8B8D0]">
                      Actionable shortage alerts, redistribution matches, and
                      procurement suggestions
                    </p>
                  </div>
                  <Link
                    href="/ai-insights"
                    className="text-xs text-[#39C9E8] hover:underline"
                  >
                    Open AI Assistant
                  </Link>
                </div>

                <div className="space-y-3">
                  {data.ai_recommendations.map((rec) => (
                    <div
                      key={rec.id}
                      className="rounded-xl bg-[#142E52] border border-white/5 p-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                    >
                      <div className="flex items-start gap-3">
                        <AlertTriangle
                          className={`h-4 w-4 mt-0.5 shrink-0 ${
                            rec.severity === "critical"
                              ? "text-[#F05A72]"
                              : rec.severity === "warning"
                              ? "text-[#F6A43A]"
                              : "text-[#39C9E8]"
                          }`}
                        />
                        <div>
                          <p className="text-sm font-semibold text-[#F5F8FF]">
                            {rec.title}
                          </p>
                          <p className="text-xs text-[#A8B8D0] mt-0.5">
                            {rec.description}
                          </p>
                        </div>
                      </div>
                      <Link
                        href={rec.action_href}
                        className="shrink-0 inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#3289F6]/20 hover:bg-[#3289F6]/30 border border-[#3289F6]/40 text-xs font-medium text-[#39C9E8] transition"
                      >
                        {rec.action_label}
                        <ArrowRight className="h-3 w-3" />
                      </Link>
                    </div>
                  ))}
                </div>
              </div>

              {/* 6. Expected Impact */}
              <div className="lg:col-span-4 rounded-2xl bg-[#10284A] border border-white/10 p-5 flex flex-col justify-between">
                <div>
                  <div className="flex items-center gap-2 mb-1">
                    <ShieldCheck className="h-4 w-4 text-[#19D69A]" />
                    <h2 className="text-base font-semibold">
                      Expected Network Impact
                    </h2>
                  </div>
                  <p className="text-xs text-[#A8B8D0]">
                    Projected outcomes if proposed redistributions &amp; FEFO
                    actions are authorized
                  </p>

                  <div className="mt-5 space-y-3">
                    <div className="rounded-xl bg-[#142E52] p-3.5 border border-white/5 flex items-center justify-between">
                      <span className="text-xs text-[#A8B8D0]">
                        Potentially Avoided Stockouts
                      </span>
                      <span className="text-xl font-bold text-[#19D69A]">
                        {data.expected_impact.potentially_avoided_stockouts}
                      </span>
                    </div>
                    <div className="rounded-xl bg-[#142E52] p-3.5 border border-white/5 flex items-center justify-between">
                      <span className="text-xs text-[#A8B8D0]">
                        At-Risk Wastage Units Identified
                      </span>
                      <span className="text-xl font-bold text-[#F6A43A]">
                        {data.expected_impact.potentially_reduced_wastage_units}
                      </span>
                    </div>
                    <div className="rounded-xl bg-[#142E52] p-3.5 border border-white/5 flex items-center justify-between">
                      <span className="text-xs text-[#A8B8D0]">
                        Facilities Receiving Support
                      </span>
                      <span className="text-xl font-bold text-[#39C9E8]">
                        {data.expected_impact.facilities_receiving_support}
                      </span>
                    </div>
                  </div>
                </div>

                <Link
                  href="/redistribution"
                  className="mt-4 w-full py-2.5 rounded-xl bg-[#19D69A]/15 hover:bg-[#19D69A]/25 border border-[#19D69A]/35 text-xs font-semibold text-[#19D69A] flex items-center justify-center gap-2 transition"
                >
                  Review Redistribution Proposals
                  <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </div>
            </div>

            {/* Row 4: Inventory & Expiry Analysis + Smart Redistribution Preview */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
              {/* 4. Inventory and Expiry Analysis */}
              <div className="lg:col-span-6 rounded-2xl bg-[#10284A] border border-white/10 p-5">
                <div className="flex items-center justify-between mb-4">
                  <h2 className="text-base font-semibold">
                    Inventory &amp; Expiry Analysis
                  </h2>
                  <Link
                    href="/expiry"
                    className="text-xs text-[#39C9E8] hover:underline"
                  >
                    Full Expiry Watch
                  </Link>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-white/10 text-[#A8B8D0]">
                        <th className="pb-2.5 font-medium">Medicine</th>
                        <th className="pb-2.5 font-medium">Facility</th>
                        <th className="pb-2.5 font-medium">Stock</th>
                        <th className="pb-2.5 font-medium">Earliest Expiry</th>
                        <th className="pb-2.5 font-medium">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-white/5">
                      {data.inventory_expiry_summary.map((item) => (
                        <tr key={item.batch_id} className="hover:bg-[#142E52]/50">
                          <td className="py-2.5 font-medium text-[#F5F8FF]">
                            {item.medicine_name.split(" (")[0]}
                          </td>
                          <td className="py-2.5 text-[#A8B8D0]">
                            {item.facility_code}
                          </td>
                          <td className="py-2.5">
                            {item.available_stock} {item.unit}
                          </td>
                          <td className="py-2.5 text-[#A8B8D0]">
                            {item.earliest_expiry_date} (
                            {item.days_remaining < 0
                              ? "Expired"
                              : `${item.days_remaining}d`}
                            )
                          </td>
                          <td className="py-2.5">
                            <StatusBadge value={item.status} />
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* 5. Smart Redistribution Preview */}
              <div className="lg:col-span-6 rounded-2xl bg-[#10284A] border border-white/10 p-5">
                <div className="flex items-center justify-between mb-4">
                  <h2 className="text-base font-semibold">
                    Smart Redistribution Preview
                  </h2>
                  <Link
                    href="/redistribution"
                    className="text-xs text-[#39C9E8] hover:underline"
                  >
                    Manage Proposals
                  </Link>
                </div>
                <div className="space-y-3">
                  {data.redistribution_preview.length === 0 ? (
                    <p className="text-xs text-[#A8B8D0] py-6 text-center">
                      No redistribution proposals currently needed.
                    </p>
                  ) : (
                    data.redistribution_preview.map((prop) => (
                      <div
                        key={prop.id}
                        className="rounded-xl bg-[#142E52] border border-white/5 p-3.5 space-y-1.5"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs font-semibold text-[#39C9E8]">
                            {prop.proposal_code} · {prop.medicine.split(" (")[0]}
                          </span>
                          <StatusBadge value={prop.status} />
                        </div>
                        <p className="text-xs text-[#F5F8FF]">
                          {prop.source_facility} &rarr; {prop.destination_facility}
                        </p>
                        <div className="flex items-center justify-between text-[11px] text-[#A8B8D0]">
                          <span>
                            Transfer:{" "}
                            <strong className="text-white">
                              {prop.quantity} {prop.unit}
                            </strong>
                          </span>
                          <span>{prop.estimated_impact}</span>
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </div>
            </div>
          </>
        ) : null}
      </div>
    </AppShell>
  );
}
