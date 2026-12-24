import type { AttackKind } from "./api/client";

/** How each kind of ATT&CK object is named, in the order in which kinds are listed. */
export const KIND_LABELS: Record<AttackKind, { one: string; many: string }> = {
  technique: { one: "Technique", many: "Techniques" },
  tactic: { one: "Tactic", many: "Tactics" },
  group: { one: "Group", many: "Groups" },
  software: { one: "Software", many: "Software" },
  campaign: { one: "Campaign", many: "Campaigns" },
  mitigation: { one: "Mitigation", many: "Mitigations" },
};

export const KINDS = Object.keys(KIND_LABELS) as AttackKind[];

export function parseKind(value: string | null | undefined): AttackKind | undefined {
  return KINDS.find((kind) => kind === value);
}

/** The address of an object's page. It keeps the release, unless that is the newest one. */
export function attackPath(kind: AttackKind, attackId: string, version: string | undefined) {
  return `/attack/${kind}/${attackId}${version ? `?version=${version}` : ""}`;
}
