"use client";

import React, { useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  ArrowRight,
  FlaskConical,
  Plus,
  RotateCcw,
  Trash2,
} from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { useToast } from "@/components/ui/ToastProvider";
import { apiFetch } from "@/lib/api";
import {
  Facility,
  Medicine,
  SimulationAdjustmentType,
  SimulationState,
  SimulationSummary,
} from "@/types";

const TYPE_OPTIONS: {
  value: SimulationAdjustmentType;
  label: string;
  unit: string;
  hint: string;
  defaultValue: string;
}[] = [
  {
    value: "consumption_increase",
    label: "Increased consumption",
    unit: "% increase in daily demand",
    hint: "Scales the consumption history and baseline demand of the selected scope.",
    defaultValue: "50",
  },
  {
    value: "stock_reduction",
    label: "Unexpected stock reduction",
    unit: "% of usable stock lost",
    hint: "Removes a share of non-expired stock (damage, theft, recall).",
    defaultValue: "30",
  },
  {
    value: "procurement_delay",
    label: "Delayed procurement",
    unit: "extra days on supplier lead time",
    hint: "Resupply arrives later than planned; pairs that run out first are escalated.",
    defaultValue: "7",
  },
];

const SUMMARY_ROWS: { key: keyof SimulationSummary; label: string }[] = [
  { key: "at_risk_pairs", label: "Medicine/facility pairs at risk" },
  { key: "critical", label: "Critical" },
  { key: "high", label: "High" },
  { key: "stockouts_within_7_days", label: "Stockouts within 7 days" },
  { key: "pairs_stocking_out_before_delivery", label: "Stock out before resupply" },
  { key: "projected_shortfall_units", label: "Projected shortfall (units)" },
  { key: "redistribution_transfers", label: "Redistribution transfers" },
  { key: "redistribution_units", label: "Units proposed for transfer" },
  { key: "procurement_units", label: "Units to procure" },
];

const CHANGE_STYLE: Record<string, string> = {
  new: "bg-[#F6A43A]/15 text-[#F6A43A] border-[#F6A43A]/40",
  changed: "bg-[#39C9E8]/15 text-[#39C9E8] border-[#39C9E8]/40",
  removed: "bg-[#F05A72]/15 text-[#F05A72] border-[#F05A72]/40",
  unchanged: "bg-[#142E52] text-[#A8B8D0] border-white/10",
};

function SimulatedTag() {
  return (
    <span className="inline-flex items-center px-1.5 py-0.5 rounded-md text-[10px] font-bold tracking-wide uppercase bg-[#F6A43A]/20 text-[#F6A43A] border border-[#F6A43A]/40">
      Simulated
    </span>
  );
}

function Delta({ base, sim }: { base: number; sim: number }) {
  if (base === sim) return <span className="text-[#A8B8D0]">{sim}</span>;
  const worse = sim > base;
  return (
    <span className="inline-flex items-center gap-1.5">
      <span className="text-[#A8B8D0] line-through">{base}</span>
      <ArrowRight className="h-3 w-3 text-[#A8B8D0]" />
      <span className={worse ? "text-[#F05A72] font-semibold" : "text-[#19D69A] font-semibold"}>
        {sim}
      </span>
    </span>
  );
}

