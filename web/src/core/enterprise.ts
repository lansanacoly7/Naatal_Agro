/** Types des réponses de /api/enterprise/. `null` = « non calculable ». */
export type Maybe = number | null;

export interface FinanceTotals {
  revenue: number; sales_revenue: number; other_income: number; expenses: number;
  net_profit: number; net_margin_pct: Maybe; sales_count: number;
}

export interface HarvestFigure { unit: string; quantity: number; yield_per_ha: Maybe }

export interface Profitability {
  revenue: Maybe; costs: Maybe; profit: Maybe; revenue_per_ha: Maybe; cost_per_ha: Maybe; profit_per_ha: Maybe;
  harvest: HarvestFigure[];
}

export interface PlotFigures extends Profitability {
  id: string; name: string; area_ha: number; latitude: Maybe; longitude: Maybe;
  soil_type: string; irrigation: string; crops: { id: string; name: string; status: string }[]; employees_count: number;
}

export interface CropFigures extends Profitability {
  id: string; name: string; crop_type: string; status: string; area_ha: number; location: string;
  planting_date: string; expected_harvest_date: string; progress_pct: Maybe; days_to_harvest: number;
}

export interface Alert { level: 'danger' | 'warning' | 'info'; kind: string; message: string }

export interface MaintenanceItem { id: string; name: string; type: string; next_maintenance_date: string; days: number }

export interface Overview {
  farm: { id: string; name: string; region: string; is_demo: boolean };
  period: { start: string; end: string; previous_start: string; previous_end: string };
  area_ha: Maybe;
  plots_count: number;
  filter: { plot: { id: string; name: string } | null; crop: { id: string; name: string } | null; crop_ids: string[] | null };
  finance: {
    current: FinanceTotals; previous: FinanceTotals;
    change_pct: { revenue: Maybe; expenses: Maybe; net_profit: Maybe };
    profit_per_ha: Maybe;
  };
  monthly: { month: string; label: string; revenue: number; expenses: number; net_profit: number }[];
  expenses_by_category: { category: string; label: string; amount: number; share_pct: Maybe }[];
  plots: PlotFigures[];
  crops: CropFigures[];
  workforce: {
    headcount: number; inactive_count: number; by_contract: { label: string; count: number }[];
    monthly_payroll: Maybe; monthly_payroll_unknown_count: number; paid_in_period: number; labour_cost_per_ha: Maybe;
  };
  equipment: {
    count: number; by_condition: { label: string; count: number }[]; purchase_value: Maybe;
    purchase_value_unknown_count: number; maintenance_cost_in_period: number;
    maintenance_overdue: MaintenanceItem[]; maintenance_upcoming: MaintenanceItem[]; out_of_order_count: number;
  };
  stock: {
    items_count: number;
    items: { id: string; name: string; quantity: number; unit: string; alert: boolean }[];
    alerts: { id: string; name: string; quantity: number; unit: string }[];
  };
  upcoming_harvests: { id: string; name: string; area_ha: number; expected_harvest_date: string; days: number }[];
  alerts: Alert[];
  generated_at: string;
}

export interface Plot {
  id: string; name: string; area_ha: string; latitude: string | null; longitude: string | null;
  soil_type: string; soil_type_label: string; irrigation: string; irrigation_label: string;
  crops: string[]; crop_names: string[]; notes: string; created_at: string;
}

export interface CropOption { id: string; name: string; crop_type: string; area_size: number; status: string }

export const SOIL_OPTIONS: [string, string][] = [
  ['inconnu', 'Non renseigné'], ['dior', 'Dior (sableux)'], ['deck', 'Deck (argileux)'], ['deck_dior', 'Deck-dior'],
  ['argilo_limoneux', 'Argilo-limoneux'], ['lateritique', 'Latéritique'], ['sale', 'Salé (tann)'], ['autre', 'Autre'],
];

export const IRRIGATION_OPTIONS: [string, string][] = [
  ['pluvial', 'Pluvial (sans irrigation)'], ['goutte_a_goutte', 'Goutte-à-goutte'], ['aspersion', 'Aspersion'],
  ['gravitaire', 'Gravitaire (submersion)'], ['manuel', 'Arrosage manuel'], ['autre', 'Autre'],
];

export interface Employee {
  id: string; full_name: string; position: string; phone: string;
  contract_type: string; contract_type_label: string; pay_basis: 'monthly' | 'daily'; pay_basis_label: string;
  pay_rate: string; days_per_month: number | null; monthly_cost: string | null; hire_date: string | null;
  is_active: boolean; plot: string | null; plot_name: string | null;
}

export interface PayrollPayment {
  id: string; employee: string; employee_name: string; date: string; period_label: string;
  days_worked: number | null; amount: string; note: string;
}

export interface Equipment {
  id: string; name: string; equipment_type: string; equipment_type_label: string; condition: string; condition_label: string;
  purchase_date: string | null; purchase_price: string | null; next_maintenance_date: string | null; notes: string;
  maintenance_total: string | number;
}

export interface MaintenanceRecord { id: string; equipment: string; equipment_name: string; date: string; description: string; cost: string }

export interface Transaction {
  id: string; transaction_type: 'income' | 'expense'; amount: string; date: string; description: string;
  category: string; category_label: string; crop: string | null; crop_name: string | null;
}

export interface Sale {
  id: string; crop: string | null; crop_name: string; product_name: string; quantity_sold: number;
  price_per_unit: string; date: string; buyer: string | null; total_revenue: number;
}

export const CONTRACT_OPTIONS: [string, string][] = [
  ['cdi', 'CDI'], ['cdd', 'CDD'], ['saisonnier', 'Saisonnier'], ['journalier', 'Journalier'], ['stagiaire', 'Stagiaire'],
];
export const PAY_BASIS_OPTIONS: [string, string][] = [['monthly', 'Salaire mensuel'], ['daily', 'Paie à la journée']];

export const EQUIPMENT_TYPE_OPTIONS: [string, string][] = [
  ['tracteur', 'Tracteur'], ['motoculteur', 'Motoculteur'], ['pompe', 'Pompe / motopompe'], ['irrigation', "Matériel d'irrigation"],
  ['pulverisateur', 'Pulvérisateur'], ['remorque', 'Remorque'], ['vehicule', 'Véhicule'], ['batteuse', 'Batteuse / décortiqueuse'],
  ['outil', 'Outillage'], ['autre', 'Autre'],
];
export const CONDITION_OPTIONS: [string, string][] = [['bon', 'Bon état'], ['moyen', 'État moyen'], ['panne', 'En panne'], ['hors_service', 'Hors service']];

export const EXPENSE_CATEGORY_OPTIONS: [string, string][] = [
  ['semences', 'Semences et plants'], ['engrais', 'Engrais et amendements'], ['phytosanitaire', 'Produits phytosanitaires'],
  ['main_oeuvre', "Main-d'œuvre et travaux"], ['carburant_transport', 'Carburant et transport'], ['irrigation', 'Irrigation et eau'],
  ['materiel', 'Matériel et outillage'], ['stockage', 'Stockage et emballage'], ['autre', 'Autre'],
];
