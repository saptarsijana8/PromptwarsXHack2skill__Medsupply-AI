"use client";

import React, { useEffect, useState } from "react";
import { Download, Printer } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { useToast } from "@/components/ui/ToastProvider";
import { apiFetch, downloadCsvReport } from "@/lib/api";
import { Facility } from "@/types";

type ReportTab =
  | "facilities"
  | "stockout"
  | "expiry"
  | "redistribution"
  | "procurement";

interface ReportsSummary {
  inventory_overview: {
    total_batches: number;
    total_units: number;
    total_value: number;
  };
  stockout_risk_report: Array<{
    medicine: string;
    facility: string;
    current_stock: number;
    daily_demand: number;
    days_remaining: number;
    risk_level: string;
  }>;
  expiry_report: Array<{
    medicine_name: string;
    batch_number: string;
    facility_name: string;
    available_quantity: number;
    expiry_date: string;
    days_remaining: number;
    expiry_category: string;
  }>;
  redistribution_history: Array<{
    code: string;
    medicine: string;
    source: string;
    destination: string;
    quantity: number;
    distance_km: number;
    status: string;
  }>;
  procurement_summary: Array<{
    code: string;
    medicine: string;
    facility: string;
    supplier: string;
    suggested_quantity: number;
    estimated_cost: number;
    priority: string;
    status: string;
  }>;
  facility_comparison: Array<{
    facility_id: number;
    facility_code: string;
    facility_name: string;
    total_batches: number;
    total_units: number;
    inventory_value: number;
    at_risk_count: number;
    expiring_soon_count: number;
  }>;
}

