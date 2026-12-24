import type { ExploitedCve, LandscapeWeek } from "../../api/client";
import { formatDate, formatQuantity } from "../../format";

export type LandscapeHit =
  | { kind: "exploited"; item: ExploitedCve }
  | { kind: "cell"; week: LandscapeWeek; band: string; count: number };

export function LandscapeTooltip({ hit }: { hit: LandscapeHit }) {
  if (hit.kind === "cell") {
    return (
      <>
        <strong className="block">{formatQuantity(hit.count, "CVE")}</strong>
        <span className="text-muted">
          CVSS {hit.band}, week of {formatDate(hit.week.week_start)}
        </span>
      </>
    );
  }
  const { cve_id, name, cvss_score, cvss_version, cvss_provider, date_added } = hit.item;
  return (
    <>
      <strong className="block">{cve_id}</strong>
      <span className="block">{name}</span>
      <span className="block text-muted">
        CVSS {cvss_version} {cvss_score?.toFixed(1)} by {cvss_provider}
      </span>
      <span className="block text-muted">Listed by CISA {formatDate(date_added)}</span>
    </>
  );
}
