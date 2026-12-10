export interface User {
  id: string;
  phone: string | null;
  email: string;
  first_name: string;
  last_name: string;
  full_name: string;
  role: 'farmer' | 'admin';
  /** Calculé par le serveur (is_staff ou rôle admin) ; chaque route d'administration le revérifie. */
  is_platform_admin?: boolean;
  location: string | null;
  date_of_birth: string | null;
  date_joined: string;
}

export interface Farm {
  id: string;
  name: string;
  region: string;
  total_area_ha: string | null;
  is_demo: boolean;
  created_at: string;
  updated_at: string;
}

export interface Preferences {
  avatar: string;
  theme: 'system' | 'light' | 'dark';
  default_period: 'year' | '12m' | 'quarter' | 'last_year';
  text_size: 'normal' | 'large';
  hidden_alerts: string[];
}

export const DEFAULT_PREFERENCES: Preferences = {
  avatar: '', theme: 'system', default_period: 'year', text_size: 'normal', hidden_alerts: [],
};

/** Ce que l'on saisit pour se connecter : un numéro de téléphone ou une adresse e-mail. */
export type Identifier = { phone_number: string } | { email: string };
