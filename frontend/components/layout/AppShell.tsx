"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  ArrowLeftRight,
  Bell,
  Box,
  BrainCircuit,
  CalendarClock,
  FileBarChart2,
  FlaskConical,
  LayoutDashboard,
  LogOut,
  Menu,
  Settings,
  ShieldAlert,
  ShoppingCart,
  TrendingDown,
  X,
} from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { apiFetch } from "@/lib/api";
import { NotificationItem } from "@/types";

const NAV_ITEMS = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { href: "/inventory", label: "Inventory", icon: Box },
  { href: "/predictions", label: "Stockout AI", icon: TrendingDown },
  { href: "/expiry", label: "Expiry Watch", icon: CalendarClock },
  { href: "/redistribution", label: "Redistribution", icon: ArrowLeftRight },
  { href: "/procurement", label: "Procurement", icon: ShoppingCart },
  { href: "/simulation", label: "Simulation", icon: FlaskConical },
  { href: "/ai-insights", label: "AI Insights", icon: BrainCircuit },
  { href: "/reports", label: "Reports", icon: FileBarChart2 },
  { href: "/settings", label: "Settings", icon: Settings },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user, loading, logout } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);

  useEffect(() => {
    if (!loading && !user) {
      router.replace("/login");
    }
  }, [loading, user, router]);

  useEffect(() => {
    if (user) {
      apiFetch<NotificationItem[]>("/settings/notifications")
        .then(setNotifications)
        .catch(() => {});
    }
  }, [user, pathname]);

  if (loading || !user) {
    return (
      <div className="min-h-screen bg-[#07152F] flex items-center justify-center">
        <div className="flex flex-col items-center gap-3">
          <Activity className="h-8 w-8 text-[#3289F6] animate-pulse" />
          <p className="text-sm text-[#A8B8D0]">Loading MedSupply AI...</p>
        </div>
      </div>
    );
  }

  const unreadCount = notifications.filter((n) => !n.is_read).length;

  const markRead = async (id: number, link?: string) => {
    try {
      await apiFetch(`/settings/notifications/${id}/read`, { method: "POST" });
      setNotifications((prev) =>
        prev.map((n) => (n.id === id ? { ...n, is_read: true } : n))
      );
      if (link) {
        setNotifOpen(false);
        router.push(link);
      }
    } catch {
      // ignore
    }
  };

  const roleLabel =
    user.role === "admin"
      ? "Administrator"
      : user.role === "inventory_manager"
      ? "Inventory Manager"
      : "Facility Staff";

  return (
    <div className="min-h-screen bg-[#07152F] text-[#F5F8FF] flex">
      {/* Mobile Backdrop */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/60 lg:hidden"
          onClick={() => setMobileOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-50 w-64 bg-[#061329] border-r border-white/10 flex flex-col transition-transform duration-200 lg:static lg:translate-x-0 ${
          mobileOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="h-16 px-5 flex items-center justify-between border-b border-white/10">
          <Link href="/dashboard" className="flex items-center gap-2.5">
            <div className="h-9 w-9 rounded-xl bg-[#3289F6]/20 border border-[#3289F6]/40 flex items-center justify-center">
              <Activity className="h-5 w-5 text-[#39C9E8]" />
            </div>
            <div>
              <span className="font-bold text-base tracking-tight text-[#F5F8FF]">
                MedSupply <span className="text-[#39C9E8]">AI</span>
              </span>
              <p className="text-[10px] text-[#A8B8D0] uppercase tracking-wider">
                Supply Intelligence
              </p>
            </div>
          </Link>
          <button
            className="lg:hidden text-[#A8B8D0] hover:text-white"
            onClick={() => setMobileOpen(false)}
            aria-label="Close sidebar"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active =
              pathname === item.href ||
              (item.href !== "/dashboard" && pathname.startsWith(item.href));
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setMobileOpen(false)}
                className={`flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-colors ${
                  active
                    ? "bg-[#3289F6]/20 text-[#F5F8FF] border border-[#3289F6]/40"
                    : "text-[#A8B8D0] hover:text-[#F5F8FF] hover:bg-[#10284A]/60"
                }`}
              >
                <Icon
                  className={`h-4 w-4 ${
                    active ? "text-[#39C9E8]" : "text-[#A8B8D0]"
                  }`}
                />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="p-3 border-t border-white/10 space-y-3">
          <div className="rounded-xl bg-[#10284A] p-3 border border-white/5">
            <p className="text-xs font-semibold text-[#F5F8FF] truncate">
              {user.full_name}
            </p>
            <p className="text-[11px] text-[#39C9E8] mt-0.5">{roleLabel}</p>
            {user.facility_name && (
              <p className="text-[11px] text-[#A8B8D0] truncate mt-0.5">
                {user.facility_name}
              </p>
            )}
          </div>
          <button
            onClick={() => {
              logout();
              router.push("/login");
            }}
            className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-xl text-xs font-medium text-[#A8B8D0] hover:text-white hover:bg-[#F05A72]/15 border border-white/10 transition"
          >
            <LogOut className="h-3.5 w-3.5" />
            Sign Out
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-16 bg-[#061329]/80 backdrop-blur-md border-b border-white/10 px-4 lg:px-6 flex items-center justify-between sticky top-0 z-30">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-2 rounded-lg bg-[#10284A] text-[#A8B8D0] hover:text-white"
              aria-label="Open menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="hidden sm:flex items-center gap-2 px-3 py-1 rounded-full bg-[#10284A] border border-[#3289F6]/25 text-xs text-[#A8B8D0]">
              <ShieldAlert className="h-3.5 w-3.5 text-[#39C9E8]" />
              <span>
                Simulated Demo Network — Recommendations require human authorization
              </span>
            </div>
          </div>

          <div className="flex items-center gap-3 relative">
            <button
              onClick={() => setNotifOpen((prev) => !prev)}
              className="relative p-2 rounded-xl bg-[#10284A] border border-white/10 text-[#A8B8D0] hover:text-white transition"
              aria-label="Notifications"
            >
              <Bell className="h-4 w-4" />
              {unreadCount > 0 && (
                <span className="absolute -top-1 -right-1 h-4 w-4 rounded-full bg-[#F05A72] text-[10px] font-bold text-white flex items-center justify-center">
                  {unreadCount}
                </span>
              )}
            </button>

            {notifOpen && (
              <div className="absolute right-0 top-12 w-80 sm:w-96 rounded-2xl bg-[#10284A] border border-[#3289F6]/30 shadow-2xl p-4 z-50">
                <div className="flex items-center justify-between pb-2 border-b border-white/10">
                  <h4 className="text-sm font-semibold">Supply Alerts</h4>
                  <button
                    onClick={() => setNotifOpen(false)}
                    className="text-[#A8B8D0] hover:text-white"
                  >
                    <X className="h-4 w-4" />
                  </button>
                </div>
                <div className="mt-2 max-h-72 overflow-y-auto space-y-2">
                  {notifications.length === 0 ? (
                    <p className="text-xs text-[#A8B8D0] py-4 text-center">
                      No active alerts.
                    </p>
                  ) : (
                    notifications.map((n) => (
                      <button
                        key={n.id}
                        onClick={() => markRead(n.id, n.link)}
                        className={`w-full text-left p-2.5 rounded-xl border transition ${
                          n.is_read
                            ? "bg-[#142E52]/40 border-white/5 opacity-70"
                            : "bg-[#142E52] border-[#3289F6]/25 hover:border-[#39C9E8]/50"
                        }`}
                      >
                        <p className="text-xs font-semibold text-[#F5F8FF]">
                          {n.title}
                        </p>
                        <p className="text-[11px] text-[#A8B8D0] mt-0.5">
                          {n.message}
                        </p>
                      </button>
                    ))
                  )}
                </div>
              </div>
            )}
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6 max-w-[1600px] w-full mx-auto">
          {children}
        </main>
      </div>
    </div>
  );
}
