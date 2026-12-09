"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, RefreshCw, TrendingDown } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { useToast } from "@/components/ui/ToastProvider";
import { useAuth } from "@/hooks/useAuth";
import { apiFetch } from "@/lib/api";
import { Facility, PredictionItem } from "@/types";

export default function PredictionsPage() {
  const { user } = useAuth();
  const { toast } = useToast();
  const [predictions, setPredictions] = useState<PredictionItem[]>([]);
  const [facilities, setFacilities] = useState<Facility[]>([]);
  const [facilityFilter, setFacilityFilter] = useState("All");
  const [riskFilter, setRiskFilter] = useState("All");
  const [loading, setLoading] = useState(true);
  const [recalculating, setRecalculating] = useState(false);

  const loadData = async () => {
    setLoading(true);
    try {
      const [pData, fData] = await Promise.all([
        apiFetch<PredictionItem[]>("/intelligence/predictions"),
        apiFetch<Facility[]>("/inventory/facilities"),
      ]);
      setPredictions(pData);
      setFacilities(fData);
    } catch (err) {
      toast({
        title: "Failed to load predictions",
        description: err instanceof Error ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleRecalculate = async () => {
    setRecalculating(true);
    try {
      await apiFetch("/intelligence/recalculate", { method: "POST" });
      toast({
        title: "Predictions recalculated",
        description: "Updated from latest consumption & inventory records.",
        variant: "success",
      });
      await loadData();
    } catch (err) {
      toast({
        title: "Recalculation failed",
        description: err instanceof Error ? err.message : "Permission denied",
        variant: "error",
      });
    } finally {
      setRecalculating(false);
    }
  };

  const filtered = predictions.filter((p) => {
    const matchFac =
      facilityFilter === "All" || String(p.facility_id) === facilityFilter;
    const matchRisk = riskFilter === "All" || p.risk_level === riskFilter;
    return matchFac && matchRisk;
  });

  const canRecalc = user?.role === "admin" || user?.role === "inventory_manager";

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold">
              Predictive Stockout Intelligence
            </h1>
            <p className="text-sm text-[#A8B8D0] mt-0.5">
              Weighted moving average + linear regression demand forecasting
              across all facilities.
            </p>
          </div>
          {canRecalc && (
            <button
              onClick={handleRecalculate}
              disabled={recalculating}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-[#3289F6] hover:bg-[#2574db] text-xs font-semibold text-white transition disabled:opacity-50"
            >
              <RefreshCw
                className={`h-4 w-4 ${recalculating ? "animate-spin" : ""}`}
              />
              {recalculating ? "Recalculating..." : "Run Forecast Engine"}
            </button>
          )}
        </div>

        {/* Filters */}
        <div className="rounded-2xl bg-[#10284A] border border-white/10 p-4 flex flex-wrap gap-3">
          <select
            value={facilityFilter}
            onChange={(e) => setFacilityFilter(e.target.value)}
            className="px-3 py-2 rounded-xl bg-[#142E52] border border-white/10 text-xs text-[#F5F8FF]"
          >
            <option value="All">All Facilities</option>
            {facilities.map((f) => (
              <option key={f.id} value={String(f.id)}>
                {f.name}
              </option>
            ))}
          </select>

          <div className="flex flex-wrap gap-2">
            {["All", "Critical", "High", "Moderate", "Healthy"].map((r) => (
              <button
                key={r}
                onClick={() => setRiskFilter(r)}
                className={`px-3 py-1.5 rounded-xl text-xs font-medium border transition ${
                  riskFilter === r
                    ? "bg-[#3289F6] border-[#3289F6] text-white"
                    : "bg-[#142E52] border-white/10 text-[#A8B8D0] hover:text-white"
                }`}
              >
                {r}
              </button>
            ))}
          </div>
        </div>

        {/* Table */}
        <div className="rounded-2xl bg-[#10284A] border border-white/10 overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#061329]/70 border-b border-white/10 text-[#A8B8D0]">
                <tr>
                  <th className="p-3.5 font-medium">Medicine</th>
                  <th className="p-3.5 font-medium">Facility</th>
                  <th className="p-3.5 font-medium">Usable Stock</th>
                  <th className="p-3.5 font-medium">Predicted Demand</th>
                  <th className="p-3.5 font-medium">Days Left</th>
                  <th className="p-3.5 font-medium">Est. Stockout</th>
                  <th className="p-3.5 font-medium">Confidence</th>
                  <th className="p-3.5 font-medium">Risk Level</th>
                  <th className="p-3.5 font-medium text-right">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {loading ? (
                  <tr>
                    <td colSpan={9} className="p-8 text-center text-[#A8B8D0]">
                      Loading stockout forecasts...
                    </td>
                  </tr>
                ) : filtered.length === 0 ? (
                  <tr>
                    <td colSpan={9} className="p-8 text-center text-[#A8B8D0]">
                      <TrendingDown className="h-6 w-6 mx-auto mb-2 opacity-50" />
                      No predictions match the selected filters.
                    </td>
                  </tr>
                ) : (
                  filtered.map((p) => (
                    <tr key={p.id} className="hover:bg-[#142E52]/50">
                      <td className="p-3.5 font-semibold text-[#F5F8FF]">
                        {p.medicine_name}
                      </td>
                      <td className="p-3.5 text-[#A8B8D0]">
                        {p.facility_name}
                      </td>
                      <td className="p-3.5 font-semibold">
                        {p.current_stock} {p.unit}
                      </td>
                      <td className="p-3.5 text-[#A8B8D0]">
                        {p.predicted_daily_demand}/day ({p.predicted_7d_demand}/7d)
                      </td>
                      <td className="p-3.5 font-bold text-[#F5F8FF]">
                        {p.estimated_days_remaining}d
                      </td>
                      <td className="p-3.5 text-[#A8B8D0]">
                        {p.estimated_stockout_date || "> 1 year"}
                      </td>
                      <td className="p-3.5 text-[#39C9E8]">
                        {Math.round(p.confidence_score * 100)}%
                      </td>
                      <td className="p-3.5">
                        <StatusBadge value={p.risk_level} />
                      </td>
                      <td className="p-3.5 text-right">
                        <Link
                          href={`/predictions/${p.id}`}
                          className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-[#3289F6]/20 hover:bg-[#3289F6]/30 text-[#39C9E8] font-medium"
                        >
                          Inspect <ArrowRight className="h-3 w-3" />
                        </Link>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </AppShell>
  );
}
