"use client";

import React, { useEffect, useState } from "react";
import {
  ArrowLeftRight,
  Check,
  CheckCircle2,
  Clock,
  MapPin,
  X,
} from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { useToast } from "@/components/ui/ToastProvider";
import { useAuth } from "@/hooks/useAuth";
import { apiFetch } from "@/lib/api";
import { RedistributionProposal } from "@/types";

export default function RedistributionPage() {
  const { user } = useAuth();
  const { toast } = useToast();
  const [proposals, setProposals] = useState<RedistributionProposal[]>([]);
  const [statusFilter, setStatusFilter] = useState("All");
  const [loading, setLoading] = useState(true);
  const [pendingAction, setPendingAction] = useState<{
    proposal: RedistributionProposal;
    action: "approve" | "reject" | "complete";
  } | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const loadData = async () => {
    setLoading(true);
    try {
      const data = await apiFetch<RedistributionProposal[]>(
        "/intelligence/redistribution"
      );
      setProposals(data);
    } catch (err) {
      toast({
        title: "Failed to load proposals",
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
        `/intelligence/redistribution/${pendingAction.proposal.id}/action`,
        {
          method: "POST",
          body: JSON.stringify({ action: pendingAction.action }),
        }
      );
      toast({
        title: `Proposal ${pendingAction.action}d`,
        description: `${pendingAction.proposal.proposal_code} updated (simulated workflow state).`,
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
  const filtered = proposals.filter(
    (p) => statusFilter === "All" || p.status === statusFilter.toLowerCase()
  );

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold">
              Smart Resource Redistribution
            </h1>
            <p className="text-sm text-[#A8B8D0] mt-0.5">
              Matches shortage-risk facilities with safe, non-expired surplus
              inventory while protecting source safety thresholds.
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

        {loading ? (
          <div className="grid gap-4">
            {[...Array(3)].map((_, i) => (
              <div
                key={i}
                className="h-36 rounded-2xl bg-[#10284A] animate-pulse"
              />
            ))}
          </div>
        ) : filtered.length === 0 ? (
          <div className="rounded-2xl bg-[#10284A] border border-white/10 p-10 text-center text-sm text-[#A8B8D0]">
            <ArrowLeftRight className="h-7 w-7 mx-auto mb-2 opacity-50" />
            No redistribution proposals in this status.
          </div>
        ) : (
          <div className="grid gap-4">
            {filtered.map((prop) => (
              <div
                key={prop.id}
                className="rounded-2xl bg-[#10284A] border border-white/10 p-5 flex flex-col lg:flex-row lg:items-center justify-between gap-4"
              >
                <div className="space-y-2 flex-1">
                  <div className="flex flex-wrap items-center gap-2.5">
                    <span className="font-mono text-xs font-bold text-[#39C9E8]">
                      {prop.proposal_code}
                    </span>
                    <StatusBadge value={prop.status} />
                    <StatusBadge value={prop.risk_addressed} />
                  </div>

                  <h3 className="text-base font-semibold text-[#F5F8FF]">
                    {prop.medicine_name} —{" "}
                    <span className="text-[#19D69A]">
                      {prop.suggested_quantity} {prop.medicine_unit}
                    </span>
                  </h3>

                  <div className="flex flex-wrap items-center gap-4 text-xs text-[#A8B8D0]">
                    <span>
                      <strong className="text-[#F5F8FF]">From:</strong>{" "}
                      {prop.source_facility_name}
                    </span>
                    <span>&rarr;</span>
                    <span>
                      <strong className="text-[#F5F8FF]">To:</strong>{" "}
                      {prop.destination_facility_name}
                    </span>
                  </div>

                  <div className="flex flex-wrap items-center gap-4 text-[11px] text-[#A8B8D0]">
                    <span className="inline-flex items-center gap-1">
                      <MapPin className="h-3.5 w-3.5 text-[#39C9E8]" />
                      {prop.estimated_distance_km} km
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <Clock className="h-3.5 w-3.5 text-[#39C9E8]" />
                      ~{prop.estimated_delivery_hours}h transit
                    </span>
                    {prop.batch_number && (
                      <span>
                        Batch: <strong className="text-white">{prop.batch_number}</strong>{" "}
                        (Exp: {prop.batch_expiry_date})
                      </span>
                    )}
                  </div>

                  <p className="text-xs text-[#A8B8D0] bg-[#142E52] p-3 rounded-xl border border-white/5">
                    {prop.reason}
                  </p>
                </div>

                {canReview && (
                  <div className="flex sm:flex-row lg:flex-col gap-2 shrink-0">
                    {prop.status === "pending" && (
                      <>
                        <button
                          onClick={() =>
                            setPendingAction({ proposal: prop, action: "approve" })
                          }
                          className="inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-xl bg-[#19D69A]/15 hover:bg-[#19D69A]/25 border border-[#19D69A]/40 text-xs font-semibold text-[#19D69A]"
                        >
                          <Check className="h-3.5 w-3.5" />
                          Approve
                        </button>
                        <button
                          onClick={() =>
                            setPendingAction({ proposal: prop, action: "reject" })
                          }
                          className="inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-xl bg-[#F05A72]/15 hover:bg-[#F05A72]/25 border border-[#F05A72]/40 text-xs font-semibold text-[#F05A72]"
                        >
                          <X className="h-3.5 w-3.5" />
                          Reject
                        </button>
                      </>
                    )}
                    {prop.status === "approved" && (
                      <button
                        onClick={() =>
                          setPendingAction({ proposal: prop, action: "complete" })
                        }
                        className="inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-xl bg-[#3289F6]/20 hover:bg-[#3289F6]/30 border border-[#3289F6]/40 text-xs font-semibold text-[#39C9E8]"
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        Mark Completed
                      </button>
                    )}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      <ConfirmDialog
        open={Boolean(pendingAction)}
        title={`Confirm ${pendingAction?.action?.toUpperCase()} Proposal`}
        description={`Update simulated proposal ${pendingAction?.proposal.proposal_code} (${pendingAction?.proposal.suggested_quantity} ${pendingAction?.proposal.medicine_unit} of ${pendingAction?.proposal.medicine_name})? This is a simulated workflow state and does not initiate physical transport.`}
        confirmLabel={`Confirm ${pendingAction?.action || ""}`}
        variant={pendingAction?.action === "reject" ? "danger" : "primary"}
        loading={submitting}
        onConfirm={executeAction}
        onCancel={() => setPendingAction(null)}
      />
    </AppShell>
  );
}
