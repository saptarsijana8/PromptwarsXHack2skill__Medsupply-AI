"use client";

import React from "react";
import Link from "next/link";
import {
  Activity,
  ArrowRight,
  ArrowLeftRight,
  BrainCircuit,
  CalendarClock,
  CheckCircle2,
  MapPin,
  ShieldCheck,
  TrendingDown,
} from "lucide-react";

const WORKFLOW_STEPS = [
  "Inventory Data",
  "Consumption Analysis",
  "Stockout Prediction",
  "Expiry Detection",
  "Surplus Identification",
  "Redistribution Matching",
  "Procurement Planning",
  "AI Explanation",
  "Human Approval",
];

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-[#07152F] text-[#F5F8FF] flex flex-col">
      {/* Top Navbar */}
      <header className="border-b border-white/10 bg-[#061329]/90 backdrop-blur-md sticky top-0 z-40">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="h-9 w-9 rounded-xl bg-[#3289F6]/20 border border-[#3289F6]/40 flex items-center justify-center">
              <Activity className="h-5 w-5 text-[#39C9E8]" />
            </div>
            <span className="font-bold text-lg tracking-tight">
              MedSupply <span className="text-[#39C9E8]">AI</span>
            </span>
          </div>
          <nav className="hidden md:flex items-center gap-6 text-sm text-[#A8B8D0]">
            <a href="#benefits" className="hover:text-white transition">
              Benefits
            </a>
            <a href="#workflow" className="hover:text-white transition">
              How It Works
            </a>
            <a href="#preview" className="hover:text-white transition">
              Platform Preview
            </a>
          </nav>
          <div className="flex items-center gap-3">
            <Link
              href="/login"
              className="px-4 py-2 rounded-xl text-sm font-medium text-[#A8B8D0] hover:text-white transition"
            >
              Sign In
            </Link>
            <Link
              href="/register"
              className="px-4 py-2 rounded-xl text-sm font-semibold bg-[#3289F6] hover:bg-[#2574db] text-white transition"
            >
              Get Started
            </Link>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="relative overflow-hidden py-16 lg:py-24 border-b border-white/10">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 grid lg:grid-cols-2 gap-12 items-center">
          <div>
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-[#10284A] border border-[#3289F6]/30 text-xs font-medium text-[#39C9E8] mb-6">
              <ShieldCheck className="h-3.5 w-3.5" />
              Healthcare Supply-Chain Intelligence Platform
            </div>
            <h1 className="text-4xl sm:text-5xl font-bold tracking-tight leading-tight text-[#F5F8FF]">
              Prevent Medicine Shortages{" "}
              <span className="text-[#39C9E8]">Before They Happen.</span>
            </h1>
            <p className="mt-5 text-base sm:text-lg text-[#A8B8D0] leading-relaxed max-w-xl">
              MedSupply AI monitors multi-facility medicine inventory, forecasts
              critical stockouts, detects batches approaching expiry, and
              recommends intelligent inter-facility redistribution and
              procurement—keeping humans in full control of every decision.
            </p>
            <div className="mt-8 flex flex-wrap items-center gap-4">
              <Link
                href="/login"
                className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-[#3289F6] hover:bg-[#2574db] text-white font-semibold text-sm transition shadow-lg shadow-[#3289F6]/20"
              >
                Open Live Demo Dashboard
                <ArrowRight className="h-4 w-4" />
              </Link>
              <Link
                href="/register"
                className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-[#10284A] hover:bg-[#142E52] border border-white/15 text-[#F5F8FF] font-semibold text-sm transition"
              >
                Create Facility Account
              </Link>
            </div>
            <p className="mt-4 text-xs text-[#A8B8D0]">
              Educational &amp; demonstration platform using simulated healthcare
              network data. No real clinical or purchasing actions are executed.
            </p>
          </div>

          {/* Dashboard Preview Card */}
          <div
            id="preview"
            className="rounded-2xl bg-[#10284A] border border-[#3289F6]/30 p-5 shadow-2xl space-y-4"
          >
            <div className="flex items-center justify-between border-b border-white/10 pb-3">
              <div>
                <p className="text-xs text-[#39C9E8] font-semibold uppercase tracking-wider">
                  Network Intelligence Preview
                </p>
                <p className="text-sm font-semibold text-[#F5F8FF]">
                  5 Connected Regional Facilities · 10 Essential Medicines
                </p>
              </div>
              <span className="px-2.5 py-1 rounded-full text-[11px] font-medium bg-[#19D69A]/15 text-[#19D69A] border border-[#19D69A]/30">
                Live Simulation
              </span>
            </div>

            <div className="grid grid-cols-3 gap-3">
              <div className="rounded-xl bg-[#142E52] p-3 border border-white/5">
                <p className="text-[11px] text-[#A8B8D0]">Stockout Alerts</p>
                <p className="text-xl font-bold text-[#F05A72] mt-1">At Risk</p>
                <p className="text-[11px] text-[#A8B8D0] mt-0.5">
                  Predictive Horizon
                </p>
              </div>
              <div className="rounded-xl bg-[#142E52] p-3 border border-white/5">
                <p className="text-[11px] text-[#A8B8D0]">Expiry Watch</p>
                <p className="text-xl font-bold text-[#F6A43A] mt-1">FEFO</p>
                <p className="text-[11px] text-[#A8B8D0] mt-0.5">
                  Batch-Level Tracking
                </p>
              </div>
              <div className="rounded-xl bg-[#142E52] p-3 border border-white/5">
                <p className="text-[11px] text-[#A8B8D0]">Redistribution</p>
                <p className="text-xl font-bold text-[#19D69A] mt-1">Matched</p>
                <p className="text-[11px] text-[#A8B8D0] mt-0.5">
                  Surplus &rarr; Deficit
                </p>
              </div>
            </div>

            <div className="rounded-xl bg-[#061329] p-4 border border-white/10 space-y-2.5">
              <div className="flex items-center justify-between text-xs">
                <span className="font-semibold text-[#F5F8FF]">
                  Example Scenario: Amoxicillin 500mg (Medicine X)
                </span>
                <span className="text-[#39C9E8]">Smart Match</span>
              </div>
              <div className="flex items-center justify-between text-xs text-[#A8B8D0]">
                <span>Facility A (5 units — Critical)</span>
                <span className="text-[#19D69A] font-medium">
                  &larr; Transfer from Facility B (100 units surplus)
                </span>
              </div>
              <div className="h-2 rounded-full bg-[#142E52] overflow-hidden">
                <div className="h-full w-3/4 bg-[#3289F6] rounded-full" />
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Benefits Section */}
      <section id="benefits" className="py-16 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="text-center max-w-2xl mx-auto mb-12">
          <h2 className="text-2xl sm:text-3xl font-bold">
            Built for Resilient Healthcare Supply Chains
          </h2>
          <p className="mt-3 text-sm sm:text-base text-[#A8B8D0]">
            Unifying inventory visibility, predictive analytics, and explainable
            AI in one cohesive command center.
          </p>
        </div>

        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-6">
          {[
            {
              icon: TrendingDown,
              color: "text-[#F05A72]",
              title: "Predictive Stockout Intelligence",
              desc: "Analyzes consumption velocity, linear demand trends, and safety thresholds to estimate days of stock remaining before shortages occur.",
            },
            {
              icon: CalendarClock,
              color: "text-[#F6A43A]",
              title: "Batch-Aware Expiry Watch",
              desc: "Classifies batches by 7, 30, and 60-day expiry windows, flags projected waste, and strictly blocks expired stock from redistribution.",
            },
            {
              icon: ArrowLeftRight,
              color: "text-[#19D69A]",
              title: "Smart Resource Redistribution",
              desc: "Matches shortage-risk facilities with nearby surplus hubs while protecting source safety floors and calculating transit distance.",
            },
            {
              icon: MapPin,
              color: "text-[#39C9E8]",
              title: "Interactive Network Map",
              desc: "Visualizes facility health across the regional network with color-coded markers for healthy, expiring, and at-risk inventory.",
            },
            {
              icon: BrainCircuit,
              color: "text-[#3289F6]",
              title: "Explainable AI Insights",
              desc: "Uses Gemini API (with a deterministic fallback engine) grounded strictly in live backend database records—never inventing numbers.",
            },
            {
              icon: CheckCircle2,
              color: "text-[#19D69A]",
              title: "Human-in-the-Loop Governance",
              desc: "Role-based access control ensures every redistribution and procurement proposal requires authorized human review.",
            },
          ].map((item) => {
            const Icon = item.icon;
            return (
              <div
                key={item.title}
                className="rounded-2xl bg-[#10284A] border border-white/10 p-6 hover:border-[#3289F6]/40 transition"
              >
                <div className="h-10 w-10 rounded-xl bg-[#142E52] flex items-center justify-center mb-4">
                  <Icon className={`h-5 w-5 ${item.color}`} />
                </div>
                <h3 className="text-base font-semibold text-[#F5F8FF]">
                  {item.title}
                </h3>
                <p className="mt-2 text-sm text-[#A8B8D0] leading-relaxed">
                  {item.desc}
                </p>
              </div>
            );
          })}
        </div>
      </section>

      {/* Workflow Section */}
      <section
        id="workflow"
        className="py-16 bg-[#061329] border-t border-b border-white/10"
      >
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="text-center max-w-2xl mx-auto mb-10">
            <h2 className="text-2xl sm:text-3xl font-bold">
              End-to-End Decision Intelligence Workflow
            </h2>
            <p className="mt-2 text-sm text-[#A8B8D0]">
              Every module connects to the same relational database and
              intelligence pipeline.
            </p>
          </div>
          <div className="flex flex-wrap justify-center gap-3">
            {WORKFLOW_STEPS.map((step, idx) => (
              <div
                key={step}
                className="flex items-center gap-2 px-4 py-2.5 rounded-xl bg-[#10284A] border border-[#3289F6]/25 text-sm"
              >
                <span className="h-5 w-5 rounded-full bg-[#3289F6]/20 text-[#39C9E8] text-xs font-bold flex items-center justify-center">
                  {idx + 1}
                </span>
                <span className="font-medium text-[#F5F8FF]">{step}</span>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="mt-auto py-8 px-4 sm:px-6 lg:px-8 max-w-7xl mx-auto w-full flex flex-col sm:flex-row items-center justify-between gap-4 text-xs text-[#A8B8D0]">
        <div className="flex items-center gap-2">
          <Activity className="h-4 w-4 text-[#39C9E8]" />
          <span className="font-semibold text-[#F5F8FF]">MedSupply AI</span>
          <span>· Educational &amp; Portfolio Demonstration Platform</span>
        </div>
        <div className="flex items-center gap-4">
          <Link href="/login" className="hover:text-white">
            Sign In
          </Link>
          <Link href="/register" className="hover:text-white">
            Register
          </Link>
        </div>
      </footer>
    </div>
  );
}
