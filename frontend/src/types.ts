export type Lang = "en" | "te";
export type Profile = {
  district: string;
  market: string;
  village: string;
  acres: number;
  sowing_date: string;
  season: "Kharif" | "Rabi";
  soil: string;
  irrigation: string;
  water: string;
  budget: number;
  risk: string;
  preferred: string[];
  mode: "synthetic" | "observed";
  nutrients: Record<string, number>;
  previous_crop: string;
  seasonal_temperature?: number | null;
  seasonal_rainfall?: number | null;
  cost_overrides?: Record<string, number>;
  yield_overrides?: Record<string, number>;
};
export type Finance = {
  total_yield: number;
  revenue: number;
  cost: number;
  net_profit: number;
  roi: number | null;
  break_even: number | null;
  loss: number;
};
export type Crop = {
  crop: string;
  name: string;
  te: string;
  suitability: {
    score: number;
    eligible: boolean;
    reasons: string[];
    warnings: string[];
    water: number;
    temperature: number[];
    rainfall: number[];
    climate?: {
      temperature: number;
      rainfall: number;
      period: string;
      source: string;
    } | null;
  };
  forecast: {
    price: number | null;
    lower: number | null;
    upper: number | null;
    harvest_date: string;
    as_of?: string;
    price_scope?: string;
    reference_market?: boolean;
    estimate_type?: "model_forecast" | "historical_reference" | null;
    history: { date: string; price: number }[];
    model: string | null;
    warning: string | null;
    provenance: string;
    volatility: number | null;
  };
  yield: {
    expected: number;
    lower: number;
    upper: number;
    method: string;
    warning: string;
    district_factor?: number;
    weather_multiplier?: number;
    model?: string;
  };
  cost_per_acre: number;
  cost_breakdown: Record<string, number>;
  cost_source: string;
  finance: {
    expected: Finance;
    pessimistic: Finance;
    optimistic: Finance;
  } | null;
  risk: {
    score: number | null;
    level: string;
    factors: Record<string, number>;
    method: string;
    warning: string;
  };
  affordable: boolean;
  score: number | null;
};
export type Allocation = {
  items: { crop: string; acres: number }[];
  fallow_acres: number;
  cost: number;
  net_profit: number;
  water_units: number;
  max_share: number;
  single_crop: { crop: string; net_profit: number } | null;
  method: string;
};
export type Plan = {
  profile: Profile;
  recommendations: Crop[];
  crops: Crop[];
  additional_crops?: {
    name: string;
    te: string;
    seasons: string[];
    soils: string[];
    needs_assured_irrigation: boolean;
    matches: boolean;
  }[];
  provenance: string;
  allocation: Allocation;
  warnings: string[];
};
export type District = {
  name: string;
  market: string;
  lat: number | null;
  lon: number | null;
};
export type Saved = {
  id: number;
  name: string;
  created_at: string;
  result: Plan;
};
export type Model = {
  provenance: string;
  selected: string;
  models: {
    model: string;
    validation: { mae: number; rmse: number; wape: number };
    test: { mae: number; rmse: number; wape: number };
  }[];
  rows: number[];
  split: Record<string, string>;
  test_interval_coverage: number;
  interval: string;
  usable: boolean;
};
type YieldScore = {
  mape: number;
  median_ape: number;
  per_crop_mape: Record<string, number>;
  rows: number;
};
export type YieldModel = {
  provenance: string;
  task: string;
  selected: string;
  selected_groups: string[];
  models: {
    model: string;
    groups: string[];
    validation: YieldScore;
    test: YieldScore;
  }[];
  split: Record<string, number[]>;
  rows: number[];
  refit_test?: YieldScore;
  test_interval_coverage?: number;
  permutation_importance_test?: Record<string, number>;
  quality_outliers_removed: number;
  usable: boolean;
};
export type Source = {
  name: string;
  url: string | null;
  status: string;
  license: string;
  coverage: string;
  limitations: string;
  accessed: string;
};
