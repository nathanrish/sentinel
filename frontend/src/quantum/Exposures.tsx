import {
  CircleDashed,
  CircleQuestionMark,
  Combine,
  KeyRound,
  LockOpen,
  type LucideIcon,
  ShieldCheck,
  TriangleAlert,
} from "lucide-react";
import type { AlgorithmExposure, Exposure, Purpose } from "../api/client";

interface Meaning {
  label: string;
  /** What it means for a plan. Never that something is safe. */
  advice: string;
  icon: LucideIcon;
  colour: string;
}

export const MEANINGS: Record<Exposure, Meaning> = {
  vulnerable: {
    label: "Quantum-vulnerable",
    advice: "A large quantum computer would break it. Plan to replace it.",
    icon: LockOpen,
    colour: "text-warning",
  },
  weak_today: {
    label: "Weak today",
    advice: "It is too weak already, without any quantum computer. Replace it now.",
    icon: TriangleAlert,
    colour: "text-critical",
  },
  hybrid: {
    label: "Hybrid",
    advice: "It joins a vulnerable and a resistant algorithm, and holds while one of them does.",
    icon: Combine,
    colour: "text-link",
  },
  resistant: {
    label: "Made to resist",
    advice: "It follows a finished standard that is made to withstand quantum computers.",
    icon: ShieldCheck,
    colour: "text-link",
  },
  unstandardised: {
    label: "Not yet standardised",
    advice:
      "It is made to withstand quantum computers, but no finished NIST standard describes it.",
    icon: CircleDashed,
    colour: "text-muted",
  },
  symmetric: {
    label: "Symmetric or hash",
    advice: "Quantum computers are no reason to replace it. Its keys and its use still matter.",
    icon: KeyRound,
    colour: "text-muted",
  },
  unknown: {
    label: "Unknown",
    advice:
      "The name is not understood, which says nothing about its strength. Find out what it is.",
    icon: CircleQuestionMark,
    colour: "text-muted",
  },
};

const PURPOSES: Record<Purpose, string> = {
  key_establishment: "Agrees on keys: traffic recorded today could be decrypted later.",
  signature: "Signs: signatures could be forged once such a computer exists.",
};

export function Exposures({ exposures }: { exposures: AlgorithmExposure[] }) {
  return (
    <ul aria-label="Algorithms" className="grid gap-3 md:grid-cols-2 2xl:grid-cols-4">
      {exposures.map((item, index) => (
        // biome-ignore lint/suspicious/noArrayIndexKey: a user may enter the same name twice
        <ExposureCard key={index} item={item} />
      ))}
    </ul>
  );
}

function ExposureCard({ item }: { item: AlgorithmExposure }) {
  const { label, advice, icon: Icon, colour } = MEANINGS[item.exposure];
  const urgent = item.exposure === "vulnerable";
  return (
    <li className="rounded-lg border border-line bg-raised/50 p-4">
      <h3 className="font-semibold break-all">{item.name}</h3>
      <p className={`mt-2 flex items-center gap-2 text-lg font-medium ${colour}`}>
        <Icon aria-hidden="true" className="size-5 shrink-0" />
        {label}
      </p>
      <p className="mt-1">{advice}</p>
      {urgent &&
        item.purposes.map((purpose) => (
          <p key={purpose} className="mt-2 text-sm text-muted">
            {PURPOSES[purpose]}
          </p>
        ))}
      {item.not_understood.length > 0 && (
        <p className="mt-2 text-sm text-muted break-words">
          Not understood: {item.not_understood.join(", ")}
        </p>
      )}
    </li>
  );
}
