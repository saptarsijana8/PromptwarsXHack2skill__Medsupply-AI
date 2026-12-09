"use client";

import React, { useEffect, useState } from "react";
import { Building2, Info, RotateCcw, Save, Shield, UserCheck } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { useToast } from "@/components/ui/ToastProvider";
import { useAuth } from "@/hooks/useAuth";
import { apiFetch } from "@/lib/api";
import { Facility, User } from "@/types";

export default function SettingsPage() {
  const { user, refreshUser } = useAuth();
  const { toast } = useToast();
  const [fullName, setFullName] = useState("");
  const [facilityId, setFacilityId] = useState<string>("");
  const [prefs, setPrefs] = useState<Record<string, boolean>>({
    stockout_alerts: true,
    expiry_alerts: true,
    redistribution_updates: true,
    procurement_updates: true,
  });
  const [facilities, setFacilities] = useState<Facility[]>([]);
  const [allUsers, setAllUsers] = useState<User[]>([]);
  const [appInfo, setAppInfo] = useState<{
    name: string;
    version: string;
    ai_mode: string;
    disclaimer: string;
  } | null>(null);
  const [resetOpen, setResetOpen] = useState(false);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (user) {
      setFullName(user.full_name);
      setFacilityId(user.facility_id ? String(user.facility_id) : "");
      if (user.notification_preferences) {
        setPrefs(user.notification_preferences);
      }
    }
  }, [user]);

  useEffect(() => {
    apiFetch<Facility[]>("/inventory/facilities").then(setFacilities).catch(() => {});
    apiFetch<{
      name: string;
      version: string;
      ai_mode: string;
      disclaimer: string;
    }>("/settings/app-info")
      .then(setAppInfo)
      .catch(() => {});

    if (user?.role === "admin") {
      apiFetch<User[]>("/settings/users").then(setAllUsers).catch(() => {});
    }
  }, [user]);

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await apiFetch("/auth/profile", {
        method: "PUT",
        body: JSON.stringify({
          full_name: fullName,
          facility_id: facilityId ? Number(facilityId) : null,
          notification_preferences: prefs,
        }),
      });
      await refreshUser();
      toast({
        title: "Profile updated",
        description: "Your settings and notification preferences were saved.",
        variant: "success",
      });
    } catch (err) {
      toast({
        title: "Update failed",
        description: err instanceof Error ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setSaving(false);
    }
  };

  const handleRoleChange = async (userId: number, newRole: string) => {
    try {
      const updated = await apiFetch<User>(`/settings/users/${userId}`, {
        method: "PATCH",
        body: JSON.stringify({ role: newRole }),
      });
      setAllUsers((prev) => prev.map((u) => (u.id === userId ? updated : u)));
      toast({
        title: "User role updated",
        description: `${updated.full_name} is now ${newRole}.`,
        variant: "success",
      });
    } catch (err) {
      toast({
        title: "Role update failed",
        description: err instanceof Error ? err.message : "Error",
        variant: "error",
      });
    }
  };

  const handleResetDemo = async () => {
    setSaving(true);
    try {
      await apiFetch("/settings/reset-demo", { method: "POST" });
      setResetOpen(false);
      toast({
        title: "Demo dataset reset",
        description: "Restored initial 5 facilities, 10 medicines, and 75-day history.",
        variant: "success",
      });
    } catch (err) {
      toast({
        title: "Reset failed",
        description: err instanceof Error ? err.message : "Admin required",
        variant: "error",
      });
    } finally {
      setSaving(false);
    }
  };

  return (
    <AppShell>
      <div className="space-y-6 max-w-5xl">
        <div>
          <h1 className="text-2xl font-bold">Settings &amp; Administration</h1>
          <p className="text-sm text-[#A8B8D0] mt-0.5">
            Manage your profile, notification preferences, facility network, and
            role permissions.
          </p>
        </div>

        <div className="grid lg:grid-cols-12 gap-6">
          {/* User Profile & Notification Preferences */}
          <form
            onSubmit={handleSaveProfile}
            className="lg:col-span-7 rounded-2xl bg-[#10284A] border border-white/10 p-6 space-y-5"
          >
            <div className="flex items-center gap-2">
              <UserCheck className="h-4 w-4 text-[#39C9E8]" />
              <h2 className="text-base font-semibold">User Profile</h2>
            </div>

            <div className="grid sm:grid-cols-2 gap-4 text-xs">
              <div>
                <label className="block text-[#A8B8D0] mb-1">Full Name</label>
                <input
                  type="text"
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  className="w-full px-3 py-2.5 rounded-xl bg-[#142E52] border border-white/10 text-[#F5F8FF]"
                />
              </div>
              <div>
                <label className="block text-[#A8B8D0] mb-1">
                  Assigned Facility
                </label>
                <select
                  value={facilityId}
                  onChange={(e) => setFacilityId(e.target.value)}
                  disabled={user?.role !== "admin"}
                  title={
                    user?.role !== "admin"
                      ? "Only an administrator can change your facility assignment"
                      : undefined
                  }
                  className="w-full px-3 py-2.5 rounded-xl bg-[#142E52] border border-white/10 text-[#F5F8FF] disabled:opacity-60"
                >
                  {facilities.map((f) => (
                    <option key={f.id} value={String(f.id)}>
                      {f.name}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="pt-2 border-t border-white/10 space-y-2.5">
              <p className="text-xs font-semibold text-[#F5F8FF]">
                Notification Preferences
              </p>
              {Object.entries(prefs).map(([key, val]) => (
                <label
                  key={key}
                  className="flex items-center justify-between p-2.5 rounded-xl bg-[#142E52] border border-white/5 text-xs cursor-pointer"
                >
                  <span className="capitalize text-[#A8B8D0]">
                    {key.replaceAll("_", " ")}
                  </span>
                  <input
                    type="checkbox"
                    checked={val}
                    onChange={(e) =>
                      setPrefs((prev) => ({ ...prev, [key]: e.target.checked }))
                    }
                    className="h-4 w-4 accent-[#3289F6]"
                  />
                </label>
              ))}
            </div>

            <button
              type="submit"
              disabled={saving}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-[#3289F6] hover:bg-[#2574db] text-xs font-semibold text-white transition"
            >
              <Save className="h-3.5 w-3.5" />
              {saving ? "Saving..." : "Save Preferences"}
            </button>
          </form>

          {/* App Info & Demo Reset */}
          <div className="lg:col-span-5 space-y-6">
            <div className="rounded-2xl bg-[#10284A] border border-white/10 p-6 space-y-3">
              <div className="flex items-center gap-2">
                <Info className="h-4 w-4 text-[#39C9E8]" />
                <h2 className="text-base font-semibold">
                  Application Information
                </h2>
              </div>
              {appInfo && (
                <div className="space-y-2 text-xs text-[#A8B8D0]">
                  <p>
                    <strong className="text-[#F5F8FF]">Platform:</strong>{" "}
                    {appInfo.name} v{appInfo.version}
                  </p>
                  <p>
                    <strong className="text-[#F5F8FF]">AI Engine:</strong>{" "}
                    {appInfo.ai_mode}
                  </p>
                  <p className="p-3 rounded-xl bg-[#142E52] border border-white/5 leading-relaxed">
                    {appInfo.disclaimer}
                  </p>
                </div>
              )}

              {user?.role === "admin" && (
                <div className="pt-3 border-t border-white/10">
                  <button
                    onClick={() => setResetOpen(true)}
                    className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-[#F05A72]/15 hover:bg-[#F05A72]/25 border border-[#F05A72]/35 text-xs font-semibold text-[#F05A72] transition"
                  >
                    <RotateCcw className="h-3.5 w-3.5" />
                    Reset Demonstration Dataset
                  </button>
                </div>
              )}
            </div>

            <div className="rounded-2xl bg-[#10284A] border border-white/10 p-6 space-y-3">
              <div className="flex items-center gap-2">
                <Building2 className="h-4 w-4 text-[#19D69A]" />
                <h2 className="text-base font-semibold">
                  Connected Facilities ({facilities.length})
                </h2>
              </div>
              <div className="space-y-2 max-h-56 overflow-y-auto">
                {facilities.map((f) => (
                  <div
                    key={f.id}
                    className="p-2.5 rounded-xl bg-[#142E52] border border-white/5 text-xs"
                  >
                    <p className="font-semibold text-[#F5F8FF]">{f.name}</p>
                    <p className="text-[11px] text-[#A8B8D0]">
                      {f.city}, {f.state} · {f.facility_type}
                    </p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>

        {/* Admin User Role Management */}
        {user?.role === "admin" && (
          <div className="rounded-2xl bg-[#10284A] border border-white/10 p-6 space-y-4">
            <div className="flex items-center gap-2">
              <Shield className="h-4 w-4 text-[#39C9E8]" />
              <h2 className="text-base font-semibold">
                User Role Management (Administrator)
              </h2>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-white/10 text-[#A8B8D0]">
                  <tr>
                    <th className="pb-2.5">Name</th>
                    <th className="pb-2.5">Email</th>
                    <th className="pb-2.5">Facility</th>
                    <th className="pb-2.5">Role</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5">
                  {allUsers.map((u) => (
                    <tr key={u.id}>
                      <td className="py-3 font-semibold">{u.full_name}</td>
                      <td className="py-3 text-[#A8B8D0]">{u.email}</td>
                      <td className="py-3 text-[#A8B8D0]">
                        {u.facility_name || "Network"}
                      </td>
                      <td className="py-3">
                        <select
                          value={u.role}
                          onChange={(e) => handleRoleChange(u.id, e.target.value)}
                          className="px-2.5 py-1.5 rounded-lg bg-[#142E52] border border-white/10 text-xs text-[#F5F8FF]"
                        >
                          <option value="admin">admin</option>
                          <option value="inventory_manager">
                            inventory_manager
                          </option>
                          <option value="facility_staff">facility_staff</option>
                        </select>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>

      <ConfirmDialog
        open={resetOpen}
        title="Reset Demonstration Dataset"
        description="This will restore all 5 facilities, 10 medicines, 31 batches, and 75-day consumption history to their initial demonstration state. Continue?"
        confirmLabel="Reset Demo Data"
        variant="danger"
        loading={saving}
        onConfirm={handleResetDemo}
        onCancel={() => setResetOpen(false)}
      />
    </AppShell>
  );
}
