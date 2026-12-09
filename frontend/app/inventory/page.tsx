"use client";

import React, { useEffect, useState } from "react";
import {
  Edit3,
  History,
  Plus,
  Search,
  SlidersHorizontal,
  Trash2,
  X,
} from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { useToast } from "@/components/ui/ToastProvider";
import { useAuth } from "@/hooks/useAuth";
import { apiFetch } from "@/lib/api";
import {
  Facility,
  InventoryBatch,
  Medicine,
  StockMovement,
  Supplier,
} from "@/types";

export default function InventoryPage() {
  const { user } = useAuth();
  const { toast } = useToast();
  const [batches, setBatches] = useState<InventoryBatch[]>([]);
  const [facilities, setFacilities] = useState<Facility[]>([]);
  const [medicines, setMedicines] = useState<Medicine[]>([]);
  const [suppliers, setSuppliers] = useState<Supplier[]>([]);
  const [loading, setLoading] = useState(true);

  const [search, setSearch] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("All");
  const [facilityFilter, setFacilityFilter] = useState("All");
  const [statusFilter, setStatusFilter] = useState("All");

  // Modals
  const [formOpen, setFormOpen] = useState(false);
  const [editingBatch, setEditingBatch] = useState<InventoryBatch | null>(null);
  const [historyBatch, setHistoryBatch] = useState<InventoryBatch | null>(null);
  const [movements, setMovements] = useState<StockMovement[]>([]);
  const [deleteTarget, setDeleteTarget] = useState<InventoryBatch | null>(null);
  const [submitting, setSubmitting] = useState(false);

  // Form fields
  const [formFacId, setFormFacId] = useState("");
  const [formMedId, setFormMedId] = useState("");
  const [formSupId, setFormSupId] = useState("");
  const [formBatchNo, setFormBatchNo] = useState("");
  const [formQty, setFormQty] = useState("50");
  const [formMin, setFormMin] = useState("20");
  const [formAdc, setFormAdc] = useState("2.5");
  const [formMfg, setFormMfg] = useState("");
  const [formExp, setFormExp] = useState("");

  const loadAll = async () => {
    setLoading(true);
    try {
      const [bData, fData, mData, sData] = await Promise.all([
        apiFetch<InventoryBatch[]>("/inventory/batches"),
        apiFetch<Facility[]>("/inventory/facilities"),
        apiFetch<Medicine[]>("/inventory/medicines"),
        apiFetch<Supplier[]>("/inventory/suppliers"),
      ]);
      setBatches(bData);
      setFacilities(fData);
      setMedicines(mData);
      setSuppliers(sData);
    } catch (err) {
      toast({
        title: "Failed to load inventory",
        description: err instanceof Error ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const openAddModal = () => {
    setEditingBatch(null);
    const startFacilities = networkWide
      ? facilities
      : facilities.filter((f) => f.id === user?.facility_id);
    setFormFacId(startFacilities[0] ? String(startFacilities[0].id) : "");
    setFormMedId(medicines[0] ? String(medicines[0].id) : "");
    setFormSupId(suppliers[0] ? String(suppliers[0].id) : "");
    setFormBatchNo(`BATCH-${Math.floor(1000 + Math.random() * 9000)}`);
    setFormQty("50");
    setFormMin("20");
    setFormAdc("2.5");
    const today = new Date();
    const mfg = new Date(today.getTime() - 60 * 86400000)
      .toISOString()
      .slice(0, 10);
    const exp = new Date(today.getTime() + 180 * 86400000)
      .toISOString()
      .slice(0, 10);
    setFormMfg(mfg);
    setFormExp(exp);
    setFormOpen(true);
  };

  const openEditModal = (b: InventoryBatch) => {
    setEditingBatch(b);
    setFormFacId(String(b.facility_id));
    setFormMedId(String(b.medicine_id));
    setFormSupId(b.supplier_id ? String(b.supplier_id) : "");
    setFormBatchNo(b.batch_number);
    setFormQty(String(b.available_quantity));
    setFormMin(String(b.minimum_stock_threshold));
    setFormAdc(String(b.average_daily_consumption));
    setFormMfg(b.manufacturing_date);
    setFormExp(b.expiry_date);
    setFormOpen(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      if (editingBatch) {
        await apiFetch(`/inventory/batches/${editingBatch.id}`, {
          method: "PUT",
          body: JSON.stringify({
            batch_number: formBatchNo,
            available_quantity: Number(formQty),
            minimum_stock_threshold: Number(formMin),
            average_daily_consumption: Number(formAdc),
            manufacturing_date: formMfg,
            expiry_date: formExp,
            supplier_id: formSupId ? Number(formSupId) : null,
          }),
        });
        toast({
          title: "Batch updated",
          description: "Predictions and redistribution refreshed.",
          variant: "success",
        });
      } else {
        await apiFetch("/inventory/batches", {
          method: "POST",
          body: JSON.stringify({
            facility_id: Number(formFacId),
            medicine_id: Number(formMedId),
            supplier_id: formSupId ? Number(formSupId) : null,
            batch_number: formBatchNo,
            available_quantity: Number(formQty),
            minimum_stock_threshold: Number(formMin),
            average_daily_consumption: Number(formAdc),
            manufacturing_date: formMfg,
            expiry_date: formExp,
          }),
        });
        toast({
          title: "Batch created",
          description: "Inventory and AI predictions updated.",
          variant: "success",
        });
      }
      setFormOpen(false);
      await loadAll();
    } catch (err) {
      toast({
        title: "Save failed",
        description: err instanceof Error ? err.message : "Validation error",
        variant: "error",
      });
    } finally {
      setSubmitting(false);
    }
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    setSubmitting(true);
    try {
      await apiFetch(`/inventory/batches/${deleteTarget.id}`, {
        method: "DELETE",
      });
      toast({
        title: "Batch deleted",
        description: `${deleteTarget.batch_number} removed from inventory.`,
        variant: "success",
      });
      setDeleteTarget(null);
      await loadAll();
    } catch (err) {
      toast({
        title: "Delete failed",
        description: err instanceof Error ? err.message : "Permission denied",
        variant: "error",
      });
    } finally {
      setSubmitting(false);
    }
  };

  const openHistory = async (b: InventoryBatch) => {
    setHistoryBatch(b);
    try {
      const m = await apiFetch<StockMovement[]>(
        `/inventory/batches/${b.id}/history`
      );
      setMovements(m);
    } catch {
      setMovements([]);
    }
  };

  const categories = [
    "All",
    ...Array.from(new Set(batches.map((b) => b.category))),
  ];
  const statuses = [
    "All",
    "Critical",
    "Low Stock",
    "Expiring Soon",
    "Expired",
    "Healthy",
    "Surplus",
  ];

  const filtered = batches.filter((b) => {
    const q = search.toLowerCase().trim();
    const matchSearch =
      !q ||
      b.medicine_name.toLowerCase().includes(q) ||
      b.batch_number.toLowerCase().includes(q) ||
      b.medicine_sku.toLowerCase().includes(q);
    const matchCat = categoryFilter === "All" || b.category === categoryFilter;
    const matchFac =
      facilityFilter === "All" || String(b.facility_id) === facilityFilter;
    const matchStatus =
      statusFilter === "All" || b.inventory_status === statusFilter;
    return matchSearch && matchCat && matchFac && matchStatus;
  });

  const canDelete = user?.role === "admin" || user?.role === "inventory_manager";
  const networkWide = canDelete;
  // Facility staff may only modify inventory of their own facility (enforced by the API too).
  const canModify = (b: InventoryBatch) =>
    networkWide || (user?.facility_id != null && user.facility_id === b.facility_id);
  const writableFacilities = networkWide
    ? facilities
    : facilities.filter((f) => f.id === user?.facility_id);

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold">
              Batch-Aware Inventory Management
            </h1>
            <p className="text-sm text-[#A8B8D0] mt-0.5">
              Track medicine stock across facilities by batch number, expiry,
              and consumption velocity.
            </p>
          </div>
          <button
            onClick={openAddModal}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-[#3289F6] hover:bg-[#2574db] text-xs font-semibold text-white transition"
          >
            <Plus className="h-4 w-4" />
            Add Medicine Batch
          </button>
        </div>

        {/* Filters */}
        <div className="rounded-2xl bg-[#10284A] border border-white/10 p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          <div className="relative">
            <Search className="h-4 w-4 text-[#A8B8D0] absolute left-3 top-2.5" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search medicine, SKU, batch..."
              className="w-full pl-9 pr-3 py-2 rounded-xl bg-[#142E52] border border-white/10 text-xs text-[#F5F8FF] focus:outline-none focus:border-[#3289F6]"
            />
          </div>

          <select
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            className="px-3 py-2 rounded-xl bg-[#142E52] border border-white/10 text-xs text-[#F5F8FF] focus:outline-none focus:border-[#3289F6]"
          >
            {categories.map((c) => (
              <option key={c} value={c}>
                Category: {c}
              </option>
            ))}
          </select>

          <select
            value={facilityFilter}
            onChange={(e) => setFacilityFilter(e.target.value)}
            className="px-3 py-2 rounded-xl bg-[#142E52] border border-white/10 text-xs text-[#F5F8FF] focus:outline-none focus:border-[#3289F6]"
          >
            <option value="All">Facility: All Facilities</option>
            {facilities.map((f) => (
              <option key={f.id} value={String(f.id)}>
                {f.name}
              </option>
            ))}
          </select>

          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-3 py-2 rounded-xl bg-[#142E52] border border-white/10 text-xs text-[#F5F8FF] focus:outline-none focus:border-[#3289F6]"
          >
            {statuses.map((s) => (
              <option key={s} value={s}>
                Status: {s}
              </option>
            ))}
          </select>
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
                  <th className="p-3.5 font-medium">Available</th>
                  <th className="p-3.5 font-medium">Min Threshold</th>
                  <th className="p-3.5 font-medium">Daily Use</th>
                  <th className="p-3.5 font-medium">Expiry Date</th>
                  <th className="p-3.5 font-medium">Status</th>
                  <th className="p-3.5 font-medium text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {loading ? (
                  <tr>
                    <td colSpan={9} className="p-8 text-center text-[#A8B8D0]">
                      Loading inventory batches...
                    </td>
                  </tr>
                ) : filtered.length === 0 ? (
                  <tr>
                    <td colSpan={9} className="p-8 text-center text-[#A8B8D0]">
                      <SlidersHorizontal className="h-6 w-6 mx-auto mb-2 opacity-50" />
                      No inventory batches match your filters.
                    </td>
                  </tr>
                ) : (
                  filtered.map((b) => (
                    <tr key={b.id} className="hover:bg-[#142E52]/50">
                      <td className="p-3.5">
                        <p className="font-semibold text-[#F5F8FF]">
                          {b.medicine_name}
                        </p>
                        <p className="text-[11px] text-[#A8B8D0]">
                          {b.medicine_sku} · {b.category}
                        </p>
                      </td>
                      <td className="p-3.5 font-mono text-[#39C9E8]">
                        {b.batch_number}
                      </td>
                      <td className="p-3.5 text-[#A8B8D0]">
                        {b.facility_code}
                      </td>
                      <td className="p-3.5 font-semibold text-white">
                        {b.available_quantity} {b.unit}
                      </td>
                      <td className="p-3.5 text-[#A8B8D0]">
                        {b.minimum_stock_threshold}
                      </td>
                      <td className="p-3.5 text-[#A8B8D0]">
                        {b.average_daily_consumption}/day
                      </td>
                      <td className="p-3.5">
                        <p className="text-[#F5F8FF]">{b.expiry_date}</p>
                        <p className="text-[11px] text-[#A8B8D0]">
                          {b.days_until_expiry < 0
                            ? `${Math.abs(b.days_until_expiry)}d ago`
                            : `${b.days_until_expiry}d left`}
                        </p>
                      </td>
                      <td className="p-3.5">
                        <StatusBadge value={b.inventory_status} />
                      </td>
                      <td className="p-3.5 text-right">
                        <div className="inline-flex items-center gap-1.5">
                          <button
                            onClick={() => openHistory(b)}
                            className="p-1.5 rounded-lg bg-[#142E52] hover:bg-[#1e3f6e] text-[#A8B8D0] hover:text-white"
                            title="Stock History"
                          >
                            <History className="h-3.5 w-3.5" />
                          </button>
                          {canModify(b) && (
                            <button
                              onClick={() => openEditModal(b)}
                              className="p-1.5 rounded-lg bg-[#142E52] hover:bg-[#1e3f6e] text-[#39C9E8]"
                              title="Edit / Update Stock"
                            >
                              <Edit3 className="h-3.5 w-3.5" />
                            </button>
                          )}
                          {canDelete && (
                            <button
                              onClick={() => setDeleteTarget(b)}
                              className="p-1.5 rounded-lg bg-[#142E52] hover:bg-[#F05A72]/20 text-[#F05A72]"
                              title="Delete Batch"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {/* Add / Edit Modal */}
      {formOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/65 backdrop-blur-sm p-4">
          <div className="w-full max-w-lg rounded-2xl bg-[#10284A] border border-[#3289F6]/30 p-6 shadow-2xl">
            <div className="flex items-center justify-between pb-3 border-b border-white/10">
              <h2 className="text-lg font-semibold">
                {editingBatch ? "Edit Medicine Batch" : "Add Medicine Batch"}
              </h2>
              <button
                onClick={() => setFormOpen(false)}
                className="text-[#A8B8D0] hover:text-white"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <form onSubmit={handleSave} className="mt-4 space-y-3 text-xs">
              {!editingBatch && (
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-[#A8B8D0] mb-1">Facility</label>
                    <select
                      value={formFacId}
                      onChange={(e) => setFormFacId(e.target.value)}
                      required
                      className="w-full px-3 py-2 rounded-xl bg-[#142E52] border border-white/10 text-[#F5F8FF]"
                    >
                      {writableFacilities.map((f) => (
                        <option key={f.id} value={f.id}>
                          {f.name}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block text-[#A8B8D0] mb-1">Medicine</label>
                    <select
                      value={formMedId}
                      onChange={(e) => setFormMedId(e.target.value)}
                      required
                      className="w-full px-3 py-2 rounded-xl bg-[#142E52] border border-white/10 text-[#F5F8FF]"
                    >
                      {medicines.map((m) => (
                        <option key={m.id} value={m.id}>
                          {m.name}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>
              )}

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-[#A8B8D0] mb-1">
                    Batch Number
                  </label>
                  <input
                    type="text"
                    required
                    value={formBatchNo}
                    onChange={(e) => setFormBatchNo(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-[#142E52] border border-white/10 text-[#F5F8FF]"
                  />
                </div>
                <div>
                  <label className="block text-[#A8B8D0] mb-1">Supplier</label>
                  <select
                    value={formSupId}
                    onChange={(e) => setFormSupId(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-[#142E52] border border-white/10 text-[#F5F8FF]"
                  >
                    {suppliers.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-3 gap-3">
                <div>
                  <label className="block text-[#A8B8D0] mb-1">
                    Available Qty
                  </label>
                  <input
                    type="number"
                    min={0}
                    required
                    value={formQty}
                    onChange={(e) => setFormQty(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-[#142E52] border border-white/10 text-[#F5F8FF]"
                  />
                </div>
                <div>
                  <label className="block text-[#A8B8D0] mb-1">
                    Min Threshold
                  </label>
                  <input
                    type="number"
                    min={0}
                    required
                    value={formMin}
                    onChange={(e) => setFormMin(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-[#142E52] border border-white/10 text-[#F5F8FF]"
                  />
                </div>
                <div>
                  <label className="block text-[#A8B8D0] mb-1">
                    Daily Use
                  </label>
                  <input
                    type="number"
                    min={0}
                    step="0.1"
                    required
                    value={formAdc}
                    onChange={(e) => setFormAdc(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-[#142E52] border border-white/10 text-[#F5F8FF]"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-[#A8B8D0] mb-1">
                    Manufacturing Date
                  </label>
                  <input
                    type="date"
                    required
                    value={formMfg}
                    onChange={(e) => setFormMfg(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-[#142E52] border border-white/10 text-[#F5F8FF]"
                  />
                </div>
                <div>
                  <label className="block text-[#A8B8D0] mb-1">
                    Expiry Date
                  </label>
                  <input
                    type="date"
                    required
                    value={formExp}
                    onChange={(e) => setFormExp(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-[#142E52] border border-white/10 text-[#F5F8FF]"
                  />
                </div>
              </div>

              <div className="pt-3 flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setFormOpen(false)}
                  className="px-4 py-2 rounded-xl bg-[#142E52] text-[#A8B8D0]"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="px-4 py-2 rounded-xl bg-[#3289F6] text-white font-semibold"
                >
                  {submitting ? "Saving..." : "Save Batch"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Stock History Modal */}
      {historyBatch && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/65 backdrop-blur-sm p-4">
          <div className="w-full max-w-lg rounded-2xl bg-[#10284A] border border-[#3289F6]/30 p-6 shadow-2xl">
            <div className="flex items-center justify-between pb-3 border-b border-white/10">
              <div>
                <h2 className="text-base font-semibold">
                  Stock Movement History
                </h2>
                <p className="text-xs text-[#A8B8D0]">
                  {historyBatch.medicine_name} · Batch {historyBatch.batch_number}
                </p>
              </div>
              <button
                onClick={() => setHistoryBatch(null)}
                className="text-[#A8B8D0] hover:text-white"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="mt-4 max-h-72 overflow-y-auto space-y-2">
              {movements.length === 0 ? (
                <p className="text-xs text-[#A8B8D0] text-center py-6">
                  No stock movements recorded.
                </p>
              ) : (
                movements.map((m) => (
                  <div
                    key={m.id}
                    className="p-3 rounded-xl bg-[#142E52] border border-white/5 flex items-center justify-between text-xs"
                  >
                    <div>
                      <p className="font-semibold capitalize">
                        {m.movement_type.replace("_", " ")}
                      </p>
                      <p className="text-[11px] text-[#A8B8D0]">{m.notes}</p>
                    </div>
                    <div className="text-right">
                      <p
                        className={`font-bold ${
                          m.change_amount >= 0
                            ? "text-[#19D69A]"
                            : "text-[#F05A72]"
                        }`}
                      >
                        {m.change_amount >= 0
                          ? `+${m.change_amount}`
                          : m.change_amount}
                      </p>
                      <p className="text-[11px] text-[#A8B8D0]">
                        {m.previous_quantity} &rarr; {m.new_quantity}
                      </p>
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Inventory Batch"
        description={`Are you sure you want to delete batch ${deleteTarget?.batch_number} (${deleteTarget?.medicine_name})? This will recalculate network predictions.`}
        confirmLabel="Delete Batch"
        variant="danger"
        loading={submitting}
        onConfirm={handleDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </AppShell>
  );
}
