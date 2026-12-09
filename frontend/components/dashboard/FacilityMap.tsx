"use client";

import React, { useEffect } from "react";
import { MapContainer, TileLayer, CircleMarker, Popup } from "react-leaflet";
import "leaflet/dist/leaflet.css";
import { DashboardOverview } from "@/types";

const COLOR_HEX: Record<string, string> = {
  green: "#19D69A",
  red: "#F05A72",
  orange: "#F6A43A",
};

export default function FacilityMap({
  markers,
}: {
  markers: DashboardOverview["facility_markers"];
}) {
  useEffect(() => {
    // Ensure Leaflet CSS is loaded cleanly
  }, []);

  const center: [number, number] =
    markers.length > 0
      ? [
          markers.reduce((acc, m) => acc + m.latitude, 0) / markers.length,
          markers.reduce((acc, m) => acc + m.longitude, 0) / markers.length,
        ]
      : [42.33, -71.12];

  return (
    <div className="h-[300px] w-full rounded-xl overflow-hidden border border-white/10">
      <MapContainer
        center={center}
        zoom={11}
        scrollWheelZoom={false}
        className="h-full w-full z-10"
      >
        <TileLayer
          attribution='&copy; <a href="https://carto.com/">CARTO</a>'
          url="https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png"
        />
        {markers.map((m) => {
          const hex = COLOR_HEX[m.status_color] || "#3289F6";
          return (
            <CircleMarker
              key={m.id}
              center={[m.latitude, m.longitude]}
              radius={10}
              pathOptions={{
                color: hex,
                fillColor: hex,
                fillOpacity: 0.75,
                weight: 2,
              }}
            >
              <Popup>
                <div className="text-xs space-y-1 min-w-[180px]">
                  <p className="font-bold text-[#F5F8FF]">{m.name}</p>
                  <p className="text-[#A8B8D0]">
                    {m.city}, {m.state} · {m.facility_type}
                  </p>
                  <div className="pt-1 border-t border-white/10 flex justify-between">
                    <span className="text-[#A8B8D0]">Status:</span>
                    <span style={{ color: hex }} className="font-semibold">
                      {m.status_label}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-[#A8B8D0]">Total Units:</span>
                    <span className="font-semibold text-white">{m.total_units}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-[#A8B8D0]">At-Risk Items:</span>
                    <span className="font-semibold text-[#F05A72]">{m.at_risk_count}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-[#A8B8D0]">Expiring (&le;30d):</span>
                    <span className="font-semibold text-[#F6A43A]">{m.expiring_count}</span>
                  </div>
                </div>
              </Popup>
            </CircleMarker>
          );
        })}
      </MapContainer>
    </div>
  );
}
