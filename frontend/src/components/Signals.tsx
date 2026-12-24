import { ShieldAlert, ShieldQuestion } from "lucide-react";
import type { ReactNode } from "react";
import type { VulnerabilityDetail } from "../api/client";
import { SEVERITY_CLASSES } from "../colours";
import { formatDate, formatProbability } from "../format";
import { Gauge } from "./charts/Gauge";

interface SignalProps {
  title: string;
  question: string;
  children: ReactNode;
  source: string;
}

function Signal({ title, question, children, source }: SignalProps) {
  return (
    <section aria-label={title} className="panel flex flex-col p-5 text-center">
      <h2 className="text-lg font-semibold">{title}</h2>
      <p className="text-sm text-muted">{question}</p>
      <div className="my-4 grid min-h-40 grow place-items-center">{children}</div>
      <p className="text-sm text-muted">{source}</p>
    </section>
  );
}

/** Three signals that answer different questions, so they are never combined into one. */
export function Signals({ detail }: { detail: VulnerabilityDetail }) {
  const { score, epss, kev } = detail;
  return (
    <div className="mt-6 grid gap-4 md:grid-cols-3">
      <Signal
        title="Severity"
        question="How bad could it be?"
        source={
          score
            ? `CVSS ${score.version}, scored by ${score.provider}`
            : "No provider gave a CVSS score"
        }
      >
        {score ? (
          <Gauge
            share={score.score / 10}
            stroke={SEVERITY_CLASSES[score.severity].stroke}
            value={score.score.toFixed(1)}
            caption={`${score.severity}, of 10`}
          />
        ) : (
          <p className="text-xl text-muted">No score</p>
        )}
      </Signal>
      <Signal
        title="Likelihood"
        question="Will it be exploited within 30 days?"
        source={epss ? `EPSS for ${formatDate(epss.day)}, a forecast by FIRST` : "EPSS by FIRST"}
      >
        {epss ? (
          <Gauge
            share={epss.score}
            stroke="stroke-forecast"
            value={formatProbability(epss.score)}
            caption="estimated chance"
          />
        ) : (
          <p className="text-xl text-muted">No estimate</p>
        )}
      </Signal>
      <Signal
        title="Exploitation"
        question="Is it used in real attacks?"
        source="CISA Known Exploited Vulnerabilities"
      >
        {kev?.listed ? (
          <div className="grid justify-items-center gap-2">
            <ShieldAlert aria-hidden="true" className="size-16 text-exploited" strokeWidth={1.5} />
            <p className="text-xl font-semibold">Confirmed by CISA</p>
            <p className="text-sm text-muted">
              {kev.ransomware_use === "known"
                ? "Also in ransomware campaigns"
                : "No statement on ransomware"}
            </p>
          </div>
        ) : (
          <div className="grid justify-items-center gap-2">
            <ShieldQuestion aria-hidden="true" className="size-16 text-muted" strokeWidth={1.5} />
            <p className="text-xl font-semibold">{kev ? "No longer listed" : "Not in KEV"}</p>
            <p className="text-sm text-muted">It may still be exploited</p>
          </div>
        )}
      </Signal>
    </div>
  );
}
