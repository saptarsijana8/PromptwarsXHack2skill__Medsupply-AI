export type UserRole = "admin" | "inventory_manager" | "facility_staff";

export interface User {
  id: number;
  email: string;
  full_name: string;
  role: UserRole;
  facility_id: number | null;
  facility_name: string | null;
  is_active: boolean;
  notification_preferences?: Record<string, boolean>;
  created_at: string;
}

export interface Facility {
  id: number;
  code: string;
  name: string;
  facility_type: string;
  city: string;
  state: string;
  address?: string;
  latitude: number;
  longitude: number;
  contact_email?: string;
  contact_phone?: string;
  capacity_level: string;
}

export interface Medicine {
  id: number;
  sku: string;
  name: string;
  generic_name?: string;
  category: string;
  dosage_form: string;
  strength?: string;
  unit: string;
  unit_price: number;
  is_essential: boolean;
  storage_condition?: string;
  description?: string;
}

export interface Supplier {
  id: number;
  code: string;
  name: string;
  contact_email?: string;
  contact_phone?: string;
  lead_time_days: number;
  reliability_score: number;
  city?: string;
}

export interface InventoryBatch {
  id: number;
  facility_id: number;
  facility_name: string;
  facility_code: string;
  medicine_id: number;
  medicine_name: string;
  medicine_sku: string;
  category: string;
  unit: string;
  unit_price: number;
  supplier_id?: number;
  supplier_name?: string;
  batch_number: string;
  available_quantity: number;
  minimum_stock_threshold: number;
  average_daily_consumption: number;
  manufacturing_date: string;
  expiry_date: string;
  days_until_expiry: number;
  expiry_category: string;
  inventory_status: string;
  last_updated: string;
}

export interface StockMovement {
  id: number;
  batch_id: number;
  change_amount: number;
  previous_quantity: number;
  new_quantity: number;
  movement_type: string;
  notes?: string;
  created_at: string;
}

export interface PredictionItem {
  id: number;
  facility_id: number;
  facility_name: string;
  medicine_id: number;
  medicine_name: string;
  category: string;
  unit: string;
  current_stock: number;
  minimum_stock_threshold: number;
  predicted_daily_demand: number;
  predicted_7d_demand: number;
  predicted_30d_demand: number;
  estimated_days_remaining: number;
  estimated_stockout_date: string | null;
  risk_level: "Critical" | "High" | "Moderate" | "Healthy";
  confidence_score: number;
  model_used: string;
  explanation: string;
  calculated_at: string;
}

export interface PredictionDetail extends PredictionItem {
  historical_consumption: Array<{ date: string; consumed: number }>;
  forecast_series: Array<{
    date: string;
    projected_stock: number;
    min_threshold: number;
    daily_demand: number;
  }>;
  contributing_factors: string[];
}

export interface ExpiryItem {
  batch_id: number;
  medicine_id: number;
  medicine_name: string;
  medicine_sku: string;
  unit: string;
  unit_price: number;
  batch_number: string;
  facility_id: number;
  facility_name: string;
  available_quantity: number;
  average_daily_consumption: number;
  expiry_date: string;
  days_remaining: number;
  expiry_category: string;
  expected_consumption_before_expiry: number;
  potential_waste_units: number;
  at_risk_of_waste: boolean;
  recommended_action: string;
}

export interface RedistributionProposal {
  id: number;
  proposal_code: string;
  medicine_id: number;
  medicine_name: string;
  medicine_unit: string;
  source_facility_id: number;
  source_facility_name: string;
  destination_facility_id: number;
  destination_facility_name: string;
  source_batch_id?: number;
  batch_number?: string;
  batch_expiry_date?: string;
  suggested_quantity: number;
  risk_addressed: string;
  estimated_distance_km: number;
  estimated_delivery_hours: number;
  reason: string;
  status: "pending" | "approved" | "rejected" | "completed";
  reviewed_at?: string;
  created_at: string;
}

export interface ProcurementOrder {
  id: number;
  order_code: string;
  facility_id: number;
  facility_name: string;
  medicine_id: number;
  medicine_name: string;
  medicine_unit: string;
  supplier_id?: number;
  supplier_name?: string;
  current_stock: number;
  forecasted_demand: number;
  suggested_quantity: number;
  estimated_lead_time_days: number;
  estimated_cost: number;
  priority: string;
  status: "pending" | "approved" | "rejected" | "completed";
  reason?: string;
  reviewed_at?: string;
  created_at: string;
}