export default function ReportsPage() {
  const { toast } = useToast();
  const [summary, setSummary] = useState<ReportsSummary | null>(null);
  const [facilities, setFacilities] = useState<Facility[]>([]);
  const [facilityFilter, setFacilityFilter] = useState<string>("");
  const [activeTab, setActiveTab] = useState<ReportTab>("facilities");
  const [loading, setLoading] = useState(true);

  const loadReports = async (facId: string) => {
    setLoading(true);
    try {
      const qs = facId ? `?facility_id=${facId}` : "";
      const [repData, facData] = await Promise.all([
        apiFetch<ReportsSummary>(`/reports/summary${qs}`),
        apiFetch<Facility[]>("/inventory/facilities"),
      ]);
      setSummary(repData);
      setFacilities(facData);
    } catch (err) {
      toast({
        title: "Failed to load reports",
        description: err instanceof Error ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadReports(facilityFilter);
  }, [facilityFilter]);

  const handleExport = async () => {
    try {
      await downloadCsvReport(
        activeTab,
        facilityFilter ? Number(facilityFilter) : undefined
      );
      toast({
        title: "CSV exported",
        description: `Downloaded medsupply_${activeTab}_report.csv`,
        variant: "success",
      });
    } catch (err) {
      toast({
        title: "Export failed",
        description: err instanceof Error ? err.message : "Error",
        variant: "error",
      });
    }
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 no-print">
          <div>
            <h1 className="text-2xl font-bold">Reports &amp; Analytics</h1>
            <p className="text-sm text-[#A8B8D0] mt-0.5">
              Exportable CSV reports and print-ready summaries generated from
              live database records.
            </p>
          </div>
          <div className="flex items-center gap-2.5">
            <select
              value={facilityFilter}
              onChange={(e) => setFacilityFilter(e.target.value)}
              className="px-3 py-2 rounded-xl bg-[#10284A] border border-white/10 text-xs text-[#F5F8FF]"
            >
              <option value="">All Facilities</option>
              {facilities.map((f) => (
                <option key={f.id} value={String(f.id)}>
                  {f.name}
                </option>
              ))}
            </select>
            <button
              onClick={handleExport}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-[#3289F6] hover:bg-[#2574db] text-xs font-semibold text-white transition"
            >
              <Download className="h-3.5 w-3.5" />
              Export CSV
            </button>
            <button
              onClick={() => window.print()}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-[#10284A] hover:bg-[#142E52] border border-white/10 text-xs font-medium text-[#F5F8FF] transition"
            >
              <Printer className="h-3.5 w-3.5" />
              Print
            </button>
          </div>
        </div>

        {/* Overview KPIs */}
        {summary && (
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div className="rounded-2xl bg-[#10284A] border border-white/10 p-5 print-card">
              <p className="text-xs text-[#A8B8D0]">Active Inventory Batches</p>
              <p className="text-2xl font-bold mt-1">
                {summary.inventory_overview.total_batches}
              </p>
            </div>
            <div className="rounded-2xl bg-[#10284A] border border-white/10 p-5 print-card">
              <p className="text-xs text-[#A8B8D0]">Total Medicine Units</p>
              <p className="text-2xl font-bold text-[#39C9E8] mt-1">
                {summary.inventory_overview.total_units.toLocaleString()}
              </p>
            </div>
            <div className="rounded-2xl bg-[#10284A] border border-white/10 p-5 print-card">
              <p className="text-xs text-[#A8B8D0]">Estimated Inventory Value</p>
              <p className="text-2xl font-bold text-[#19D69A] mt-1">
                ${summary.inventory_overview.total_value.toLocaleString()}
              </p>
            </div>
          </div>
        )}

        {/* Tabs */}
        <div className="flex flex-wrap gap-2 no-print">
          {(
            [
              ["facilities", "Facility Comparison"],
              ["stockout", "Stockout Risk"],
              ["expiry", "Medicine Expiry"],
              ["redistribution", "Redistribution History"],
              ["procurement", "Procurement Summary"],
            ] as Array<[ReportTab, string]>
          ).map(([key, label]) => (
            <button
              key={key}
              onClick={() => setActiveTab(key)}
              className={`px-3.5 py-2 rounded-xl text-xs font-medium border transition ${
                activeTab === key
                  ? "bg-[#3289F6] border-[#3289F6] text-white"
                  : "bg-[#10284A] border-white/10 text-[#A8B8D0] hover:text-white"
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        {/* Report Table */}
        <div className="rounded-2xl bg-[#10284A] border border-white/10 overflow-hidden print-card">
          <div className="overflow-x-auto">
            {loading || !summary ? (
              <div className="p-8 text-center text-xs text-[#A8B8D0]">
                Generating report...
              </div>
            ) : activeTab === "facilities" ? (
              <table className="w-full text-left text-xs">
                <thead className="bg-[#061329]/70 border-b border-white/10 text-[#A8B8D0]">
                  <tr>
                    <th className="p-3.5">Code</th>
                    <th className="p-3.5">Facility Name</th>
                    <th className="p-3.5">Batches</th>
                    <th className="p-3.5">Total Units</th>
                    <th className="p-3.5">Inventory Value</th>
                    <th className="p-3.5">At-Risk Items</th>
                    <th className="p-3.5">Expiring (&le;30d)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5">
                  {summary.facility_comparison.map((r) => (
                    <tr key={r.facility_id}>
                      <td className="p-3.5 font-mono text-[#39C9E8]">
                        {r.facility_code}
                      </td>
                      <td className="p-3.5 font-semibold">{r.facility_name}</td>
                      <td className="p-3.5">{r.total_batches}</td>
                      <td className="p-3.5">{r.total_units}</td>
                      <td className="p-3.5">
                        ${r.inventory_value.toLocaleString()}
                      </td>
                      <td className="p-3.5 text-[#F05A72] font-semibold">
                        {r.at_risk_count}
                      </td>
                      <td className="p-3.5 text-[#F6A43A] font-semibold">
                        {r.expiring_soon_count}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : activeTab === "stockout" ? (
              <table className="w-full text-left text-xs">
                <thead className="bg-[#061329]/70 border-b border-white/10 text-[#A8B8D0]">
                  <tr>
                    <th className="p-3.5">Medicine</th>
                    <th className="p-3.5">Facility</th>
                    <th className="p-3.5">Current Stock</th>
                    <th className="p-3.5">Daily Demand</th>
                    <th className="p-3.5">Days Remaining</th>
                    <th className="p-3.5">Risk Level</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5">
                  {summary.stockout_risk_report.map((r, i) => (
                    <tr key={i}>
                      <td className="p-3.5 font-semibold">{r.medicine}</td>
                      <td className="p-3.5 text-[#A8B8D0]">{r.facility}</td>
                      <td className="p-3.5">{r.current_stock}</td>
                      <td className="p-3.5">{r.daily_demand}/day</td>
                      <td className="p-3.5 font-bold">{r.days_remaining}d</td>
                      <td className="p-3.5">
                        <StatusBadge value={r.risk_level} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : activeTab === "expiry" ? (
              <table className="w-full text-left text-xs">
                <thead className="bg-[#061329]/70 border-b border-white/10 text-[#A8B8D0]">
                  <tr>
                    <th className="p-3.5">Medicine</th>
                    <th className="p-3.5">Batch</th>
                    <th className="p-3.5">Facility</th>
                    <th className="p-3.5">Qty</th>
                    <th className="p-3.5">Expiry Date</th>
                    <th className="p-3.5">Category</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5">
                  {summary.expiry_report.map((r, i) => (
                    <tr key={i}>
                      <td className="p-3.5 font-semibold">{r.medicine_name}</td>
                      <td className="p-3.5 font-mono text-[#39C9E8]">
                        {r.batch_number}
                      </td>
                      <td className="p-3.5 text-[#A8B8D0]">{r.facility_name}</td>
                      <td className="p-3.5">{r.available_quantity}</td>
                      <td className="p-3.5">{r.expiry_date}</td>
                      <td className="p-3.5">
                        <StatusBadge value={r.expiry_category} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : activeTab === "redistribution" ? (
              <table className="w-full text-left text-xs">
                <thead className="bg-[#061329]/70 border-b border-white/10 text-[#A8B8D0]">
                  <tr>
                    <th className="p-3.5">Code</th>
                    <th className="p-3.5">Medicine</th>
                    <th className="p-3.5">Source</th>
                    <th className="p-3.5">Destination</th>
                    <th className="p-3.5">Qty</th>
                    <th className="p-3.5">Distance</th>
                    <th className="p-3.5">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5">
                  {summary.redistribution_history.map((r) => (
                    <tr key={r.code}>
                      <td className="p-3.5 font-mono text-[#39C9E8]">{r.code}</td>
                      <td className="p-3.5 font-semibold">{r.medicine}</td>
                      <td className="p-3.5 text-[#A8B8D0]">{r.source}</td>
                      <td className="p-3.5 text-[#A8B8D0]">{r.destination}</td>
                      <td className="p-3.5 font-semibold">{r.quantity}</td>
                      <td className="p-3.5">{r.distance_km} km</td>
                      <td className="p-3.5">
                        <StatusBadge value={r.status} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <table className="w-full text-left text-xs">
                <thead className="bg-[#061329]/70 border-b border-white/10 text-[#A8B8D0]">
                  <tr>
                    <th className="p-3.5">Order</th>
                    <th className="p-3.5">Medicine</th>
                    <th className="p-3.5">Facility</th>
                    <th className="p-3.5">Supplier</th>
                    <th className="p-3.5">Qty</th>
                    <th className="p-3.5">Cost</th>
                    <th className="p-3.5">Priority</th>
                    <th className="p-3.5">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5">
                  {summary.procurement_summary.map((r) => (
                    <tr key={r.code}>
                      <td className="p-3.5 font-mono text-[#39C9E8]">{r.code}</td>
                      <td className="p-3.5 font-semibold">{r.medicine}</td>
                      <td className="p-3.5 text-[#A8B8D0]">{r.facility}</td>
                      <td className="p-3.5 text-[#A8B8D0]">{r.supplier}</td>
                      <td className="p-3.5 font-semibold">
                        {r.suggested_quantity}
                      </td>
                      <td className="p-3.5">
                        ${r.estimated_cost.toLocaleString()}
                      </td>
                      <td className="p-3.5">
                        <StatusBadge value={r.priority} />
                      </td>
                      <td className="p-3.5">
                        <StatusBadge value={r.status} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
