export interface User {
  id: string;
  phone: string | null;
  first_name: string;
  last_name: string;
  full_name: string;
  role: 'farmer' | 'admin';
  location: string | null;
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
