"use client";

import React, { useEffect, useState } from "react";
import { AlertOctagon, CalendarClock } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { useToast } from "@/components/ui/ToastProvider";
import { apiFetch } from "@/lib/api";
import { ExpiryItem } from "@/types";

const EXPIRY_CATEGORIES = [
  "All",
  "Already Expired",
  "Expiring within 7 days",
  "Expiring within 30 days",
  "Expiring within 60 days",
  "Safe",
];

export default function ExpiryPage() {
  const { toast } = useToast();
  const [items, setItems] = useState<ExpiryItem[]>([]);
  const [categoryFilter, setCategoryFilter] = useState("All");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiFetch<ExpiryItem[]>("/intelligence/expiry")
      .then(setItems)
      .catch((err) =>
        toast({
          title: "Failed to load expiry analysis",
          description: err instanceof Error ? err.message : "Error",
          variant: "error",
        })
      )
      .finally(() => setLoading(false));
  }, []);

  const filtered = items.filter(
    (i) => categoryFilter === "All" || i.expiry_category === categoryFilter
  );

  const expiredCount = items.filter(
    (i) => i.expiry_category === "Already Expired"
  ).length;
  const within30Count = items.filter(
    (i) => i.days_remaining >= 0 && i.days_remaining <= 30
  ).length;
  const totalWasteUnits = items
    .filter((i) => i.at_risk_of_waste)
    .reduce((acc, i) => acc + i.potential_waste_units, 0);

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold">Medicine Expiry Intelligence</h1>
          <p className="text-sm text-[#A8B8D0] mt-0.5">
            FEFO batch monitoring, waste projection, and quarantine alerts.
            Expired batches are strictly blocked from redistribution.
          </p>
        </div>

        {/* Summary Cards */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div className="rounded-2xl bg-[#10284A] border border-[#F05A72]/35 p-5">
            <div className="flex items-center justify-between">
              <span className="text-xs text-[#A8B8D0]">Already Expired</span>
              <AlertOctagon className="h-4 w-4 text-[#F05A72]" />
            </div>
            <p className="text-3xl font-bold text-[#F05A72] mt-2">
              {expiredCount}
            </p>
            <p className="text-xs text-[#A8B8D0] mt-1">
              Quarantine immediately (Never distribute)
            </p>
          </div>

          <div className="rounded-2xl bg-[#10284A] border border-[#F6A43A]/35 p-5">
            <div className="flex items-center justify-between">
              <span className="text-xs text-[#A8B8D0]">
                Expiring Within 30 Days
              </span>
              <CalendarClock className="h-4 w-4 text-[#F6A43A]" />
            </div>
            <p className="text-3xl font-bold text-[#F6A43A] mt-2">
              {within30Count}
            </p>
            <p className="text-xs text-[#A8B8D0] mt-1">
              Batches requiring priority FEFO use
            </p>
          </div>

          <div className="rounded-2xl bg-[#10284A] border border-white/10 p-5">
            <span className="text-xs text-[#A8B8D0]">
              Projected Unconsumed Waste
            </span>
            <p className="text-3xl font-bold text-[#39C9E8] mt-2">
              {totalWasteUnits} units
            </p>
            <p className="text-xs text-[#A8B8D0] mt-1">
              Stock exceeding expected consumption before expiry
            </p>
          </div>
        </div>

        {/* Category Pills */}
        <div className="flex flex-wrap gap-2">
          {EXPIRY_CATEGORIES.map((c) => (
            <button
              key={c}
              onClick={() => setCategoryFilter(c)}
              className={`px-3 py-1.5 rounded-xl text-xs font-medium border transition ${
                categoryFilter === c
                  ? "bg-[#3289F6] border-[#3289F6] text-white"
                  : "bg-[#10284A] border-white/10 text-[#A8B8D0] hover:text-white"
              }`}
            >
              {c}
            </button>
          ))}
        </div>

        {/* Table */}
        <div className="rounded-2xl bg-[#10284A] border border-white/10 overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#061329]/70 border-b border-white/10 text-[#A8B8D0]">
                <tr>
                  <th className="p-3.5 font-medium">Medicine</th>
                  <th className="p-3.5 font-medium">Batch</th>
                  <th className="p-3.5 font-medium">Facility</th>
                  <th className="p-3.5 font-medium">Qty</th>
                  <th className="p-3.5 font-medium">Expiry Date</th>
                  <th className="p-3.5 font-medium">Days Left</th>
                  <th className="p-3.5 font-medium">Category</th>
                  <th className="p-3.5 font-medium">Recommended Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {loading ? (
                  <tr>
                    <td colSpan={8} className="p-8 text-center text-[#A8B8D0]">
                      Analyzing batch expiry windows...
                    </td>
                  </tr>
                ) : filtered.length === 0 ? (
                  <tr>
                    <td colSpan={8} className="p-8 text-center text-[#A8B8D0]">
                      No batches in this expiry category.
                    </td>
                  </tr>
                ) : (
                  filtered.map((item) => (
                    <tr key={item.batch_id} className="hover:bg-[#142E52]/50">
                      <td className="p-3.5 font-semibold text-[#F5F8FF]">
                        {item.medicine_name}
                      </td>
                      <td className="p-3.5 font-mono text-[#39C9E8]">
                        {item.batch_number}
                      </td>
                      <td className="p-3.5 text-[#A8B8D0]">
                        {item.facility_name}
                      </td>
                      <td className="p-3.5 font-semibold">
                        {item.available_quantity} {item.unit}
                      </td>
                      <td className="p-3.5 text-[#A8B8D0]">
                        {item.expiry_date}
                      </td>
                      <td className="p-3.5 font-bold">
                        {item.days_remaining < 0
                          ? `Expired (${Math.abs(item.days_remaining)}d ago)`
                          : `${item.days_remaining}d`}
                      </td>
                      <td className="p-3.5">
                        <StatusBadge value={item.expiry_category} />
                      </td>
                      <td className="p-3.5 text-[#A8B8D0] max-w-xs">
                        {item.recommended_action}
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