export default function SimulationPage() {
  const { toast } = useToast();
  const [state, setState] = useState<SimulationState | null>(null);
  const [facilities, setFacilities] = useState<Facility[]>([]);
  const [medicines, setMedicines] = useState<Medicine[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [resetOpen, setResetOpen] = useState(false);
  const [onlyAffected, setOnlyAffected] = useState(true);

  const [type, setType] = useState<SimulationAdjustmentType>("consumption_increase");
  const [facilityId, setFacilityId] = useState("");
  const [medicineId, setMedicineId] = useState("");
  const [value, setValue] = useState("50");

  const load = async () => {
    setLoading(true);
    try {
      const [sim, facs, meds] = await Promise.all([
        apiFetch<SimulationState>("/simulation"),
        apiFetch<Facility[]>("/inventory/facilities"),
        apiFetch<Medicine[]>("/inventory/medicines"),
      ]);
      setState(sim);
      setFacilities(facs);
      setMedicines(meds);
    } catch (err) {
      toast({
        title: "Failed to load simulation",
        description: err instanceof Error ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const typeMeta = TYPE_OPTIONS.find((t) => t.value === type)!;

  const run = async (fn: () => Promise<SimulationState>, okTitle: string) => {
    setBusy(true);
    try {
      setState(await fn());
      toast({ title: okTitle, description: "Original records were not modified.", variant: "success" });
    } catch (err) {
      toast({
        title: "Simulation update failed",
        description: err instanceof Error ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setBusy(false);
    }
  };

  const handleAdd = (e: React.FormEvent) => {
    e.preventDefault();
    run(
      () =>
        apiFetch<SimulationState>("/simulation/adjustments", {
          method: "POST",
          body: JSON.stringify({
            type,
            facility_id: facilityId ? Number(facilityId) : null,
            medicine_id: medicineId ? Number(medicineId) : null,
            value: Number(value),
          }),
        }),
      "Scenario recalculated"
    );
  };

  const handleRemove = (id: number) =>
    run(
      () => apiFetch<SimulationState>(`/simulation/adjustments/${id}`, { method: "DELETE" }),
      "Change removed"
    );

  const handleReset = async () => {
    setResetOpen(false);
    await run(
      () => apiFetch<SimulationState>("/simulation/reset", { method: "POST" }),
      "Simulation reset to original data"
    );
  };

  const items = useMemo(() => {
    if (!state) return [];
    return state.items.filter((i) => !onlyAffected || i.is_simulated || i.changed);
  }, [state, onlyAffected]);

  const hasAdjustments = (state?.adjustments.length ?? 0) > 0;

  return (
    <AppShell>
      <div className="space-y-6">
        {/* Persistent simulation banner */}
        <div className="rounded-2xl border border-[#F6A43A]/50 bg-[#F6A43A]/10 p-4 flex items-start gap-3">
          <AlertTriangle className="h-5 w-5 text-[#F6A43A] shrink-0 mt-0.5" />
          <div className="text-xs text-[#F5F8FF]">
            <p className="font-bold text-[#F6A43A] tracking-wide">SIMULATION MODE</p>
            <p className="text-[#A8B8D0] mt-0.5">
              {state?.notice ??
                "Everything on this page is computed on a temporary copy of the data. Your original inventory, consumption history and approvals are not changed."}
            </p>
          </div>
        </div>

        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold flex items-center gap-2">
              <FlaskConical className="h-6 w-6 text-[#39C9E8]" />
              What-If Simulation
            </h1>
            <p className="text-sm text-[#A8B8D0] mt-0.5">
              Stress-test the network: surge demand, sudden stock loss or late resupply, then compare
              recalculated stockout risk and redistribution plans against the original data.
            </p>
          </div>
          <button
            onClick={() => setResetOpen(true)}
            disabled={!hasAdjustments || busy}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-[#142E52] hover:bg-[#1e3f6e] border border-white/10 text-xs font-semibold text-[#F5F8FF] transition disabled:opacity-40"
          >
            <RotateCcw className="h-4 w-4" />
            Reset simulated dataset
          </button>
        </div>

        <div className="grid lg:grid-cols-12 gap-6">
          {/* Scenario builder */}
          <div className="lg:col-span-5 space-y-6">
            <form
              onSubmit={handleAdd}
              className="rounded-2xl bg-[#10284A] border border-white/10 p-5 space-y-4 text-xs"
            >
              <h2 className="text-base font-semibold">Add a simulated change</h2>
              <div>
                <label className="block text-[#A8B8D0] mb-1">Scenario</label>
                <select
                  value={type}
                  onChange={(e) => {
                    const next = e.target.value as SimulationAdjustmentType;
                    setType(next);
                    setValue(TYPE_OPTIONS.find((t) => t.value === next)!.defaultValue);
                  }}
                  className="w-full px-3 py-2.5 rounded-xl bg-[#142E52] border border-white/10 text-[#F5F8FF]"
                >
                  {TYPE_OPTIONS.map((t) => (
                    <option key={t.value} value={t.value}>
                      {t.label}
                    </option>
                  ))}
                </select>
                <p className="text-[11px] text-[#A8B8D0] mt-1">{typeMeta.hint}</p>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-[#A8B8D0] mb-1">Facility</label>
                  <select
                    value={facilityId}
                    onChange={(e) => setFacilityId(e.target.value)}
                    className="w-full px-3 py-2.5 rounded-xl bg-[#142E52] border border-white/10 text-[#F5F8FF]"
                  >
                    <option value="">All facilities</option>
                    {facilities.map((f) => (
                      <option key={f.id} value={f.id}>
                        {f.code}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-[#A8B8D0] mb-1">Medicine</label>
                  <select
                    value={medicineId}
                    onChange={(e) => setMedicineId(e.target.value)}
                    className="w-full px-3 py-2.5 rounded-xl bg-[#142E52] border border-white/10 text-[#F5F8FF]"
                  >
                    <option value="">All medicines</option>
                    {medicines.map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
              <div>
                <label className="block text-[#A8B8D0] mb-1">Amount ({typeMeta.unit})</label>
                <input
                  type="number"
                  min={1}
                  step="any"
                  required
                  value={value}
                  onChange={(e) => setValue(e.target.value)}
                  className="w-full px-3 py-2.5 rounded-xl bg-[#142E52] border border-white/10 text-[#F5F8FF]"
                />
              </div>
              <button
                type="submit"
                disabled={busy}
                className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-[#3289F6] hover:bg-[#2574db] font-semibold text-white transition disabled:opacity-50"
              >
                <Plus className="h-4 w-4" />
                {busy ? "Recalculating..." : "Apply & recalculate"}
              </button>
            </form>

            <div className="rounded-2xl bg-[#10284A] border border-white/10 p-5 space-y-3">
              <h2 className="text-base font-semibold">Active simulated changes</h2>
              {!state || state.adjustments.length === 0 ? (
                <p className="text-xs text-[#A8B8D0]">
                  None yet — the simulated dataset currently equals the original data.
                </p>
              ) : (
                <ul className="space-y-2">
                  {state.adjustments.map((a) => (
                    <li
                      key={a.id}
                      className="flex items-start justify-between gap-3 p-3 rounded-xl bg-[#142E52] border border-[#F6A43A]/25"
                    >
                      <div className="space-y-1">
                        <SimulatedTag />
                        <p className="text-xs text-[#F5F8FF]">{a.description}</p>
                      </div>
                      <button
                        onClick={() => handleRemove(a.id)}
                        disabled={busy}
                        className="p-1.5 rounded-lg hover:bg-[#F05A72]/20 text-[#F05A72] disabled:opacity-40"
                        title="Remove this change"
                        aria-label="Remove simulated change"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>

          {/* Impact summary */}
          <div className="lg:col-span-7 rounded-2xl bg-[#10284A] border border-white/10 p-5">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-semibold">Impact: original vs simulated</h2>
              {hasAdjustments && <SimulatedTag />}
            </div>
            {loading || !state ? (
              <p className="text-xs text-[#A8B8D0] py-6">Loading simulation…</p>
            ) : (
              <table className="w-full text-xs mt-3">
                <thead className="text-[#A8B8D0] border-b border-white/10">
                  <tr>
                    <th className="text-left py-2 font-medium">Metric</th>
                    <th className="text-right py-2 font-medium">Original</th>
                    <th className="text-right py-2 font-medium">Simulated</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5">
                  {SUMMARY_ROWS.map((r) => (
                    <tr key={r.key}>
                      <td className="py-2 text-[#F5F8FF]">{r.label}</td>
                      <td className="py-2 text-right text-[#A8B8D0]">
                        {state.baseline_summary[r.key]}
                      </td>
                      <td className="py-2 text-right">
                        <Delta
                          base={state.baseline_summary[r.key]}
                          sim={state.simulated_summary[r.key]}
                        />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>

        {/* Recalculated stockout predictions */}
        <div className="rounded-2xl bg-[#10284A] border border-white/10 overflow-hidden">
          <div className="p-4 flex flex-wrap items-center justify-between gap-3 border-b border-white/10">
            <h2 className="text-base font-semibold">Recalculated stockout predictions</h2>
            <label className="flex items-center gap-2 text-xs text-[#A8B8D0]">
              <input
                type="checkbox"
                checked={onlyAffected}
                onChange={(e) => setOnlyAffected(e.target.checked)}
                className="h-4 w-4 accent-[#3289F6]"
              />
              Show only affected rows
            </label>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#061329]/70 border-b border-white/10 text-[#A8B8D0]">
                <tr>
                  <th className="p-3.5 font-medium">Facility / Medicine</th>
                  <th className="p-3.5 font-medium">Stock</th>
                  <th className="p-3.5 font-medium">Demand/day</th>
                  <th className="p-3.5 font-medium">Days left</th>
                  <th className="p-3.5 font-medium">Stockout date</th>
                  <th className="p-3.5 font-medium">Risk</th>
                  <th className="p-3.5 font-medium">Resupply</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {items.length === 0 ? (
                  <tr>
                    <td colSpan={7} className="p-6 text-center text-[#A8B8D0]">
                      {hasAdjustments
                        ? "No predictions match the current filter."
                        : "Add a simulated change to see recalculated predictions."}
                    </td>
                  </tr>
                ) : (
                  items.map((i) => (
                    <tr
                      key={`${i.facility_id}-${i.medicine_id}`}
                      className={i.is_simulated ? "bg-[#F6A43A]/[0.04]" : ""}
                    >
                      <td className="p-3.5">
                        <div className="flex items-center gap-2 flex-wrap">
                          <p className="font-semibold text-[#F5F8FF]">{i.medicine_name}</p>
                          {i.is_simulated && <SimulatedTag />}
                        </div>
                        <p className="text-[11px] text-[#A8B8D0]">{i.facility_name}</p>
                        {i.applied_adjustments.length > 0 && (
                          <p className="text-[11px] text-[#F6A43A] mt-0.5">
                            {i.applied_adjustments.join(" · ")}
                          </p>
                        )}
                      </td>
                      <td className="p-3.5">
                        <Delta base={i.baseline_stock} sim={i.simulated_stock} />{" "}
                        <span className="text-[#A8B8D0]">{i.unit}</span>
                      </td>
                      <td className="p-3.5">
                        <Delta base={i.baseline_daily_demand} sim={i.simulated_daily_demand} />
                      </td>
                      <td className="p-3.5">
                        <span className="text-[#A8B8D0]">{i.baseline_days_remaining}</span>
                        {i.baseline_days_remaining !== i.simulated_days_remaining && (
                          <>
                            {" "}
                            <ArrowRight className="inline h-3 w-3 text-[#A8B8D0]" />{" "}
                            <span className="font-semibold text-[#F5F8FF]">
                              {i.simulated_days_remaining}
                            </span>
                          </>
                        )}
                      </td>
                      <td className="p-3.5 text-[#A8B8D0]">
                        {i.simulated_stockout_date ?? "> 1 year"}
                        {i.baseline_stockout_date !== i.simulated_stockout_date && (
                          <p className="text-[11px] line-through">
                            {i.baseline_stockout_date ?? "> 1 year"}
                          </p>
                        )}
                      </td>
                      <td className="p-3.5">
                        <div className="flex items-center gap-1.5 flex-wrap">
                          {i.baseline_risk !== i.simulated_risk && (
                            <>
                              <StatusBadge value={i.baseline_risk} />
                              <ArrowRight className="h-3 w-3 text-[#A8B8D0]" />
                            </>
                          )}
                          <StatusBadge value={i.simulated_risk} />
                        </div>
                        {i.risk_escalated_by_delay && (
                          <p className="text-[11px] text-[#F6A43A] mt-0.5">Escalated by delay</p>
                        )}
                      </td>
                      <td className="p-3.5 text-[#A8B8D0]">
                        {i.effective_lead_time_days}d lead
                        {i.procurement_delay_days > 0 && (
                          <span className="text-[#F6A43A]"> (+{i.procurement_delay_days}d)</span>
                        )}
                        {i.stockout_before_delivery && (
                          <p className="text-[11px] text-[#F05A72]">
                            Out {i.uncovered_days}d early · short {i.projected_shortfall_units} {i.unit}
                          </p>
                        )}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>

        {/* Redistribution comparison */}
        <div className="rounded-2xl bg-[#10284A] border border-white/10 overflow-hidden">
          <div className="p-4 border-b border-white/10">
            <h2 className="text-base font-semibold">Recalculated redistribution recommendations</h2>
            <p className="text-[11px] text-[#A8B8D0] mt-0.5">
              Simulated proposals are previews only — they are never saved as real proposals and cannot
              be approved from this page.
            </p>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#061329]/70 border-b border-white/10 text-[#A8B8D0]">
                <tr>
                  <th className="p-3.5 font-medium">Change</th>
                  <th className="p-3.5 font-medium">Medicine</th>
                  <th className="p-3.5 font-medium">Source → Destination</th>
                  <th className="p-3.5 font-medium">Original qty</th>
                  <th className="p-3.5 font-medium">Simulated qty</th>
                  <th className="p-3.5 font-medium">Distance</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {!state || state.redistribution.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="p-6 text-center text-[#A8B8D0]">
                      No redistribution transfers are recommended.
                    </td>
                  </tr>
                ) : (
                  state.redistribution.map((t) => (
                    <tr
                      key={`${t.source_facility_id}-${t.destination_facility_id}-${t.medicine_id}`}
                      className={t.is_simulated ? "bg-[#F6A43A]/[0.04]" : ""}
                    >
                      <td className="p-3.5">
                        <span
                          className={`inline-flex px-2 py-0.5 rounded-full text-[11px] font-medium border uppercase ${CHANGE_STYLE[t.change]}`}
                        >
                          {t.change === "unchanged" ? "Original" : `Simulated · ${t.change}`}
                        </span>
                      </td>
                      <td className="p-3.5 text-[#F5F8FF]">{t.medicine_name}</td>
                      <td className="p-3.5 text-[#A8B8D0]">
                        {t.source_facility_name}{" "}
                        <ArrowRight className="inline h-3 w-3" /> {t.destination_facility_name}
                      </td>
                      <td className="p-3.5 text-[#A8B8D0]">
                        {t.baseline_quantity ?? "—"}
                      </td>
                      <td className="p-3.5 font-semibold text-[#F5F8FF]">
                        {t.simulated_quantity ?? "—"} {t.simulated_quantity != null && t.unit}
                      </td>
                      <td className="p-3.5 text-[#A8B8D0]">
                        {t.distance_km} km · ~{t.delivery_hours}h
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <ConfirmDialog
        open={resetOpen}
        title="Reset simulated dataset?"
        description="All simulated changes will be discarded and the simulation will match the original data again. Your real inventory is not affected either way."
        confirmLabel="Reset simulation"
        onConfirm={handleReset}
        onCancel={() => setResetOpen(false)}
      />
    </AppShell>
  );
}