export interface AIStructuredResponse {
  question: string;
  engine: string;
  problem_identified: string;
  relevant_evidence: string[];
  affected_facilities: string[];
  suggested_action: string;
  reasoning: string;
  limitations_or_uncertainty: string;
  generated_at: string;
}

export interface NotificationItem {
  id: number;
  title: string;
  message: string;
  severity: "critical" | "warning" | "info" | "success";
  category: string;
  is_read: boolean;
  link?: string;
  created_at: string;
}

export interface DashboardOverview {
  kpis: {
    total_medicines_tracked: number;
    total_batches_tracked: number;
    medicines_at_risk: number;
    medicines_expiring_soon: number;
    pending_redistributions: number;
    total_facilities: number;
  };
  forecast_chart: Array<Record<string, string | number>>;
  forecast_series_meta: Array<{
    key: string;
    label: string;
    days_remaining: number;
    risk_level: string;
    current_stock: number;
  }>;
  facility_markers: Array<{
    id: number;
    code: string;
    name: string;
    city: string;
    state: string;
    facility_type: string;
    latitude: number;
    longitude: number;
    status_color: "green" | "red" | "orange";
    status_label: string;
    total_units: number;
    at_risk_count: number;
    expiring_count: number;
  }>;
  ai_recommendations: Array<{
    id: string;
    type: string;
    severity: string;
    title: string;
    description: string;
    action_label: string;
    action_href: string;
  }>;
  inventory_expiry_summary: Array<{
    batch_id: number;
    medicine_name: string;
    facility_code: string;
    batch_number: string;
    available_stock: number;
    unit: string;
    earliest_expiry_date: string;
    days_remaining: number;
    status: string;
  }>;
  redistribution_preview: Array<{
    id: number;
    proposal_code: string;
    source_facility: string;
    destination_facility: string;
    medicine: string;
    quantity: number;
    unit: string;
    status: string;
    estimated_impact: string;
  }>;
  expected_impact: {
    potentially_avoided_stockouts: number;
    potentially_reduced_wastage_units: number;
    facilities_receiving_support: number;
    total_units_proposed_for_transfer: number;
  };
}

// --- Simulation (what-if analysis; never modifies operational data) ---
export type SimulationAdjustmentType =
  | "consumption_increase"
  | "stock_reduction"
  | "procurement_delay";

export interface SimulationAdjustment {
  id: number;
  type: SimulationAdjustmentType;
  facility_id: number | null;
  facility_name: string | null;
  medicine_id: number | null;
  medicine_name: string | null;
  value: number;
  description: string;
  created_at?: string;
}

export interface SimulationSummary {
  critical: number;
  high: number;
  moderate: number;
  healthy: number;
  at_risk_pairs: number;
  stockouts_within_7_days: number;
  total_usable_stock: number;
  redistribution_transfers: number;
  redistribution_units: number;
  procurement_orders: number;
  procurement_units: number;
  projected_shortfall_units: number;
  pairs_stocking_out_before_delivery: number;
}

export interface SimulationItem {
  facility_id: number;
  facility_name: string;
  medicine_id: number;
  medicine_name: string;
  unit: string;
  is_simulated: boolean;
  changed: boolean;
  applied_adjustments: string[];
  baseline_stock: number;
  simulated_stock: number;
  baseline_daily_demand: number;
  simulated_daily_demand: number;
  baseline_days_remaining: number;
  simulated_days_remaining: number;
  baseline_stockout_date: string | null;
  simulated_stockout_date: string | null;
  baseline_risk: string;
  simulated_risk: string;
  risk_escalated_by_delay: boolean;
  procurement_lead_time_days: number;
  procurement_delay_days: number;
  effective_lead_time_days: number;
  stockout_before_delivery: boolean;
  uncovered_days: number;
  projected_shortfall_units: number;
}

export interface SimulationTransfer {
  medicine_id: number;
  medicine_name: string;
  unit: string;
  source_facility_id: number;
  source_facility_name: string;
  destination_facility_id: number;
  destination_facility_name: string;
  batch_number: string | null;
  risk_addressed: string;
  distance_km: number;
  delivery_hours: number;
  reason: string;
  baseline_quantity: number | null;
  simulated_quantity: number | null;
  change: "new" | "changed" | "removed" | "unchanged";
  is_simulated: boolean;
}

export interface SimulationState {
  is_simulation: boolean;
  original_data_modified: boolean;
  notice: string;
  adjustments: SimulationAdjustment[];
  baseline_summary: SimulationSummary;
  simulated_summary: SimulationSummary;
  items: SimulationItem[];
  redistribution: SimulationTransfer[];
}
