"use client";

import React from "react";

const VARIANT_MAP: Record<string, string> = {
  // Risk & Status
  Critical: "bg-[#F05A72]/15 text-[#F05A72] border-[#F05A72]/35",
  "Critical Stockout": "bg-[#F05A72]/15 text-[#F05A72] border-[#F05A72]/35",
  Expired: "bg-[#F05A72]/15 text-[#F05A72] border-[#F05A72]/35",
  "Already Expired": "bg-[#F05A72]/15 text-[#F05A72] border-[#F05A72]/35",
  rejected: "bg-[#F05A72]/15 text-[#F05A72] border-[#F05A72]/35",

  High: "bg-[#F6A43A]/15 text-[#F6A43A] border-[#F6A43A]/35",
  "High Stockout": "bg-[#F6A43A]/15 text-[#F6A43A] border-[#F6A43A]/35",
  "Low Stock": "bg-[#F6A43A]/15 text-[#F6A43A] border-[#F6A43A]/35",
  "Expiring Soon": "bg-[#F6A43A]/15 text-[#F6A43A] border-[#F6A43A]/35",
  "Expiring within 7 days": "bg-[#F05A72]/15 text-[#F05A72] border-[#F05A72]/35",
  "Expiring within 30 days": "bg-[#F6A43A]/15 text-[#F6A43A] border-[#F6A43A]/35",
  "Expiring within 60 days": "bg-[#39C9E8]/15 text-[#39C9E8] border-[#39C9E8]/35",
  Moderate: "bg-[#39C9E8]/15 text-[#39C9E8] border-[#39C9E8]/35",
  "Moderate Stockout": "bg-[#39C9E8]/15 text-[#39C9E8] border-[#39C9E8]/35",
  pending: "bg-[#F6A43A]/15 text-[#F6A43A] border-[#F6A43A]/35",

  Healthy: "bg-[#19D69A]/15 text-[#19D69A] border-[#19D69A]/35",
  Safe: "bg-[#19D69A]/15 text-[#19D69A] border-[#19D69A]/35",
  Surplus: "bg-[#3289F6]/15 text-[#39C9E8] border-[#3289F6]/40",
  approved: "bg-[#19D69A]/15 text-[#19D69A] border-[#19D69A]/35",
  completed: "bg-[#3289F6]/15 text-[#3289F6] border-[#3289F6]/40",
};

export function StatusBadge({ value }: { value: string }) {
  const cls =
    VARIANT_MAP[value] ||
    "bg-[#142E52] text-[#A8B8D0] border-[#3289F6]/20";
  const label = value.charAt(0).toUpperCase() + value.slice(1);
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border whitespace-nowrap ${cls}`}
    >
      {label}
    </span>
  );
}
