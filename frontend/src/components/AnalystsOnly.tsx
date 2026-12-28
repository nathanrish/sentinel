import type { ReactNode } from "react";
import { SIGN_IN_ADDRESS } from "../api/client";
import { isAnalyst, useSession } from "../api/session";
import { QueryState } from "./QueryState";

interface Props {
  title: string;
  /** Why not everyone may see it. */
  reason: string;
  children: ReactNode;
}

/** Shows its content to analysts and administrators, and tells everyone else why they do not see it. */
export function AnalystsOnly({ title, reason, children }: Props) {
  const session = useSession();
  return (
    <QueryState query={session} loadingLabel="Checking who is signed in…">
      {({ member, sign_in }) =>
        isAnalyst({ member, sign_in }) ? (
          children
        ) : (
          <div className="panel max-w-prose p-6">
            <h2 className="text-lg font-semibold">{title}</h2>
            <p className="mt-2">
              {reason}
              {member &&
                " You are signed in as a viewer. An administrator can make you an analyst."}
              {!member && !sign_in && " This server has no sign-in."}
            </p>
            {!member && sign_in && (
              <a href={SIGN_IN_ADDRESS} className="mt-4 inline-block field">
                Sign in with Google
              </a>
            )}
          </div>
        )
      }
    </QueryState>
  );
}
