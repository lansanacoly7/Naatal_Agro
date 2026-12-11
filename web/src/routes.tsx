import {
  Bot, CalendarCheck, ClipboardCheck, CloudSun, PiggyBank, Receipt, FileBarChart, LayoutDashboard, LucideIcon, Map, Package, Settings, ShieldCheck, Sprout, Tractor, UserPlus, Users, Wallet,
} from 'lucide-react';

export interface NavItem {
  path: string;
  label: string;
  icon: LucideIcon;
  /** Ce que l'écran contiendra (affiché tant qu'il est en préparation). */
  plan: string[];
}

export interface NavSection {
  title: string;
  adminOnly?: boolean;
  items: NavItem[];
}

export const NAV_SECTIONS: NavSection[] = [
  {
    title: 'Pilotage',
    items: [
      { path: '/', label: "Vue d'ensemble", icon: LayoutDashboard,
        plan: ['Bénéfice, revenus, dépenses, surface et effectif', 'Courbes mensuelles', 'Alertes à traiter'] },
      { path: '/finances', label: 'Finances', icon: Wallet,
        plan: ['Bénéfices détaillés et marge', 'Dépenses par catégorie', 'Comparaison de périodes'] },
      { path: '/factures', label: 'Factures clients', icon: Receipt, plan: [] },
      { path: '/budget', label: 'Budget', icon: PiggyBank, plan: [] },
      { path: '/rapports', label: 'Rapports', icon: FileBarChart,
        plan: ['Choix de la période et des sections', 'Aperçu imprimable (PDF)', 'Export CSV'] },
      { path: '/assistant', label: 'Assistant IA', icon: Bot,
        plan: ["Questions sur les chiffres de l'exploitation", 'Questions suggérées', 'Chiffres cités dans chaque réponse'] },
    ],
  },
  {
    title: 'Exploitation',
    items: [
      { path: '/parcelles', label: 'Parcelles', icon: Map,
        plan: ['Carte et liste des parcelles', 'Rentabilité et rendement par hectare'] },
      { path: '/cultures', label: 'Cultures et récoltes', icon: Sprout,
        plan: ['Avancement des cultures', 'Dates de récolte prévues', 'Rendements'] },
      { path: '/employes', label: 'Employés', icon: Users,
        plan: ['Liste, ajout et modification', 'Masse salariale', 'Salaires versés'] },
      { path: '/planning', label: 'Planning et tâches', icon: CalendarCheck, plan: [] },
      { path: '/presences', label: 'Présences et paie', icon: ClipboardCheck, plan: [] },
      { path: '/meteo', label: 'Météo', icon: CloudSun, plan: [] },
      { path: '/stocks', label: 'Stocks et achats', icon: Package, plan: [] },
      { path: '/materiel', label: 'Matériel', icon: Tractor,
        plan: ['Liste et état du matériel', 'Calendrier de maintenance', "Coûts d'entretien"] },
    ],
  },
  {
    title: 'Mon compte',
    items: [
      { path: '/equipe', label: 'Mon équipe', icon: UserPlus, plan: [] },
      { path: '/profil', label: 'Profil et paramètres', icon: Settings, plan: [] },
    ],
  },
  {
    title: 'Naatal Agro',
    adminOnly: true,
    items: [
      { path: '/admin', label: 'Administration', icon: ShieldCheck,
        plan: ['Utilisateurs', "Usage de l'IA", 'Marchés et prix', 'Alertes ravageurs', 'Contenus à valider'] },
    ],
  },
];

export const ALL_ITEMS = NAV_SECTIONS.flatMap((s) => s.items);
