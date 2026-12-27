import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, type GraphLink, type GraphNode, type NewReview } from "../api/client";
import { useSession } from "../api/session";
import { formatDate } from "../format";

type Verdict = NewReview["verdict"];

const CHOICES: Record<Verdict, string> = {
  supported: "The link holds",
  disputed: "The link does not hold",
  withdrawn: "Withdraw my verdict",
};

interface Props {
  from: GraphNode;
  link: GraphLink;
  canJudge: boolean;
}

/** What analysts think of a link, beside what the sources say, and a form for analysts. */
export function Verdicts({ from, link, canJudge }: Props) {
  const { data: session } = useSession();
  const [open, setOpen] = useState(false);
  const [saved, setSaved] = useState(false);
  const member = session?.member;
  const mayJudge = canJudge && member && member.role !== "viewer";
  return (
    <>
      {link.reviews.length > 0 && (
        <ul aria-label="Verdicts" className="mt-3 grid gap-3">
          {link.reviews.map(({ verdict, reason, author, at }) => (
            <li
              key={at + author}
              className={`border-l-2 pl-3 ${verdict === "disputed" ? "border-warning" : "border-line"}`}
            >
              <p className="whitespace-pre-line break-words">{reason}</p>
              <p className="mt-1 text-sm text-muted">
                <span className="text-ink">
                  {verdict === "disputed" ? "Disputed" : "Supported"}
                </span>{" "}
                by {author} on {formatDate(at)}.
              </p>
            </li>
          ))}
        </ul>
      )}
      {mayJudge &&
        (open ? (
          <VerdictForm
            from={from}
            link={link}
            hasVerdict={link.reviews.some(({ author }) => author === member.name)}
            onClose={(done) => {
              setOpen(false);
              setSaved(done);
            }}
          />
        ) : (
          <button type="button" onClick={() => setOpen(true)} className="mt-3 field py-1.5">
            Give your verdict
          </button>
        ))}
      <p role="status" className="text-sm text-muted not-empty:mt-2">
        {saved && !open ? "Your verdict is saved." : ""}
      </p>
    </>
  );
}

interface FormProps {
  from: GraphNode;
  link: GraphLink;
  hasVerdict: boolean;
  onClose: (saved: boolean) => void;
}

function VerdictForm({ from, link, hasVerdict, onClose }: FormProps) {
  const queries = useQueryClient();
  const save = useMutation({
    mutationFn: api.reviewLink,
    onSuccess: async () => {
      await queries.invalidateQueries({ queryKey: ["graph"] });
      onClose(true);
    },
  });
  const choices: Verdict[] = ["supported", "disputed"];
  if (hasVerdict) {
    choices.push("withdrawn");
  }
  const [start, end] = link.direction === "outgoing" ? [from, link.node] : [link.node, from];

  function submit(fields: FormData) {
    save.mutate({
      start: { type: start.type, key: start.key },
      relation: link.relation,
      end: { type: end.type, key: end.key },
      verdict: fields.get("verdict") as Verdict,
      reason: String(fields.get("reason")),
    });
  }

  return (
    <form
      aria-label="Your verdict"
      onSubmit={(event) => {
        event.preventDefault();
        submit(new FormData(event.currentTarget));
      }}
      className="mt-3 grid gap-3 rounded-md border border-line p-3"
    >
      <fieldset className="grid gap-1.5">
        <legend className="mb-1.5 font-medium">Your verdict</legend>
        {choices.map((verdict) => (
          <label key={verdict} className="flex items-center gap-2">
            <input type="radio" name="verdict" value={verdict} required />
            {CHOICES[verdict]}
          </label>
        ))}
      </fieldset>
      <label className="grid gap-1">
        <span className="text-sm text-muted">Reason</span>
        <textarea name="reason" required maxLength={2000} rows={3} className="field" />
      </label>
      <p className="text-sm text-muted">
        Everyone who opens this link can read your name, verdict and reason. What the sources say
        stays as it is.
      </p>
      {save.error && (
        <p role="alert" className="text-sm">
          Your verdict is not saved: {save.error.message}
        </p>
      )}
      <div className="flex gap-3">
        <button type="submit" disabled={save.isPending} className="field py-1.5">
          Save verdict
        </button>
        <button type="button" onClick={() => onClose(false)} className="field py-1.5 text-muted">
          Cancel
        </button>
      </div>
    </form>
  );
}
