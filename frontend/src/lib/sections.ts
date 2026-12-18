import { Activity, Bot, Database, Gauge, LayoutDashboard, Radar, ScanSearch, ShieldAlert, type LucideIcon } from "lucide-react";

export const sections: { path: string; title: string; icon: LucideIcon }[] = [
  { path: "/", title: "Security overview", icon: LayoutDashboard },
  { path: "/traffic", title: "Network traffic", icon: Activity },
  { path: "/anomalies", title: "Anomaly detection", icon: ScanSearch },
  { path: "/threats", title: "Threat intelligence", icon: ShieldAlert },
  { path: "/forecast", title: "Attack forecasting", icon: Radar },
  { path: "/analyst", title: "AI security analyst", icon: Bot },
  { path: "/datasets", title: "Dataset management", icon: Database },
  { path: "/models", title: "Model performance", icon: Gauge },
];
