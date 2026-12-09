import type { ProjectionInterval } from './lib/projection';

export interface Asset {
  id: number;
  account_id: number;
  name: string;
  code?: string;
  category: string;
  target_weight: number;
  current_price: number;
  avg_price: number;
  quantity: number;
  
  // Computed
  current_value: number;
  invested_amount: number;
  pl_amount: number;
  pl_rate: number;
  current_weight: number;
  target_value: number;
  diff_value: number;
  action: "BUY" | "SELL" | "HOLD";
  action_quantity: number;
}

export type ProjectionRangePatch = {
  projection_interval_years?: ProjectionInterval;
  projection_end_years?: number;
};

export interface Account {
  id: number;
  name: string;
  cash: number;
  monthly_contribution: number;
  projection_interval_years: ProjectionInterval;
  projection_end_years: number;
  assets: Asset[];

  // Computed Summary
  total_asset_value: number;
  total_invested_value: number;
  total_pl_amount: number;
  total_pl_rate: number;
}

// Portfolio presets (Plan B). Mirrors the backend Preset* response DTOs.
export interface PresetItem {
  // No id: PresetItem is a child of the Preset aggregate with no surfaced
  // identity (backend omits it). Key items by code/name on the client.
  name: string;
  code: string | null;
  category: string;  // "주식" | "채권" | "원자재" | "현금" | "기타"
  target_weight: number;
}

export interface Preset {
  id: number;
  name: string;
  created_at: string;
  items: PresetItem[];
}

// Response from POST /presets/{id}/apply/{account_id}.
export interface ApplyPresetResult {
  account: Account;       // recomputed (calculated) account
  updated_count: number;
  created_count: number;
  weight_sum: number;
}

export type ReturnStatus = 'ok' | 'no_target_weight' | 'price_not_found' | 'insufficient_history';

// Response from POST /finance/portfolio-return.
export interface PortfolioReturn {
  status: ReturnStatus;
  annual_return: number | null;
  period_start: string | null;
  period_end: string | null;
  years: number | null;
  substitutions: { code: string; proxy_code: string; before_month: string }[];
  missing_codes: string[];
}
