"use client";

import React, { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { ArrowLeft, CheckCircle2, Info } from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AppShell } from "@/components/layout/AppShell";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { apiFetch } from "@/lib/api";
import { PredictionDetail } from "@/types";

export default function PredictionDetailPage() {
  const params = useParams();
  const id = params?.id;
  const [detail, setDetail] = useState<PredictionDetail | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!id) return;
    apiFetch<PredictionDetail>(`/intelligence/predictions/${id}`)
      .then(setDetail)
      .catch(() => {})
      .finally(() => setLoading(false));
  }, [id]);

  return (
    <AppShell>
      <div className="space-y-6">
        <Link
          href="/predictions"
          className="inline-flex items-center gap-1.5 text-xs text-[#39C9E8] hover:underline"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to Stockout Intelligence
        </Link>

        {loading ? (
          <div className="h-64 rounded-2xl bg-[#10284A] animate-pulse" />
        ) : !detail ? (
          <div className="rounded-2xl bg-[#10284A] p-8 text-center text-sm text-[#A8B8D0]">
            Prediction record not found.
          </div>
        ) : (
          <>
            <div className="rounded-2xl bg-[#10284A] border border-white/10 p-6 flex flex-col md:flex-row md:items-center justify-between gap-4">
              <div>
                <div className="flex items-center gap-3">
                  <h1 className="text-xl font-bold">{detail.medicine_name}</h1>
                  <StatusBadge value={detail.risk_level} />
                </div>
                <p className="text-sm text-[#A8B8D0] mt-1">
                  {detail.facility_name} · Model: {detail.model_used} (Confidence{" "}
                  {Math.round(detail.confidence_score * 100)}%)
                </p>
              </div>
              <div className="flex items-center gap-6 text-sm">
                <div>
                  <p className="text-xs text-[#A8B8D0]">Current Stock</p>
                  <p className="text-lg font-bold">
                    {detail.current_stock} {detail.unit}
                  </p>
                </div>
                <div>
                  <p className="text-xs text-[#A8B8D0]">Days Remaining</p>
                  <p className="text-lg font-bold text-[#F05A72]">
                    {detail.estimated_days_remaining} days
                  </p>
                </div>
                <div>
                  <p className="text-xs text-[#A8B8D0]">Est. Stockout</p>
                  <p className="text-lg font-bold">
                    {detail.estimated_stockout_date || "Safe"}
                  </p>
                </div>
              </div>
            </div>

            {/* Explanation & Factors */}
            <div className="grid lg:grid-cols-12 gap-6">
              <div className="lg:col-span-7 rounded-2xl bg-[#10284A] border border-white/10 p-5">
                <h2 className="text-base font-semibold mb-1">
                  14-Day Projected Inventory Depletion
                </h2>
                <p className="text-xs text-[#A8B8D0] mb-4">
                  Projected stock trajectory vs. safety threshold (
                  {detail.minimum_stock_threshold} {detail.unit})
                </p>
                <div className="h-[260px]">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={detail.forecast_series}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e3b68" />
                      <XAxis
                        dataKey="date"
                        stroke="#A8B8D0"
                        fontSize={11}
                        tickFormatter={(v) => String(v).slice(5)}
                      />
                      <YAxis stroke="#A8B8D0" fontSize={11} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#061329",
                          borderColor: "rgba(50,137,246,0.35)",
                          borderRadius: "12px",
                          fontSize: "12px",
                        }}
                      />
                      <ReferenceLine
                        y={detail.minimum_stock_threshold}
                        stroke="#F05A72"
                        strokeDasharray="4 4"
                        label={{
                          value: "Min Threshold",
                          fill: "#F05A72",
                          fontSize: 10,
                        }}
                      />
                      <Area
                        type="monotone"
                        dataKey="projected_stock"
                        name="Projected Stock"
                        stroke="#39C9E8"
                        fill="#3289F6"
                        fillOpacity={0.25}
                        strokeWidth={2.5}
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="lg:col-span-5 rounded-2xl bg-[#10284A] border border-white/10 p-5 space-y-4">
                <div className="flex items-center gap-2">
                  <Info className="h-4 w-4 text-[#39C9E8]" />
                  <h2 className="text-base font-semibold">
                    Why This Medicine Is Flagged
                  </h2>
                </div>
                <p className="text-xs text-[#A8B8D0] leading-relaxed bg-[#142E52] p-3.5 rounded-xl border border-white/5">
                  {detail.explanation}
                </p>
                <div className="space-y-2">
                  <p className="text-xs font-semibold text-[#F5F8FF]">
                    Contributing Analytical Factors
                  </p>
                  {detail.contributing_factors.map((f, i) => (
                    <div
                      key={i}
                      className="flex items-start gap-2 text-xs text-[#A8B8D0]"
                    >
                      <CheckCircle2 className="h-3.5 w-3.5 text-[#19D69A] shrink-0 mt-0.5" />
                      <span>{f}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>

            {/* Historical Consumption Chart */}
            <div className="rounded-2xl bg-[#10284A] border border-white/10 p-5">
              <h2 className="text-base font-semibold mb-1">
                30-Day Historical Consumption Pattern
              </h2>
              <p className="text-xs text-[#A8B8D0] mb-4">
                Daily units dispensed at {detail.facility_name}
              </p>
              <div className="h-[220px]">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={detail.historical_consumption}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e3b68" />
                    <XAxis
                      dataKey="date"
                      stroke="#A8B8D0"
                      fontSize={10}
                      tickFormatter={(v) => String(v).slice(5)}
                    />
                    <YAxis stroke="#A8B8D0" fontSize={11} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "#061329",
                        borderColor: "rgba(50,137,246,0.35)",
                        borderRadius: "12px",
                        fontSize: "12px",
                      }}
                    />
                    <Bar
                      dataKey="consumed"
                      name="Units Consumed"
                      fill="#3289F6"
                      radius={[4, 4, 0, 0]}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </>
        )}
      </div>
    </AppShell>
  );
}
