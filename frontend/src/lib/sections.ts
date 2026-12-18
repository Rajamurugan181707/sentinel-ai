import { Activity, Bot, Database, Gauge, LayoutDashboard, Radar, ScanSearch, ShieldAlert, type LucideIcon } from "lucide-react";

export const sections: { path: string; title: string; icon: LucideIcon; group: string }[] = [
  { path: "/", title: "Security overview", icon: LayoutDashboard, group: "Monitor" },
  { path: "/traffic", title: "Network traffic", icon: Activity, group: "Monitor" },
  { path: "/anomalies", title: "Anomaly detection", icon: ScanSearch, group: "Monitor" },
  { path: "/threats", title: "Threat intelligence", icon: ShieldAlert, group: "Monitor" },
  { path: "/forecast", title: "Attack forecasting", icon: Radar, group: "Monitor" },
  { path: "/analyst", title: "AI security analyst", icon: Bot, group: "Assist" },
  { path: "/datasets", title: "Dataset management", icon: Database, group: "Manage" },
  { path: "/models", title: "Model performance", icon: Gauge, group: "Manage" },
];
