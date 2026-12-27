import { useQuery } from "@tanstack/react-query";
import { type AttackRelease, api } from "../api/client";
import { formatDate, formatTime } from "../format";

interface PickerProps {
  /** The release in the address, or undefined for the newest one. */
  version: string | undefined;
  onChange: (version: string) => void;
}

export function ReleasePicker({ version, onChange }: PickerProps) {
  const { data = [] } = useQuery({
    queryKey: ["attack-releases"],
    queryFn: ({ signal }) => api.attackReleases(signal),
  });
  const newest = data[0]?.version;
  return (
    <label className="grid gap-1">
      <span className="text-sm text-muted">Release</span>
      <select
        value={version ?? newest ?? ""}
        onChange={(event) => onChange(event.target.value === newest ? "" : event.target.value)}
        className="field"
      >
        {data.map((release) => (
          <option key={release.version} value={release.version}>
            {release.version}
            {release.version === newest && " (newest)"}
          </option>
        ))}
      </select>
    </label>
  );
}

/** The release shown, and the notice that MITRE's terms require on every copy. */
export function AttackNotice({ release }: { release: AttackRelease }) {
  return (
    <footer className="mt-12 max-w-3xl border-t border-line pt-4 text-sm text-muted">
      <p>
        ATT&amp;CK for Enterprise {release.version}, released {formatDate(release.released_at)} and
        retrieved {formatTime(release.retrieved_at)}.
      </p>
      <p className="mt-1">
        © {new Date(release.released_at).getUTCFullYear()} The MITRE Corporation. This work is
        reproduced and distributed with the permission of The MITRE Corporation.{" "}
        <a
          href="https://attack.mitre.org/resources/legal-and-branding/terms-of-use/"
          rel="noreferrer"
          className="text-link-underlined"
        >
          Terms of use
        </a>
      </p>
      <p className="mt-1">{release.copyright}</p>
    </footer>
  );
}

/** For pages without a release of their own. They show the newest one, or the newest known at a past time. */
export function NewestAttackNotice({ knownAt }: { knownAt?: string | null }) {
  const { data } = useQuery({
    queryKey: ["attack-releases"],
    queryFn: ({ signal }) => api.attackReleases(signal),
  });
  const newest = data?.find(
    ({ retrieved_at }) => !knownAt || Date.parse(retrieved_at) <= Date.parse(knownAt),
  );
  return newest ? <AttackNotice release={newest} /> : null;
}
