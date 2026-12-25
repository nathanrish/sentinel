import {
  Bug,
  Building2,
  Flag,
  type LucideIcon,
  Package,
  ShieldCheck,
  Swords,
  Terminal,
  Users,
} from "lucide-react";
import type { NodeType } from "../api/client";
import type { Basis } from "./model";

/** An icon tells the types apart. The colours are those of the other pages: pink for CVEs, violet for ATT&CK. */
export const NODE_STYLES: Record<NodeType, { icon: LucideIcon; ring: string; ink: string }> = {
  vulnerability: { icon: Bug, ring: "stroke-exploited", ink: "text-exploited" },
  vendor: { icon: Building2, ring: "stroke-muted", ink: "text-ink" },
  product: { icon: Package, ring: "stroke-muted", ink: "text-ink" },
  technique: { icon: Swords, ring: "stroke-volume", ink: "text-link" },
  group: { icon: Users, ring: "stroke-volume", ink: "text-link" },
  software: { icon: Terminal, ring: "stroke-volume", ink: "text-link" },
  campaign: { icon: Flag, ring: "stroke-volume", ink: "text-link" },
  mitigation: { icon: ShieldCheck, ring: "stroke-volume", ink: "text-link" },
};

/** Each basis has its own pattern, so that none is told by colour alone. */
export const LINE_STYLES: Record<Basis, { strokeWidth: number; strokeDasharray?: string }> = {
  observed: { strokeWidth: 3.5 },
  source_claim: { strokeWidth: 1.5 },
  analyst: { strokeWidth: 2, strokeDasharray: "10 5" },
  inferred: { strokeWidth: 2, strokeDasharray: "2 5" },
  names: { strokeWidth: 1.5, strokeDasharray: "9 4 2 4" },
};
