"use client";

import React, { useEffect, useState } from "react";
import { Check, ShoppingCart, X } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { useToast } from "@/components/ui/ToastProvider";
import { useAuth } from "@/hooks/useAuth";
import { apiFetch } from "@/lib/api";
import { ProcurementOrder } from "@/types";

export default function ProcurementPage() {
  const { user } = useAuth();
  const { toast } = useToast();
  const [orders, setOrders] = useState<ProcurementOrder[]>([]);
  const [statusFilter, setStatusFilter] = useState("All");
  const [loading, setLoading] = useState(true);
  const [pendingAction, setPendingAction] = useState<{
    order: ProcurementOrder;
    action: "approve" | "reject" | "complete";
  } | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const loadData = async () => {
    setLoading(true);
    try {
      const data = await apiFetch<ProcurementOrder[]>(
        "/intelligence/procurement"
      );
      setOrders(data);
    } catch (err) {
      toast({
        title: "Failed to load procurement recommendations",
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

  const executeAction = async () => {
    if (!pendingAction) return;
    setSubmitting(true);
    try {
      await apiFetch(
        `/intelligence/procurement/${pendingAction.order.id}/action`,
        {
          method: "POST",
          body: JSON.stringify({ action: pendingAction.action }),
        }
      );
      toast({
        title: `Procurement ${pendingAction.action}d`,
        description: `${pendingAction.order.order_code} updated (simulated order).`,
        variant: "success",
      });
      setPendingAction(null);
      await loadData();
    } catch (err) {
      toast({
        title: "Action failed",
        description: err instanceof Error ? err.message : "Permission denied",
        variant: "error",
      });
    } finally {
      setSubmitting(false);
    }
  };

  const canReview = user?.role === "admin" || user?.role === "inventory_manager";
  const filtered = orders.filter(
    (o) => statusFilter === "All" || o.status === statusFilter.toLowerCase()
  );

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold">
              Intelligent Procurement Planning
            </h1>
            <p className="text-sm text-[#A8B8D0] mt-0.5">
              Reorder recommendations calculated from 30-day forecasted demand,
              safety stock, supplier lead times, and incoming transfers.
            </p>
          </div>
          {!canReview && (
            <span className="px-3 py-1.5 rounded-xl bg-[#10284A] border border-white/10 text-xs text-[#A8B8D0]">
              View-only mode (Manager/Admin required to approve)
            </span>
          )}
        </div>

        <div className="flex flex-wrap gap-2">
          {["All", "Pending", "Approved", "Rejected", "Completed"].map((s) => (
            <button
              key={s}
              onClick={() => setStatusFilter(s)}
              className={`px-3 py-1.5 rounded-xl text-xs font-medium border transition ${
                statusFilter === s
                  ? "bg-[#3289F6] border-[#3289F6] text-white"
                  : "bg-[#10284A] border-white/10 text-[#A8B8D0] hover:text-white"
              }`}
            >
              {s}
            </button>
          ))}
        </div>

        <div className="rounded-2xl bg-[#10284A] border border-white/10 overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#061329]/70 border-b border-white/10 text-[#A8B8D0]">
                <tr>
                  <th className="p-3.5 font-medium">Order Code</th>
                  <th className="p-3.5 font-medium">Medicine</th>
                  <th className="p-3.5 font-medium">Facility</th>
                  <th className="p-3.5 font-medium">Current / 30d Demand</th>
                  <th className="p-3.5 font-medium">Suggested Qty</th>
                  <th className="p-3.5 font-medium">Supplier &amp; Lead Time</th>
                  <th className="p-3.5 font-medium">Est. Cost</th>
                  <th className="p-3.5 font-medium">Priority</th>
                  <th className="p-3.5 font-medium">Status</th>
                  {canReview && (
                    <th className="p-3.5 font-medium text-right">Actions</th>
                  )}
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {loading ? (
                  <tr>
                    <td colSpan={10} className="p-8 text-center text-[#A8B8D0]">
                      Loading procurement recommendations...
                    </td>
                  </tr>
                ) : filtered.length === 0 ? (
                  <tr>
                    <td colSpan={10} className="p-8 text-center text-[#A8B8D0]">
                      <ShoppingCart className="h-6 w-6 mx-auto mb-2 opacity-50" />
                      No procurement proposals in this status.
                    </td>
                  </tr>
                ) : (
                  filtered.map((o) => (
                    <tr key={o.id} className="hover:bg-[#142E52]/50">
                      <td className="p-3.5 font-mono text-[#39C9E8]">
                        {o.order_code}
                      </td>
                      <td className="p-3.5 font-semibold text-[#F5F8FF]">
                        {o.medicine_name}
                      </td>
                      <td className="p-3.5 text-[#A8B8D0]">
                        {o.facility_name}
                      </td>
                      <td className="p-3.5 text-[#A8B8D0]">
                        {o.current_stock} / {Math.round(o.forecasted_demand)}{" "}
                        {o.medicine_unit}
                      </td>
                      <td className="p-3.5 font-bold text-[#19D69A]">
                        {o.suggested_quantity} {o.medicine_unit}
                      </td>
                      <td className="p-3.5 text-[#A8B8D0]">
                        {o.supplier_name || "Default"} (
                        {o.estimated_lead_time_days}d)
                      </td>
                      <td className="p-3.5 font-semibold">
                        ${o.estimated_cost.toLocaleString()}
                      </td>
                      <td className="p-3.5">
                        <StatusBadge value={o.priority} />
                      </td>
                      <td className="p-3.5">
                        <StatusBadge value={o.status} />
                      </td>
                      {canReview && (
                        <td className="p-3.5 text-right">
                          {o.status === "pending" && (
                            <div className="inline-flex gap-1.5">
                              <button
                                onClick={() =>
                                  setPendingAction({ order: o, action: "approve" })
                                }
                                className="p-1.5 rounded-lg bg-[#19D69A]/15 hover:bg-[#19D69A]/25 text-[#19D69A]"
                                title="Approve Simulated Order"
                              >
                                <Check className="h-3.5 w-3.5" />
                              </button>
                              <button
                                onClick={() =>
                                  setPendingAction({ order: o, action: "reject" })
                                }
                                className="p-1.5 rounded-lg bg-[#F05A72]/15 hover:bg-[#F05A72]/25 text-[#F05A72]"
                                title="Reject"
                              >
                                <X className="h-3.5 w-3.5" />
                              </button>
                            </div>
                          )}
                        </td>
                      )}
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <ConfirmDialog
        open={Boolean(pendingAction)}
        title={`Confirm ${pendingAction?.action?.toUpperCase()} Purchase Proposal`}
        description={`Confirm simulated procurement order ${pendingAction?.order.order_code} for ${pendingAction?.order.suggested_quantity} ${pendingAction?.order.medicine_unit} of ${pendingAction?.order.medicine_name}? No real purchase is executed.`}
        confirmLabel={`Confirm ${pendingAction?.action || ""}`}
        variant={pendingAction?.action === "reject" ? "danger" : "primary"}
        loading={submitting}
        onConfirm={executeAction}
        onCancel={() => setPendingAction(null)}
      />
    </AppShell>
  );
}
