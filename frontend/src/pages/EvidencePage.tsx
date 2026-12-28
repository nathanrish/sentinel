import { useQuery } from "@tanstack/react-query";
import { CircleCheck, CircleQuestionMark, Download, TriangleAlert } from "lucide-react";
import { Link, useParams } from "react-router";
import { ApiError, api, type ForecastEvidence } from "../api/client";
import { Fact } from "../components/Fact";
import { Panel } from "../components/Panel";
import { QueryState } from "../components/QueryState";
import { formatCount, formatTime } from "../format";

export function EvidencePage() {
  const { forecastId = "" } = useParams();
  const query = useQuery({
    queryKey: ["evidence", forecastId],
    queryFn: ({ signal }) => api.forecastEvidence(forecastId, signal),
  });
  // Lost or changed evidence is a finding. Trying again would not help.
  const finding =
    query.error instanceof ApiError && [404, 409].includes(query.error.status)
      ? query.error.message
      : undefined;
  return (
    <>
      <p className="mb-2">
        <Link to="/forecast" className="text-link-underlined">
          KEV forecast
        </Link>
      </p>
      <h1 className="text-3xl font-semibold">The file behind a forecast</h1>
      <p className="mt-2 mb-6 max-w-prose text-muted">
        SENTINEL keeps the exact file that each forecast was made from. When this page opens, it
        counts that file again and lets the model make the forecast again.
      </p>
      {finding ? (
        <Panel title="This forecast cannot be checked">
          <p className="flex items-start gap-2">
            <TriangleAlert aria-hidden="true" className="mt-1 size-4.5 shrink-0 text-critical" />
            {finding}
          </p>
        </Panel>
      ) : (
        <QueryState query={query} loadingLabel="Checking the file…">
          {(evidence) => <Evidence id={forecastId} evidence={evidence} />}
        </QueryState>
      )}
    </>
  );
}

function Evidence({ id, evidence }: { id: string; evidence: ForecastEvidence }) {
  return (
    <div className="grid items-start gap-6 xl:grid-cols-2">
      <Panel title="Made again just now">
        <ul className="grid gap-3">
          <Check
            passed={evidence.same_data}
            yes="The file gives the same weekly counts as when the forecast was made."
            no="The file gives other weekly counts than when the forecast was made."
          />
          <Check
            passed={evidence.same_forecast}
            yes="The model gives the same forecast again."
            no="The model gives another forecast now."
            unknown="The model has changed since, so this forecast cannot be made again."
          />
        </ul>
        <p className="mt-4 max-w-prose text-sm text-muted">
          This shows that the forecast follows from the file. That nobody replaced both later rests
          on the word of whoever runs this server, since no outsider has witnessed them.
        </p>
      </Panel>
      <Panel title="The file">
        <dl className="grid gap-4">
          <Fact label="Source">
            <a href={evidence.source_url} className="text-link-underlined">
              {evidence.source_name}
            </a>
          </Fact>
          <Fact label="Fetched">{formatTime(evidence.retrieved_at)}</Fact>
          <Fact label="Version">{evidence.source_version ?? "Not stated"}</Fact>
          <Fact label="Licence">{evidence.licence}</Fact>
          <Fact label="Size">{formatCount(evidence.size_bytes)} bytes</Fact>
          <Fact label="SHA-256">
            <span className="break-all">{evidence.snapshot_sha256}</span>
          </Fact>
        </dl>
        <p className="mt-5">
          <a
            href={`/api/v1/forecasts/${encodeURIComponent(id)}/evidence/file`}
            download
            className="field inline-flex items-center gap-2"
          >
            <Download aria-hidden="true" className="size-4.5" />
            Download the file
          </a>
        </p>
        <p className="mt-3 max-w-prose text-sm text-muted">
          To check it yourself, compare the SHA-256 of the download with the one above.
        </p>
      </Panel>
    </div>
  );
}

interface CheckProps {
  /** Null if it cannot be said. */
  passed: boolean | null;
  yes: string;
  no: string;
  unknown?: string;
}

function Check({ passed, yes, no, unknown }: CheckProps) {
  const [Icon, colour, text] =
    passed === null
      ? [CircleQuestionMark, "text-muted", unknown]
      : passed
        ? [CircleCheck, "text-link", yes]
        : [TriangleAlert, "text-critical", no];
  return (
    <li className="flex items-start gap-2">
      <Icon aria-hidden="true" className={`mt-1 size-4.5 shrink-0 ${colour}`} />
      {text}
    </li>
  );
}
