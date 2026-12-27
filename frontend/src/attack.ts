import type { AttackKind, AttackRelation, TechniqueClaim } from "./api/client";

/** How each kind of ATT&CK object is named, in the order in which kinds are listed. */
export const KIND_LABELS: Record<AttackKind, { one: string; many: string }> = {
  technique: { one: "Technique", many: "Techniques" },
  tactic: { one: "Tactic", many: "Tactics" },
  group: { one: "Group", many: "Groups" },
  software: { one: "Software", many: "Software" },
  campaign: { one: "Campaign", many: "Campaigns" },
  mitigation: { one: "Mitigation", many: "Mitigations" },
};

/** How a statement is introduced, before the name of its source. */
export const CLASSIFICATIONS: Record<AttackRelation["classification"], string> = {
  observed: "Observed",
  source_claim: "Stated by",
  analyst: "Analyst judgement from",
  inferred: "Inferred from",
};

/** The part that a technique plays in the exploitation of a CVE. */
export const CLAIM_TYPES: Record<TechniqueClaim["type"], string> = {
  exploitation_technique: "Exploitation technique",
  primary_impact: "Primary impact",
  secondary_impact: "Secondary impact",
};

export const KINDS = Object.keys(KIND_LABELS) as AttackKind[];

export function parseKind(value: string | null | undefined): AttackKind | undefined {
  return KINDS.find((kind) => kind === value);
}

/** The address of an object's page. It keeps the release, unless that is the newest one. */
export function attackPath(kind: AttackKind, attackId: string, version: string | undefined) {
  return `/attack/${kind}/${attackId}${version ? `?version=${version}` : ""}`;
}
