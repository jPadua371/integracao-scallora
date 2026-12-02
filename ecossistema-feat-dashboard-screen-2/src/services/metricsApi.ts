import { djangoRequest } from "./djangoClient";

export type BackendDateRange = "today" | "yesterday" | "7d" | "18d" | "month" | "all";

export interface BackendMetricItem {
  key: string;
  label: string;
  value: number | null;
  status: "available" | "no_data" | "undefined" | "insufficient_data";
  formula: string;
  source: string;
  unit: string;
  currency?: string | null;
  explanation?: string;
  limitation?: string;
}

export interface BackendThermometer {
  status: "available" | "no_data" | "insufficient_data";
  tone?: "red" | "yellow" | "green";
  label?: string;
  returned?: number;
  cost?: number;
  profit?: number;
  goal?: number | null;
  goal_configured?: boolean;
  investment_goal?: number | null;
  value_percent?: number;
  cost_percent?: number;
  goal_percent?: number | null;
  scale?: number;
  reason?: string;
}

export interface BackendBestProduct {
  status: "available" | "no_data" | "insufficient_data";
  reason?: string;
  product?: {
    id: number;
    name: string;
    url?: string;
    marketplace?: string;
    commission_total: number;
    expense_total: number;
    profit: number;
    image_url?: string;
    current_price?: number | null;
  };
}

export interface BackendMetricsResponse {
  sucesso: boolean;
  period: {
    start_date: string | null;
    end_date: string | null;
    all_time?: boolean;
    platform?: string | null;
    niche?: string | null;
    label: string;
  };
  summary: {
    products: number;
    links: number;
    ofertas: number;
    enviadas: number;
  };
  metrics: Record<string, BackendMetricItem>;
  domains: {
    cpa: Record<string, any>;
    roi: Record<string, any>;
    ltv: Record<string, any>;
  };
  financial_thermometer: BackendThermometer;
  best_profitable_product: BackendBestProduct;
  sales_clicks: {
    data: Array<[string, number | null, number | null]>;
    granularity: string;
    sales_status: string;
    sales_reason: string;
    clicks_status: string;
    clicks_reason: string;
  };
  filter_options: {
    platforms: string[];
    niches: string[];
  };
}

export interface BackendIntegrationConnection {
  id: number;
  provider: string;
  account_label: string;
  status: string;
  is_active: boolean;
  last_validated_at: string | null;
  last_synced_at: string | null;
  created_at: string | null;
}

export interface BackendIntegrationsResponse {
  sucesso: boolean;
  capabilities: Record<string, Record<string, any>>;
  connections: BackendIntegrationConnection[];
}

export async function fetchDashboardMetrics(range: BackendDateRange = "month"): Promise<BackendMetricsResponse | null> {
  const res = await djangoRequest<BackendMetricsResponse>(
    `/api/desktop/metrics/?range=${encodeURIComponent(range)}`
  );
  if (!res.ok) return null;
  return res.data;
}

export async function fetchIntegrations(): Promise<BackendIntegrationsResponse | null> {
  const res = await djangoRequest<BackendIntegrationsResponse>("/api/desktop/integrations/");
  if (!res.ok) return null;
  return res.data;
}
