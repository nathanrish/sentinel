import type { ReactNode } from "react";
import { SIGN_IN_ADDRESS } from "../api/client";
import { useSession } from "../api/session";
import { QueryState } from "../components/QueryState";

/** Shows its content to analysts, and tells everyone else why they do not see it. */
export function AnalystsOnly({ children }: { children: ReactNode }) {
  const session = useSession();
  return (
    <QueryState query={session} loadingLabel="Checking who is signed in…">
      {({ member, sign_in }) =>
        member && member.role !== "viewer" ? (
          children
        ) : (
          <div className="panel max-w-prose p-6">
            <h2 className="text-lg font-semibold">Only analysts can read inventories</h2>
            <p className="mt-2">
              An inventory shows where an organisation is weak, so it is not public.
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
